"""Sequential planning & outbound calling orchestrator."""

import logging
import threading
import time
import uuid
from datetime import date, datetime, timezone
from typing import Any, Callable, Optional
from app.config import get_settings
from app.db import get_db
from app.models import Child, Donor, Slot
from app.planner import compute_gaps, rank_donors_for_gap
from app.twilio_routes import place_outbound_call
from app.voice_agent import get_call_session
from app.webcall_routes import clear_active_browser_call, get_active_browser_call, place_browser_call

logger = logging.getLogger(__name__)

_RUN_LOCK = threading.Lock()

_AGENT_STATE: dict[str, Any] = {
    "is_running": False,
    "started_at": None,
    "gaps": [],
}


def get_agent_state() -> dict[str, Any]:
    return {
        "is_running": _AGENT_STATE["is_running"],
        "started_at": _AGENT_STATE["started_at"],
        "gaps": list(reversed(_AGENT_STATE["gaps"])),
    }


def _parse_demo_phones(demo_phones_override: Optional[set[str]] = None) -> set[str]:
    if demo_phones_override is not None:
        return {p.strip() for p in demo_phones_override if p and p.strip()}
    raw = get_settings().demo_phones or ""
    return {p.strip() for p in raw.split(",") if p.strip()}


def _load_collection(db: Any, name: str, model_cls: type) -> list:
    docs = db.collection(name).stream()
    items = []
    for doc in docs:
        data = doc.to_dict() or {}
        data["id"] = doc.id
        items.append(model_cls(**data))
    return items


def _wait_for_call_outcome(
    call_id: str,
    db: Any,
    timeout_s: int = 75,
    poll_interval_s: float = 1.0,
    browser_mode: bool = False,
    ring_timeout_s: int = 20,
) -> str:
    """Wait until the active call reaches a terminal outcome or times out."""
    deadline = time.monotonic() + timeout_s
    while time.monotonic() < deadline:
        session = get_call_session(call_id)
        if session and session.get("ended") and session.get("outcome") != "in_progress":
            return str(session["outcome"])

        if browser_mode:
            active_b = get_active_browser_call()
            if (
                active_b
                and active_b["call_id"] == call_id
                and active_b["status"] == "ringing"
                and active_b["ring_elapsed_s"] >= ring_timeout_s
            ):
                if session:
                    session["outcome"] = "no_answer"
                    session["ended"] = True
                db.collection("calls").document(call_id).set(
                    {"outcome": "no_answer", "summary": "No answer in browser (20s)"}, merge=True
                )
                clear_active_browser_call(call_id)
                return "no_answer"

        snap = db.collection("calls").document(call_id).get()
        if snap.exists:
            outcome = (snap.to_dict() or {}).get("outcome", "in_progress")
            if outcome != "in_progress":
                return str(outcome)
        time.sleep(poll_interval_s)
    if browser_mode:
        clear_active_browser_call(call_id)
    return "no_answer"


def run_plan(
    db: Any = None,
    call_fn: Optional[Callable[..., dict]] = None,
    wait_fn: Optional[Callable[[str, Any], str]] = None,
    max_attempts_per_gap: int = 5,
    today: Optional[date] = None,
    blood_group: Optional[str] = None,
    earliest_only: bool = False,
    demo_phones: Optional[set[str]] = None,
    browser_mode: bool = False,
) -> dict:
    """Execute one planning & outreach cycle, saving a plan_runs record."""
    if not _RUN_LOCK.acquire(blocking=False):
        return {"status": "already running"}

    try:
        fs = db if db is not None else get_db()
        placer = call_fn or (place_browser_call if browser_mode else place_outbound_call)
        waiter = wait_fn or (
            lambda cid, d: _wait_for_call_outcome(cid, d, browser_mode=browser_mode)
        )
        ref_day = today or date.today()
        allowed_phones = _parse_demo_phones(demo_phones)

        children: list[Child] = _load_collection(fs, "children", Child)
        donors: list[Donor] = _load_collection(fs, "donors", Donor)
        slots: list[Slot] = _load_collection(fs, "slots", Slot)

        gaps = compute_gaps(children, slots, today=ref_day, horizon_days=14)
        if blood_group:
            gaps = [g for g in gaps if g.blood_group == blood_group]
        if earliest_only and gaps:
            gaps = gaps[:1]

        calls_placed = 0
        slots_filled = 0
        gaps_summary: list[dict] = []
        called_donor_ids: set[str] = set()

        _AGENT_STATE["is_running"] = True
        _AGENT_STATE["started_at"] = datetime.now(timezone.utc).isoformat()
        _AGENT_STATE["gaps"] = []

        try:
            for gap in gaps:
                ranked = [
                    d
                    for d in rank_donors_for_gap(donors, gap.blood_group, today=ref_day)
                    if d.id not in called_donor_ids
                    and (not allowed_phones or d.phone.strip() in allowed_phones)
                ]

                gap_state: dict[str, Any] = {
                    "date": gap.date,
                    "blood_group": gap.blood_group,
                    "units_short": gap.units_short,
                    "status": "running",
                    "message": "",
                    "attempts": [],
                }
                _AGENT_STATE["gaps"].append(gap_state)

                if not ranked:
                    gap_state["status"] = "follow_up"
                    gap_state["message"] = "Needs staff follow-up"
                    gap_dict = gap.model_dump()
                    gap_dict["filled_in_run"] = 0
                    gap_dict["attempts"] = 0
                    gap_dict["flagged_red"] = True
                    gap_dict["needs_follow_up"] = True
                    gaps_summary.append(gap_dict)
                    continue

                attempts = 0
                filled_for_gap = 0

                for donor in ranked:
                    if filled_for_gap >= gap.units_short or attempts >= max_attempts_per_gap:
                        break

                    attempts += 1
                    calls_placed += 1
                    attempt_entry = {"donor_name": donor.name, "outcome": "in_progress"}
                    gap_state["attempts"].append(attempt_entry)

                    if donor.id:
                        called_donor_ids.add(donor.id)
                        fs.collection("donors").document(donor.id).set(
                            {
                                "times_called": donor.times_called + 1,
                                "last_called": ref_day.isoformat(),
                            },
                            merge=True,
                        )

                    try:
                        call_info = placer(
                            phone=donor.phone,
                            donor_id=donor.id or "",
                            donor_name=donor.name,
                            blood_group=gap.blood_group,
                            needed_date=gap.date,
                        )
                    except Exception as exc:
                        logger.exception("Failed to place outbound call to donor %s: %s", donor.id, exc)
                        failed_call_id = f"call_failed_{uuid.uuid4().hex[:10]}"
                        fs.collection("calls").document(failed_call_id).set({
                            "donor_id": donor.id or "",
                            "donor_name": donor.name,
                            "blood_group": gap.blood_group,
                            "slot_id": None,
                            "started_at": datetime.now(timezone.utc).isoformat(),
                            "outcome": "failed",
                            "transcript": "",
                            "summary": f"Call placement failed: {exc}",
                            "duration_s": 0,
                        })
                        attempt_entry["outcome"] = "failed"
                        continue

                    outcome = waiter(call_info["call_id"], fs)
                    attempt_entry["outcome"] = outcome
                    if outcome == "booked":
                        filled_for_gap += 1
                        slots_filled += 1

                if filled_for_gap >= gap.units_short:
                    gap_state["status"] = "covered"
                    gap_state["message"] = f"Filled {filled_for_gap}/{gap.units_short}"
                else:
                    gap_state["status"] = "follow_up"
                    gap_state["message"] = "Needs staff follow-up"

                gap_dict = gap.model_dump()
                gap_dict["filled_in_run"] = filled_for_gap
                gap_dict["attempts"] = attempts
                gap_dict["flagged_red"] = filled_for_gap < gap.units_short
                gaps_summary.append(gap_dict)
        finally:
            _AGENT_STATE["is_running"] = False

        run_id = f"run_{uuid.uuid4().hex[:10]}"
        plan_record = {
            "run_at": datetime.now(timezone.utc).isoformat(),
            "gaps_found": gaps_summary,
            "calls_placed": calls_placed,
            "slots_filled": slots_filled,
        }
        fs.collection("plan_runs").document(run_id).set(plan_record)
        return {"run_id": run_id, **plan_record}
    finally:
        _RUN_LOCK.release()
