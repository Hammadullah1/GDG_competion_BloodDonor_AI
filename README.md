# BloodBank AI — DevFest Pakistan 2026 Buildathon

An AI voice & supply-planning agent for thalassemia centres in Pakistan that forecasts blood shortages 14 days ahead and places real outbound Urdu phone calls to opt-in donors to book slots automatically.

---

## The Problem
Roughly **100,000 registered thalassemia major patients** in Pakistan depend on blood transfusions every 2 to 4 weeks for life. Centres still coordinate donors manually—calling people one by one or sending WhatsApp appeals—leading to last-minute shortages (especially during Ramazan) and missed 90-day donation-gap tracking.

## How It Works
1. **14-Day Forecast:** Reads each child's `blood_group`, `next_transfusion`, and `units_needed` from Firestore, subtracts already-booked slots, and computes exact unit shortages per date and blood group.
2. **Smart Donor Ranking:** Filters opt-in donors (`consent=true`, matching blood group, `>= 90` days since last donation, not called in the last 7 days) and ranks them by response rate (`times_said_yes / times_called`) then longest gap since last donation.
3. **Outbound Urdu Voice Agent:** Places a real phone call via Twilio. In the **very first sentence**, the agent discloses that it is **BloodBank AI, an AI assistant**, conducts brief preliminary screening, offers 2 donation slots, and books one in under 60 seconds.
4. **Automatic Retry Loop:** On `declined`, `ineligible` (skips donor for 90 days), `no-answer`, `busy`, or `failed`, the orchestrator automatically calls the next ranked donor (up to 5 attempts per gap, flagging unfilled gaps red).
5. **Real-Time Dashboard:** React + Tailwind dashboard served from the same Cloud Run service, polling every 3 seconds to display the 14-day × 8-blood-group shortage calendar, live Urdu/Roman-Urdu call transcripts, and children/donors tables.

---

## Architecture

```
Cloud Scheduler (9:00 AM PKT) ──▶ POST /plan/run (X-Plan-Secret)
                                        │
Dashboard ("Run today's plan") ─────────▼
                              ┌───────────────────┐
                              │  FastAPI Service  │  (Google Cloud Run, 3600s timeout)
                              │  + React /static  │
                              └─────────┬─────────┘
                    ┌───────────────────┼───────────────────┐
                    ▼                   ▼                   ▼
             Firestore (Native)   Vertex AI Gemini     Twilio Voice
             - children           - Function Calling   - Outbound Call
             - donors               book_slot          - <Record> -> Cloud STT (ur-PK)
             - slots                mark_declined      - Cloud TTS (ur-PK) -> <Play>
             - calls                mark_ineligible    - Status Callback
             - plan_runs            reschedule / end_call
```

### Agent Tools (Function Calling)
- `book_slot(slot_id, time)` — Books the slot in Firestore, links `donor_id`, increments `times_said_yes`.
- `mark_declined(reason)` — Records decline; orchestrator moves to the next donor.
- `mark_ineligible(reason)` — Records ineligibility and sets a 90-day `skip_until` cooldown.
- `reschedule(preferred_date)` — Logs preferred date for follow-up.
- `end_call(summary)` — Saves call summary and hangs up.

---

## Setup & Local Development

### 1. Environment Variables
Copy `.env.example` to `.env` and fill in your values (never commit `.env`):

| Variable | Description |
| --- | --- |
| `GCP_PROJECT_ID` | Google Cloud project ID |
| `GCP_REGION` | Vertex AI & Cloud Run region (e.g., `asia-south1` or `us-central1`) |
| `GEMINI_MODEL` | Gemini model ID from your project's Vertex AI Model Garden |
| `TWILIO_ACCOUNT_SID` | Twilio Account SID |
| `TWILIO_AUTH_TOKEN` | Twilio Auth Token |
| `TWILIO_FROM_NUMBER` | Twilio outbound phone number (E.164) |
| `PUBLIC_BASE_URL` | Public HTTPS URL of your Cloud Run service |
| `CENTRE_NAME` | Thalassemia centre name announced in Urdu calls |
| `PLAN_RUN_SECRET` | Shared secret header (`X-Plan-Secret`) for Cloud Scheduler |

### 2. Run Locally
```bash
python -m venv .venv
source .venv/bin/activate   # Windows: .\.venv\Scripts\activate
pip install -r requirements.txt

# Build frontend into /static
cd frontend && npm install && npm run build && cd ..

# Run unit tests
pytest -v

# Seed Firestore (20 made-up children, 40 made-up donors)
python -m scripts.seed --clear

# Start FastAPI
uvicorn app.main:app --host 0.0.0.0 --port 8080 --reload
```

### 3. Deploy to Cloud Run & Schedule Daily Job
```bash
bash scripts/deploy.sh
```
This deploys the single container (`--timeout=3600`, `--min-instances=0`) and configures the `bloodbank-daily-plan` Cloud Scheduler job (`0 9 * * *` in `Asia/Karachi`) with `X-Plan-Secret`.

---

## How We Used Google Cloud Credits
We used Google Cloud credits across five core services:
1. **Vertex AI (Gemini):** Powers the Urdu voice agent's multi-turn conversation, preliminary screening, and structured function calling (`book_slot`, `mark_declined`, `mark_ineligible`, `reschedule`, `end_call`).
2. **Cloud Run:** Hosts the unified Python 3.12 FastAPI backend, Twilio webhooks, and compiled React + Tailwind dashboard in a single service (`min-instances=0` to conserve credits).
3. **Cloud Firestore (Native Mode):** Stores all 5 collections (`children`, `donors`, `slots`, `calls`, `plan_runs`) with real-time updates for the 3-second polling dashboard.
4. **Cloud Scheduler:** Triggers `POST /plan/run` daily at 9:00 AM PKT (`Asia/Karachi`) to forecast shortages and initiate donor outreach automatically.
5. **Cloud Speech-to-Text & Cloud Text-to-Speech:** Transcribes donor responses in Pakistani Urdu (`ur-PK`) and synthesizes natural Urdu voice prompts for `<Play>`.
