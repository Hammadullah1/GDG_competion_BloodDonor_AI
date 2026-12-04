"""Forecasting and donor-ranking planner for BloodBank AI."""

from datetime import date, datetime, timedelta
from typing import Optional
from app.models import BloodGroup, Child, Donor, Gap, Slot

BLOOD_GROUPS: list[BloodGroup] = ["A+", "A-", "B+", "B-", "O+", "O-", "AB+", "AB-"]


def _parse_date(value: Optional[str]) -> Optional[date]:
    if not value:
        return None
    return datetime.fromisoformat(value[:10]).date()


def compute_gaps(
    children: list[Child],
    slots: list[Slot],
    today: Optional[date] = None,
    horizon_days: int = 14,
) -> list[Gap]:
    """Compute blood unit shortages over the next `horizon_days` days."""
    ref_day = today or date.today()
    end_day = ref_day + timedelta(days=horizon_days)

    needed: dict[tuple[str, BloodGroup], int] = {}
    for child in children:
        next_dt = _parse_date(child.next_transfusion)
        if next_dt is None:
            continue
        if ref_day <= next_dt <= end_day:
            key = (next_dt.isoformat(), child.blood_group)
            needed[key] = needed.get(key, 0) + child.units_needed

    booked: dict[tuple[str, BloodGroup], int] = {}
    for slot in slots:
        if slot.status in ("booked", "done"):
            key = (slot.date, slot.blood_group)
            booked[key] = booked.get(key, 0) + 1

    gaps: list[Gap] = []
    for (gap_date, bg), units_req in sorted(needed.items()):
        units_bk = booked.get((gap_date, bg), 0)
        short = units_req - units_bk
        if short > 0:
            gaps.append(
                Gap(
                    date=gap_date,
                    blood_group=bg,
                    units_needed=units_req,
                    units_booked=units_bk,
                    units_short=short,
                )
            )
    return gaps


def is_donor_eligible(
    donor: Donor,
    blood_group: BloodGroup,
    today: Optional[date] = None,
    min_donation_gap_days: int = 90,
    min_call_cooldown_days: int = 7,
) -> bool:
    """Return True if donor matches blood group, consented, >=90d since donation, and >=7d since last call."""
    if not donor.consent or donor.blood_group != blood_group:
        return False

    ref_day = today or date.today()

    last_don = _parse_date(donor.last_donation)
    if last_don is not None and (ref_day - last_don).days < min_donation_gap_days:
        return False

    last_call = _parse_date(donor.last_called)
    if last_call is not None and (ref_day - last_call).days < min_call_cooldown_days:
        return False

    skip_until = _parse_date(donor.skip_until)
    if skip_until is not None and ref_day < skip_until:
        return False

    return True


def rank_donors_for_gap(
    donors: list[Donor],
    blood_group: BloodGroup,
    today: Optional[date] = None,
    min_donation_gap_days: int = 90,
    min_call_cooldown_days: int = 7,
) -> list[Donor]:
    """Filter eligible donors and rank by response rate (yes/called, 0.5 prior if never called), then longest since donation."""
    ref_day = today or date.today()
    eligible = [
        d
        for d in donors
        if is_donor_eligible(
            d,
            blood_group=blood_group,
            today=ref_day,
            min_donation_gap_days=min_donation_gap_days,
            min_call_cooldown_days=min_call_cooldown_days,
        )
    ]

    def sort_key(d: Donor) -> tuple[float, int]:
        response_rate = (d.times_said_yes / d.times_called) if d.times_called > 0 else 0.5
        last_don = _parse_date(d.last_donation)
        days_since_donation = (ref_day - last_don).days if last_don is not None else 9999
        return (response_rate, days_since_donation)

    return sorted(eligible, key=sort_key, reverse=True)


def compute_calendar_grid(
    children: list[Child],
    slots: list[Slot],
    today: Optional[date] = None,
    horizon_days: int = 14,
) -> dict:
    """Build a 14-day x 8-blood-group supply grid for the dashboard."""
    ref_day = today or date.today()
    dates = [(ref_day + timedelta(days=i)).isoformat() for i in range(horizon_days)]

    needed: dict[tuple[str, str], int] = {}
    children_map: dict[tuple[str, str], list[dict]] = {}
    for child in children:
        key = (child.next_transfusion, child.blood_group)
        needed[key] = needed.get(key, 0) + child.units_needed
        children_map.setdefault(key, []).append({
            "id": child.id,
            "name": child.name,
            "units_needed": child.units_needed,
        })

    booked: dict[tuple[str, str], int] = {}
    for slot in slots:
        if slot.status in ("booked", "done"):
            key = (slot.date, slot.blood_group)
            booked[key] = booked.get(key, 0) + 1

    cells: list[dict] = []
    for d_str in dates:
        for bg in BLOOD_GROUPS:
            req = needed.get((d_str, bg), 0)
            bk = booked.get((d_str, bg), 0)
            short = max(0, req - bk)
            if req == 0:
                status = "none"
            elif short == 0:
                status = "green"
            elif bk > 0:
                status = "amber"
            else:
                status = "red"
            cells.append({
                "date": d_str,
                "blood_group": bg,
                "needed": req,
                "booked": bk,
                "short": short,
                "status": status,
                "children": children_map.get((d_str, bg), []),
            })

    return {"dates": dates, "blood_groups": BLOOD_GROUPS, "cells": cells}
