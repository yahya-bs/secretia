"""
SecretIA — Vapi Webhook Handler (Multi-cabinet, DB-backed)

Identifies which cabinet is being called by matching
the Vapi phone number ID to a cabinet in the database.
"""

import json
import logging
import uuid
from datetime import datetime

from fastapi import APIRouter, BackgroundTasks, Header, HTTPException, Request
from sqlalchemy.orm import Session

from config.settings import settings
from models.database import SessionFactory, Cabinet, Call, Appointment
from services.google_calendar import GoogleCalendarService, _cabinet_tokens
from services.notifications import NotificationService

logger = logging.getLogger(__name__)
router = APIRouter()

calendar_service     = GoogleCalendarService()
notification_service = NotificationService()


def get_db():
    db = SessionFactory()
    try:
        return db
    except Exception:
        db.close()
        raise


def get_cabinet_by_phone(phone_number_id: str, db) -> Cabinet:
    """Find cabinet by Vapi phone number ID. Falls back to cab_001 for dev."""
    cab = db.query(Cabinet).filter_by(vapi_phone_number=phone_number_id).first()
    if not cab:
        cab = db.query(Cabinet).filter_by(id="cab_001").first()
    return cab


# ── Main webhook ──────────────────────────────────────────────────────────────

@router.post("/vapi")
async def vapi_webhook(
    request: Request,
    background_tasks: BackgroundTasks,
    x_vapi_secret: str = Header(default=""),
):
    body = await request.body()
    try:
        event = json.loads(body.decode("utf-8"))
    except (json.JSONDecodeError, UnicodeDecodeError):
        raise HTTPException(status_code=400, detail="Invalid JSON")

    event_type = event.get("message", {}).get("type", "")
    logger.info(f"Webhook: {event_type}")

    handlers = {
        "call-start":         handle_call_started,
        "end-of-call-report": handle_call_ended,
        "tool-calls":         handle_tool_call,
        "transcript":         handle_transcript,
    }

    handler = handlers.get(event_type)
    if handler:
        if event_type == "tool-calls":
            # Tool calls need synchronous response
            return await handle_tool_call(event)
        background_tasks.add_task(handler, event)

    return {"status": "received"}


# ── Handlers ──────────────────────────────────────────────────────────────────

async def handle_call_started(event: dict):
    db  = get_db()
    try:
        msg            = event.get("message", {})
        call_data      = msg.get("call", {})
        call_id        = call_data.get("id", str(uuid.uuid4()))
        caller_number  = call_data.get("customer", {}).get("number", "Inconnu")
        phone_num_id   = call_data.get("phoneNumberId", "")

        cabinet = get_cabinet_by_phone(phone_num_id, db)
        if not cabinet:
            logger.warning(f"No cabinet found for phone: {phone_num_id}")
            return

        call = Call(
            id             = call_id,
            cabinet_id     = cabinet.id,
            caller_number  = caller_number,
            started_at     = datetime.utcnow(),
            status         = "in_progress",
        )
        db.add(call)
        db.commit()
        logger.info(f"Call started: {call_id} → {cabinet.name}")
    finally:
        db.close()


async def handle_call_ended(event: dict):
    db = get_db()
    try:
        msg       = event.get("message", {})
        call_data = msg.get("call", {})
        call_id   = call_data.get("id", "")

        transcript  = msg.get("transcript", "")
        summary     = msg.get("summary", "")
        duration    = msg.get("durationSeconds", 0)
        analysis    = msg.get("analysis", {})
        structured  = analysis.get("structuredData", {})

        patient_name  = structured.get("patient_name", "")
        patient_phone = structured.get("patient_phone", "")
        action        = structured.get("action", "info")
        appt_dt       = structured.get("appointment_datetime", "")
        appt_type     = structured.get("appointment_type", "standard")

        call = db.query(Call).filter_by(id=call_id).first()
        if call:
            call.ended_at     = datetime.utcnow()
            call.duration_s   = duration
            call.transcript   = transcript
            call.summary      = summary
            call.action       = action
            call.patient_name = patient_name
            call.patient_phone= patient_phone
            call.status       = "completed"
            db.commit()
            cabinet_id = call.cabinet_id
        else:
            # Call started before we tracked it
            phone_num_id = call_data.get("phoneNumberId", "")
            cabinet      = get_cabinet_by_phone(phone_num_id, db)
            cabinet_id   = cabinet.id if cabinet else "cab_001"

        # Book in Google Calendar if appointment was made
        if action == "rdv_pris" and appt_dt and patient_name:
            event_id = await calendar_service.book_appointment(
                cabinet_id       = cabinet_id,
                patient_name     = patient_name,
                patient_phone    = patient_phone,
                datetime_str     = appt_dt,
                consultation_type= appt_type,
            )
            if event_id:
                try:
                    parsed_appt_dt = datetime.fromisoformat(appt_dt)
                except (ValueError, TypeError):
                    parsed_appt_dt = datetime.now()
                appt = Appointment(
                    id                = str(uuid.uuid4()),
                    cabinet_id        = cabinet_id,
                    call_id           = call_id,
                    patient_name      = patient_name,
                    patient_phone     = patient_phone,
                    appointment_dt    = parsed_appt_dt,
                    consultation_type = appt_type,
                    google_event_id   = event_id,
                    status            = "confirmed",
                )
                db.add(appt)
                db.commit()

        # Urgency alert
        if action == "urgence":
            cabinet = db.query(Cabinet).filter_by(id=cabinet_id).first()
            if cabinet:
                await notification_service.send_urgency_alert(
                    doctor_phone = cabinet.phone,
                    patient_name = patient_name,
                    caller_number= call_data.get("customer", {}).get("number", ""),
                    summary      = summary,
                )

        logger.info(f"Call ended: {call_id} | action={action} | {duration}s")
    finally:
        db.close()


async def handle_tool_call(event: dict) -> dict:
    """Execute real-time tool calls during conversation."""
    db = get_db()
    try:
        msg        = event.get("message", {})
        tool_calls = msg.get("toolCalls", [])
        call_data  = msg.get("call", {})
        phone_num_id = call_data.get("phoneNumberId", "")

        cabinet    = get_cabinet_by_phone(phone_num_id, db)
        cabinet_id = cabinet.id if cabinet else "cab_001"
        schedule   = cabinet.schedule if cabinet else None

        results = []
        for tool_call in tool_calls:
            tool_name = tool_call.get("function", {}).get("name", "")
            args_raw  = tool_call.get("function", {}).get("arguments", "{}")
            tool_id   = tool_call.get("id", "")

            try:
                args = json.loads(args_raw) if isinstance(args_raw, str) else args_raw
            except Exception:
                args = {}

            result = await execute_tool(tool_name, args, cabinet_id, schedule)
            results.append({"toolCallId": tool_id, "result": result})

        return {"results": results}
    finally:
        db.close()


async def execute_tool(
    tool_name: str,
    args: dict,
    cabinet_id: str,
    schedule: dict = None,
) -> str:
    logger.info(f"🔧 TOOL CALL: {tool_name} | cabinet={cabinet_id} | args={args}")

    if tool_name == "check_availability":
        slots = await calendar_service.get_available_slots(
            cabinet_id        = cabinet_id,
            date_preference   = args.get("date_preference", ""),
            consultation_type = args.get("consultation_type", "standard"),
            n_slots           = 3,
            cabinet_schedule  = schedule,
        )
        if not slots:
            return "Aucun créneau disponible. Proposez une autre période."
        return f"Créneaux disponibles : {', '.join(slots)}"

    elif tool_name == "book_appointment":
        patient_name  = args.get("patient_name", "")
        patient_phone = args.get("patient_phone", "")
        datetime_str  = args.get("datetime", "")
        consult_type  = args.get("consultation_type", "standard")

        if not patient_name or not datetime_str:
            return "Informations manquantes pour la réservation."

        event_id = await calendar_service.book_appointment(
            cabinet_id        = cabinet_id,
            patient_name      = patient_name,
            patient_phone     = patient_phone,
            datetime_str      = datetime_str,
            consultation_type = consult_type,
        )
        logger.info(f"🔧 book_appointment result: event_id={event_id!r} for {patient_name} @ {datetime_str!r}")
        if event_id:
            # Send SMS confirmation to the patient.
            # NOTE: on a Twilio trial account, SMS can only be delivered
            # to numbers you've explicitly verified in the Twilio console
            # (Verified Caller IDs). Real patient numbers given over the
            # phone during a live beta will fail silently on trial until
            # the account is upgraded to a paid plan.
            db = SessionFactory()
            try:
                cabinet = db.query(Cabinet).filter_by(id=cabinet_id).first()
                cabinet_name    = cabinet.name    if cabinet else "Cabinet médical"
                cabinet_address = cabinet.address if cabinet else ""
            finally:
                db.close()

            if patient_phone:
                await notification_service.send_appointment_confirmation(
                    to_number            = patient_phone,
                    patient_name         = patient_name,
                    appointment_datetime = datetime_str,
                    cabinet_name         = cabinet_name,
                    cabinet_address      = cabinet_address,
                )
            return f"Rendez-vous confirmé pour {patient_name} le {datetime_str}. Noté dans l'agenda du médecin. SMS de confirmation envoyé."
        return "Erreur lors de la réservation. Proposez un autre créneau."

    elif tool_name == "cancel_appointment":
        success = await calendar_service.cancel_appointment(
            cabinet_id       = cabinet_id,
            patient_name     = args.get("patient_name", ""),
            appointment_date = args.get("appointment_date", ""),
        )
        if success:
            return f"Rendez-vous annulé pour {args.get('patient_name', '')}."
        return "Rendez-vous introuvable. Demandez au patient de préciser la date."

    elif tool_name == "get_cabinet_info":
        db = SessionFactory()
        try:
            cabinet = db.query(Cabinet).filter_by(id=cabinet_id).first()
            if not cabinet:
                return "Information non disponible."
            info_type = args.get("info_type", "")
            info_map = {
                "address":    cabinet.address,
                "hours":      f"Lundi-Vendredi 8h-19h, Samedi 9h-13h.",
                "sector":     cabinet.sector,
                "teleconsult":f"{'Oui' if cabinet.teleconsult else 'Non'}, sur demande.",
            }
            return info_map.get(info_type, "Information non disponible.")
        finally:
            db.close()

    return "Action non reconnue."


async def handle_transcript(event: dict):
    msg     = event.get("message", {})
    call_id = msg.get("call", {}).get("id", "")
    role    = msg.get("role", "")
    text    = msg.get("transcript", "")
    logger.debug(f"[{call_id}] {role}: {text[:80]}")