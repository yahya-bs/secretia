"""
SecretIA — Google Calendar OAuth Routes

Flow:
1. Doctor visits /api/calendar/connect?cabinet_id=cab_001
2. Redirected to Google consent screen
3. Google redirects back to /api/calendar/oauth/callback
4. Tokens stored, cabinet is connected
5. Test at /api/calendar/test?cabinet_id=cab_001
"""

import os
from fastapi import APIRouter, HTTPException, Query
from fastapi.responses import HTMLResponse, RedirectResponse

from services.google_calendar import (
    GoogleCalendarService,
    get_auth_url,
    handle_oauth_callback,
    _cabinet_tokens,
)

router = APIRouter()
calendar_service = GoogleCalendarService()

BASE_URL = os.getenv("BACKEND_URL", "http://localhost:8000")
REDIRECT_URI = f"{BASE_URL}/api/calendar/oauth/callback"


# ── Step 1: Start OAuth flow ──────────────────────────────────────────────────

@router.get("/connect")
async def connect_calendar(cabinet_id: str = Query(...)):
    """
    Send the doctor to Google's consent screen.
    Usage: open this URL in browser:
    http://localhost:8000/api/calendar/connect?cabinet_id=cab_001
    """
    try:
        auth_url = get_auth_url(cabinet_id, REDIRECT_URI)
        return RedirectResponse(url=auth_url)
    except FileNotFoundError as e:
        raise HTTPException(status_code=500, detail=str(e))


# ── Step 2: OAuth callback ────────────────────────────────────────────────────

@router.get("/oauth/callback")
async def oauth_callback(
    code: str = Query(...),
    state: str = Query(...),   # cabinet_id passed through OAuth
    error: str = Query(default=""),
):
    """Google redirects here after the doctor authorizes SecretIA."""
    if error:
        return HTMLResponse(
            content=f"<h2>❌ Erreur d'autorisation</h2><p>{error}</p>",
            status_code=400
        )

    cabinet_id = state
    success = handle_oauth_callback(
        cabinet_id=cabinet_id,
        code=code,
        redirect_uri=REDIRECT_URI,
        calendar_id="primary",  # Use their main calendar
    )

    if success:
        return HTMLResponse(content="""
        <html><body style="font-family:sans-serif;max-width:500px;margin:80px auto;text-align:center">
            <h2>✅ Google Agenda connecté !</h2>
            <p>SecretIA peut maintenant lire vos disponibilités et créer des rendez-vous dans votre agenda.</p>
            <p style="color:#888;font-size:14px">Vous pouvez fermer cette fenêtre.</p>
        </body></html>
        """)
    else:
        return HTMLResponse(
            content="<h2>❌ Échec de la connexion. Réessayez.</h2>",
            status_code=500
        )


# ── Test: Verify connection + get slots ───────────────────────────────────────

@router.get("/test")
async def test_calendar(
    cabinet_id: str = Query(default="cab_001"),
    date: str = Query(default=""),
):
    """
    Test the calendar connection and return available slots.
    Usage: http://localhost:8000/api/calendar/test?cabinet_id=cab_001
    """
    connected = cabinet_id in _cabinet_tokens
    slots = await calendar_service.get_available_slots(
        cabinet_id=cabinet_id,
        date_preference=date,
        consultation_type="standard",
        n_slots=5,
    )
    return {
        "cabinet_id":   cabinet_id,
        "connected":    connected,
        "mode":         "live" if connected else "demo (mock slots)",
        "available_slots": slots,
    }


# ── Test: Create a test booking ───────────────────────────────────────────────

@router.post("/test-booking")
async def test_booking(cabinet_id: str = Query(default="cab_001")):
    """
    Create a test appointment to verify write access.
    Usage: POST http://localhost:8000/api/calendar/test-booking?cabinet_id=cab_001
    """
    from datetime import datetime, timedelta
    tomorrow_9am = (datetime.now() + timedelta(days=1)).replace(
        hour=9, minute=0, second=0, microsecond=0
    )

    event_id = await calendar_service.book_appointment(
        cabinet_id=cabinet_id,
        patient_name="Jean Dupont (TEST)",
        patient_phone="+33600000000",
        datetime_str=tomorrow_9am.strftime("%Y-%m-%d %H:%M"),
        consultation_type="standard",
    )

    return {
        "success":    event_id is not None,
        "event_id":   event_id,
        "cabinet_id": cabinet_id,
        "mode":       "live" if cabinet_id in _cabinet_tokens else "demo",
        "message":    (
            "✅ Rendez-vous créé dans Google Agenda"
            if cabinet_id in _cabinet_tokens
            else "⚠️ Mode démo — connectez d'abord Google Agenda via /api/calendar/connect"
        ),
    }
