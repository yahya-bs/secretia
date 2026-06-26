"""SecretIA — FastAPI Backend"""

import logging
import sys

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles

from config.settings import settings
from models.database import Base, get_engine
from routes import webhooks, cabinets, health, calendar_routes as calendar, auth_routes as auth

# ── Logging ───────────────────────────────────────────────────────────────────
# Without this, every logger.info()/logger.warning()/logger.error() call in
# our own modules (webhooks.py, google_calendar.py, etc.) is silently
# discarded — Python's root logger defaults to WARNING with no handler,
# so only uncaught exceptions or print() statements were ever visible.
# This previously made it look like our diagnostic logging "wasn't firing"
# when in fact it was firing, just swallowed before reaching the terminal.
logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
    datefmt="%H:%M:%S",
    stream=sys.stdout,
)

# Create all DB tables on startup
Base.metadata.create_all(get_engine())

app = FastAPI(
    title="SecretIA API",
    version="1.0.0",
    docs_url="/docs" if settings.APP_ENV == "development" else None,
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(health.router,    tags=["Health"])
app.include_router(auth.router,      prefix="/api/auth",      tags=["Auth"])
app.include_router(webhooks.router,  prefix="/api/webhooks",  tags=["Webhooks"])
app.include_router(cabinets.router,  prefix="/api/cabinets",  tags=["Cabinets"])
app.include_router(calendar.router,  prefix="/api/calendar",  tags=["Calendar"])