import os
from pathlib import Path
from typing import Optional
from fastapi import BackgroundTasks, FastAPI, Header, HTTPException, Query
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse, JSONResponse
from fastapi.staticfiles import StaticFiles
from app.config import get_settings
from app.db import get_db
from app.models import Child, Donor, Slot
from datetime import date
from app.orchestrator import get_agent_state, run_plan
from app.planner import compute_calendar_grid, compute_gaps
from app.twilio_routes import router as twilio_router
from app.webcall_routes import get_active_browser_call, router as webcall_router

app = FastAPI(title="BloodBank AI", version="0.2.0")

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(twilio_router)
app.include_router(webcall_router)

STATIC_DIR = Path(__file__).resolve().parent.parent / "static"


@app.get("/health")
def health():
    settings = get_settings()
    return {
        "status": "ok",
        "service": "bloodbank-ai",
        "centre": settings.centre_name,
    }


@app.post("/plan/run")
def plan_run_endpoint(
    background_tasks: BackgroundTasks,
    background: bool = Query(False),
    blood_group: Optional[str] = Query(default=None),
    earliest_only: bool = Query(False),
    browser_mode: bool = Query(False),
    x_plan_secret: Optional[str] = Header(default=None),
):
    """Cloud Scheduler & API endpoint to run daily shortage planning + outbound calls."""
    settings = get_settings()
    if settings.plan_run_secret and x_plan_secret != settings.plan_run_secret:
        raise HTTPException(status_code=403, detail="Invalid X-Plan-Secret header")
    if get_agent_state()["is_running"]:
        return {"status": "already running"}
    if background:
        background_tasks.add_task(
            run_plan, blood_group=blood_group, earliest_only=earliest_only, browser_mode=browser_mode
        )
        return {"status": "started"}
    return run_plan(blood_group=blood_group, earliest_only=earliest_only, browser_mode=browser_mode)


@app.post("/api/dashboard/run-plan")
def dashboard_run_plan(
    background_tasks: BackgroundTasks,
    blood_group: Optional[str] = Query(default=None),
    earliest_only: bool = Query(False),
    browser_mode: bool = Query(False),
):
    """Trigger planning + calling in background from the dashboard button."""
    if get_agent_state()["is_running"]:
        return {"status": "already running"}
    background_tasks.add_task(
        run_plan, blood_group=blood_group, earliest_only=earliest_only, browser_mode=browser_mode
    )
    return {"status": "started"}


@app.post("/api/donors")
def add_or_update_donor(donor: Donor):
    """Create or update a donor record (useful for live demo / verified numbers)."""
    db = get_db()
    doc_id = donor.id or f"donor_{donor.phone.replace('+', '')}"
    payload = donor.model_dump(exclude={"id"})
    db.collection("donors").document(doc_id).set(payload, merge=True)
    return {"id": doc_id, **payload}


def _read_col(db, name: str) -> list[dict]:
    items = []
    for doc in db.collection(name).stream():
        d = doc.to_dict() or {}
        d["id"] = doc.id
        items.append(d)
    return items


@app.get("/api/dashboard")
def get_dashboard():
    """Return all data needed by the BloodBank AI web dashboard."""
    settings = get_settings()
    db = get_db()

    children_raw = _read_col(db, "children")
    donors_raw = _read_col(db, "donors")
    slots_raw = _read_col(db, "slots")
    calls_raw = _read_col(db, "calls")
    runs_raw = _read_col(db, "plan_runs")

    children = [Child(**c) for c in children_raw]
    slots = [Slot(**s) for s in slots_raw]

    calendar = compute_calendar_grid(children, slots, horizon_days=14)
    gaps = [g.model_dump() for g in compute_gaps(children, slots, horizon_days=14)]

    calls_sorted = sorted(calls_raw, key=lambda x: x.get("started_at", ""), reverse=True)
    runs_sorted = sorted(runs_raw, key=lambda x: x.get("run_at", ""), reverse=True)

    today_str = date.today().isoformat()
    calls_today = [c for c in calls_sorted if str(c.get("started_at", "")).startswith(today_str)]
    booked_today = sum(1 for c in calls_today if c.get("outcome") == "booked")
    booked_today_pct = round((booked_today / len(calls_today)) * 100) if calls_today else 0

    units_needed = sum(c.get("needed", 0) for c in calendar["cells"])
    units_confirmed = sum(c.get("booked", 0) for c in calendar["cells"])
    shortage_units = sum(c.get("short", 0) for c in calendar["cells"])

    return {
        "centre_name": settings.centre_name,
        "agent": get_agent_state(),
        "browser_call": get_active_browser_call(),
        "kpis": {
            "units_needed": units_needed,
            "units_confirmed": units_confirmed,
            "shortage_units": shortage_units,
            "calls_today": len(calls_today),
            "booked_today_pct": booked_today_pct,
        },
        "calendar": calendar,
        "gaps": gaps,
        "calls": calls_sorted[:50],
        "children": sorted(children_raw, key=lambda x: x.get("next_transfusion", "")),
        "donors": sorted(donors_raw, key=lambda x: x.get("name", "")),
        "slots": slots_raw,
        "plan_runs": runs_sorted[:10],
    }


if STATIC_DIR.exists():
    assets_dir = STATIC_DIR / "assets"
    if assets_dir.exists():
        app.mount("/assets", StaticFiles(directory=assets_dir), name="assets")

    @app.get("/{full_path:path}")
    def serve_spa(full_path: str):
        if full_path.startswith(("api/", "twilio/", "plan/", "calls/", "health")):
            return JSONResponse({"detail": "Not Found"}, status_code=404)
        index_file = STATIC_DIR / "index.html"
        if index_file.exists():
            return FileResponse(index_file)
        return JSONResponse({"detail": "Frontend not built yet"}, status_code=404)
