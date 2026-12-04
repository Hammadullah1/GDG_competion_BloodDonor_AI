"""Browser Web-Call fallback endpoints (reuses Gemini + 5 tools + STT ur-PK + TTS)."""

import time
import uuid
from typing import Any, Optional
from fastapi import APIRouter, File, Form, HTTPException, UploadFile
from app.db import get_db
from app.speech import store_audio, synthesize_urdu, transcribe_urdu_browser
from app.voice_agent import create_call_session, get_call_session, run_agent_turn

router = APIRouter()

_ACTIVE_BROWSER_CALL: Optional[dict[str, Any]] = None


def get_active_browser_call() -> Optional[dict[str, Any]]:
    if not _ACTIVE_BROWSER_CALL:
        return None
    elapsed = int(time.monotonic() - _ACTIVE_BROWSER_CALL["ring_started_at"])
    return {
        "call_id": _ACTIVE_BROWSER_CALL["call_id"],
        "donor_id": _ACTIVE_BROWSER_CALL["donor_id"],
        "donor_name": _ACTIVE_BROWSER_CALL["donor_name"],
        "blood_group": _ACTIVE_BROWSER_CALL["blood_group"],
        "needed_date": _ACTIVE_BROWSER_CALL["needed_date"],
        "status": _ACTIVE_BROWSER_CALL["status"],
        "greeting": _ACTIVE_BROWSER_CALL["greeting"],
        "greeting_audio_url": _ACTIVE_BROWSER_CALL["greeting_audio_url"],
        "transcript": _ACTIVE_BROWSER_CALL["transcript"],
        "ring_elapsed_s": elapsed,
    }


def clear_active_browser_call(call_id: Optional[str] = None) -> None:
    global _ACTIVE_BROWSER_CALL
    if call_id is None or (_ACTIVE_BROWSER_CALL and _ACTIVE_BROWSER_CALL["call_id"] == call_id):
        _ACTIVE_BROWSER_CALL = None


def place_browser_call(
    phone: str,
    donor_id: str,
    donor_name: str,
    blood_group: str,
    needed_date: str,
    db: Any = None,
) -> dict:
    """Create a call session and expose an incoming browser call card instead of dialing Twilio."""
    global _ACTIVE_BROWSER_CALL
    call_id = f"bcall_{uuid.uuid4().hex[:10]}"
    session = create_call_session(
        call_id=call_id,
        donor_id=donor_id,
        donor_name=donor_name,
        blood_group=blood_group,
        needed_date=needed_date,
        db=db,
    )
    greeting = session["transcript_lines"][0].removeprefix("AI: ")
    mp3_bytes = synthesize_urdu(greeting)
    audio_id = store_audio(mp3_bytes)

    _ACTIVE_BROWSER_CALL = {
        "call_id": call_id,
        "donor_id": donor_id,
        "donor_name": donor_name,
        "blood_group": blood_group,
        "needed_date": needed_date,
        "status": "ringing",
        "greeting": greeting,
        "greeting_audio_url": f"/twilio/audio/{audio_id}.mp3",
        "transcript": f"AI: {greeting}",
        "ring_started_at": time.monotonic(),
    }
    return {"call_id": call_id, "to": phone, "mode": "browser"}


@router.post("/api/webcall/{call_id}/answer")
def answer_browser_call(call_id: str):
    if not _ACTIVE_BROWSER_CALL or _ACTIVE_BROWSER_CALL["call_id"] != call_id:
        raise HTTPException(status_code=404, detail="No matching ringing call")
    _ACTIVE_BROWSER_CALL["status"] = "connected"
    return {
        "call_id": call_id,
        "status": "connected",
        "greeting": _ACTIVE_BROWSER_CALL["greeting"],
        "audio_url": _ACTIVE_BROWSER_CALL["greeting_audio_url"],
        "transcript": _ACTIVE_BROWSER_CALL["transcript"],
    }


@router.post("/api/webcall/{call_id}/decline")
def decline_browser_call(call_id: str):
    session = get_call_session(call_id)
    if session:
        session["outcome"] = "no_answer"
        session["ended"] = True
    get_db().collection("calls").document(call_id).set(
        {"outcome": "no_answer", "summary": "Declined in browser"}, merge=True
    )
    clear_active_browser_call(call_id)
    return {"ok": True, "outcome": "no_answer"}


@router.post("/api/webcall/{call_id}/turn")
async def browser_call_turn(
    call_id: str,
    audio: Optional[UploadFile] = File(default=None),
    text: str = Form(default=""),
):
    session = get_call_session(call_id)
    if not session:
        raise HTTPException(status_code=404, detail="Call session not found")

    user_text = text.strip()
    if audio is not None and not user_text:
        audio_bytes = await audio.read()
        user_text = transcribe_urdu_browser(audio_bytes, audio.content_type or "")

    reply_text, should_hangup = run_agent_turn(call_id, user_text)
    mp3_bytes = synthesize_urdu(reply_text)
    audio_id = store_audio(mp3_bytes)
    transcript = "\n".join(session["transcript_lines"])

    if _ACTIVE_BROWSER_CALL and _ACTIVE_BROWSER_CALL["call_id"] == call_id:
        _ACTIVE_BROWSER_CALL["transcript"] = transcript

    if should_hangup:
        clear_active_browser_call(call_id)

    return {
        "call_id": call_id,
        "user_text": user_text,
        "reply_text": reply_text,
        "audio_url": f"/twilio/audio/{audio_id}.mp3",
        "ended": should_hangup,
        "outcome": session["outcome"],
        "transcript": transcript,
    }
