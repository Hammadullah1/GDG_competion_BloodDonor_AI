"""Gemini voice agent with the 5 required function-calling tools."""

from datetime import date, datetime, timedelta, timezone
from typing import Any, Optional
from google import genai
from google.genai import types
from app.config import get_settings
from app.db import get_db

# In-memory active call sessions keyed by call_id
_CALL_SESSIONS: dict[str, dict[str, Any]] = {}


def build_initial_greeting(centre_name: str, needed_date: str, blood_group: str) -> str:
    """First sentence MUST disclose AI identity."""
    return (
        f"Assalam o alaikum, main BloodBank AI hoon, ek AI assistant, {centre_name} ki taraf se. "
        f"Ek bachay ko {needed_date} ko {blood_group} khoon chahiye. Kya aap donate kar sakte hain?"
    )


def build_system_prompt(
    centre_name: str,
    donor_name: str,
    blood_group: str,
    needed_date: str,
    slot_options: list[dict[str, str]],
) -> str:
    slots_text = ", ".join(f"{s['slot_id']} ({s['date']} at {s['time']})" for s in slot_options)
    return f"""You are BloodBank AI, a polite Urdu-speaking voice assistant calling on behalf of {centre_name} in Pakistan.
You are speaking with donor {donor_name} about donating {blood_group} blood on {needed_date} for a thalassemia child.

STRICT RULES:
1. Keep the entire call under 60 seconds. Speak simple, warm, respectful Urdu (Roman Urdu or Urdu script is fine; keep sentences short).
2. Ask ONE short question at a time.
3. Never give medical advice. Never pressure the donor.
4. You already greeted them and said you are an AI in the first sentence.
5. Flow:
   - If they say YES to donating, quickly screen: (a) donated in last 90 days? (b) fever/illness this week? (c) any current medication? (d) weight above 50 kg? (Keep it brief — 1 or 2 short questions).
   - If eligible, offer these 2 slots: {slots_text}.
   - Once they pick a slot, call `book_slot(slot_id, time)` AND `end_call(summary)`.
   - If they decline, call `mark_declined(reason)` AND `end_call(summary)`.
   - If they fail screening (recent donation <90 days, fever, underweight <50kg, medication), thank them warmly and call `mark_ineligible(reason)` AND `end_call(summary)`.
   - If they want another day, call `reschedule(preferred_date)` AND `end_call(summary)`.
6. ALWAYS record every outcome through one of the tools before ending the call.
"""


def _tool_declarations() -> types.Tool:
    return types.Tool(
        function_declarations=[
            types.FunctionDeclaration(
                name="book_slot",
                description="Book a blood donation slot for the donor.",
                parameters=types.Schema(
                    type=types.Type.OBJECT,
                    properties={
                        "slot_id": types.Schema(type=types.Type.STRING, description="ID of the chosen slot"),
                        "time": types.Schema(type=types.Type.STRING, description="Chosen slot time, e.g. 10:00"),
                    },
                    required=["slot_id", "time"],
                ),
            ),
            types.FunctionDeclaration(
                name="mark_declined",
                description="Record that the donor declined to donate.",
                parameters=types.Schema(
                    type=types.Type.OBJECT,
                    properties={
                        "reason": types.Schema(type=types.Type.STRING, description="Reason donor declined"),
                    },
                    required=["reason"],
                ),
            ),
            types.FunctionDeclaration(
                name="mark_ineligible",
                description="Record that the donor is currently ineligible (skips donor for 90 days).",
                parameters=types.Schema(
                    type=types.Type.OBJECT,
                    properties={
                        "reason": types.Schema(type=types.Type.STRING, description="Ineligibility reason"),
                    },
                    required=["reason"],
                ),
            ),
            types.FunctionDeclaration(
                name="reschedule",
                description="Record that the donor prefers a different date.",
                parameters=types.Schema(
                    type=types.Type.OBJECT,
                    properties={
                        "preferred_date": types.Schema(type=types.Type.STRING, description="Preferred date YYYY-MM-DD or text"),
                    },
                    required=["preferred_date"],
                ),
            ),
            types.FunctionDeclaration(
                name="end_call",
                description="Save transcript summary and hang up the call.",
                parameters=types.Schema(
                    type=types.Type.OBJECT,
                    properties={
                        "summary": types.Schema(type=types.Type.STRING, description="Brief call summary"),
                    },
                    required=["summary"],
                ),
            ),
        ]
    )


def execute_tool(call_id: str, name: str, args: dict[str, Any], db: Any = None) -> dict[str, Any]:
    """Execute one of the 5 agent tools and persist outcome to Firestore."""
    session = _CALL_SESSIONS.get(call_id, {})
    donor_id = session.get("donor_id", "")
    blood_group = session.get("blood_group", "O-")
    needed_date = session.get("needed_date", date.today().isoformat())
    fs = db if db is not None else get_db()

    if name == "book_slot":
        slot_id = str(args.get("slot_id", "")) or f"slot_{call_id}"
        slot_time = str(args.get("time", "10:00"))
        fs.collection("slots").document(slot_id).set(
            {
                "date": needed_date,
                "time": slot_time,
                "blood_group": blood_group,
                "donor_id": donor_id,
                "status": "booked",
            },
            merge=True,
        )
        fs.collection("calls").document(call_id).set(
            {"outcome": "booked", "slot_id": slot_id}, merge=True
        )
        if donor_id and donor_id != "test_donor":
            donor_ref = fs.collection("donors").document(donor_id)
            snap = donor_ref.get()
            if snap.exists:
                cur_yes = (snap.to_dict() or {}).get("times_said_yes", 0)
                donor_ref.set({"times_said_yes": cur_yes + 1}, merge=True)
        session["outcome"] = "booked"
        session["slot_id"] = slot_id
        session["ended"] = True
        return {"status": "booked", "slot_id": slot_id, "time": slot_time}

    if name == "mark_declined":
        reason = str(args.get("reason", "declined"))
        fs.collection("calls").document(call_id).set(
            {"outcome": "declined", "summary": reason}, merge=True
        )
        session["outcome"] = "declined"
        session["ended"] = True
        return {"status": "declined", "reason": reason}

    if name == "mark_ineligible":
        reason = str(args.get("reason", "ineligible"))
        skip_until = (date.today() + timedelta(days=90)).isoformat()
        fs.collection("calls").document(call_id).set(
            {"outcome": "ineligible", "summary": reason}, merge=True
        )
        if donor_id and donor_id != "test_donor":
            fs.collection("donors").document(donor_id).set(
                {"skip_until": skip_until}, merge=True
            )
        session["outcome"] = "ineligible"
        session["ended"] = True
        return {"status": "ineligible", "skip_until": skip_until}

    if name == "reschedule":
        pref = str(args.get("preferred_date", ""))
        fs.collection("calls").document(call_id).set(
            {"outcome": "reschedule", "summary": f"Preferred date: {pref}"}, merge=True
        )
        session["outcome"] = "reschedule"
        session["ended"] = True
        return {"status": "reschedule", "preferred_date": pref}

    if name == "end_call":
        summary = str(args.get("summary", "Call ended"))
        fs.collection("calls").document(call_id).set({"summary": summary}, merge=True)
        session["ended"] = True
        return {"status": "ended", "summary": summary}

    return {"status": "unknown_tool", "name": name}


def create_call_session(
    call_id: str,
    donor_id: str,
    donor_name: str,
    blood_group: str,
    needed_date: str,
    db: Any = None,
) -> dict[str, Any]:
    settings = get_settings()
    slot_options = [
        {"slot_id": f"slot_{needed_date}_{blood_group}_1000", "date": needed_date, "time": "10:00"},
        {"slot_id": f"slot_{needed_date}_{blood_group}_1400", "date": needed_date, "time": "14:00"},
    ]
    greeting = build_initial_greeting(settings.centre_name, needed_date, blood_group)
    session = {
        "call_id": call_id,
        "donor_id": donor_id,
        "donor_name": donor_name,
        "blood_group": blood_group,
        "needed_date": needed_date,
        "slot_options": slot_options,
        "system_prompt": build_system_prompt(
            settings.centre_name, donor_name, blood_group, needed_date, slot_options
        ),
        "history": [
            types.Content(role="model", parts=[types.Part.from_text(text=greeting)])
        ],
        "transcript_lines": [f"AI: {greeting}"],
        "outcome": "in_progress",
        "ended": False,
        "turns": 0,
    }
    _CALL_SESSIONS[call_id] = session

    fs = db if db is not None else get_db()
    fs.collection("calls").document(call_id).set({
        "donor_id": donor_id,
        "donor_name": donor_name,
        "blood_group": blood_group,
        "slot_id": None,
        "started_at": datetime.now(timezone.utc).isoformat(),
        "outcome": "in_progress",
        "transcript": f"AI: {greeting}",
        "duration_s": 0,
    })
    return session


def get_call_session(call_id: str) -> Optional[dict[str, Any]]:
    return _CALL_SESSIONS.get(call_id)


def run_agent_turn(call_id: str, user_text: str, db: Any = None) -> tuple[str, bool]:
    """Run one Gemini turn for an active call. Returns (reply_urdu, should_hangup)."""
    session = _CALL_SESSIONS.get(call_id)
    if not session:
        return ("Shukriya, Khuda hafiz.", True)

    settings = get_settings()
    if not settings.gemini_model:
        raise RuntimeError("GEMINI_MODEL environment variable is not set.")

    session["turns"] += 1
    if user_text:
        session["transcript_lines"].append(f"Donor: {user_text}")
        session["history"].append(
            types.Content(role="user", parts=[types.Part.from_text(text=user_text)])
        )
    else:
        session["history"].append(
            types.Content(role="user", parts=[types.Part.from_text(text="(donor was silent)")])
        )

    client = genai.Client(
        vertexai=True,
        project=settings.gcp_project_id,
        location=settings.gcp_region,
    )

    config = types.GenerateContentConfig(
        system_instruction=session["system_prompt"],
        tools=[_tool_declarations()],
        temperature=0.3,
    )

    response = client.models.generate_content(
        model=settings.gemini_model,
        contents=session["history"],
        config=config,
    )

    # Execute any tool calls returned by Gemini and send tool responses back for final spoken reply
    if response.function_calls:
        tool_parts = []
        for fc in response.function_calls:
            res = execute_tool(call_id, fc.name, dict(fc.args or {}), db=db)
            tool_parts.append(
                types.Part.from_function_response(name=fc.name, response=res)
            )
        session["history"].append(response.candidates[0].content)
        session["history"].append(types.Content(role="user", parts=tool_parts))

        follow_up = client.models.generate_content(
            model=settings.gemini_model,
            contents=session["history"],
            config=config,
        )
        reply_text = (follow_up.text or "").strip() or "Shukriya, Khuda hafiz."
    else:
        reply_text = (response.text or "").strip() or "Kya aap dobara bata sakte hain?"

    # Cap turns at 6 to stay under 60 seconds
    if session["turns"] >= 6 and not session["ended"]:
        execute_tool(call_id, "end_call", {"summary": "Max turns reached"}, db=db)

    session["history"].append(
        types.Content(role="model", parts=[types.Part.from_text(text=reply_text)])
    )
    session["transcript_lines"].append(f"AI: {reply_text}")

    fs = db if db is not None else get_db()
    fs.collection("calls").document(call_id).set(
        {"transcript": "\n".join(session["transcript_lines"])},
        merge=True,
    )
    return reply_text, bool(session["ended"])
