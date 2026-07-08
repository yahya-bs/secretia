"""
SecretIA — Google Calendar Service

Handles:
- OAuth2 flow (each cabinet connects their own Google Calendar)
- Reading available slots (what's free?)
- Writing appointments (book a slot)
- Cancelling appointments (delete an event)

Each cabinet has their own google_calendar_id and oauth tokens
stored in the cabinets table (in-memory dict for MVP).
"""

import json
import logging
import os
from datetime import datetime, timedelta
from pathlib import Path
from typing import Optional

import pytz
from google.auth.transport.requests import Request
from google.oauth2.credentials import Credentials
from google_auth_oauthlib.flow import Flow
from googleapiclient.discovery import build
from googleapiclient.errors import HttpError

logger = logging.getLogger(__name__)


def _get_cabinet_tz(cabinet_id: str):
    """Return a pytz timezone for the cabinet, falling back to Europe/Paris."""
    try:
        from models.database import SessionFactory, Cabinet
        db = SessionFactory()
        try:
            cab = db.query(Cabinet).filter_by(id=cabinet_id).first()
            tz_str = (cab.timezone if cab and cab.timezone else None) or "Europe/Paris"
            return pytz.timezone(tz_str)
        finally:
            db.close()
    except Exception:
        return pytz.timezone("Europe/Paris")

# Google Calendar API scope — read/write events
SCOPES = ["https://www.googleapis.com/auth/calendar"]

# Consultation durations in minutes by type
CONSULTATION_DURATIONS = {
    "standard":   20,
    "longue":     40,
    "urgence":    15,
    "bilan":      45,
    "teleconsult":15,
    "suivi":      15,
    "premiere":   30,
}

# Path to OAuth credentials file downloaded from Google Cloud Console
CREDENTIALS_FILE = Path(__file__).parent.parent / "credentials.json"

# In-memory token store per cabinet — acts as a fast cache.
# On first access per process, we lazily hydrate this from the
# database (Cabinet.google_tokens) so a server restart doesn't
# lose the OAuth connection (previously every uvicorn restart
# wiped this dict, forcing a full re-authorization).
# { cabinet_id: {"token": "...", "refresh_token": "...", "calendar_id": "..."} }
_cabinet_tokens: dict = {}

# In-memory flow store — needed so the code_verifier (PKCE) survives
# between the /connect redirect and the /oauth/callback request.
# This one is fine to stay in-memory only: it only needs to survive
# the few seconds between redirect and callback within the same run.
# { cabinet_id: Flow }
_pending_flows: dict = {}


def _persist_tokens_to_db(cabinet_id: str, token_data: dict):
    """Save token data to the database so it survives server restarts."""
    try:
        from models.database import SessionFactory, Cabinet
        db = SessionFactory()
        try:
            cab = db.query(Cabinet).filter_by(id=cabinet_id).first()
            if cab:
                cab.google_tokens = token_data
                db.commit()
                logger.info(f"Persisted Google tokens to DB for {cabinet_id}")
        finally:
            db.close()
    except Exception as e:
        logger.error(f"Failed to persist tokens to DB for {cabinet_id}: {e}")


def _load_tokens_from_db(cabinet_id: str) -> Optional[dict]:
    """Load token data from the database (used to rehydrate after a restart)."""
    try:
        from models.database import SessionFactory, Cabinet
        db = SessionFactory()
        try:
            cab = db.query(Cabinet).filter_by(id=cabinet_id).first()
            if cab and cab.google_tokens:
                return cab.google_tokens
            return None
        finally:
            db.close()
    except Exception as e:
        logger.error(f"Failed to load tokens from DB for {cabinet_id}: {e}")
        return None


# ── OAuth2 Flow ───────────────────────────────────────────────────────────────

def get_oauth_flow(redirect_uri: str) -> Flow:
    """Create a Google OAuth2 flow."""
    if not CREDENTIALS_FILE.exists():
        raise FileNotFoundError(
            f"credentials.json not found at {CREDENTIALS_FILE}\n"
            "Download it from Google Cloud Console → APIs & Services → Credentials"
        )
    flow = Flow.from_client_secrets_file(
        str(CREDENTIALS_FILE),
        scopes=SCOPES,
        redirect_uri=redirect_uri,
    )
    return flow


def get_auth_url(cabinet_id: str, redirect_uri: str) -> str:
    """Generate the Google OAuth URL for a cabinet to authorize SecretIA."""
    flow = get_oauth_flow(redirect_uri)
    auth_url, _ = flow.authorization_url(
        access_type="offline",
        include_granted_scopes="true",
        prompt="consent",
        state=cabinet_id,  # Pass cabinet_id through OAuth flow
    )
    # Store the SAME flow object so its internal code_verifier (PKCE)
    # is reused during the callback's fetch_token() call.
    _pending_flows[cabinet_id] = flow
    return auth_url


def handle_oauth_callback(
    cabinet_id: str,
    code: str,
    redirect_uri: str,
    calendar_id: str = "primary",
) -> bool:
    """
    Handle the OAuth callback after doctor authorizes SecretIA.
    Stores tokens for future API calls.
    """
    try:
        # Reuse the exact flow created in get_auth_url() so the
        # PKCE code_verifier matches. Fall back to a fresh flow
        # (without PKCE issues) if somehow not found.
        flow = _pending_flows.pop(cabinet_id, None)
        if flow is None:
            flow = get_oauth_flow(redirect_uri)

        flow.fetch_token(code=code)
        creds = flow.credentials

        token_data = {
            "token":         creds.token,
            "refresh_token": creds.refresh_token,
            "token_uri":     creds.token_uri,
            "client_id":     creds.client_id,
            "client_secret": creds.client_secret,
            "scopes":        list(creds.scopes),
            "calendar_id":   calendar_id,
        }
        _cabinet_tokens[cabinet_id] = token_data
        _persist_tokens_to_db(cabinet_id, token_data)

        logger.info(f"OAuth successful for cabinet: {cabinet_id}")
        return True

    except Exception as e:
        logger.error(f"OAuth callback error for {cabinet_id}: {e}")
        return False


def get_credentials(cabinet_id: str) -> Optional[Credentials]:
    """
    Get valid (possibly refreshed) credentials for a cabinet.

    Checks the in-memory cache first; on a miss (e.g. right after a
    server restart, since _cabinet_tokens resets to empty), falls
    back to loading from the database before giving up. This is what
    makes the Google Calendar connection survive uvicorn restarts.
    """
    token_data = _cabinet_tokens.get(cabinet_id)

    if not token_data:
        token_data = _load_tokens_from_db(cabinet_id)
        if token_data:
            _cabinet_tokens[cabinet_id] = token_data
            logger.info(f"Rehydrated Google tokens from DB for {cabinet_id}")

    if not token_data:
        return None

    creds = Credentials(
        token=token_data["token"],
        refresh_token=token_data["refresh_token"],
        token_uri=token_data["token_uri"],
        client_id=token_data["client_id"],
        client_secret=token_data["client_secret"],
        scopes=token_data["scopes"],
    )

    # Auto-refresh if expired
    if creds.expired and creds.refresh_token:
        creds.refresh(Request())
        # Update stored token, both in-memory and persisted
        _cabinet_tokens[cabinet_id]["token"] = creds.token
        _persist_tokens_to_db(cabinet_id, _cabinet_tokens[cabinet_id])
        logger.info(f"Token refreshed for cabinet: {cabinet_id}")

    return creds


# ── Calendar Service ──────────────────────────────────────────────────────────

class GoogleCalendarService:

    def get_service(self, cabinet_id: str):
        """Build an authenticated Google Calendar API client."""
        creds = get_credentials(cabinet_id)
        if not creds:
            raise ValueError(
                f"No Google Calendar credentials for cabinet '{cabinet_id}'. "
                "The doctor needs to authorize SecretIA first."
            )
        return build("calendar", "v3", credentials=creds)

    def get_calendar_id(self, cabinet_id: str) -> str:
        """Get the calendar ID for a cabinet."""
        token_data = _cabinet_tokens.get(cabinet_id, {})
        return token_data.get("calendar_id", "primary")

    # ── Read: Get available slots ─────────────────────────────────────────────

    async def get_available_slots(
        self,
        cabinet_id: str,
        date_preference: str = "",
        consultation_type: str = "standard",
        n_slots: int = 3,
        cabinet_schedule: dict = None,
    ) -> list[str]:
        """
        Return N available slots in natural French.

        Steps:
        1. Determine the search window based on date_preference
        2. Fetch existing events from Google Calendar (busy times)
        3. Walk the cabinet's schedule, skip busy slots
        4. Return first N free slots as French strings
        """
        try:
            service     = self.get_service(cabinet_id)
            calendar_id = self.get_calendar_id(cabinet_id)
            duration    = CONSULTATION_DURATIONS.get(consultation_type, 20)
            schedule    = self._normalize_schedule(cabinet_schedule or self._default_schedule())
            cab_tz      = _get_cabinet_tz(cabinet_id)

            # Determine search start
            start_dt = self._parse_date_preference(date_preference, tz=cab_tz)
            end_dt   = start_dt + timedelta(days=14)  # Search up to 2 weeks ahead

            # Fetch busy periods from Google Calendar
            busy_periods = self._get_busy_periods(
                service, calendar_id, start_dt, end_dt, cab_tz
            )

            # Find free slots
            slots = []
            current = start_dt
            attempts = 0

            while len(slots) < n_slots and attempts < 500:
                attempts += 1

                # Skip closed days
                day_schedule = schedule.get(current.weekday())
                if day_schedule is None:
                    current = (current + timedelta(days=1)).replace(
                        hour=8, minute=0, second=0, microsecond=0
                    )
                    continue

                open_h, open_m   = day_schedule["open"]
                close_h, close_m = day_schedule["close"]
                lunch_start      = current.replace(hour=12, minute=30, second=0)
                lunch_end        = current.replace(hour=14, minute=0,  second=0)

                # Advance to opening time
                if (current.hour, current.minute) < (open_h, open_m):
                    current = current.replace(
                        hour=open_h, minute=open_m, second=0, microsecond=0
                    )

                # Past closing → next day
                if (current.hour, current.minute) >= (close_h, close_m):
                    current = (current + timedelta(days=1)).replace(
                        hour=8, minute=0, second=0, microsecond=0
                    )
                    continue

                # Skip lunch
                if lunch_start <= current < lunch_end:
                    current = lunch_end
                    continue

                # Check if slot end fits before closing
                slot_end = current + timedelta(minutes=duration)
                if (slot_end.hour, slot_end.minute) > (close_h, close_m):
                    current = (current + timedelta(days=1)).replace(
                        hour=8, minute=0, second=0, microsecond=0
                    )
                    continue

                # Check against busy periods from Google Calendar
                if not self._is_busy(current, slot_end, busy_periods):
                    slots.append(self._format_slot_fr(current))

                current += timedelta(minutes=20)

            return slots

        except ValueError as e:
            # No credentials yet — return mock slots for demo
            logger.warning(f"No calendar credentials for {cabinet_id}: {e}")
            return self._mock_slots(date_preference)

        except HttpError as e:
            logger.error(f"Google Calendar API error: {e}")
            return self._mock_slots(date_preference)

    def _get_busy_periods(
        self, service, calendar_id: str, start: datetime, end: datetime, tz=None
    ) -> list[tuple]:
        """
        Use Google Calendar's freebusy API to get all busy periods.
        Returns list of naive (start_dt, end_dt) tuples in the cabinet's local time,
        matching the naive local datetimes used throughout slot-finding.

        IMPORTANT: `start`/`end` arrive as naive datetimes representing
        cabinet local time. We must localize them before sending to Google
        (otherwise Google interprets a bare "Z" suffix as UTC, silently
        shifting the whole window by the UTC offset — this previously caused
        real free afternoon slots to look busy).
        """
        tz = tz or pytz.timezone("Europe/Paris")
        start_paris = tz.localize(start) if start.tzinfo is None else start
        end_paris   = tz.localize(end)   if end.tzinfo   is None else end

        body = {
            "timeMin": start_paris.isoformat(),
            "timeMax": end_paris.isoformat(),
            "items":   [{"id": calendar_id}],
        }
        result  = service.freebusy().query(body=body).execute()
        busy    = result.get("calendars", {}).get(calendar_id, {}).get("busy", [])

        periods = []
        for period in busy:
            # Google returns UTC ISO strings (with "Z" or "+00:00").
            # Parse them timezone-aware, then convert to Paris local time
            # and strip tzinfo so they compare cleanly against the naive
            # local datetimes used by the slot-finding loop.
            p_start_utc = datetime.fromisoformat(period["start"].replace("Z", "+00:00"))
            p_end_utc   = datetime.fromisoformat(period["end"].replace("Z", "+00:00"))
            p_start = p_start_utc.astimezone(tz).replace(tzinfo=None)
            p_end   = p_end_utc.astimezone(tz).replace(tzinfo=None)
            periods.append((p_start, p_end))

        return periods

    def _is_busy(
        self,
        slot_start: datetime,
        slot_end: datetime,
        busy_periods: list[tuple],
    ) -> bool:
        """Check if a slot overlaps with any busy period."""
        for busy_start, busy_end in busy_periods:
            if slot_start < busy_end and slot_end > busy_start:
                return True
        return False

    # ── Write: Book appointment ───────────────────────────────────────────────

    async def book_appointment(
        self,
        cabinet_id: str,
        patient_name: str,
        patient_phone: str,
        datetime_str: str,
        consultation_type: str = "standard",
    ) -> Optional[str]:
        """
        Create a Google Calendar event for the appointment.
        Returns the event ID on success, None on failure.
        """
        try:
            service     = self.get_service(cabinet_id)
            calendar_id = self.get_calendar_id(cabinet_id)
            duration    = CONSULTATION_DURATIONS.get(consultation_type, 20)
            cab_tz      = _get_cabinet_tz(cabinet_id)

            start_dt = self._parse_datetime_str(datetime_str)
            if start_dt is None:
                logger.error(
                    f"book_appointment: unparseable datetime '{datetime_str}' "
                    f"for patient {patient_name} — refusing to book a wrong fallback time."
                )
                return None
            end_dt   = start_dt + timedelta(minutes=duration)

            event = {
                "summary": f"🩺 {patient_name} — {consultation_type.capitalize()}",
                "description": (
                    f"Patient : {patient_name}\n"
                    f"Téléphone : {patient_phone}\n"
                    f"Type : {consultation_type}\n"
                    f"Réservé via : SecretIA (IA réceptionniste)\n"
                    f"⚠️ À confirmer dans Doctolib si nécessaire"
                ),
                "start": {
                    "dateTime": start_dt.isoformat(),
                    "timeZone": cab_tz.zone,
                },
                "end": {
                    "dateTime": end_dt.isoformat(),
                    "timeZone": cab_tz.zone,
                },
                "colorId": "5",  # Banana yellow — easily identifiable
                "reminders": {
                    "useDefault": False,
                    "overrides": [
                        {"method": "popup",  "minutes": 30},
                        {"method": "popup",  "minutes": 5},
                    ],
                },
                "extendedProperties": {
                    "private": {
                        "secretia":        "true",
                        "patient_phone":   patient_phone,
                        "cabinet_id":      cabinet_id,
                        "consult_type":    consultation_type,
                    }
                },
            }

            created = service.events().insert(
                calendarId=calendar_id,
                body=event,
                sendUpdates="none",  # Don't send Google's own email — we send SMS
            ).execute()

            event_id = created.get("id")
            logger.info(
                f"Calendar event created: {event_id} | "
                f"{patient_name} | {start_dt.strftime('%d/%m/%Y %H:%M')}"
            )
            return event_id

        except ValueError as e:
            logger.warning(f"No credentials for {cabinet_id}: {e}")
            return f"mock_event_{patient_name.replace(' ', '_')}"

        except HttpError as e:
            logger.error(f"Failed to create calendar event: {e}")
            return None

    # ── Write: Cancel appointment ─────────────────────────────────────────────

    async def cancel_appointment(
        self,
        cabinet_id: str,
        patient_name: str,
        appointment_date: str,
    ) -> bool:
        """
        Find and delete a SecretIA calendar event by patient name + date.
        """
        try:
            service     = self.get_service(cabinet_id)
            calendar_id = self.get_calendar_id(cabinet_id)

            # Parse date to search window
            search_dt  = self._parse_date_hint(appointment_date)
            time_min   = search_dt.replace(hour=0,  minute=0).isoformat() + "Z"
            time_max   = search_dt.replace(hour=23, minute=59).isoformat() + "Z"

            # Search events on that day
            events_result = service.events().list(
                calendarId=calendar_id,
                timeMin=time_min,
                timeMax=time_max,
                singleEvents=True,
                orderBy="startTime",
            ).execute()

            events = events_result.get("items", [])

            # Find the matching patient event
            for event in events:
                summary = event.get("summary", "").lower()
                if patient_name.lower() in summary:
                    service.events().delete(
                        calendarId=calendar_id,
                        eventId=event["id"],
                    ).execute()
                    logger.info(
                        f"Event cancelled: {event['id']} for {patient_name}"
                    )
                    return True

            logger.warning(f"No event found for {patient_name} on {appointment_date}")
            return False

        except (ValueError, HttpError) as e:
            logger.error(f"Cancel error: {e}")
            return False

    # ── Helpers ───────────────────────────────────────────────────────────────

    def _normalize_schedule(self, schedule: dict) -> dict:
        """
        Normalize schedule dict keys to int weekdays (0=Monday...6=Sunday).
        Handles schedules coming from JSON/DB where keys are strings.
        Also normalizes open/close values to (hour, minute) tuples,
        whether they arrive as lists (from JSON) or tuples.
        """
        normalized = {}
        for key, value in schedule.items():
            int_key = int(key)
            if value is None:
                normalized[int_key] = None
            else:
                normalized[int_key] = {
                    "open":  tuple(value["open"]),
                    "close": tuple(value["close"]),
                }
        return normalized

    def _default_schedule(self) -> dict:
        """Default cabinet schedule — overridden per client in production."""
        return {
            0: {"open": (8, 0),  "close": (19, 0)},  # Monday
            1: {"open": (8, 0),  "close": (19, 0)},  # Tuesday
            2: {"open": (8, 0),  "close": (19, 0)},  # Wednesday
            3: {"open": (8, 0),  "close": (19, 0)},  # Thursday
            4: {"open": (8, 0),  "close": (18, 0)},  # Friday
            5: {"open": (9, 0),  "close": (13, 0)},  # Saturday
            6: None,                                   # Sunday — closed
        }

    def _parse_date_preference(self, pref: str, tz=None) -> datetime:
        """
        Parse French date hints into a search start datetime.

        Day and time-of-day are detected independently and composed,
        so phrases like "demain après-midi" correctly combine
        day=tomorrow + time=14h00, instead of the first matching
        keyword short-circuiting the rest (which previously made
        "demain après-midi" return "demain 8h00", ignoring "après-midi"
        entirely).
        """
        if tz is not None:
            now = datetime.now(tz).replace(tzinfo=None)
        else:
            now = datetime.now()
        now  = now.replace(second=0, microsecond=0)
        pref = (pref or "").lower()

        # ── Step 1: determine the target DAY ──────────────────────────
        target_day = None  # date portion, time set separately below

        if "semaine prochaine" in pref or "semaine suivante" in pref:
            days = 7 - now.weekday()
            target_day = now + timedelta(days=days)
        elif "lundi" in pref:
            target_day = self._next_weekday(now, 0)
        elif "mardi" in pref:
            target_day = self._next_weekday(now, 1)
        elif "mercredi" in pref:
            target_day = self._next_weekday(now, 2)
        elif "jeudi" in pref:
            target_day = self._next_weekday(now, 3)
        elif "vendredi" in pref:
            target_day = self._next_weekday(now, 4)
        elif "samedi" in pref:
            target_day = self._next_weekday(now, 5)
        elif "demain" in pref:
            target_day = now + timedelta(days=1)
        elif "aujourd" in pref:  # "aujourd'hui"
            target_day = now

        # ── Step 2: determine the target TIME OF DAY ──────────────────
        target_hour, target_minute = None, None

        if "après-midi" in pref or "apres-midi" in pref or "aprem" in pref:
            target_hour, target_minute = 14, 0
        elif "matin" in pref:
            target_hour, target_minute = 8, 0
        elif "midi" in pref:
            target_hour, target_minute = 12, 0
        elif "soir" in pref:
            target_hour, target_minute = 17, 0

        # ── Step 3: compose day + time ─────────────────────────────────
        if target_day is None and target_hour is None:
            # Nothing recognized at all — search from now + 1 hour
            return now + timedelta(hours=1)

        base_day = target_day if target_day is not None else now
        hour     = target_hour if target_hour is not None else 8
        minute   = target_minute if target_minute is not None else 0

        result = base_day.replace(hour=hour, minute=minute, second=0, microsecond=0)

        # If composing day+time landed in the past (e.g. "aujourd'hui matin"
        # asked at 16h), push to the next reasonable moment instead of
        # searching a window that's already over.
        if result < now and target_day is None:
            result = result + timedelta(days=1)

        return result

    def _next_weekday(self, dt: datetime, weekday: int) -> datetime:
        days = (weekday - dt.weekday() + 7) % 7 or 7
        return (dt + timedelta(days=days)).replace(hour=8, minute=0)

    def _parse_datetime_str(self, s: str) -> Optional[datetime]:
        """
        Parse various datetime formats, including French natural language
        like 'lundi 22 juin à 8h20' (which is what check_availability returns,
        and what the AI tends to pass back verbatim to book_appointment).

        Returns None if nothing could be parsed — caller must handle this
        explicitly rather than silently booking a wrong fallback time.
        """
        s = s.strip()

        # Strict machine formats first
        formats = [
            "%Y-%m-%dT%H:%M:%S",
            "%Y-%m-%d %H:%M",
            "%Y-%m-%d %Hh%M",
            "%d/%m/%Y %H:%M",
            "%d/%m/%Y %Hh%M",
        ]
        for fmt in formats:
            try:
                return datetime.strptime(s, fmt)
            except ValueError:
                continue

        # French natural language: "lundi 22 juin à 8h20" / "mardi 23 juin à 9h"
        parsed = self._parse_french_natural_datetime(s)
        if parsed:
            return parsed

        logger.error(f"Could not parse datetime string: '{s}'")
        return None

    def _parse_french_natural_datetime(self, s: str) -> Optional[datetime]:
        """Parse strings like 'lundi 22 juin à 8h20' or 'mardi 23 juin à 9h'."""
        import re

        months_fr = {
            "janvier":1, "février":2, "mars":3, "avril":4, "mai":5, "juin":6,
            "juillet":7, "août":8, "septembre":9, "octobre":10,
            "novembre":11, "décembre":12,
        }

        # Match: <day_name> <day_num> <month_name> à <hour>h<minute optional>
        pattern = r"(\d{1,2})\s+(\w+)\s*(?:à)?\s*(\d{1,2})h(\d{2})?"
        match = re.search(pattern, s.lower())
        if not match:
            return None

        day_num, month_word, hour, minute = match.groups()
        month_num = months_fr.get(month_word.strip())
        if not month_num:
            return None

        now = datetime.now()
        year = now.year
        try:
            dt = datetime(year, month_num, int(day_num), int(hour), int(minute or 0))
        except ValueError:
            return None

        # If the parsed date is in the past, assume next year
        if dt < now - timedelta(days=1):
            dt = dt.replace(year=year + 1)

        return dt

    def _parse_date_hint(self, hint: str) -> datetime:
        """Parse a date hint for cancellation search."""
        formats = ["%d/%m/%Y", "%Y-%m-%d", "%d %B %Y"]
        for fmt in formats:
            try:
                return datetime.strptime(hint.strip(), fmt)
            except ValueError:
                continue
        return datetime.now()

    def _format_slot_fr(self, dt: datetime) -> str:
        """Format a datetime as natural French: 'mardi 17 juin à 9h00'"""
        days_fr   = ["lundi","mardi","mercredi","jeudi","vendredi","samedi","dimanche"]
        months_fr = [
            "","janvier","février","mars","avril","mai","juin",
            "juillet","août","septembre","octobre","novembre","décembre"
        ]
        time_str = f"{dt.hour}h{dt.minute:02d}" if dt.minute else f"{dt.hour}h"
        return f"{days_fr[dt.weekday()]} {dt.day} {months_fr[dt.month]} à {time_str}"

    def _mock_slots(self, date_preference: str = "") -> list[str]:
        """
        Return realistic mock slots when no calendar is connected.
        Used during demo mode so the conversation still flows naturally.
        """
        base = self._parse_date_preference(date_preference)
        # Skip to next weekday
        while base.weekday() >= 5:
            base += timedelta(days=1)
        slots = []
        for i in range(3):
            slot = base + timedelta(hours=i+1)
            slots.append(self._format_slot_fr(slot))
        return slots