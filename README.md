# SecretIA 🎙️
### AI Receptionist for French Medical Cabinets

> Répond aux appels, prend les rendez-vous, réduit les no-shows.  
> En français. 24h/24. Sans secrétaire supplémentaire.

---

## Stack

| Layer | Tech |
|---|---|
| Voice AI | Vapi (MVP) → ElevenLabs + Twilio (production) |
| AI Brain | Anthropic Claude Sonnet |
| Transcription | Deepgram Nova-2 (French) |
| Backend | FastAPI (Python) |
| SMS | Twilio |
| Database | PostgreSQL (in-memory for MVP) |
| Frontend | React (dashboard — next sprint) |

---

## Getting a Live Demo Call in 3 Steps

### Step 1 — Accounts & Keys (15 min)

Create these free accounts and grab your API keys:

| Service | URL | What you need |
|---|---|---|
| **Vapi** | https://vapi.ai | API Key (Dashboard → API Keys) |
| **Anthropic** | https://console.anthropic.com | API Key |
| **Twilio** | https://twilio.com | Account SID + Auth Token + French number |

### Step 2 — Configure (5 min)

```bash
# Clone / navigate to project
cd secretia

# Copy env file
cp .env.example .env

# Fill in your keys
nano .env   # or code .env
```

Minimum required in `.env`:
```
VAPI_API_KEY=va-...
ANTHROPIC_API_KEY=sk-ant-...
```

### Step 3 — Create the Vapi Agent (2 min)

```bash
cd secretia
python vapi/setup.py
```

This will:
1. Create the SecretIA assistant on Vapi with the full French medical prompt
2. Try to provision a French phone number
3. Save your `VAPI_ASSISTANT_ID` to `.env` automatically

**You'll see:**
```
✓ Assistant créé: asst_xxxxxxxxxx
✓ Numéro provisonné: +33 1 XX XX XX XX
✓ IDs sauvegardés dans .env
```

### Start the Backend

```bash
cd backend
pip install fastapi uvicorn python-dotenv httpx
uvicorn main:app --reload --port 8000
```

Backend runs at: http://localhost:8000  
API docs at: http://localhost:8000/docs

### Expose to Vapi (for webhooks)

Vapi needs to reach your backend. During development, use ngrok:

```bash
# Install ngrok: https://ngrok.com
ngrok http 8000
```

Copy the ngrok URL (e.g. `https://abc123.ngrok.io`) and update your assistant:

```bash
# Update BACKEND_URL in .env, then re-run:
BACKEND_URL=https://abc123.ngrok.io python vapi/setup.py
```

### Make the First Test Call

1. Go to https://vapi.ai → your assistant
2. Click **"Test"** → **"Web call"** in the Vapi dashboard
3. Say: *"Bonjour, je voudrais prendre un rendez-vous"*
4. Watch the logs: `uvicorn` terminal shows every event in real time

---

## Project Structure

```
secretia/
├── .env.example              # Environment variables template
├── vapi/
│   ├── assistant_config.json # Full Vapi assistant prompt & settings
│   └── setup.py              # One-shot setup script
└── backend/
    ├── main.py               # FastAPI app entry point
    ├── config/
    │   └── settings.py       # Env var loader
    ├── routes/
    │   ├── webhooks.py       # ← Vapi sends all call events here
    │   ├── cabinets.py       # Dashboard API (stats, call logs)
    │   └── appointments.py   # Available slots API
    └── services/
        ├── appointments.py   # Calendar logic & slot management
        ├── notifications.py  # Twilio SMS
        └── call_logger.py    # Call transcript & stats storage
```

---

## How Calls Work

```
Patient calls → Vapi receives the call
                     ↓
            SecretIA (Claude) responds in French
                     ↓
         Needs to check calendar? → POST /api/webhooks/vapi (tool-call)
                     ↓                      ↓
              Our backend                AppointmentService
              checks slots               returns available times
                     ↓
         SecretIA proposes slots to patient
                     ↓
         Patient confirms → SecretIA books
                     ↓
         Call ends → POST /api/webhooks/vapi (end-of-call-report)
                     ↓
         Backend saves transcript + sends SMS confirmation to patient
```

---

## Customising for a Real Cabinet

Edit `vapi/setup.py`, lines 30-42:

```python
raw = raw.replace("{{cabinet_name}}", "Cabinet du Dr. Votre Nom")
raw = raw.replace("{{doctor_name}}", "Docteur Votre Nom")
raw = raw.replace("{{cabinet_address}}", "Votre adresse")
raw = raw.replace("{{cabinet_specialty}}", "Votre spécialité")
raw = raw.replace(
    "{{availability_schedule}}",
    "Vos horaires réels ici"
)
```

Then re-run `python vapi/setup.py` to push the new config to Vapi.

---

## Vapi Dashboard — What to Configure Manually

After running `setup.py`, go to https://vapi.ai and:

1. **Phone number** → if auto-provisioning failed, buy a French number manually and assign it to the SecretIA assistant
2. **Call forwarding test** → use the web call tester first before pointing a real number
3. **Recording** → enable if you want call playback in the dashboard

---

## Next Sprints

| Sprint | What |
|---|---|
| **Sprint 2 (this week)** | ✅ Vapi agent + backend webhook |
| **Sprint 3** | React dashboard — call logs, stats, transcript viewer |
| **Sprint 4** | Doctolib API integration (real calendar sync) |
| **Sprint 5** | Multi-cabinet support + onboarding flow |
| **Sprint 6** | Stripe billing + customer portal |
| **Sprint 7** | SMS reminder cron (24h before appointments) |

---

## Contact

contact@secretia.fr
