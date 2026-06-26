"""SecretIA — Cabinets API (DB-backed, multi-cabinet)"""
from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session
from sqlalchemy import desc

from models.database import get_db, Cabinet, Call, Appointment
from services.auth_service import get_current_user

router = APIRouter()

@router.get("/me")
async def get_my_cabinet(user=Depends(get_current_user), db: Session = Depends(get_db)):
    cab = db.query(Cabinet).filter_by(id=user.cabinet_id).first()
    if not cab:
        raise HTTPException(status_code=404, detail="Cabinet introuvable")
    return {
        "id": cab.id, "name": cab.name, "doctor_name": cab.doctor_name,
        "specialty": cab.specialty, "address": cab.address,
        "schedule": cab.schedule, "sector": cab.sector,
        "teleconsult": cab.teleconsult, "carte_vitale": cab.carte_vitale,
        "calendar_connected": cab.google_tokens is not None,
    }

@router.get("/me/stats")
async def get_my_stats(user=Depends(get_current_user), db: Session = Depends(get_db)):
    cab_id = user.cabinet_id
    calls  = db.query(Call).filter_by(cabinet_id=cab_id).all()
    completed = [c for c in calls if c.status == "completed"]
    appts  = db.query(Appointment).filter_by(cabinet_id=cab_id).all()
    return {
        "total_calls":    len(calls),
        "calls_handled":  len(completed),
        "rdv_pris":       sum(1 for c in completed if c.action == "rdv_pris"),
        "rdv_annules":    sum(1 for c in completed if c.action == "rdv_annule"),
        "urgences":       sum(1 for c in completed if c.action == "urgence"),
        "avg_duration_s": (
            sum(c.duration_s or 0 for c in completed) // len(completed)
            if completed else 0
        ),
        "appointments_total":     len(appts),
        "appointments_confirmed": sum(1 for a in appts if a.status == "confirmed"),
    }

@router.get("/me/calls")
async def get_my_calls(
    limit: int = 50,
    user=Depends(get_current_user),
    db: Session = Depends(get_db),
):
    calls = (
        db.query(Call)
        .filter_by(cabinet_id=user.cabinet_id)
        .order_by(desc(Call.started_at))
        .limit(limit)
        .all()
    )
    return [
        {
            "id": c.id, "caller_number": c.caller_number,
            "started_at": c.started_at.isoformat() if c.started_at else None,
            "ended_at":   c.ended_at.isoformat()   if c.ended_at   else None,
            "duration_s": c.duration_s, "action": c.action,
            "patient_name": c.patient_name, "summary": c.summary,
            "status": c.status,
        }
        for c in calls
    ]

@router.get("/me/calls/{call_id}")
async def get_call_detail(
    call_id: str,
    user=Depends(get_current_user),
    db: Session = Depends(get_db),
):
    call = db.query(Call).filter_by(id=call_id, cabinet_id=user.cabinet_id).first()
    if not call:
        raise HTTPException(status_code=404, detail="Appel introuvable")
    return {
        "id": call.id, "caller_number": call.caller_number,
        "started_at": call.started_at.isoformat() if call.started_at else None,
        "ended_at":   call.ended_at.isoformat()   if call.ended_at   else None,
        "duration_s": call.duration_s, "action": call.action,
        "patient_name": call.patient_name, "patient_phone": call.patient_phone,
        "summary": call.summary, "transcript": call.transcript,
        "status": call.status, "recording_url": call.recording_url,
    }

@router.get("/me/appointments")
async def get_my_appointments(
    user=Depends(get_current_user),
    db: Session = Depends(get_db),
):
    appts = (
        db.query(Appointment)
        .filter_by(cabinet_id=user.cabinet_id)
        .order_by(desc(Appointment.appointment_dt))
        .limit(100)
        .all()
    )
    return [
        {
            "id": a.id, "patient_name": a.patient_name,
            "patient_phone": a.patient_phone,
            "appointment_dt": a.appointment_dt.isoformat() if a.appointment_dt else None,
            "consultation_type": a.consultation_type,
            "status": a.status, "sms_sent": a.sms_sent,
        }
        for a in appts
    ]
