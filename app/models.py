from typing import Literal, Optional
from pydantic import BaseModel, Field

BloodGroup = Literal["A+", "A-", "B+", "B-", "O+", "O-", "AB+", "AB-"]
SlotStatus = Literal["open", "booked", "done", "no_show"]
CallOutcome = Literal["booked", "declined", "no_answer", "ineligible", "reschedule", "in_progress", "failed"]


class Child(BaseModel):
    id: Optional[str] = None
    name: str
    age: Optional[int] = None
    blood_group: BloodGroup
    interval_days: int = Field(ge=7, le=60)
    last_transfusion: str  # YYYY-MM-DD
    next_transfusion: str  # YYYY-MM-DD
    units_needed: int = Field(default=1, ge=1, le=5)


class Donor(BaseModel):
    id: Optional[str] = None
    name: str
    phone: str
    blood_group: BloodGroup
    city: str
    last_donation: Optional[str] = None  # YYYY-MM-DD or None
    consent: bool = True
    times_called: int = 0
    times_said_yes: int = 0
    last_called: Optional[str] = None  # ISO datetime or YYYY-MM-DD
    skip_until: Optional[str] = None  # YYYY-MM-DD (e.g. 90-day skip after ineligible)


class Slot(BaseModel):
    id: Optional[str] = None
    date: str  # YYYY-MM-DD
    time: str  # HH:MM
    blood_group: BloodGroup
    child_id: Optional[str] = None
    donor_id: Optional[str] = None
    status: SlotStatus = "open"


class CallRecord(BaseModel):
    id: Optional[str] = None
    donor_id: str
    donor_name: Optional[str] = None
    blood_group: Optional[BloodGroup] = None
    slot_id: Optional[str] = None
    twilio_call_sid: Optional[str] = None
    started_at: str  # ISO datetime
    outcome: CallOutcome = "in_progress"
    transcript: str = ""
    summary: Optional[str] = None
    duration_s: int = 0


class Gap(BaseModel):
    date: str  # YYYY-MM-DD
    blood_group: BloodGroup
    units_needed: int
    units_booked: int
    units_short: int
    flagged_red: bool = False


class PlanRun(BaseModel):
    id: Optional[str] = None
    run_at: str  # ISO datetime
    gaps_found: list[dict] = Field(default_factory=list)
    calls_placed: int = 0
    slots_filled: int = 0
