"""
SecretIA — Notification Service

Handles all outbound SMS:
- Appointment confirmation to patient
- Reminder 24h before
- Urgency alert to doctor
- Cancellation confirmation

Uses Twilio in production. Logs to console in development.
"""

import logging
import os
from datetime import datetime

logger = logging.getLogger(__name__)


class NotificationService:

    def __init__(self):
        self.account_sid  = os.getenv("TWILIO_ACCOUNT_SID", "")
        self.auth_token   = os.getenv("TWILIO_AUTH_TOKEN", "")
        self.from_number  = os.getenv("TWILIO_FROM_NUMBER", "")
        # Dedicated flag so we can enable real SMS sending without
        # having to flip APP_ENV to "production" (which also disables
        # /docs and other dev conveniences we still want locally).
        self.sms_enabled  = os.getenv("SMS_ENABLED", "false").lower() == "true"

    async def send_appointment_confirmation(
        self,
        to_number: str,
        patient_name: str,
        appointment_datetime: str,
        cabinet_name: str,
        cabinet_address: str,
    ) -> bool:
        """Send SMS confirmation after appointment is booked."""
        first_name = patient_name.split()[0] if patient_name else "Madame/Monsieur"

        message = (
            f"Bonjour {first_name}, votre rendez-vous au {cabinet_name} "
            f"est confirmé le {appointment_datetime}. "
            f"Adresse : {cabinet_address}. "
            f"Pour annuler, rappelez le cabinet. — SecretIA"
        )
        return await self._send_sms(to_number, message)

    async def send_appointment_reminder(
        self,
        to_number: str,
        patient_name: str,
        appointment_datetime: str,
        cabinet_name: str,
    ) -> bool:
        """Send reminder SMS 24h before the appointment."""
        first_name = patient_name.split()[0] if patient_name else "Madame/Monsieur"
        message = (
            f"Rappel : {first_name}, vous avez un rendez-vous demain "
            f"au {cabinet_name} à {appointment_datetime}. "
            f"En cas d'empêchement, merci d'annuler en rappelant le cabinet. — SecretIA"
        )
        return await self._send_sms(to_number, message)

    async def send_cancellation_confirmation(
        self,
        to_number: str,
        patient_name: str,
        appointment_datetime: str,
    ) -> bool:
        """Confirm a cancelled appointment to the patient."""
        first_name = patient_name.split()[0] if patient_name else "Madame/Monsieur"
        message = (
            f"Bonjour {first_name}, votre rendez-vous du {appointment_datetime} "
            f"a bien été annulé. Pour reprendre un rendez-vous, rappelez le cabinet. — SecretIA"
        )
        return await self._send_sms(to_number, message)

    async def send_urgency_alert(
        self,
        doctor_phone: str,
        patient_name: str,
        caller_number: str,
        summary: str,
    ) -> bool:
        """Alert doctor immediately when SecretIA detects an urgency."""
        message = (
            f"🚨 URGENCE SecretIA\n"
            f"Patient : {patient_name or 'Inconnu'}\n"
            f"Numéro : {caller_number}\n"
            f"Résumé : {summary[:160]}"
        )
        return await self._send_sms(doctor_phone, message)

    async def send_new_message_alert(
        self,
        doctor_phone: str,
        patient_name: str,
        message_summary: str,
    ) -> bool:
        """Alert doctor when a patient left a message."""
        msg = (
            f"📩 Message SecretIA\n"
            f"De : {patient_name}\n"
            f"Message : {message_summary[:200]}"
        )
        return await self._send_sms(doctor_phone, msg)

    # ── Core send ─────────────────────────────────────────────────────────────

    def _normalize_phone_e164(self, phone: str, default_country_code: str = "+33") -> str:
        """
        Convert a French local-format number (e.g. '0782335857') into
        E.164 format (e.g. '+33782335857') as required by Twilio.

        Patients naturally give their number in local format over the
        phone; Twilio rejects anything that isn't E.164, which previously
        caused every booking SMS to fail with 'Invalid To Phone Number'.
        """
        cleaned = "".join(ch for ch in phone if ch.isdigit() or ch == "+")

        if cleaned.startswith("+"):
            return cleaned
        if cleaned.startswith("00"):
            return "+" + cleaned[2:]
        if cleaned.startswith("0"):
            # French local format: drop leading 0, prepend country code
            return default_country_code + cleaned[1:]
        # Already missing a leading 0 or country code — best effort
        return default_country_code + cleaned

    async def _send_sms(self, to: str, body: str) -> bool:
        to_e164 = self._normalize_phone_e164(to)

        if not self.sms_enabled or not all([self.account_sid, self.auth_token, self.from_number]):
            # Dev mode: just log
            logger.info(f"[DEV SMS] To: {to_e164}\n{body}\n")
            return True

        try:
            # Production: use Twilio
            from twilio.rest import Client
            client = Client(self.account_sid, self.auth_token)
            msg = client.messages.create(
                body=body,
                from_=self.from_number,
                to=to_e164,
            )
            logger.info(f"SMS sent: {msg.sid} → {to_e164}")
            return True
        except Exception as e:
            logger.error(f"SMS failed to {to_e164} (original input: {to!r}): {e}")
            return False