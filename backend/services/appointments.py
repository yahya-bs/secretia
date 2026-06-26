"""
SecretIA — Appointment Service

Handles all calendar operations:
- Checking available slots
- Booking appointments
- Cancelling appointments

In MVP: uses a simple in-memory store + mock calendar.
In production: connects to Doctolib API / Google Calendar / Maiia.
"""

import logging
from datetime import datetime, timedelta
from typing import List, Optional

logger = logging.getLogger(__name__)


# ── Simple in-memory store (replace with DB in production) ────────────────────

_appointments: dict = {}  # {id: appointment_dict}
_booked_slots: set  = set()  # {"2026-06-16 09:00", ...}


# ── Consultation durations by type (minutes) ──────────────────────────────────

CONSULTATION_DURATIONS = {
    "standard":      20,
    "longue":        40,
    "urgence":       15,
    "bilan":         45,
    "teleconsult":   15,
    "suivi":         15,
    "premiere":      30,
}

# ── Cabinet schedule ──────────────────────────────────────────────────────────

SCHEDULE = {
    0: ("08:00", "19:00"),  # Monday
    1: ("08:00", "19:00"),  # Tuesday
    2: ("08:00", "19:00"),  # Wednesday
    3: ("08:00", "19:00"),  # Thursday
    4: ("08:00", "18:00"),  # Friday
    5: ("09:00", "13:00"),  # Saturday
    6: None,                # Sunday — closed
}

LUNCH_BREAK = ("12:30", "14:00")


class AppointmentService:

    async def get_available_slots(
        self,
        date_preference: str = "",
        consultation_type: str = "standard",
        n_slots: int = 3,
    ) -> List[str]:
        """
        Return the next N available slots in natural French language.
        Example: ["mardi 17 juin à 9h00", "mardi 17 juin à 10h00", "mercredi 18 juin à 14h30"]
        """
        duration = CONSULTATION_DURATIONS.get(consultation_type, 20)
        slots    = []
        check_dt = datetime.now().replace(minute=0, second=0, microsecond=0)

        # Parse date preference if given ("demain", "semaine prochaine", specific date)
        check_dt = self._parse_date_preference(date_preference, check_dt)

        attempts = 0
        while len(slots) < n_slots and attempts < 200:
            attempts += 1

            # Skip closed days
            schedule = SCHEDULE.get(check_dt.weekday())
            if schedule is None:
                check_dt += timedelta(days=1)
                check_dt  = check_dt.replace(hour=8, minute=0)
                continue

            open_h, open_m   = (int(x) for x in schedule[0].split(":"))
            close_h, close_m = (int(x) for x in schedule[1].split(":"))
            lunch_start = check_dt.replace(hour=12, minute=30)
            lunch_end   = check_dt.replace(hour=14, minute=0)

            # Advance to opening time if before
            if check_dt.hour < open_h or (check_dt.hour == open_h and check_dt.minute < open_m):
                check_dt = check_dt.replace(hour=open_h, minute=0)

            # Past closing time → next day
            if check_dt.hour > close_h or (check_dt.hour == close_h and check_dt.minute >= close_m):
                check_dt += timedelta(days=1)
                check_dt  = check_dt.replace(hour=8, minute=0)
                continue

            # Skip lunch
            if lunch_start <= check_dt < lunch_end:
                check_dt = lunch_end
                continue

            # Check if slot is free
            slot_key = check_dt.strftime("%Y-%m-%d %H:%M")
            if slot_key not in _booked_slots:
                # Check appointment fits before closing
                end_dt = check_dt + timedelta(minutes=duration)
                if end_dt.hour < close_h or (end_dt.hour == close_h and end_dt.minute <= close_m):
                    slots.append(self._format_slot_fr(check_dt))

            check_dt += timedelta(minutes=20)  # Slot granularity

        return slots

    async def book_slot(
        self,
        patient_name: str,
        patient_phone: str,
        datetime_str: str,
        consultation_type: str = "standard",
    ) -> bool:
        """Book a slot. Returns True on success."""
        try:
            # Parse the datetime
            dt = self._parse_datetime_str(datetime_str)
            slot_key = dt.strftime("%Y-%m-%d %H:%M")

            if slot_key in _booked_slots:
                logger.warning(f"Slot already booked: {slot_key}")
                return False

            # Create appointment record
            appt_id = f"appt_{len(_appointments)+1:04d}"
            _appointments[appt_id] = {
                "id":               appt_id,
                "patient_name":     patient_name,
                "patient_phone":    patient_phone,
                "datetime":         dt.isoformat(),
                "consultation_type": consultation_type,
                "status":           "confirmed",
                "created_at":       datetime.now().isoformat(),
            }
            _booked_slots.add(slot_key)

            logger.info(f"Appointment booked: {appt_id} | {patient_name} | {slot_key}")

            # TODO: sync to Doctolib/Google Calendar API here
            await self._sync_to_external_calendar(appt_id)

            return True

        except Exception as e:
            logger.error(f"Error booking appointment: {e}")
            return False

    async def cancel_appointment(
        self,
        patient_name: str,
        appointment_date: str,
    ) -> bool:
        """Cancel an appointment by patient name + date."""
        for appt_id, appt in _appointments.items():
            name_match = patient_name.lower() in appt["patient_name"].lower()
            date_match = appointment_date in appt["datetime"]
            if name_match and date_match:
                appt["status"] = "cancelled"
                slot_key = datetime.fromisoformat(appt["datetime"]).strftime("%Y-%m-%d %H:%M")
                _booked_slots.discard(slot_key)
                logger.info(f"Appointment cancelled: {appt_id}")
                return True
        return False

    async def create_appointment(
        self,
        patient_name: str,
        patient_phone: str,
        datetime_str: str,
        appointment_type: str,
        call_id: str,
    ) -> Optional[str]:
        """Called after call ends to persist the appointment."""
        success = await self.book_slot(
            patient_name=patient_name,
            patient_phone=patient_phone,
            datetime_str=datetime_str,
            consultation_type=appointment_type or "standard",
        )
        return "created" if success else None

    # ── Helpers ───────────────────────────────────────────────────────────────

    def _format_slot_fr(self, dt: datetime) -> str:
        """Format datetime as natural French: 'mardi 17 juin à 9h00'"""
        days_fr   = ["lundi","mardi","mercredi","jeudi","vendredi","samedi","dimanche"]
        months_fr = ["","janvier","février","mars","avril","mai","juin",
                     "juillet","août","septembre","octobre","novembre","décembre"]
        day_name  = days_fr[dt.weekday()]
        month     = months_fr[dt.month]
        time_str  = f"{dt.hour}h{dt.minute:02d}" if dt.minute else f"{dt.hour}h"
        return f"{day_name} {dt.day} {month} à {time_str}"

    def _parse_date_preference(self, pref: str, default: datetime) -> datetime:
        """Parse French date preferences into a datetime."""
        pref_lower = (pref or "").lower()
        now = datetime.now()

        if "demain" in pref_lower:
            return (now + timedelta(days=1)).replace(hour=8, minute=0)
        if "semaine prochaine" in pref_lower or "semaine suivante" in pref_lower:
            days_ahead = 7 - now.weekday()
            return (now + timedelta(days=days_ahead)).replace(hour=8, minute=0)
        if "lundi" in pref_lower:
            return self._next_weekday(now, 0)
        if "mardi" in pref_lower:
            return self._next_weekday(now, 1)
        if "mercredi" in pref_lower:
            return self._next_weekday(now, 2)
        if "jeudi" in pref_lower:
            return self._next_weekday(now, 3)
        if "vendredi" in pref_lower:
            return self._next_weekday(now, 4)
        if "matin" in pref_lower:
            return default.replace(hour=8, minute=0)
        if "après-midi" in pref_lower or "aprem" in pref_lower:
            return default.replace(hour=14, minute=0)

        # Default: start from next working hour
        return default if default > now else now

    def _next_weekday(self, dt: datetime, weekday: int) -> datetime:
        days = (weekday - dt.weekday() + 7) % 7 or 7
        return (dt + timedelta(days=days)).replace(hour=8, minute=0)

    def _parse_datetime_str(self, s: str) -> datetime:
        """Try multiple formats to parse a datetime string."""
        formats = [
            "%Y-%m-%dT%H:%M:%S",
            "%Y-%m-%d %H:%M",
            "%Y-%m-%d %Hh%M",
            "%d/%m/%Y %H:%M",
        ]
        for fmt in formats:
            try:
                return datetime.strptime(s, fmt)
            except ValueError:
                continue
        # Fallback: return tomorrow at 9am
        return datetime.now().replace(hour=9, minute=0) + timedelta(days=1)

    async def _sync_to_external_calendar(self, appt_id: str):
        """
        Sync to external calendar (Doctolib, Google Calendar, etc.)
        TODO: implement per-client calendar integration.
        """
        logger.info(f"[TODO] Sync {appt_id} to external calendar")
