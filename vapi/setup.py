#!/usr/bin/env python3
"""
SecretIA — Vapi Setup Script
Run this once to create your assistant and get the assistant ID.

Usage:
  python vapi/setup.py

Requirements:
  pip install httpx python-dotenv
"""

import json
import os
import sys
from datetime import datetime
from pathlib import Path

import httpx
from dotenv import load_dotenv

load_dotenv()

VAPI_API_KEY = os.getenv("VAPI_API_KEY")
BACKEND_URL  = os.getenv("BACKEND_URL", "https://your-backend.com")
WEBHOOK_SECRET = os.getenv("WEBHOOK_SECRET", "change-me")

VAPI_BASE = "https://api.vapi.ai"

HEADERS = {
    "Authorization": f"Bearer {VAPI_API_KEY}",
    "Content-Type": "application/json",
}

# ── Load assistant config ─────────────────────────────────────────────────────

def load_config() -> dict:
    config_path = Path(__file__).parent / "assistant_config.json"
    with open(config_path) as f:
        raw = f.read()

    # Real current date, injected fresh every time this script runs.
    # Without this, the AI has no reliable anchor for "today" and can
    # default to a wrong year when generating datetime strings for
    # book_appointment (observed: booking "demain" using 2025 instead
    # of the actual current year 2026 — the appointment was created
    # successfully in Google Calendar, just 365 days in the past).
    today = datetime.now()
    jours_fr = ["lundi","mardi","mercredi","jeudi","vendredi","samedi","dimanche"]
    mois_fr  = ["","janvier","février","mars","avril","mai","juin",
                "juillet","août","septembre","octobre","novembre","décembre"]
    current_date_str = (
        f"{jours_fr[today.weekday()]} {today.day} {mois_fr[today.month]} {today.year}"
    )

    # Demo cabinet defaults — in production, these come from the database per client
    raw = raw.replace("{{current_date}}", current_date_str)
    raw = raw.replace("{{current_year}}", str(today.year))
    raw = raw.replace("{{cabinet_name}}", "Cabinet du Dr. Martin")
    raw = raw.replace("{{doctor_name}}", "Docteur Martin")
    raw = raw.replace("{{cabinet_address}}", "12 rue de la Paix, 75001 Paris")
    raw = raw.replace("{{cabinet_sector}}", "Secteur 1 (pas de dépassement)")
    raw = raw.replace("{{cabinet_specialty}}", "Médecine générale")
    raw = raw.replace("{{carte_vitale}}", "oui")
    raw = raw.replace("{{teleconsultation}}", "oui, sur demande")
    raw = raw.replace("{{YOUR_BACKEND_URL}}", BACKEND_URL)
    raw = raw.replace("{{WEBHOOK_SECRET}}", WEBHOOK_SECRET)
    raw = raw.replace(
        "{{availability_schedule}}",
        "Lundi–Vendredi 8h00–19h00, Samedi 9h00–13h00. Fermé dimanche et jours fériés."
    )
    return json.loads(raw)


# ── Create assistant ──────────────────────────────────────────────────────────

def create_or_update_assistant(config: dict) -> str:
    existing_id = os.getenv("VAPI_ASSISTANT_ID", "")

    if existing_id:
        print(f"→ Mise à jour de l'assistant existant: {existing_id}...")
        resp = httpx.patch(
            f"{VAPI_BASE}/assistant/{existing_id}",
            headers=HEADERS,
            json=config,
            timeout=30,
        )
        if resp.status_code in (200, 201):
            print(f"✓ Assistant mis à jour: {existing_id}")
            return existing_id
        else:
            print(f"  ⚠ Échec de la mise à jour ({resp.status_code}), création d'un nouveau...")

    return create_assistant(config)


def create_assistant(config: dict) -> str:
    print("→ Création de l'assistant SecretIA sur Vapi...")
    resp = httpx.post(
        f"{VAPI_BASE}/assistant",
        headers=HEADERS,
        json=config,
        timeout=30,
    )
    if resp.status_code not in (200, 201):
        print(f"✗ Erreur Vapi: {resp.status_code}")
        print(resp.text)
        sys.exit(1)

    data = resp.json()
    assistant_id = data["id"]
    print(f"✓ Assistant créé: {assistant_id}")
    return assistant_id


# ── List phone numbers ────────────────────────────────────────────────────────

def list_phone_numbers() -> list:
    resp = httpx.get(f"{VAPI_BASE}/phone-number", headers=HEADERS, timeout=15)
    if resp.status_code == 200:
        return resp.json()
    return []


# ── Buy a French phone number ─────────────────────────────────────────────────

def buy_french_number(assistant_id: str) -> dict:
    print("→ Achat d'un numéro de téléphone français...")
    resp = httpx.post(
        f"{VAPI_BASE}/phone-number/buy",
        headers=HEADERS,
        json={
            "provider": "twilio",
            "countryCode": "FR",
            "numberType": "local",
            "assistantId": assistant_id,
            "name": "SecretIA — Numéro Principal",
        },
        timeout=30,
    )
    if resp.status_code not in (200, 201):
        print(f"  ⚠ Impossible d'acheter un numéro via l'API Vapi.")
        print(f"  → Achetez un numéro français manuellement dans le dashboard Vapi")
        print(f"     et associez-le à l'assistant ID: {assistant_id}")
        return {}

    data = resp.json()
    print(f"✓ Numéro provisonné: {data.get('number', 'N/A')}")
    return data


# ── Save IDs to .env ──────────────────────────────────────────────────────────

def save_to_env(assistant_id: str, phone_number_id: str = ""):
    env_path = Path(__file__).parent.parent / ".env"
    lines = []

    if env_path.exists():
        with open(env_path) as f:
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

    with open(env_path, "w") as f:
        f.writelines(lines)

    print(f"✓ IDs sauvegardés dans .env")


# ── Main ──────────────────────────────────────────────────────────────────────

def main():
    print("\n══════════════════════════════════════")
    print("  SecretIA — Configuration Vapi")
    print("══════════════════════════════════════\n")

    if not VAPI_API_KEY or VAPI_API_KEY == "your_vapi_api_key_here":
        print("✗ VAPI_API_KEY manquant dans .env")
        print("  → Créez un compte sur https://vapi.ai et copiez votre clé API")
        sys.exit(1)

    config = load_config()
    assistant_id = create_or_update_assistant(config)

    print("\n→ Vérification des numéros existants...")
    numbers = list_phone_numbers()
    if numbers:
        print(f"  Numéros existants: {[n.get('number') for n in numbers]}")
        phone_number_id = numbers[0].get("id", "")
    else:
        phone_data = buy_french_number(assistant_id)
        phone_number_id = phone_data.get("id", "")

    save_to_env(assistant_id, phone_number_id)

    print("\n══════════════════════════════════════")
    print("  ✓ Setup terminé !")
    print("══════════════════════════════════════")
    print(f"\n  Assistant ID : {assistant_id}")
    print(f"  Phone ID     : {phone_number_id or 'À configurer manuellement'}")
    print(f"\n  Prochaine étape : démarrer le backend")
    print(f"  → cd backend && uvicorn main:app --reload")
    print()


if __name__ == "__main__":
    main()