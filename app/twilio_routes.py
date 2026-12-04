"""Twilio outbound voice webhooks (turn-based: Record -> STT ur-PK -> Gemini -> TTS -> Play)."""

import uuid
from datetime import date, timedelta
from xml.sax.saxutils import escape
import httpx
from fastapi import APIRouter, Form, HTTPException, Query, Request, Response
from twilio.rest import Client as TwilioClient
from app.config import get_settings
from app.db import get_db
from app.speech import get_audio, store_audio, synthesize_urdu, transcribe_urdu_wav
from app.voice_agent import create_call_session, get_call_session, run_agent_turn

router = APIRouter()


def place_outbound_call(
    phone: str,
    donor_id: str,
    donor_name: str,
    blood_group: str,
    needed_date: str,
) -> dict:
    """Create call session in Firestore and trigger outbound Twilio call."""
    settings = get_settings()
    if not all([settings.twilio_account_sid, settings.twilio_auth_token, settings.twilio_from_number, settings.public_base_url]):
        raise HTTPException(
            status_code=500,
            detail="Missing Twilio or PUBLIC_BASE_URL configuration in environment.",
        )

    call_id = f"call_{uuid.uuid4().hex[:12]}"
    create_call_session(
        call_id=call_id,
        donor_id=donor_id,
        donor_name=donor_name,
        blood_group=blood_group,
        needed_date=needed_date,
    )

    base = settings.public_base_url.rstrip("/")
    twilio_client = TwilioClient(settings.twilio_account_sid, settings.twilio_auth_token)
    call = twilio_client.calls.create(
        to=phone,
        from_=settings.twilio_from_number,
        url=f"{base}/twilio/voice?call_id={call_id}",
        status_callback=f"{base}/twilio/status?call_id={call_id}",
        status_callback_event=["completed", "busy", "no-answer", "failed", "canceled"],
        timeout=25,
    )

    get_db().collection("calls").document(call_id).set(
        {"twilio_call_sid": call.sid}, merge=True
    )
    return {"call_id": call_id, "twilio_call_sid": call.sid, "to": phone}


@router.post("/calls/test")
def test_call(
    phone: str = Query(..., description="Verified E.164 phone number, e.g. +923001234567"),
    blood_group: str = Query("O-"),
    needed_date: str = Query(default_factory=lambda: (date.today() + timedelta(days=2)).isoformat()),
    donor_name: str = Query("Test Donor"),
):
    """Place one test Urdu call and log the outcome in Firestore."""
    return place_outbound_call(
        phone=phone,
        donor_id="test_donor",
        donor_name=donor_name,
        blood_group=blood_group,
        needed_date=needed_date,
    )


def _twiml_play_and_record(play_url: str, action_url: str) -> Response:
    xml = (
        '<?xml version="1.0" encoding="UTF-8"?>'
        "<Response>"
        f"<Play>{escape(play_url)}</Play>"
        f'<Record maxLength="10" playBeep="false" timeout="3" action="{escape(action_url)}" />'
        "</Response>"
    )
    return Response(content=xml, media_type="application/xml")


def _twiml_play_and_hangup(play_url: str) -> Response:
    xml = (
        '<?xml version="1.0" encoding="UTF-8"?>'
        "<Response>"
        f"<Play>{escape(play_url)}</Play>"
        "<Hangup/>"
        "</Response>"
    )
    return Response(content=xml, media_type="application/xml")


def _base_url(request: Request) -> str:
    settings = get_settings()
    if settings.public_base_url:
        return settings.public_base_url.rstrip("/")
    return str(request.base_url).rstrip("/")


@router.post("/twilio/voice")
def twilio_voice(request: Request, call_id: str = Query(...)):
    session = get_call_session(call_id)
    if not session:
        return Response(
            content='<?xml version="1.0" encoding="UTF-8"?><Response><Hangup/></Response>',
            media_type="application/xml",
        )
    greeting = session["transcript_lines"][0].removeprefix("AI: ")
    mp3_bytes = synthesize_urdu(greeting)
    audio_id = store_audio(mp3_bytes)
    base = _base_url(request)
    return _twiml_play_and_record(
        play_url=f"{base}/twilio/audio/{audio_id}.mp3",
        action_url=f"{base}/twilio/turn?call_id={call_id}",
    )


@router.post("/twilio/turn")
def twilio_turn(
    request: Request,
    call_id: str = Query(...),
    RecordingUrl: str = Form(default=""),
):
    settings = get_settings()
    user_text = ""
    if RecordingUrl:
        wav_url = f"{RecordingUrl}.wav"
        resp = httpx.get(
            wav_url,
            auth=(settings.twilio_account_sid, settings.twilio_auth_token),
            timeout=15.0,
            follow_redirects=True,
        )
        if resp.status_code == 200:
            user_text = transcribe_urdu_wav(resp.content)

    reply_text, should_hangup = run_agent_turn(call_id, user_text)
    mp3_bytes = synthesize_urdu(reply_text)
    audio_id = store_audio(mp3_bytes)
    base = _base_url(request)
    play_url = f"{base}/twilio/audio/{audio_id}.mp3"

    if should_hangup:
        return _twiml_play_and_hangup(play_url)
    return _twiml_play_and_record(
        play_url=play_url,
        action_url=f"{base}/twilio/turn?call_id={call_id}",
    )


@router.get("/twilio/audio/{audio_id}.mp3")
def serve_audio(audio_id: str):
    data = get_audio(audio_id)
    if not data:
        raise HTTPException(status_code=404, detail="Audio not found")
    return Response(content=data, media_type="audio/mpeg")


@router.post("/twilio/status")
def twilio_status(
    call_id: str = Query(...),
    CallStatus: str = Form(default=""),
    CallDuration: str = Form(default="0"),
):
    db = get_db()
    updates: dict = {"duration_s": int(CallDuration or 0)}
    session = get_call_session(call_id)
    if CallStatus in ("no-answer", "busy", "failed", "canceled"):
        if not session or session.get("outcome") == "in_progress":
            updates["outcome"] = "no_answer"
            if session:
                session["outcome"] = "no_answer"
                session["ended"] = True
    db.collection("calls").document(call_id).set(updates, merge=True)
    return {"ok": True, "call_id": call_id, "status": CallStatus}
