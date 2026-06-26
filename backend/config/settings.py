import os
from dotenv import load_dotenv

load_dotenv()

class Settings:
    APP_ENV: str            = os.getenv("APP_ENV", "development")
    APP_SECRET: str         = os.getenv("APP_SECRET", "dev-secret")
    FRONTEND_URL: str       = os.getenv("FRONTEND_URL", "http://localhost:3000")
    WEBHOOK_SECRET: str     = os.getenv("WEBHOOK_SECRET", "")

    VAPI_API_KEY: str       = os.getenv("VAPI_API_KEY", "")
    VAPI_ASSISTANT_ID: str  = os.getenv("VAPI_ASSISTANT_ID", "")

    ANTHROPIC_API_KEY: str  = os.getenv("ANTHROPIC_API_KEY", "")

    DATABASE_URL: str       = os.getenv("DATABASE_URL", "")

    TWILIO_ACCOUNT_SID: str = os.getenv("TWILIO_ACCOUNT_SID", "")
    TWILIO_AUTH_TOKEN: str  = os.getenv("TWILIO_AUTH_TOKEN", "")
    TWILIO_FROM_NUMBER: str = os.getenv("TWILIO_FROM_NUMBER", "")

settings = Settings()
