"""Unit tests for voice agent tools and sequential orchestrator loop (with fake Firestore)."""

from datetime import date, timedelta
from app.orchestrator import run_plan
from app.voice_agent import create_call_session, execute_tool


class _FakeSnap:
    def __init__(self, data):
        self._data = data
        self.exists = data is not None

    def to_dict(self):
        return self._data


class _FakeDoc:
    def __init__(self, store: dict, doc_id: str):
        self._store = store
        self.id = doc_id

    def set(self, data: dict, merge: bool = False):
        if merge and self.id in self._store:
            self._store[self.id].update(data)
        else:
            self._store[self.id] = dict(data)

    def get(self):
        return _FakeSnap(self._store.get(self.id))

    def to_dict(self):
        return self._store.get(self.id, {})


class _FakeCollection:
    def __init__(self, store: dict):
        self._store = store

    def document(self, doc_id: str):
        return _FakeDoc(self._store, doc_id)

    def stream(self):
        return [_FakeDoc(self._store, k) for k in list(self._store.keys())]


class FakeFirestore:
    def __init__(self):
        self.cols: dict[str, dict] = {}

    def collection(self, name: str):
        return _FakeCollection(self.cols.setdefault(name, {}))


def test_voice_tools_book_and_ineligible():
    db = FakeFirestore()
    db.collection("donors").document("d1").set({
        "name": "Ali",
        "phone": "+923001111111",
        "blood_group": "O-",
        "city": "Karachi",
        "consent": True,
        "times_called": 1,
        "times_said_yes": 0,
    })

    create_call_session("call_1", "d1", "Ali", "O-", "2026-12-06", db=db)
    res = execute_tool("call_1", "book_slot", {"slot_id": "slot_1", "time": "10:00"}, db=db)
    assert res["status"] == "booked"
    assert db.cols["calls"]["call_1"]["outcome"] == "booked"
    assert db.cols["slots"]["slot_1"]["status"] == "booked"
    assert db.cols["donors"]["d1"]["times_said_yes"] == 1

    create_call_session("call_2", "d1", "Ali", "O-", "2026-12-06", db=db)
    res2 = execute_tool("call_2", "mark_ineligible", {"reason": "fever"}, db=db)
    assert res2["status"] == "ineligible"
    assert db.cols["calls"]["call_2"]["outcome"] == "ineligible"
    assert "skip_until" in db.cols["donors"]["d1"]


def test_orchestrator_retries_on_decline_then_books():
    db = FakeFirestore()
    today = date(2026, 12, 4)
    needed_date = (today + timedelta(days=2)).isoformat()

    db.collection("children").document("c1").set({
        "name": "Ayaan",
        "blood_group": "O-",
        "interval_days": 14,
        "last_transfusion": (today - timedelta(days=12)).isoformat(),
        "next_transfusion": needed_date,
        "units_needed": 1,
    })
    db.collection("donors").document("d_first").set({
        "name": "Donor One",
        "phone": "+923000000001",
        "blood_group": "O-",
        "city": "Karachi",
        "consent": True,
        "times_called": 2,
        "times_said_yes": 2,
    })
    db.collection("donors").document("d_second").set({
        "name": "Donor Two",
        "phone": "+923000000002",
        "blood_group": "O-",
        "city": "Karachi",
        "consent": True,
        "times_called": 2,
        "times_said_yes": 1,
    })

    called_order = []

    def fake_place(phone, donor_id, donor_name, blood_group, needed_date):
        called_order.append(donor_id)
        return {"call_id": f"call_{donor_id}"}

    def fake_wait(call_id, fs):
        return "declined" if call_id == "call_d_first" else "booked"

    result = run_plan(db=db, call_fn=fake_place, wait_fn=fake_wait, today=today)
    assert called_order == ["d_first", "d_second"]
    assert result["calls_placed"] == 2
    assert result["slots_filled"] == 1
    assert result["gaps_found"][0]["flagged_red"] is False
    assert len(db.cols["plan_runs"]) == 1


def test_orchestrator_continues_when_call_placement_raises():
    db = FakeFirestore()
    today = date(2026, 12, 4)
    needed_date = (today + timedelta(days=2)).isoformat()

    db.collection("children").document("c1").set({
        "name": "Ayaan",
        "blood_group": "O-",
        "interval_days": 14,
        "last_transfusion": (today - timedelta(days=12)).isoformat(),
        "next_transfusion": needed_date,
        "units_needed": 1,
    })
    db.collection("donors").document("d_unverified").set({
        "name": "Unverified Donor",
        "phone": "+923000000001",
        "blood_group": "O-",
        "city": "Karachi",
        "consent": True,
        "times_called": 5,
        "times_said_yes": 5,
    })
    db.collection("donors").document("d_verified").set({
        "name": "Verified Donor",
        "phone": "+923000000002",
        "blood_group": "O-",
        "city": "Karachi",
        "consent": True,
        "times_called": 2,
        "times_said_yes": 1,
    })

    def flaky_place(phone, donor_id, donor_name, blood_group, needed_date):
        if donor_id == "d_unverified":
            raise RuntimeError("Twilio 21219: unverified number on trial")
        return {"call_id": f"call_{donor_id}"}

    def fake_wait(call_id, fs):
        return "booked"

    result = run_plan(db=db, call_fn=flaky_place, wait_fn=fake_wait, today=today)
    assert result["calls_placed"] == 2
    assert result["slots_filled"] == 1
    failed_calls = [c for c in db.cols["calls"].values() if c.get("outcome") == "failed"]
    assert len(failed_calls) == 1
    assert "unverified" in failed_calls[0]["summary"]


def test_orchestrator_demo_phones_and_earliest_only():
    db = FakeFirestore()
    today = date(2026, 12, 4)
    day1 = (today + timedelta(days=1)).isoformat()
    day5 = (today + timedelta(days=5)).isoformat()

    db.collection("children").document("c1").set({
        "name": "Ayaan",
        "blood_group": "O-",
        "interval_days": 14,
        "last_transfusion": (today - timedelta(days=13)).isoformat(),
        "next_transfusion": day1,
        "units_needed": 1,
    })
    db.collection("children").document("c2").set({
        "name": "Rayyan",
        "blood_group": "A-",
        "interval_days": 14,
        "last_transfusion": (today - timedelta(days=9)).isoformat(),
        "next_transfusion": day5,
        "units_needed": 1,
    })
    db.collection("donors").document("d_fake").set({
        "name": "Fake Donor",
        "phone": "+923000009999",
        "blood_group": "O-",
        "city": "Karachi",
        "consent": True,
        "times_called": 5,
        "times_said_yes": 5,
    })
    db.collection("donors").document("d_demo").set({
        "name": "Demo Donor",
        "phone": "+923001112222",
        "blood_group": "O-",
        "city": "Karachi",
        "consent": True,
        "times_called": 2,
        "times_said_yes": 1,
    })

    called = []

    def fake_place(phone, donor_id, donor_name, blood_group, needed_date):
        called.append(phone)
        return {"call_id": f"call_{donor_id}"}

    result = run_plan(
        db=db,
        call_fn=fake_place,
        wait_fn=lambda cid, fs: "booked",
        today=today,
        earliest_only=True,
        demo_phones={"+923001112222"},
    )
    assert called == ["+923001112222"]
    assert len(result["gaps_found"]) == 1
    assert result["gaps_found"][0]["blood_group"] == "O-"

    # Running A- with no reachable DEMO_PHONES marks "Needs staff follow-up" without any calls
    result_a_minus = run_plan(
        db=db,
        call_fn=fake_place,
        wait_fn=lambda cid, fs: "booked",
        today=today,
        blood_group="A-",
        demo_phones={"+923001112222"},
    )
    assert result_a_minus["calls_placed"] == 0
    assert result_a_minus["gaps_found"][0]["needs_follow_up"] is True


def test_browser_webcall_answer_and_decline():
    from unittest.mock import patch
    from fastapi.testclient import TestClient
    from app.main import app
    import app.webcall_routes as wc

    db = FakeFirestore()
    with patch.object(wc, "synthesize_urdu", return_value=b"MP3DATA"), patch.object(
        wc, "get_db", return_value=db
    ):
        info = wc.place_browser_call(
            phone="+923001112222",
            donor_id="d_demo",
            donor_name="Ali",
            blood_group="O-",
            needed_date="2026-12-05",
            db=db,
        )
        assert info["mode"] == "browser"
        active = wc.get_active_browser_call()
        assert active is not None
        assert active["status"] == "ringing"
        assert active["donor_name"] == "Ali"

        client = TestClient(app)
        ans = client.post(f"/api/webcall/{info['call_id']}/answer")
        assert ans.status_code == 200
        assert ans.json()["status"] == "connected"
        assert wc.get_active_browser_call()["status"] == "connected"

        dec = client.post(f"/api/webcall/{info['call_id']}/decline")
        assert dec.status_code == 200
        assert dec.json()["outcome"] == "no_answer"
        assert wc.get_active_browser_call() is None
        assert db.cols["calls"][info["call_id"]]["outcome"] == "no_answer"
