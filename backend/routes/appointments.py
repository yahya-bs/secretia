"""SecretIA — Appointments route"""
from fastapi import APIRouter
from services.appointments import AppointmentService

router = APIRouter()
appt_service = AppointmentService()

@router.get("/available")
async def get_available(date: str = "", type: str = "standard"):
    slots = await appt_service.get_available_slots(date_preference=date, consultation_type=type)
    return {"slots": slots}
