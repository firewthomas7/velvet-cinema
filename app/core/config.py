import os
from pathlib import Path

from dotenv import load_dotenv

BASE_DIR = Path(__file__).resolve().parents[2]

load_dotenv(BASE_DIR / ".env")

APP_NAME = os.getenv("APP_NAME", "Velvet Cinema")
APP_ENV = os.getenv("APP_ENV", "development")
DEBUG = os.getenv("DEBUG", "false").lower() == "true"

BASE_URL = os.getenv("BASE_URL", "http://localhost:8000")

BOT_TOKEN = os.getenv("BOT_TOKEN", "")
BOT_USERNAME = os.getenv("BOT_USERNAME", "")
WEBAPP_URL = os.getenv("WEBAPP_URL", "")
ADMIN_IDS = [
    int(item.strip())
    for item in os.getenv("ADMIN_IDS", "").split(",")
    if item.strip().isdigit()
]

DATABASE_URL = os.getenv(
    "DATABASE_URL",
    "sqlite:///./velvet_cinema.db"
)

DEFAULT_LANGUAGE = os.getenv("DEFAULT_LANGUAGE", "am")
DEFAULT_HOLD_MINUTES = int(
    os.getenv("DEFAULT_HOLD_MINUTES", "30")
)

TIMEZONE = os.getenv("TIMEZONE", "Africa/Addis_Ababa")

TELEGRAM_WEBAPP_SECRET = os.getenv(
    "TELEGRAM_WEBAPP_SECRET", ""
)

S3_ENDPOINT_URL = os.getenv("S3_ENDPOINT_URL", "")
S3_ACCESS_KEY = os.getenv("S3_ACCESS_KEY", "")
S3_SECRET_KEY = os.getenv("S3_SECRET_KEY", "")
S3_BUCKET = os.getenv("S3_BUCKET", "")
S3_REGION = os.getenv("S3_REGION", "")
