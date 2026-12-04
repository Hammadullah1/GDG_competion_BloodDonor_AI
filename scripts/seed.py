"""Seed Firestore with 20 made-up children, 40 made-up donors, and sample slots."""

import argparse
from datetime import date, timedelta
from app.db import get_db

# 4 placeholder slots where you should put your Twilio-verified phone numbers
# e.g. VERIFIED_PHONE_1=+923001234567 or edit these directly before running seed.
VERIFIED_DONOR_SLOTS = [
    {
        "id": "donor_verified_1",
        "name": "Tariq Mahmood (Verified 1)",
        "phone": "+923000000001",  # REPLACE WITH VERIFIED PHONE 1
        "blood_group": "O-",
        "city": "Karachi",
        "days_since_donation": 140,
        "consent": True,
        "times_called": 3,
        "times_said_yes": 3,
        "days_since_called": 30,
    },
    {
        "id": "donor_verified_2",
        "name": "Saadullah Khan (Verified 2)",
        "phone": "+923000000002",  # REPLACE WITH VERIFIED PHONE 2
        "blood_group": "O-",
        "city": "Karachi",
        "days_since_donation": 120,
        "consent": True,
        "times_called": 4,
        "times_said_yes": 3,
        "days_since_called": 21,
    },
    {
        "id": "donor_verified_3",
        "name": "Hira Siddiqui (Verified 3)",
        "phone": "+923000000003",  # REPLACE WITH VERIFIED PHONE 3
        "blood_group": "B+",
        "city": "Karachi",
        "days_since_donation": 110,
        "consent": True,
        "times_called": 2,
        "times_said_yes": 2,
        "days_since_called": 15,
    },
    {
        "id": "donor_verified_4",
        "name": "Usman Qureshi (Verified 4)",
        "phone": "+923000000004",  # REPLACE WITH VERIFIED PHONE 4
        "blood_group": "A+",
        "city": "Karachi",
        "days_since_donation": 100,
        "consent": True,
        "times_called": 1,
        "times_said_yes": 1,
        "days_since_called": 14,
    },
]

MADE_UP_CHILDREN = [
    ("Ayaan Raza", "O-", 14, 1, 2),
    ("Zoya Fatima", "O-", 21, 2, 1),
    ("Hamza Ali", "B+", 14, 1, 2),
    ("Mahnoor Tariq", "A+", 21, 3, 1),
    ("Bilal Ahmed", "O+", 14, 4, 2),
    ("Haniya Noor", "AB+", 28, 5, 1),
    ("Zainab Malik", "B-", 21, 6, 1),
    ("Rayyan Sheikh", "A-", 14, 7, 1),
    ("Eshal Kamran", "O-", 21, 8, 2),
    ("Umar Farooq", "B+", 14, 9, 1),
    ("Inaya Javed", "A+", 21, 10, 2),
    ("Mustafa Hassan", "O+", 14, 11, 1),
    ("Anumta Zahid", "AB-", 28, 12, 1),
    ("Saifullah Baig", "B+", 21, 13, 1),
    ("Hareem Iqbal", "O+", 14, 3, 1),
    ("Daniyal Mirza", "A+", 21, 5, 1),
    ("Sanaullah Yousuf", "B-", 28, 7, 1),
    ("Mehwish Akram", "O-", 14, 10, 1),
    ("Arham Siddiqui", "A-", 21, 12, 1),
    ("Roha Nadeem", "AB+", 28, 14, 1),
]

MADE_UP_DONORS_36 = [
    # O- donors (include mix of eligible, recent <90d, and recently called)
    ("Kamran Abbas", "O-", "Karachi", 180, True, 5, 4, 20),
    ("Nadia Hussain", "O-", "Karachi", 95, True, 2, 1, 10),
    ("Faisal Rehman", "O-", "Karachi", 45, True, 3, 2, 15),   # ineligible (<90d)
    ("Saima Pervez", "O-", "Lahore", 130, True, 4, 2, 3),     # called <7d ago
    # O+ donors
    ("Imran Qadir", "O+", "Karachi", 150, True, 6, 5, 25),
    ("Ayesha Nawaz", "O+", "Karachi", 110, True, 3, 2, 12),
    ("Waqas Gillani", "O+", "Karachi", 92, True, 2, 1, 18),
    ("Farah Deeba", "O+", "Karachi", 60, True, 1, 1, 60),     # ineligible (<90d)
    ("Asadullah Jan", "O+", "Islamabad", 200, False, 1, 0, 90),  # consent=False
    # B+ donors
    ("Shahid Afridi Jr", "B+", "Karachi", 160, True, 4, 4, 30),
    ("Komal Rizvi", "B+", "Karachi", 105, True, 3, 2, 14),
    ("Noman Ijaz", "B+", "Karachi", 91, True, 5, 2, 22),
    ("Sadia Imam", "B+", "Karachi", 30, True, 2, 2, 30),      # ineligible (<90d)
    ("Junaid Jamshed", "B+", "Lahore", 145, True, 3, 1, 2),   # called <7d ago
    # B- donors
    ("Taimoor Bajwa", "B-", "Karachi", 175, True, 3, 3, 28),
    ("Hina Altaf", "B-", "Karachi", 115, True, 2, 1, 19),
    ("Rizwan Butt", "B-", "Karachi", 80, True, 1, 1, 80),     # ineligible (<90d)
    ("Zoya Nasir", "B-", "Karachi", 210, True, 4, 2, 40),
    # A+ donors
    ("Fahad Mustafa", "A+", "Karachi", 135, True, 5, 4, 21),
    ("Mahira Khanam", "A+", "Karachi", 98, True, 2, 2, 16),
    ("Ahsan Khan", "A+", "Karachi", 125, True, 4, 1, 35),
    ("Sajal Aly", "A+", "Karachi", 50, True, 2, 1, 50),       # ineligible (<90d)
    ("Hamayun Saeed", "A+", "Karachi", 190, False, 0, 0, None),  # consent=False
    # A- donors
    ("Sheheryar Munawar", "A-", "Karachi", 155, True, 3, 3, 24),
    ("Maya Ali", "A-", "Karachi", 102, True, 2, 1, 11),
    ("Bilal Ashraf", "A-", "Karachi", 94, True, 4, 2, 15),
    ("Urwa Hocane", "A-", "Karachi", 70, True, 1, 1, 70),     # ineligible (<90d)
    # AB+ donors
    ("Osman Khalid", "AB+", "Karachi", 165, True, 3, 2, 27),
    ("Kubra Khan", "AB+", "Karachi", 112, True, 2, 2, 14),
    ("Gohar Rasheed", "AB+", "Karachi", 95, True, 1, 0, 20),
    ("Mawra Hussain", "AB+", "Lahore", 140, True, 2, 1, 5),   # called <7d ago
    # AB- donors
    ("Adnan Siddiqui", "AB-", "Karachi", 185, True, 4, 3, 33),
    ("Yumna Zaidi", "AB-", "Karachi", 120, True, 2, 2, 18),
    ("Wahaj Ali", "AB-", "Karachi", 99, True, 3, 1, 25),
    ("Durefishan Saleem", "AB-", "Karachi", 40, True, 1, 1, 40),  # ineligible (<90d)
    ("Affan Waheed", "AB-", "Karachi", None, True, 0, 0, None),   # never donated -> eligible
]


def _clear_collection(db, name: str) -> None:
    docs = db.collection(name).stream()
    for doc in docs:
        doc.reference.delete()


def seed(clear: bool = False) -> dict:
    db = get_db()
    today = date.today()

    if clear:
        for col in ("children", "donors", "slots", "calls", "plan_runs"):
            _clear_collection(db, col)

    # 1. Seed 20 children
    for idx, (name, bg, interval, days_ahead, units) in enumerate(MADE_UP_CHILDREN, start=1):
        next_dt = today + timedelta(days=days_ahead)
        last_dt = next_dt - timedelta(days=interval)
        db.collection("children").document(f"child_{idx:02d}").set({
            "name": name,
            "blood_group": bg,
            "interval_days": interval,
            "last_transfusion": last_dt.isoformat(),
            "next_transfusion": next_dt.isoformat(),
            "units_needed": units,
        })

    # 2. Seed 40 donors (4 verified slots + 36 made-up donors)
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

    for idx, (name, bg, city, days_don, consent, called, yes, days_call) in enumerate(
        MADE_UP_DONORS_36, start=1
    ):
        last_don = (today - timedelta(days=days_don)).isoformat() if days_don is not None else None
        last_call = (today - timedelta(days=days_call)).isoformat() if days_call is not None else None
        db.collection("donors").document(f"donor_{idx:02d}").set({
            "name": name,
            "phone": f"+92311{idx:07d}",
            "blood_group": bg,
            "city": city,
            "last_donation": last_don,
            "consent": consent,
            "times_called": called,
            "times_said_yes": yes,
            "last_called": last_call,
        })

    # 3. Seed a few pre-booked slots so calendar shows green/amber/red mix
    sample_slots = [
        ("slot_seed_1", (today + timedelta(days=1)).isoformat(), "10:00", "B+", "child_03", "donor_10", "booked"),
        ("slot_seed_2", (today + timedelta(days=3)).isoformat(), "11:00", "O+", "child_15", "donor_05", "booked"),
    ]
    for sid, sdate, stime, sbg, cid, did, status in sample_slots:
        db.collection("slots").document(sid).set({
            "date": sdate,
            "time": stime,
            "blood_group": sbg,
            "child_id": cid,
            "donor_id": did,
            "status": status,
        })

    return {"children": len(MADE_UP_CHILDREN), "donors": 4 + len(MADE_UP_DONORS_36), "slots": len(sample_slots)}


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Seed BloodBank AI Firestore database")
    parser.add_argument("--clear", action="store_true", help="Clear existing collections before seeding")
    args = parser.parse_args()
    counts = seed(clear=args.clear)
    print(f"Seeded Firestore: {counts}")
