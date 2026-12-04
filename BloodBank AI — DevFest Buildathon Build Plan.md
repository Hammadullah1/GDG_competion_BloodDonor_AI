# BloodBank AI — DevFest Pakistan 2026 Buildathon Build Plan

Dec 4, 2026 · @Salman

## Requirements checklist

BloodBank AI meets every rule in the brief. Submission closes **Friday 4 Dec, 11:59 PM PKT**; our own hard stop is **11:15 PM**.

| Requirement (from the brief) | How BloodBank AI meets it | Owner |
| --- | --- | --- |
| Theme: rebuild a slow, manual process with agents | Replaces centre staff phoning donors one by one and WhatsApp appeals | Both |
| Real improvement | Saves staff hours, forecasts shortages 14 days ahead, enforces the 90-day donor gap | Both |
| Agents at the core | One agent plans, picks donors, calls, books, retries. No agent = no product | Salman |
| Web or mobile app | Deployed web dashboard + real phone calls | Teammate |
| Think local (own award) | Thalassemia centres in Pakistan, Urdu calls | Both |
| Google Cloud credits (compulsory) | Gemini on Vertex AI, Cloud Run, Firestore, Cloud Scheduler | Salman |
| Team of 1 to 4 | 2 members | Both |
| Idea & Uniqueness | Recurring supply planning + outbound Urdu voice; donor apps only do emergency matching by text | Both |
| End-to-End | Shortage found → donor called → slot booked → dashboard updated → backup called | Both |
| UI/UX | 3 clean screens: shortage calendar, live call feed, people | Teammate |
| Shippability | Live URL on Cloud Run, real Firestore database, CSV donor import | Teammate |
| Use of Agents | Single agent with tools + voice, runs on a schedule | Salman |

**Submission form needs:**

- [ ] Project name and description
- [ ] GitHub repository link (compulsory, public)
- [ ] Deployed link (Cloud Run URL)
- [ ] Google Cloud credits proof: redemption screenshot + how credits were used
- [ ] Demo video (unlisted YouTube or Drive link)

The form link is posted on the GDG Live Pakistan Discord. Check it now so there are no surprise fields.

## Product scope

BloodBank AI is an AI agent that keeps a thalassemia centre's blood supply full by forecasting shortages and phoning opt-in donors in Urdu to book them.

**Problem:** about 100,000 registered thalassemia major patients in Pakistan need transfusions every 2 to 4 weeks for life. Centres coordinate donors by phone and WhatsApp, by hand, and supply drops in Ramazan.

**MVP (must work end to end tonight):**

1. **Forecast:** from each child's blood group and transfusion interval, compute units needed per blood group for the next 14 days, minus confirmed donors.
2. **Pick donors:** filter the opt-in donor list by matching blood group, 90+ days since last donation, city, not called in the last 7 days. Rank by response history.
3. **Call in Urdu:** outbound phone call. The agent says it is an AI, asks basic screening questions, offers 2 slots, books one.
4. **Adapt:** on no, no answer or ineligible, move to the next donor automatically until the gap is filled.
5. **Dashboard:** shortage calendar, live call feed with transcripts, children and donors lists, a Run today's plan button.

**Nice to have (only after 9 PM):**

- Reminder call the day before a booking
- Browser web-call mode (free backup for the live demo)
- CSV import of a donor list
- Ramazan mode: start calling earlier when turnout is known to drop

**Cut:**

- SMS (costs about $0.47 each on Twilio)
- Multi-agent setups (no extra points per the brief)
- Real patient data. Use made-up names only

## Free-first stack and costs

Tonight costs $0. Only the Sunday live demo needs about $20 of Twilio credit, and only if we are shortlisted.

| Layer | Choice | Cost now | Notes |
| --- | --- | --- | --- |
| LLM (agent brain) | Gemini Flash on Vertex AI | Free (credits) | Pick the model your project lists in Model Garden; don't hardcode names from AI reports |
| Voice | Twilio Media Streams + Gemini, or record → Speech-to-Text (ur-PK) → Gemini → Cloud TTS | Free (credits + Twilio trial) | Reuse the Aivenix outbound stack; swap the LLM to Gemini |
| Backend | Python FastAPI on Cloud Run | Free (credits) | WebSockets supported; set request timeout to 3600s |
| Database | Firestore (Native mode) | Free (credits) | One database, 5 collections |
| Scheduler | Cloud Scheduler → POST /plan/run | Free (credits) | Daily 9 AM PKT |
| Frontend | React + Vite + Tailwind, built into the same Cloud Run service | Free | One URL for judges |
| Code | GitHub public repo | Free | Compulsory for submission |
| Phone calls | Twilio trial | Free | Calls only verified numbers; plays a trial notice first |
| Phone calls (Sunday) | Twilio paid | \~$20 top-up | Pakistan mobile is $0.18/min; a 70-second call bills as 2 min |

**Trial strategy:**

- Verify both team phones + 2 or 3 friends as donors in the Twilio console now.
- Record the demo video on the trial. The notice at the start is fine for the video.
- Top up $20 only if shortlisted, so judges' phones can ring on Sunday with no trial notice.
- Keep calls under 60 seconds so each bills as 1 minute.

## Architecture and data model

Everything runs in one Cloud Run service, so there is one URL, one deploy and one log to watch.

&#91;embedded content: BloodBank AI architecture · one Cloud Run service\]

The scheduler or the dashboard button starts a planning run; the voice agent places calls through Twilio and writes every result to Firestore, which the dashboard reads.

**Firestore collections:**

| Collection | Key fields |
| --- | --- |
| `children` | name (made up), blood\_group, interval\_days, last\_transfusion, next\_transfusion, units\_needed |
| `donors` | name, phone, blood\_group, city, last\_donation, consent (true), times\_called, times\_said\_yes, last\_called |
| `slots` | date, time, blood\_group, child\_id, donor\_id, status (open / booked / done / no\_show) |
| `calls` | donor\_id, slot\_id, started\_at, outcome (booked / declined / no\_answer / ineligible / reschedule), transcript, duration\_s |
| `plan_runs` | run\_at, gaps\_found\[\], calls\_placed, slots\_filled |

**API endpoints:** `POST /plan/run`, `POST /twilio/voice` (call webhook), `WS /twilio/stream` (audio), `POST /twilio/status`, `GET /api/dashboard`, `POST /api/donors/import`.

**Seed data:** 20 children and 40 donors with made-up names, mixed blood groups, and 3 or 4 donors on your own verified phone numbers.

## Agent design

One Gemini agent with tools does all the work; the planner decides who to call and the voice conversation decides the outcome.

**Planner (runs on each plan run):**

1. For each child, if next\_transfusion falls in the next 14 days, add units\_needed to that date and blood group.
2. Subtract slots already booked. What remains is the gap list, e.g. O− short 3 units on 12 Dec.
3. For each gap, pick donors: same blood group, last\_donation at least 90 days ago (centre policy, configurable), consent true, not called in the last 7 days. Rank by times\_said\_yes / times\_called, then by longest since last donation.
4. Call the top donor. On booked, fill the slot. On declined, no answer or ineligible, call the next one. Stop at 5 attempts per gap and flag it red for staff.
5. Calls run one at a time on the trial (sequential is simpler and cheaper; parallel later).

**Call flow (target under 60 seconds):**

1. Greet and disclose: "Assalam o alaikum, main BloodBank AI hoon, ek AI assistant, \[centre\] ki taraf se."
2. Ask: "Ek bachay ko \[date\] ko \[group\] khoon chahiye. Kya aap donate kar sakte hain?"
3. If yes, screen: last donation date, fever or illness this week, current medication, weight above 50 kg.
4. Offer 2 slots and book one, then confirm date, time and address.
5. Thank them and end.

**Tools the agent can call:**

| Tool | Input | Effect |
| --- | --- | --- |
| `book_slot` | slot\_id, time | Marks slot booked, links donor |
| `mark_declined` | reason | Logs outcome, planner moves to next donor |
| `mark_ineligible` | reason | Logs outcome, skips donor for 90 days |
| `reschedule` | preferred\_date | Saves preference, planner retries later |
| `end_call` | summary | Saves transcript summary, hangs up |

**System prompt essentials:** speak simple Urdu (Roman Urdu in logs), always say you are an AI in the first sentence, never give medical advice, never pressure, keep it under 60 seconds, one question at a time, call a tool for every outcome.

**Safety rules (say these to judges):** donors opted in with the centre; phone screening is preliminary and the centre does the real medical check; minimal data stored; made-up names in the demo.

## Team split and timeline

Salman owns the voice agent and cloud setup; the teammate owns the dashboard, data and planner. Features freeze at **9:30 PM**, submission by **11:15 PM**.

**3:45 – 4:30 PM · Setup**

- [ ] Salman: redeem credits, take the redemption screenshot, create the project, enable Vertex AI, Cloud Run, Firestore, Cloud Scheduler, Speech-to-Text, Text-to-Speech
- [ ] Salman: Twilio trial, buy nothing yet, verify both phones + 2 or 3 friends
- [ ] Teammate: public GitHub repo, FastAPI + Vite skeleton, deploy hello-world to Cloud Run
- [ ] Both: 20-minute test that Gemini holds a short Urdu exchange over a real Twilio call

**4:30 – 6:30 PM · Core pieces**

- [ ] Salman: outbound call with Gemini as the brain, Urdu greeting + disclosure, the 5 tools wired
- [ ] Teammate: Firestore collections, seed 20 children + 40 donors, planner function (gaps + ranked donor list)

**6:30 – 8:00 PM · Join them**

- [ ] Both: POST /plan/run finds gaps → calls donors in order → tools write results → next donor on no
- [ ] Salman: call status webhook (no answer, busy) moves to the next donor
- [ ] Teammate: save transcripts and outcomes to calls

**8:00 – 9:30 PM · Dashboard**

- [ ] Teammate: shortage calendar (14 days × blood groups, red / amber / green), live call feed with transcripts, children and donors lists, Run today's plan button
- [ ] Salman: Cloud Scheduler job at 9 AM PKT, end-to-end test on our own phones

**9:30 PM · Feature freeze**

**9:30 – 10:30 PM · Ship**

- [ ] Final deploy to Cloud Run, test the live URL in an incognito window
- [ ] README: problem, how it works, architecture image, setup steps, how credits were used
- [ ] Screenshot billing report showing usage per service

**10:30 – 11:15 PM · Video and submit**

- [ ] Record the demo video, upload unlisted by 10:55 PM
- [ ] Fill the submission form, submit by 11:15 PM
- [ ] Set Cloud Run minimum instances to 0 overnight to save credits

**If behind schedule, cut in this order:** reminder calls → CSV import → Scheduler job (keep the button) → calendar colours (keep a plain table).

## Google Cloud credits

Redeem the credits before writing any code, because the proof screenshot is compulsory and every service we use runs on them.

1. Follow the redemption link in the [Cloud Credits Use Deck](https://g.dev/ai/usecloudcredits) (also slide 3 of the [Vibe Coding Handbook](https://g.dev/ai/vibecode-pk)). Open it in a browser; it is a Google Slides deck.
2. Link the credits to a billing account, then create one project (e.g. `bloodbank-ai`) on that billing account.
3. **Screenshot 1:** Billing → Credits page showing the redeemed credit and remaining balance.
4. Enable the APIs: Vertex AI, Cloud Run, Firestore, Cloud Scheduler, Speech-to-Text, Text-to-Speech, Cloud Build, Artifact Registry.
5. Set a budget alert (e.g. 50% of the credit) so nothing surprising happens.
6. **Screenshot 2 (at 10 PM):** Billing → Reports filtered to the project, grouped by service, showing usage.

**Credits usage text for the form (edit before pasting):**

> We used Google Cloud credits for: Gemini on Vertex AI (the voice agent's conversation and planning decisions), Cloud Run (FastAPI backend, WebSocket audio stream and dashboard), Firestore (children, donors, slots, calls and plan runs), Cloud Scheduler (daily automatic planning run) and Cloud Speech-to-Text / Text-to-Speech (Urdu audio).

## Demo video and submission

The video is under 3 minutes and shows a real phone ringing; that single moment proves the agent does real work.

**Video script (about 2.5 minutes):**

1. **0:00 – 0:20 · Problem.** About 100,000 thalassemia major patients in Pakistan need blood every 2 to 4 weeks. Centres still phone donors one by one.
2. **0:20 – 0:40 · Dashboard.** Show the shortage calendar: O− short 3 units on a date.
3. **0:40 – 1:50 · The agent works.** Press Run today's plan. Phone 1 rings (screen-record the call or film the phone): the agent speaks Urdu, says it is an AI, the donor says no. Phone 2 rings automatically, donor says yes, slot booked. The calendar turns green and the transcript appears in the call feed.
4. **1:50 – 2:15 · Why agents.** It forecasts, chooses who to call, respects the 90-day rule, and retries on its own every day via Cloud Scheduler.
5. **2:15 – 2:30 · Stack and close.** Gemini on Vertex AI, Cloud Run, Firestore. Built for centres like Fatimid, Sundas and Kashif Iqbal; next step is a pilot.

**Submission checklist:**

- [ ] Project name: BloodBank AI
- [ ] Description (2 to 3 lines): AI voice agent that keeps thalassemia centres supplied with blood by forecasting shortages and calling opt-in donors in Urdu to book them
- [ ] GitHub link (public, README complete)
- [ ] Deployed link (Cloud Run URL, tested in incognito)
- [ ] Credits screenshot 1 (redemption) + screenshot 2 (usage) + usage text
- [ ] Demo video link (unlisted, plays without login)
- [ ] Submitted by 11:15 PM; save a screenshot of the confirmation

## Sunday judging, questions and fallbacks

If shortlisted, spend about $20 on Twilio on Saturday and make the judges' own phones ring on Sunday.

**Saturday (only if shortlisted):**

- [ ] Top up Twilio about $20 to remove the trial notice and call any number
- [ ] Rehearse the 3-minute pitch twice with a timer
- [ ] Set Cloud Run minimum instances to 1 thirty minutes before judging
- [ ] Message one thalassemia centre; any reply ("we'd try this") is pitch gold

**Live demo:** add 2 or 3 judges as O− donors in the dashboard, press Run today's plan, their phones ring in Urdu. One says no, the agent moves on; one says yes, the slot books live.

**Likely judge questions:**

| Question | Answer |
| --- | --- |
| How is this different from donor apps or Hayaat AI? | They match emergencies by text or WhatsApp. We plan recurring supply for thalassemia centres and reach donors by a normal Urdu phone call |
| Why not ChatGPT? | It cannot place calls, remember 90-day donation gaps or retry no-shows on a schedule |
| Is an AI calling donors safe? | Donors opted in, the AI says it is an AI, screening is preliminary, the centre does the medical check |
| Who pays for calls at scale? | About $0.18 per minute today; a local SIP line or a centre's own number cuts this. Much cheaper than staff hours |
| Is it ready for real users? | Deployed, real database, CSV donor import; next step is a pilot with one centre |

**Risks and fallbacks:**

| Risk | Fallback |
| --- | --- |
| Gemini Urdu over the phone sounds poor | Turn-based: record → Speech-to-Text ur-PK → Gemini → Cloud TTS |
| Twilio fails live on Sunday | Browser web-call mode, or play the recorded video segment |
| Running out of time | Cut order from the timeline section; never cut the real call |
| Cold start delays the demo | Minimum instances 1 during judging |
| Credits proof forgotten | Screenshot 1 is the very first task at 3:45 PM |
