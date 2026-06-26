"""
SecretIA — Assign a Vapi phone number to a cabinet

Usage:
  python models/assign_phone.py cab_002 <vapi_phone_number_id>

The <vapi_phone_number_id> is the Vapi-internal ID of the phone number
(not the actual phone number itself) — find it in the Vapi dashboard
under Phone Numbers, or via the Vapi API /phone-number endpoint.
"""

import sys
import os
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from models.database import SessionFactory, Cabinet


def assign_phone(cabinet_id: str, vapi_phone_number_id: str):
    db = SessionFactory()
    try:
        cab = db.query(Cabinet).filter_by(id=cabinet_id).first()
        if not cab:
            print(f"✗ Cabinet '{cabinet_id}' not found.")
            return

        cab.vapi_phone_number = vapi_phone_number_id
        db.commit()
        print(f"✓ {cab.name} ({cabinet_id}) now routes calls from phone number ID: {vapi_phone_number_id}")
    finally:
        db.close()


if __name__ == "__main__":
    if len(sys.argv) != 3:
        print("Usage: python models/assign_phone.py <cabinet_id> <vapi_phone_number_id>")
        sys.exit(1)
    assign_phone(sys.argv[1], sys.argv[2])
