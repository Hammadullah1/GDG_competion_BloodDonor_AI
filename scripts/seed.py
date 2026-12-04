"""Seed Firestore with realistic demo data for Fatimid Thalassemia Centre, Karachi.

All patient and donor names are completely made up.
Run with: python -m scripts.seed --clear
"""

import argparse
import os
import random
from datetime import date, datetime, timedelta, timezone
from app.db import get_db

# Replace with your Twilio-verified phone numbers (or set VERIFIED_PHONE_1..4 env vars).
# All 4 are O- with 120d since last donation and 5/5 response rate so they rank #1 for the O- demo gap.
VERIFIED_DONOR_SLOTS = [
    {
        "id": "donor_verified_1",
        "name": "Tariq Mahmood",
        "phone": os.getenv("VERIFIED_PHONE_1", "+923000000001"),
        "blood_group": "O-",
        "city": "Gulshan, Karachi",
        "days_since_donation": 120,
        "consent": True,
        "times_called": 5,
        "times_said_yes": 5,
        "days_since_called": 30,
    },
    {
        "id": "donor_verified_2",
        "name": "Sanaullah Khan",
        "phone": os.getenv("VERIFIED_PHONE_2", "+923000000002"),
        "blood_group": "O-",
        "city": "North Nazimabad, Karachi",
        "days_since_donation": 120,
        "consent": True,
        "times_called": 5,
        "times_said_yes": 5,
        "days_since_called": 25,
    },
    {
        "id": "donor_verified_3",
        "name": "Hira Siddiqui",
        "phone": os.getenv("VERIFIED_PHONE_3", "+923000000003"),
        "blood_group": "O-",
        "city": "Clifton, Karachi",
        "days_since_donation": 120,
        "consent": True,
        "times_called": 5,
        "times_said_yes": 5,
        "days_since_called": 20,
    },
    {
        "id": "donor_verified_4",
        "name": "Usman Qureshi",
        "phone": os.getenv("VERIFIED_PHONE_4", "+923000000004"),
        "blood_group": "O-",
        "city": "DHA, Karachi",
        "days_since_donation": 120,
        "consent": True,
        "times_called": 5,
        "times_said_yes": 5,
        "days_since_called": 18,
    },
]

KARACHI_AREAS = [
    "Gulshan",
    "North Nazimabad",
    "Clifton",
    "Korangi",
    "Saddar",
    "Malir",
    "DHA",
    "Gulistan-e-Jauhar",
]

# 30 made-up children: B+ 9 (30%), O+ 8 (27%), A+ 7 (23%), AB+ 2 (7%), Negatives 4 (13%: 2 O-, 1 A-, 1 B-)
# Format: (name, age, blood_group, interval_days, days_ahead, units_needed)
CHILDREN_DATA = [
    # EARLIEST gap: 2-unit O- gap tomorrow (days_ahead=1, 0 booked slots)
    ("Ayaan Raza", 6, "O-", 14, 1, 1),
    ("Zoya Fatima", 9, "O-", 21, 1, 1),
    # Smaller gaps later in the 14 days (A- on day 6, B+ on day 8 & day 11)
    ("Rayyan Sheikh", 5, "A-", 14, 6, 2),
    ("Hamza Ali", 11, "B+", 14, 8, 2),
    ("Umar Farooq", 4, "B+", 14, 11, 1),
    # Covered / mixed days across 0..13 (day 0 fully covered by booked slots)
    ("Mahnoor Tariq", 7, "B+", 21, 0, 1),
    ("Bilal Ahmed", 12, "O+", 14, 0, 1),
    ("Haniya Noor", 3, "A+", 21, 2, 1),
    ("Zainab Malik", 14, "B+", 14, 2, 1),
    ("Eshal Kamran", 8, "O+", 21, 3, 1),
    ("Inaya Javed", 10, "A+", 21, 3, 1),
    ("Mustafa Hassan", 15, "O+", 14, 4, 1),
    ("Anumta Zahid", 6, "B+", 28, 4, 1),
    ("Saifullah Baig", 13, "A+", 21, 5, 1),
    ("Hareem Iqbal", 2, "O+", 14, 5, 1),
    ("Daniyal Mirza", 16, "AB+", 28, 6, 1),
    ("Sanaullah Yousuf", 9, "B-", 28, 7, 1),
    ("Mehwish Akram", 7, "O+", 14, 7, 1),
    ("Arham Siddiqui", 11, "A+", 21, 9, 1),
    ("Roha Nadeem", 4, "AB+", 28, 9, 1),
    ("Taha Mahmood", 10, "B+", 14, 10, 1),
    ("Areeba Khan", 8, "O+", 21, 10, 1),
    ("Huzaifa Tariq", 12, "A+", 14, 11, 1),
    ("Minahil Asif", 5, "B+", 21, 12, 1),
    ("Zainul Abideen", 14, "O+", 14, 12, 1),
    ("Fajar Saleem", 3, "A+", 28, 13, 1),
    ("Shayan Raza", 11, "B+", 21, 13, 1),
    ("Maham Waqar", 6, "O+", 14, 2, 1),
    ("Affan Khalid", 15, "A+", 21, 4, 1),
    ("Noorul Ain", 8, "B+", 28, 5, 1),
]

FIRST_NAMES = [
    "Kamran", "Nadia", "Faisal", "Saima", "Imran", "Ayesha", "Waqas", "Farah",
    "Asad", "Shahid", "Komal", "Noman", "Sadia", "Junaid", "Taimoor", "Hina",
    "Rizwan", "Zoya", "Fahad", "Mahira", "Ahsan", "Sajal", "Humayun", "Sheheryar",
    "Maya", "Bilal", "Urwa", "Osman", "Kubra", "Gohar", "Mawra", "Adnan",
    "Yumna", "Wahaj", "Durefishan", "Affan", "Salman", "Iqra", "Yasir", "Kinza",
]
LAST_NAMES = [
    "Abbas", "Hussain", "Rehman", "Pervez", "Qadir", "Nawaz", "Gillani", "Siddiqui",
    "Qureshi", "Rizvi", "Ijaz", "Bajwa", "Altaf", "Butt", "Nasir", "Mustafa",
    "Khan", "Malik", "Sheikh", "Mirza", "Javed", "Farooq", "Zaidi", "Saleem",
]

DONOR_BLOOD_WEIGHTS = (
    ["B+"] * 22
    + ["O+"] * 21
    + ["A+"] * 16
    + ["AB+"] * 6
    + ["O-"] * 4
    + ["A-"] * 3
    + ["B-"] * 2
    + ["AB-"] * 2
)

SAMPLE_TRANSCRIPTS = {
    "booked": (
        "AI: Assalam o alaikum, main BloodBank AI hoon, ek AI assistant, Fatimid Thalassemia Centre Karachi ki taraf se. "
        "Ek bachay ko khoon chahiye. Kya aap donate kar sakte hain?\n"
        "Donor: Walaikum assalam, ji bilkul main aa sakta hoon.\n"
        "AI: Shukriya! Kya aapko is haftay bukhar ya koi bimari rahi hai aur kya aapka wazan 50 kg se zyada hai?\n"
        "Donor: Ji koi bimari nahi aur wazan 72 kg hai.\n"
        "AI: Zabardast. Subah 10 baje ya dopehar 2 baje ka slot behtar rahega?\n"
        "Donor: Subah 10 baje book kar dein.\n"
        "AI: Aapka 10:00 AM ka slot book ho gaya hai. Allah aapko jaza de, Khuda hafiz."
    ),
    "declined": (
        "AI: Assalam o alaikum, main BloodBank AI hoon, ek AI assistant, Fatimid Thalassemia Centre Karachi ki taraf se. "
        "Ek bachay ko khoon chahiye. Kya aap donate kar sakte hain?\n"
        "Donor: Walaikum assalam, maazrat main is haftay Karachi se bahar hoon.\n"
        "AI: Koi baat nahi, aapka waqt dene ka shukriya. Khuda hafiz."
    ),
    "ineligible": (
        "AI: Assalam o alaikum, main BloodBank AI hoon, ek AI assistant, Fatimid Thalassemia Centre Karachi ki taraf se. "
        "Kya aap donate kar sakte hain?\n"
        "Donor: Ji main dena chahta hoon lekin pichlay mahinay hi donate kiya tha.\n"
        "AI: Sehat ke liye 90 din ka waqfa zaroori hai, is liye abhi aap aaraam karein. Shukriya, Khuda hafiz."
    ),
    "no_answer": "AI: (Call rang 25 seconds — no answer)",
}


def _clear_collection(db, name: str) -> None:
    for doc in db.collection(name).stream():
        doc.reference.delete()


def seed(clear: bool = False) -> dict:
    db = get_db()
    rng = random.Random(2026)
    today = date.today()
    now_utc = datetime.now(timezone.utc)

    if clear:
        for col in ("children", "donors", "slots", "calls", "plan_runs"):
            _clear_collection(db, col)

    # 1. Seed 30 children
    for idx, (name, age, bg, interval, days_ahead, units) in enumerate(CHILDREN_DATA, start=1):
        next_dt = today + timedelta(days=days_ahead)
        last_dt = next_dt - timedelta(days=interval)
        db.collection("children").document(f"child_{idx:02d}").set({
            "name": name,
            "age": age,
            "blood_group": bg,
            "interval_days": interval,
            "last_transfusion": last_dt.isoformat(),
            "next_transfusion": next_dt.isoformat(),
            "units_needed": units,
        })

    # 2. Seed 80 donors (4 verified O- slots + 76 synthetic Karachi donors)
    for item in VERIFIED_DONOR_SLOTS:
        last_don = (today - timedelta(days=item["days_since_donation"])).isoformat()
        last_call = (today - timedelta(days=item["days_since_called"])).isoformat()
        db.collection("donors").document(item["id"]).set({
            "name": item["name"],
            "phone": item["phone"],
            "blood_group": item["blood_group"],
            "city": item["city"],
            "last_donation": last_don,
            "consent": item["consent"],
            "times_called": item["times_called"],
            "times_said_yes": item["times_said_yes"],
            "last_called": last_call,
        })

    synthetic_donors = []
    for idx in range(1, 77):
        name = f"{FIRST_NAMES[(idx - 1) % len(FIRST_NAMES)]} {LAST_NAMES[(idx * 3) % len(LAST_NAMES)]}"
        bg = DONOR_BLOOD_WEIGHTS[idx - 1]
        area = KARACHI_AREAS[idx % len(KARACHI_AREAS)]
        days_don = rng.randint(30, 200)
        called = rng.randint(0, 6)
        # Keep synthetic O- donors strictly below 1.0 response rate so VERIFIED_DONOR_SLOTS rank #1
        if bg == "O-":
            called = max(called, 3)
            yes = rng.randint(1, called - 1)
        else:
            yes = rng.randint(0, called)
        days_call = rng.randint(2, 45) if called > 0 else None
        consent = (idx % 19 != 0)
        donor_id = f"donor_{idx:02d}"
        payload = {
            "name": name,
            "phone": f"+92300000{1000 + idx:04d}",
            "blood_group": bg,
            "city": f"{area}, Karachi",
            "last_donation": (today - timedelta(days=days_don)).isoformat(),
            "consent": consent,
            "times_called": called,
            "times_said_yes": yes,
            "last_called": (today - timedelta(days=days_call)).isoformat() if days_call else None,
        }
        db.collection("donors").document(donor_id).set(payload)
        synthetic_donors.append((donor_id, payload))

    # 3. Seed 12 booked slots covering several children (leaving O- day 3, A- day 6, B+ day 8/11 open as gaps)
    booked_children_indices = [6, 7, 8, 9, 10, 11, 12, 13, 14, 15, 16, 18]
    for s_idx, child_idx in enumerate(booked_children_indices, start=1):
        _, _, bg, _, days_ahead, _ = CHILDREN_DATA[child_idx - 1]
        slot_date = (today + timedelta(days=days_ahead)).isoformat()
        donor_id, _ = synthetic_donors[(s_idx * 5) % len(synthetic_donors)]
        db.collection("slots").document(f"slot_seed_{s_idx:02d}").set({
            "date": slot_date,
            "time": "10:00" if s_idx % 2 == 1 else "14:00",
            "blood_group": bg,
            "child_id": f"child_{child_idx:02d}",
            "donor_id": donor_id,
            "status": "booked",
        })

    # 4. Seed 25 past calls over the last 7 days
    outcomes_pool = (
        ["booked"] * 10
        + ["declined"] * 7
        + ["no_answer"] * 5
        + ["ineligible"] * 3
    )
    rng.shuffle(outcomes_pool)
    for c_idx, outcome in enumerate(outcomes_pool, start=1):
        donor_id, donor_data = synthetic_donors[(c_idx * 3) % len(synthetic_donors)]
        hours_ago = rng.randint(2, 7 * 24 - 1)
        started = (now_utc - timedelta(hours=hours_ago)).isoformat()
        duration = rng.randint(20, 55) if outcome != "no_answer" else 0
        db.collection("calls").document(f"call_seed_{c_idx:02d}").set({
            "donor_id": donor_id,
            "donor_name": donor_data["name"],
            "blood_group": donor_data["blood_group"],
            "slot_id": f"slot_seed_{(c_idx % 12) + 1:02d}" if outcome == "booked" else None,
            "started_at": started,
            "outcome": outcome,
            "transcript": SAMPLE_TRANSCRIPTS[outcome],
            "summary": f"Historical {outcome} call",
            "duration_s": duration,
        })

    # 5. Seed 5 past plan_runs
    for r_idx in range(1, 6):
        run_dt = (now_utc - timedelta(days=r_idx)).isoformat()
        db.collection("plan_runs").document(f"run_seed_{r_idx:02d}").set({
            "run_at": run_dt,
            "gaps_found": [
                {"date": (today - timedelta(days=r_idx - 1)).isoformat(), "blood_group": "B+", "units_short": 2},
                {"date": (today + timedelta(days=r_idx)).isoformat(), "blood_group": "O+", "units_short": 1},
            ],
            "calls_placed": rng.randint(4, 9),
            "slots_filled": rng.randint(2, 4),
        })

    return {
        "children": len(CHILDREN_DATA),
        "donors": len(VERIFIED_DONOR_SLOTS) + len(synthetic_donors),
        "slots": len(booked_children_indices),
        "calls": len(outcomes_pool),
        "plan_runs": 5,
    }


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Seed BloodBank AI Firestore database")
    parser.add_argument("--clear", action="store_true", help="Clear existing collections before seeding")
    args = parser.parse_args()
    counts = seed(clear=args.clear)
    print(f"Seeded Firestore: {counts}")
