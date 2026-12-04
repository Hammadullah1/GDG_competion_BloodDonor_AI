"""Sequential planning & outbound calling orchestrator."""

import logging
import time
import uuid
from datetime import date, datetime, timezone
from typing import Any, Callable, Optional
from app.db import get_db
from app.models import Child, Donor, Slot
from app.planner import compute_gaps, rank_donors_for_gap
from app.twilio_routes import place_outbound_call
from app.voice_agent import get_call_session

logger = logging.getLogger(__name__)

_AGENT_STATE: dict[str, Any] = {
    "is_running": False,
    "steps": [],
    "started_at": None,
}


def get_agent_state() -> dict[str, Any]:
    return {
        "is_running": _AGENT_STATE["is_running"],
        "steps": list(_AGENT_STATE["steps"]),
        "started_at": _AGENT_STATE["started_at"],
    }


def _load_collection(db: Any, name: str, model_cls: type) -> list:
    docs = db.collection(name).stream()
    items = []
    for doc in docs:
        data = doc.to_dict() or {}
        data["id"] = doc.id
        items.append(model_cls(**data))
    return items


def _wait_for_call_outcome(
    call_id: str, db: Any, timeout_s: int = 75, poll_interval_s: float = 1.0
) -> str:
    """Wait until the active call reaches a terminal outcome or times out."""
    deadline = time.monotonic() + timeout_s
    while time.monotonic() < deadline:
        session = get_call_session(call_id)
        if session and session.get("ended") and session.get("outcome") != "in_progress":
            return str(session["outcome"])
        snap = db.collection("calls").document(call_id).get()
        if snap.exists:
            outcome = (snap.to_dict() or {}).get("outcome", "in_progress")
            if outcome != "in_progress":
                return str(outcome)
        time.sleep(poll_interval_s)
    return "no_answer"


def run_plan(
    db: Any = None,
    call_fn: Optional[Callable[..., dict]] = None,
    wait_fn: Optional[Callable[[str, Any], str]] = None,
    max_attempts_per_gap: int = 5,
    today: Optional[date] = None,
) -> dict:
    """Execute one planning & outreach cycle, saving a plan_runs record."""
    fs = db if db is not None else get_db()
    placer = call_fn or place_outbound_call
    waiter = wait_fn or _wait_for_call_outcome
    ref_day = today or date.today()

    children: list[Child] = _load_collection(fs, "children", Child)
    donors: list[Donor] = _load_collection(fs, "donors", Donor)
    slots: list[Slot] = _load_collection(fs, "slots", Slot)

    gaps = compute_gaps(children, slots, today=ref_day, horizon_days=14)
    calls_placed = 0
    slots_filled = 0
    gaps_summary: list[dict] = []
    called_donor_ids: set[str] = set()

    _AGENT_STATE["is_running"] = True
    _AGENT_STATE["started_at"] = datetime.now(timezone.utc).isoformat()
    _AGENT_STATE["steps"] = []

    try:
        for gap in gaps:
            _AGENT_STATE["steps"].append({
                "label": f"Found {gap.units_short}-unit {gap.blood_group} gap ({gap.date})",
                "status": "done",
            })
            ranked = [
                d
                for d in rank_donors_for_gap(donors, gap.blood_group, today=ref_day)
                if d.id not in called_donor_ids
            ]
            attempts = 0
            filled_for_gap = 0

            for donor in ranked:
                if filled_for_gap >= gap.units_short or attempts >= max_attempts_per_gap:
                    break

                attempts += 1
                calls_placed += 1
                _AGENT_STATE["steps"].append({
                    "label": f"Calling {donor.name} ({gap.blood_group})",
                    "status": "active",
                })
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
                    _AGENT_STATE["steps"][-1]["status"] = "done"
                    _AGENT_STATE["steps"].append({"label": "Failed", "status": "done"})
                    continue

                outcome = waiter(call_info["call_id"], fs)
                _AGENT_STATE["steps"][-1]["status"] = "done"
                label_outcome = "Booked ✓" if outcome == "booked" else outcome.replace("_", " ").title()
                _AGENT_STATE["steps"].append({"label": label_outcome, "status": "done"})
                if outcome == "booked":
                    filled_for_gap += 1
                    slots_filled += 1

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
