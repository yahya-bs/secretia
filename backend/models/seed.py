"""
SecretIA — Database Seed Script

Creates 2 test cabinets + 2 doctor accounts for local testing.

Usage:
  cd backend
  python models/seed.py

Cabinets created:
  cab_001 → Cabinet Dr. Martin  (your phone number 1)
  cab_002 → Cabinet Dr. Dubois  (your phone number 2)

Doctor logins:
  martin@secretia.test  / password: test1234
  dubois@secretia.test  / password: test1234
"""

import sys
import os
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from passlib.context import CryptContext
from models.database import SessionFactory, Base, get_engine, Cabinet, User

pwd_ctx = CryptContext(schemes=["bcrypt"], deprecated="auto")

def seed():
    engine = get_engine()
    Base.metadata.create_all(engine)
    db = SessionFactory()

    print("🌱 Seeding database...\n")

    # ── Cabinet 1 ─────────────────────────────────────────────────────────────
    if not db.query(Cabinet).filter_by(id="cab_001").first():
        cab1 = Cabinet(
            id                 = "cab_001",
            name               = "Cabinet du Dr. Martin",
            doctor_name        = "Dr. Sophie Martin",
            specialty          = "Médecine générale",
            address            = "12 rue de la Paix, 75001 Paris",
            phone              = "+33700000001",   # ← replace with your real number 1
            vapi_phone_number  = "464f2b34-9b15-4ffa-a926-2e5508a5ff19",               # ← fill after buying Vapi number
            schedule           = {
                "0": {"open": [8, 0],  "close": [19, 0]},
                "1": {"open": [8, 0],  "close": [19, 0]},
                "2": {"open": [8, 0],  "close": [19, 0]},
                "3": {"open": [8, 0],  "close": [19, 0]},
                "4": {"open": [8, 0],  "close": [18, 0]},
                "5": {"open": [9, 0],  "close": [13, 0]},
                "6": None,
            },
            sector             = "Secteur 1",
            teleconsult        = True,
            carte_vitale       = True,
            timezone           = "Europe/Paris",
        )
        db.add(cab1)
        print("✓ Cabinet 1: Cabinet du Dr. Martin (cab_001)")
    else:
        print("· Cabinet 1 already exists")

    # ── Cabinet 2 ─────────────────────────────────────────────────────────────
    if not db.query(Cabinet).filter_by(id="cab_002").first():
        cab2 = Cabinet(
            id                 = "cab_002",
            name               = "Cabinet Dentaire Dubois",
            doctor_name        = "Dr. Marc Dubois",
            specialty          = "Chirurgie dentaire",
            address            = "8 avenue Victor Hugo, 75016 Paris",
            phone              = "+33600000002",   # ← replace with your real number 2
            vapi_phone_number  = "efd1c93f-48b8-442d-ac0b-f2d79a695a7a",
            schedule           = {
                "0": {"open": [9, 0],  "close": [18, 0]},
                "1": {"open": [9, 0],  "close": [18, 0]},
                "2": {"open": [9, 0],  "close": [18, 0]},
                "3": {"open": [9, 0],  "close": [18, 0]},
                "4": {"open": [9, 0],  "close": [17, 0]},
                "5": None,
                "6": None,
            },
            sector             = "Secteur 2",
            teleconsult        = False,
            carte_vitale       = True,
            timezone           = "Europe/Paris",
        )
        db.add(cab2)
        print("✓ Cabinet 2: Cabinet Dentaire Dubois (cab_002)")
    else:
        print("· Cabinet 2 already exists")

    # ── Users ──────────────────────────────────────────────────────────────────
    if not db.query(User).filter_by(email="martin@secretia.test").first():
        user1 = User(
            id              = "user_001",
            cabinet_id      = "cab_001",
            email           = "martin@secretia.test",
            hashed_password = pwd_ctx.hash("test1234"),
            role            = "doctor",
        )
        db.add(user1)
        print("✓ User: martin@secretia.test / test1234")

    if not db.query(User).filter_by(email="dubois@secretia.test").first():
        user2 = User(
            id              = "user_002",
            cabinet_id      = "cab_002",
            email           = "dubois@secretia.test",
            hashed_password = pwd_ctx.hash("test1234"),
            role            = "doctor",
        )
        db.add(user2)
        print("✓ User: dubois@secretia.test / test1234")

    db.commit()
    db.close()

    print("\n✅ Database seeded successfully!")
    print("\nDoctor logins:")
    print("  martin@secretia.test  →  password: test1234  →  cab_001")
    print("  dubois@secretia.test  →  password: test1234  →  cab_002")
    print("\nNext: connect Google Calendar")
    print("  http://localhost:8000/api/calendar/connect?cabinet_id=cab_001")
    print("  http://localhost:8000/api/calendar/connect?cabinet_id=cab_002")


if __name__ == "__main__":
    seed()
