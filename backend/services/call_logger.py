"""
SecretIA — Call Logger

Stores every call event for the doctor's dashboard:
- Call start/end timestamps
- Full transcript
- AI summary
- Action taken (rdv_pris, rdv_annule, urgence, message)
- Duration

MVP: in-memory store. Production: PostgreSQL.
"""

import logging
from datetime import datetime
from typing import Optional

logger = logging.getLogger(__name__)

# In-memory store (replace with DB)
_calls: dict = {}
_transcripts: dict = {}  # {call_id: [{"role": ..., "text": ..., "ts": ...}]}


class CallLogger:

    async def log_call_start(self, call_id: str, caller_number: str):
        _calls[call_id] = {
            "id":            call_id,
            "caller_number": caller_number,
            "started_at":    datetime.now().isoformat(),
            "ended_at":      None,
            "duration_s":    None,
            "transcript":    "",
            "summary":       "",
            "action":        None,
            "patient_name":  None,
            "patient_phone": None,
            "status":        "in_progress",
        }
        _transcripts[call_id] = []
        logger.info(f"Call started: {call_id}")

    async def log_call_end(
        self,
        call_id: str,
        transcript: str,
        summary: str,
        duration_seconds: int,
        action: str,
        patient_name: str,
        patient_phone: str,
    ):
        if call_id not in _calls:
            _calls[call_id] = {"id": call_id}

        _calls[call_id].update({
            "ended_at":      datetime.now().isoformat(),
            "duration_s":    duration_seconds,
            "transcript":    transcript,
            "summary":       summary,
            "action":        action,
            "patient_name":  patient_name,
            "patient_phone": patient_phone,
            "status":        "completed",
        })
        logger.info(f"Call ended: {call_id} | action={action} | {duration_seconds}s")

    async def log_transcript_segment(self, call_id: str, role: str, text: str):
        if call_id not in _transcripts:
            _transcripts[call_id] = []
        _transcripts[call_id].append({
            "role": role,
            "text": text,
            "ts":   datetime.now().isoformat(),
        })

    def get_all_calls(self) -> list:
        return sorted(_calls.values(), key=lambda c: c.get("started_at", ""), reverse=True)

    def get_call(self, call_id: str) -> Optional[dict]:
        return _calls.get(call_id)

    def get_transcript(self, call_id: str) -> list:
        return _transcripts.get(call_id, [])

    def get_stats(self) -> dict:
        calls = list(_calls.values())
        completed = [c for c in calls if c.get("status") == "completed"]
        return {
            "total_calls":      len(calls),
            "completed":        len(completed),
            "rdv_pris":         sum(1 for c in completed if c.get("action") == "rdv_pris"),
            "rdv_annules":      sum(1 for c in completed if c.get("action") == "rdv_annule"),
            "urgences":         sum(1 for c in completed if c.get("action") == "urgence"),
            "avg_duration_s":   (
                sum(c.get("duration_s", 0) for c in completed) // len(completed)
                if completed else 0
            ),
        }
