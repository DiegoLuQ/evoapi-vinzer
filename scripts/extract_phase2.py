import os

with open('main.py', 'r', encoding='utf-8') as f:
    lines = f.readlines()

COMMON_STDLIB = """import os
import re
import json
import time
import hmac
import hashlib
import secrets
import base64
import random
import asyncio
from datetime import datetime, timedelta
from typing import Optional, List, Dict, Any
import httpx
"""

COMMON_FASTAPI = """from fastapi import APIRouter, Request, HTTPException, Header, Depends, Response, Query
from fastapi.responses import HTMLResponse, RedirectResponse, JSONResponse
"""

COMMON_PROJECT = """import core.config as cfg
from core.config import (
    BASE_DIR, HOST, PORT, BASE_URL, EVOLUTION_API_URL, EVOLUTION_API_KEY, EVOLUTION_INSTANCE,
    VINZER_API_KEY, VINZER_ADMIN_KEY, VINZER_WEBHOOK_URL, VINZER_GLOBAL_WEBHOOK_URL,
    VINZER_WEBHOOK_SECRET, VINZER_GLOBAL_WEBHOOK_SECRET, VINZER_GLOBAL_WEBHOOK_SECRET_FALLBACK,
    VINZER_SHARED_BACKUP_INSTANCE, SANDBOX_MODE, ALLOW_SANDBOX,
    SHARED_CHANNELS_POOL, GOOGLE_REVIEW_URL, BOT_PHONE, ADMIN_ALERT_EMAIL,
    SMTP_HOST, SMTP_PORT, SMTP_USER, SMTP_PASS, templates, evo_client, shield
)
from schemas.models import *
from core.security import *
from core.templates import *
from database import *
"""

# 1. core/workers.py (lines 212 to 807 -> index 211 to 807)
workers_header = f'''"""
Workers asíncronos, cola de mensajes, webhooks salientes (HMAC) y alertas SMTP.
"""
{COMMON_STDLIB}
{COMMON_PROJECT}
'''
workers_body = ''.join(lines[211:807])
workers_body = workers_body.replace('ACTIVE_SHARED_INSTANCE', 'cfg.ACTIVE_SHARED_INSTANCE')
with open('core/workers.py', 'w', encoding='utf-8') as f:
    f.write(workers_header + workers_body)
print("Created core/workers.py")

WORKERS_IMPORT = """from core.workers import (
    _send_smtp_sync, send_disconnection_email_alert, handle_session_disconnection,
    render_strict_snake_case_template, _dispatch_webhook_with_retries, emit_vinzer_webhook,
    compute_quiet_hours_schedule, _process_v1_sandbox_worker, _process_v1_message_worker,
    _scheduled_queue_poller, _periodic_db_maintenance_worker
)
"""

# 2. routers/webhook.py (lines 808 to 1270 -> index 807 to 1270)
webhook_header = f'''"""
Router Webhook de Evolution API (/api/webhook/evolution).
"""
{COMMON_STDLIB}
{COMMON_FASTAPI}
{COMMON_PROJECT}
{WORKERS_IMPORT}
router = APIRouter(tags=["Evolution Webhook"])

'''
webhook_body = ''.join(lines[807:1270])
webhook_body = webhook_body.replace('@app.', '@router.').replace('ACTIVE_SHARED_INSTANCE', 'cfg.ACTIVE_SHARED_INSTANCE')
with open('routers/webhook.py', 'w', encoding='utf-8') as f:
    f.write(webhook_header + webhook_body)
print("Created routers/webhook.py")

# 3. routers/instances.py (lines 1271 to 1954 -> index 1270 to 1954)
instances_header = f'''"""
Router de Vistas Públicas, Sesiones WhatsApp, Categorías, Etapas y Sandbox CRM.
"""
{COMMON_STDLIB}
{COMMON_FASTAPI}
{COMMON_PROJECT}
{WORKERS_IMPORT}
router = APIRouter(tags=["Instances & Sandbox CRM"])

'''
instances_body = ''.join(lines[1270:1954])
instances_body = instances_body.replace('@app.', '@router.').replace('ACTIVE_SHARED_INSTANCE', 'cfg.ACTIVE_SHARED_INSTANCE')
with open('routers/instances.py', 'w', encoding='utf-8') as f:
    f.write(instances_header + instances_body)
print("Created routers/instances.py")

# 4. routers/v1_gateway.py (lines 1955 to 3411 -> index 1954 to 3411)
v1_header = f'''"""
Router Gateway Empresarial B2B /v1 para Vinzer SaaS.
"""
{COMMON_STDLIB}
{COMMON_FASTAPI}
{COMMON_PROJECT}
{WORKERS_IMPORT}
router = APIRouter(tags=["V1 B2B Gateway"])

'''
v1_body = ''.join(lines[1954:3411])
v1_body = v1_body.replace('@app.', '@router.')
v1_body = v1_body.replace('global ACTIVE_SHARED_INSTANCE', '# dynamic config update')
v1_body = v1_body.replace('ACTIVE_SHARED_INSTANCE', 'cfg.ACTIVE_SHARED_INSTANCE')
with open('routers/v1_gateway.py', 'w', encoding='utf-8') as f:
    f.write(v1_header + v1_body)
print("Created routers/v1_gateway.py")

# 5. routers/ui_dashboard.py (lines 3412 to 4380 -> index 3411 to 4380)
ui_header = f'''"""
Router de Panel UI React (/api/ui/*), Chat Interactivo y Laboratorio Multimedia.
"""
{COMMON_STDLIB}
{COMMON_FASTAPI}
{COMMON_PROJECT}
{WORKERS_IMPORT}
router = APIRouter(tags=["UI Dashboard & Chat"])

'''
ui_body = ''.join(lines[3411:4380])
ui_body = ui_body.replace('@app.', '@router.').replace('ACTIVE_SHARED_INSTANCE', 'cfg.ACTIVE_SHARED_INSTANCE')
with open('routers/ui_dashboard.py', 'w', encoding='utf-8') as f:
    f.write(ui_header + ui_body)
print("Created routers/ui_dashboard.py")

# 6. Slim main.py entrypoint
main_slim = '''"""
EvoAPI Gateway — Punto de Entrada Principal FastAPI.
"""
import os
import asyncio
from fastapi import FastAPI, Request
from fastapi.responses import JSONResponse
from fastapi.staticfiles import StaticFiles

from core.config import HOST, PORT, EVOLUTION_INSTANCE, evo_client
from core.security import verify_access_token
from core.workers import _scheduled_queue_poller, _periodic_db_maintenance_worker
from database import init_db

from routers.auth import router as auth_router
from routers.broadcast import router as broadcast_router, _broadcast_pull_scheduler_worker
from routers.webhook import router as webhook_router
from routers.instances import router as instances_router
from routers.v1_gateway import router as v1_gateway_router
from routers.ui_dashboard import router as ui_dashboard_router

app = FastAPI(title="Evolution API v2 — Sandbox Avanzado con WhatsAppShield & Chat Simulator")

# Montaje de Routers Modulares
app.include_router(auth_router)
app.include_router(broadcast_router)
app.include_router(webhook_router)
app.include_router(instances_router)
app.include_router(v1_gateway_router)
app.include_router(ui_dashboard_router)

# Archivos estáticos y compilado de Frontend React
app.mount("/static", StaticFiles(directory=os.path.join(os.path.dirname(__file__), "static")), name="static")
frontend_dist_assets = os.path.join(os.path.dirname(__file__), "frontend", "dist", "assets")
if os.path.exists(frontend_dist_assets):
    app.mount("/assets", StaticFiles(directory=frontend_dist_assets), name="frontend_assets")


@app.middleware("http")
async def dashboard_auth_middleware(request: Request, call_next):
    """Protege todas las rutas de la interfaz (/api/ui/...) requiriendo token JWT activo."""
    path = request.url.path
    if path.startswith("/api/ui"):
        token = None
        auth_header = request.headers.get("authorization")
        if auth_header and auth_header.lower().startswith("bearer "):
            token = auth_header.split(" ", 1)[1].strip()
        elif "evoapi_token" in request.cookies:
            token = request.cookies.get("evoapi_token")

        if not token or not verify_access_token(token):
            return JSONResponse(
                status_code=401,
                content={"detail": "No autenticado. Por favor inicie sesión."}
            )
    return await call_next(request)


@app.on_event("startup")
async def on_startup():
    init_db()

    async def _bg_reg():
        try:
            gw_url = os.getenv("GATEWAY_INTERNAL_URL", f"http://host.docker.internal:{PORT}")
            webhook_url = f"{gw_url.rstrip('/')}/api/webhook/evolution"
            await asyncio.wait_for(evo_client.set_webhook(EVOLUTION_INSTANCE, webhook_url), timeout=3.0)
            await asyncio.wait_for(evo_client.set_settings(EVOLUTION_INSTANCE), timeout=3.0)
        except Exception as e:
            print("Webhook & Settings auto-register skipped:", e)

    asyncio.create_task(_bg_reg())
    asyncio.create_task(_scheduled_queue_poller())
    asyncio.create_task(_periodic_db_maintenance_worker())
    asyncio.create_task(_broadcast_pull_scheduler_worker())


@app.on_event("shutdown")
async def on_shutdown():
    try:
        await evo_client.aclose()
    except Exception:
        pass


if __name__ == '__main__':
    import uvicorn
    uvicorn.run('main:app', host=HOST, port=PORT, reload=True)
'''

with open('main.py', 'w', encoding='utf-8') as f:
    f.write(main_slim)
print(f"Updated main.py ({len(main_slim.splitlines())} lines)")
