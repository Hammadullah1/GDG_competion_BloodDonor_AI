"""Unit tests for the BloodBank AI planner (90-day rule, 7-day cooldown, ranking, gaps)."""

from datetime import date, timedelta
from app.models import Child, Donor, Slot
from app.planner import compute_gaps, is_donor_eligible, rank_donors_for_gap


def test_90_day_rule_and_eligibility():
    today = date(2026, 12, 4)

    # Exactly 90 days ago -> eligible
    d_90 = Donor(
        id="d90",
        name="Donor 90",
        phone="+923001",
        blood_group="O-",
        city="Karachi",
        last_donation=(today - timedelta(days=90)).isoformat(),
        consent=True,
    )
    assert is_donor_eligible(d_90, "O-", today=today) is True

    # 89 days ago -> ineligible
    d_89 = Donor(
        id="d89",
        name="Donor 89",
        phone="+923002",
        blood_group="O-",
        city="Karachi",
        last_donation=(today - timedelta(days=89)).isoformat(),
        consent=True,
    )
    assert is_donor_eligible(d_89, "O-", today=today) is False

    # Never donated -> eligible
    d_never = Donor(
        id="d_never",
        name="Donor Never",
        phone="+923003",
        blood_group="O-",
        city="Karachi",
        last_donation=None,
        consent=True,
    )
    assert is_donor_eligible(d_never, "O-", today=today) is True

    # Called 6 days ago -> ineligible (7-day cooldown)
    d_recent_call = Donor(
        id="d_rc",
        name="Donor Recent Call",
        phone="+923004",
        blood_group="O-",
        city="Karachi",
        last_donation=(today - timedelta(days=120)).isoformat(),
        last_called=(today - timedelta(days=6)).isoformat(),
        consent=True,
    )
    assert is_donor_eligible(d_recent_call, "O-", today=today) is False

    # No consent -> ineligible
    d_no_consent = Donor(
        id="d_nc",
        name="Donor No Consent",
        phone="+923005",
        blood_group="O-",
        city="Karachi",
        last_donation=(today - timedelta(days=150)).isoformat(),
        consent=False,
    )
    assert is_donor_eligible(d_no_consent, "O-", today=today) is False


def test_donor_ranking_response_rate_then_longest_gap():
    today = date(2026, 12, 4)

    # Low response rate (1/4 = 0.25), very old donation
    d_low = Donor(
        id="low",
        name="Low Rate",
        phone="+923001",
        blood_group="O-",
        city="Karachi",
        last_donation=(today - timedelta(days=300)).isoformat(),
        times_called=4,
        times_said_yes=1,
        consent=True,
    )
    # High response rate (3/4 = 0.75), 100 days ago
    d_high_100 = Donor(
        id="high_100",
        name="High 100",
        phone="+923002",
        blood_group="O-",
        city="Karachi",
        last_donation=(today - timedelta(days=100)).isoformat(),
        times_called=4,
        times_said_yes=3,
        consent=True,
    )
    # Same high response rate (3/4 = 0.75), 180 days ago -> should rank #1
    d_high_180 = Donor(
        id="high_180",
        name="High 180",
        phone="+923003",
        blood_group="O-",
        city="Karachi",
        last_donation=(today - timedelta(days=180)).isoformat(),
        times_called=4,
        times_said_yes=3,
        consent=True,
    )
    # Ineligible (50 days ago) -> excluded
    d_inelig = Donor(
        id="inelig",
        name="Ineligible",
        phone="+923004",
        blood_group="O-",
        city="Karachi",
        last_donation=(today - timedelta(days=50)).isoformat(),
        times_called=1,
        times_said_yes=1,
        consent=True,
    )

    ranked = rank_donors_for_gap([d_low, d_high_100, d_high_180, d_inelig], "O-", today=today)
    assert [d.id for d in ranked] == ["high_180", "high_100", "low"]


def test_compute_gaps_subtracts_booked_slots():
    today = date(2026, 12, 4)
    target = (today + timedelta(days=2)).isoformat()
    far_future = (today + timedelta(days=20)).isoformat()

    children = [
        Child(
            id="c1",
            name="Child 1",
            blood_group="O-",
            interval_days=14,
            last_transfusion=(today - timedelta(days=12)).isoformat(),
            next_transfusion=target,
            units_needed=2,
        ),
        Child(
            id="c2",
            name="Child 2",
            blood_group="O-",
            interval_days=14,
            last_transfusion=(today - timedelta(days=12)).isoformat(),
            next_transfusion=target,
            units_needed=1,
        ),
        Child(
            id="c3",
            name="Child 3 (outside 14d)",
            blood_group="A+",
            interval_days=28,
            last_transfusion=(today - timedelta(days=8)).isoformat(),
            next_transfusion=far_future,
            units_needed=1,
        ),
    ]
    slots = [
        Slot(id="s1", date=target, time="10:00", blood_group="O-", status="booked"),
        Slot(id="s2", date=target, time="11:00", blood_group="O-", status="open"),  # open does not reduce gap
    ]

    gaps = compute_gaps(children, slots, today=today, horizon_days=14)
    assert len(gaps) == 1
    assert gaps[0].date == target
    assert gaps[0].blood_group == "O-"
    assert gaps[0].units_needed == 3
    assert gaps[0].units_booked == 1
    assert gaps[0].units_short == 2
