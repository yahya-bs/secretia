#!/usr/bin/env python3
"""
SecretIA — Vapi Setup Script
Run this once to create/update your assistant.

Usage:
  python vapi/setup.py
"""

import json
import os
import sys
import pytz
from datetime import datetime
from pathlib import Path
try:
    from zoneinfo import ZoneInfo
except Exception:
    from pytz import timezone as ZoneInfo
import httpx
from dotenv import load_dotenv

load_dotenv()

VAPI_API_KEY    = os.getenv("VAPI_API_KEY")
BACKEND_URL     = os.getenv("BACKEND_URL", "https://your-backend.com")
WEBHOOK_SECRET  = os.getenv("WEBHOOK_SECRET", "change-me")
VAPI_BASE       = "https://api.vapi.ai"

HEADERS = {
    "Authorization": f"Bearer {VAPI_API_KEY}",
    "Content-Type": "application/json",
}


def _get_cabinet_tz_str(cabinet_id: str = "cab_001") -> str:
    """Read the cabinet's timezone from the DB; fall back to Europe/Paris."""
    try:
        backend_path = str(Path(__file__).parent.parent / "backend")
        if backend_path not in sys.path:
            sys.path.insert(0, backend_path)
        from models.database import SessionFactory, Cabinet
        db = SessionFactory()
        try:
            cab = db.query(Cabinet).filter_by(id=cabinet_id).first()
            return (cab.timezone if cab and cab.timezone else None) or "Europe/Paris"
        finally:
            db.close()
    except Exception:
        return "Europe/Paris"


def load_config() -> dict:
    config_path = Path(__file__).parent / "assistant_config.json"

    # CRITICAL: explicit UTF-8 encoding to prevent Windows from
    # mangling French accented characters (e.g. e-acute becomes garbage)
    # which corrupts the system prompt — previously caused wrong year
    # output and garbled French instructions.
    with open(config_path, encoding="utf-8") as f:
        raw = f.read()

    # Real current date in the cabinet's timezone — injected fresh every run.
    # Derived from Cabinet.timezone so the date is correct regardless of
    # whether the developer's machine or VPN is set to another timezone.
    import pytz
    now = datetime.now(pytz.timezone(_get_cabinet_tz_str()))
    jours_fr = ["lundi","mardi","mercredi","jeudi","vendredi","samedi","dimanche"]
    mois_fr  = ["","janvier","fevrier","mars","avril","mai","juin",
                "juillet","aout","septembre","octobre","novembre","decembre"]
    current_date_str = (
        f"{jours_fr[now.weekday()]} {now.day} {mois_fr[now.month]} {now.year}"
    )

    raw = raw.replace("{{current_date}}", current_date_str)
    raw = raw.replace("{{current_year}}", str(now.year))
    raw = raw.replace("{{cabinet_name}}", "Cabinet du Dr. Martin")
    raw = raw.replace("{{doctor_name}}", "Docteur Martin")
    raw = raw.replace("{{cabinet_address}}", "12 rue de la Paix, 75001 Paris")
    raw = raw.replace("{{cabinet_sector}}", "Secteur 1 (pas de depassement)")
    raw = raw.replace("{{cabinet_specialty}}", "Medecine generale")
    raw = raw.replace("{{carte_vitale}}", "oui")
    raw = raw.replace("{{teleconsultation}}", "oui, sur demande")
    raw = raw.replace("{{YOUR_BACKEND_URL}}", BACKEND_URL)
    raw = raw.replace("{{WEBHOOK_SECRET}}", WEBHOOK_SECRET)
    raw = raw.replace(
        "{{availability_schedule}}",
        "Lundi-Vendredi 8h00-19h00, Samedi 9h00-13h00. Ferme dimanche et jours feries."
    )

    config = json.loads(raw)

    # Verify no encoding corruption slipped through
    prompt = config["model"]["systemPrompt"]
    corruption_markers = ["\u00c3\u00a9", "\u00e2\u0080\u0094"]
    if any(marker in prompt for marker in corruption_markers):
            print("WARNING: Encoding corruption detected in system prompt!")
            print("Make sure assistant_config.json is saved as UTF-8 in your editor.")
            sys.exit(1)
    return config


def create_or_update_assistant(config: dict) -> str:
    existing_id = os.getenv("VAPI_ASSISTANT_ID", "")

    if existing_id:
        print(f"-> Mise a jour de l'assistant existant: {existing_id}...")
        resp = httpx.patch(
            f"{VAPI_BASE}/assistant/{existing_id}",
            headers=HEADERS,
            json=config,
            timeout=30,
        )
        if resp.status_code in (200, 201):
            print(f"OK Assistant mis a jour: {existing_id}")
            return existing_id
        else:
            print(f"  Echec de la mise a jour ({resp.status_code}), creation d'un nouveau...")

    return create_assistant(config)


def create_assistant(config: dict) -> str:
    print("-> Creation de l'assistant SecretIA sur Vapi...")
    resp = httpx.post(
        f"{VAPI_BASE}/assistant",
        headers=HEADERS,
        json=config,
        timeout=30,
    )
    if resp.status_code not in (200, 201):
        print(f"Erreur Vapi: {resp.status_code}")
        print(resp.text)
        sys.exit(1)

    data = resp.json()
    assistant_id = data["id"]
    print(f"OK Assistant cree: {assistant_id}")
    return assistant_id


def save_to_env(assistant_id: str, phone_number_id: str = ""):
    env_path = Path(__file__).parent.parent / ".env"
    lines = []

    if env_path.exists():
        with open(env_path, encoding="utf-8") as f:
            lines = f.readlines()

    def update_or_append(key: str, value: str):
        for i, line in enumerate(lines):
            if line.startswith(f"{key}="):
                lines[i] = f"{key}={value}\n"
                return
        lines.append(f"{key}={value}\n")

    update_or_append("VAPI_ASSISTANT_ID", assistant_id)
    if phone_number_id:
        update_or_append("VAPI_PHONE_NUMBER_ID", phone_number_id)

    with open(env_path, "w", encoding="utf-8") as f:
        f.writelines(lines)

    print("OK IDs sauvegardes dans .env")


def main():
    print("\n======================================")
    print("  SecretIA - Configuration Vapi")
    print("======================================\n")

    if not VAPI_API_KEY or VAPI_API_KEY == "your_vapi_api_key_here":
        print("ERREUR: VAPI_API_KEY manquant dans .env")
        sys.exit(1)

    config = load_config()

    now = datetime.now(pytz.timezone(_get_cabinet_tz_str()))
    print(f"  Date injectee ({now.tzname()}): {now.strftime('%d/%m/%Y %H:%M')}")

    assistant_id = create_or_update_assistant(config)

    print("\n-> Verification des numeros existants...")
    numbers = []
    try:
        resp = httpx.get(f"{VAPI_BASE}/phone-number", headers=HEADERS, timeout=15)
        if resp.status_code == 200:
            numbers = resp.json()
            print(f"  Numeros: {[n.get('number') for n in numbers]}")
    except Exception:
        pass

    phone_number_id = numbers[0].get("id", "") if numbers else ""
    save_to_env(assistant_id, phone_number_id)

    print("\n======================================")
    print("  OK Setup termine!")
    print("======================================")
    print(f"\n  Assistant ID : {assistant_id}")
    print()


if __name__ == "__main__":
    main()
