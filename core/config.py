"""
Configuración centralizada, variables de entorno y singletons compartidos de EvoAPI Gateway.
"""
import os
import asyncio
from typing import Dict
from dotenv import load_dotenv
from fastapi.templating import Jinja2Templates

from env_required import require_env
from evolution_client import EvolutionClient
from shield_service import WhatsAppShieldService

load_dotenv(override=True)

BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))

HOST = os.getenv("HOST", "0.0.0.0")
PORT = int(os.getenv("PORT", 8001))
BASE_URL = os.getenv("BASE_URL", "http://localhost:8001").rstrip("/")
EVOLUTION_API_URL = os.getenv("EVOLUTION_API_URL", "http://localhost:8085")
EVOLUTION_API_KEY = require_env("EVOLUTION_API_KEY")
EVOLUTION_INSTANCE = os.getenv("EVOLUTION_INSTANCE", "vinzer_pro_shared")

OPT_OUT_PEPPER = require_env("OPT_OUT_PEPPER")

VINZER_API_KEY = os.getenv("VINZER_API_KEY", "")
VINZER_ADMIN_KEY = os.getenv("VINZER_ADMIN_KEY", "")
VINZER_WEBHOOK_URL = os.getenv("VINZER_WEBHOOK_URL", "")
VINZER_GLOBAL_WEBHOOK_URL = os.getenv("VINZER_GLOBAL_WEBHOOK_URL", VINZER_WEBHOOK_URL)
VINZER_WEBHOOK_SECRET = os.getenv("VINZER_WEBHOOK_SECRET", "")
VINZER_GLOBAL_WEBHOOK_SECRET = os.getenv("VINZER_GLOBAL_WEBHOOK_SECRET", VINZER_WEBHOOK_SECRET)
VINZER_GLOBAL_WEBHOOK_SECRET_FALLBACK = os.getenv("VINZER_GLOBAL_WEBHOOK_SECRET_FALLBACK", "")
VINZER_SHARED_BACKUP_INSTANCE = os.getenv("VINZER_SHARED_BACKUP_INSTANCE", "vinzer_pro_backup")

SANDBOX_MODE = os.getenv("SANDBOX_MODE", "false").lower() == "true"
ALLOW_SANDBOX = os.getenv("ALLOW_SANDBOX", "true").lower() == "true"
ACTIVE_SHARED_INSTANCE = EVOLUTION_INSTANCE
SHARED_CHANNELS_POOL = {EVOLUTION_INSTANCE, VINZER_SHARED_BACKUP_INSTANCE, "vinzer_pro_shared", "vinzer_pro_backup"}

GOOGLE_REVIEW_URL = os.getenv("GOOGLE_REVIEW_URL", "")
BOT_PHONE = os.getenv("BOT_PHONE", "")
ADMIN_ALERT_EMAIL = os.getenv("ADMIN_ALERT_EMAIL", "")
SMTP_HOST = os.getenv("SMTP_HOST", "")
SMTP_PORT = int(os.getenv("SMTP_PORT", 587)) if os.getenv("SMTP_PORT") else 587
SMTP_USER = os.getenv("SMTP_USER", "")
SMTP_PASS = os.getenv("SMTP_PASS", "")

templates = Jinja2Templates(directory=os.path.join(BASE_DIR, "templates"))
evo_client = EvolutionClient(base_url=EVOLUTION_API_URL, api_key=EVOLUTION_API_KEY)
shield = WhatsAppShieldService(evo_client=evo_client, instance_name=EVOLUTION_INSTANCE)
