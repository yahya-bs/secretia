"""
SecretIA — Database Models (SQLAlchemy)

Tables:
  - cabinets      → one row per doctor/cabinet
  - calls         → every call SecretIA handles
  - appointments  → every booking made during a call
  - users         → doctor login accounts
"""

from datetime import datetime
from sqlalchemy import (
    Column, String, Integer, Float, Boolean,
    DateTime, Text, ForeignKey, JSON, create_engine
)
from sqlalchemy.ext.declarative import declarative_base
from sqlalchemy.orm import relationship, sessionmaker
import os

Base = declarative_base()


class Cabinet(Base):
    __tablename__ = "cabinets"

    id                  = Column(String, primary_key=True)  # "cab_001"
    name                = Column(String, nullable=False)     # "Cabinet Dr. Martin"
    doctor_name         = Column(String, nullable=False)
    specialty           = Column(String, default="Médecine générale")
    address             = Column(String, default="")
    phone               = Column(String, default="")         # Their real phone
    vapi_phone_number   = Column(String, default="")         # Vapi-assigned number
    vapi_assistant_id   = Column(String, default="")
    google_calendar_id  = Column(String, default="primary")
    google_tokens       = Column(JSON, default=None)         # OAuth tokens (encrypted in prod)
    schedule            = Column(JSON, default=None)         # Opening hours
    sector              = Column(String, default="Secteur 1")
    teleconsult         = Column(Boolean, default=False)
    carte_vitale        = Column(Boolean, default=True)
    timezone            = Column(String, default="Europe/Paris")
    active              = Column(Boolean, default=True)
    created_at          = Column(DateTime, default=datetime.utcnow)

    calls               = relationship("Call", back_populates="cabinet")
    appointments        = relationship("Appointment", back_populates="cabinet")
    users               = relationship("User", back_populates="cabinet")


class Call(Base):
    __tablename__ = "calls"

    id              = Column(String, primary_key=True)   # Vapi call ID
    cabinet_id      = Column(String, ForeignKey("cabinets.id"), nullable=False)
    caller_number   = Column(String, default="")
    started_at      = Column(DateTime, default=datetime.utcnow)
    ended_at        = Column(DateTime, nullable=True)
    duration_s      = Column(Integer, default=0)
    transcript      = Column(Text, default="")
    summary         = Column(Text, default="")
    action          = Column(String, default="")         # rdv_pris | rdv_annule | message | urgence | info
    patient_name    = Column(String, default="")
    patient_phone   = Column(String, default="")
    status          = Column(String, default="in_progress")  # in_progress | completed | failed
    recording_url   = Column(String, default="")

    cabinet         = relationship("Cabinet", back_populates="calls")
    appointment     = relationship("Appointment", back_populates="call", uselist=False)


class Appointment(Base):
    __tablename__ = "appointments"

    id                  = Column(String, primary_key=True)
    cabinet_id          = Column(String, ForeignKey("cabinets.id"), nullable=False)
    call_id             = Column(String, ForeignKey("calls.id"), nullable=True)
    patient_name        = Column(String, nullable=False)
    patient_phone       = Column(String, default="")
    appointment_dt      = Column(DateTime, nullable=False)
    consultation_type   = Column(String, default="standard")
    google_event_id     = Column(String, default="")
    status              = Column(String, default="confirmed")  # confirmed | cancelled | completed
    sms_sent            = Column(Boolean, default=False)
    created_at          = Column(DateTime, default=datetime.utcnow)

    cabinet             = relationship("Cabinet", back_populates="appointments")
    call                = relationship("Call", back_populates="appointment")


class User(Base):
    __tablename__ = "users"

    id              = Column(String, primary_key=True)
    cabinet_id      = Column(String, ForeignKey("cabinets.id"), nullable=False)
    email           = Column(String, unique=True, nullable=False)
    hashed_password = Column(String, nullable=False)
    role            = Column(String, default="doctor")   # doctor | secretary | admin
    created_at      = Column(DateTime, default=datetime.utcnow)

    cabinet         = relationship("Cabinet", back_populates="users")


# ── Database setup ────────────────────────────────────────────────────────────

def get_engine():
    db_url = os.getenv("DATABASE_URL", "sqlite:///./secretia.db")
    # SQLite for local dev, PostgreSQL for Railway
    if db_url.startswith("postgresql"):
        return create_engine(db_url)
    return create_engine(db_url, connect_args={"check_same_thread": False})


def get_session_factory():
    engine = get_engine()
    Base.metadata.create_all(engine)
    return sessionmaker(autocommit=False, autoflush=False, bind=engine)


SessionFactory = get_session_factory()


def get_db():
    """FastAPI dependency — yields a DB session."""
    db = SessionFactory()
    try:
        yield db
    finally:
        db.close()
