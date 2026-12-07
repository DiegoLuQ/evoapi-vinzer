"""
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
from routers.ai_providers import router as ai_providers_router

app = FastAPI(title="Evolution API v2 — Sandbox Avanzado con WhatsAppShield & Chat Simulator")

# Montaje de Routers Modulares
app.include_router(auth_router)
app.include_router(broadcast_router)
app.include_router(webhook_router)
app.include_router(instances_router)
app.include_router(v1_gateway_router)
app.include_router(ui_dashboard_router)
app.include_router(ai_providers_router)

# Archivos estáticos y compilado de Frontend React
app.mount("/static", StaticFiles(directory=os.path.join(os.path.dirname(__file__), "static")), name="static")
frontend_dist_assets = os.path.join(os.path.dirname(__file__), "frontend", "dist", "assets")
if os.path.exists(frontend_dist_assets):
    app.mount("/assets", StaticFiles(directory=frontend_dist_assets), name="frontend_assets")


# Únicas rutas /api que no usan la sesión del panel. El webhook valida su propio token.
PUBLIC_API_PATHS = {"/api/auth/login", "/api/auth/logout", "/api/webhook/evolution"}


@app.middleware("http")
async def dashboard_auth_middleware(request: Request, call_next):
    """Exige token JWT activo en todas las rutas /api, salvo PUBLIC_API_PATHS. Las /v1 usan API Key."""
    path = request.url.path
    if path.startswith("/api/") and path not in PUBLIC_API_PATHS:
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
    response = await call_next(request)
    response.headers.setdefault("X-Frame-Options", "SAMEORIGIN")
    response.headers.setdefault("X-Content-Type-Options", "nosniff")
    response.headers.setdefault("Referrer-Policy", "strict-origin-when-cross-origin")
    return response


@app.on_event("startup")
async def on_startup():
    init_db()

    async def _bg_reg():
        """Worker de autorrecuperación y auto-registro automático de Webhooks para todas las sesiones WhatsApp."""
        while True:
            try:
                # 1. Asegurar webhook y settings en la instancia compartida PRO
                await evo_client.ensure_webhook_and_settings(EVOLUTION_INSTANCE)

                # 2. Asegurar en todas las instancias dedicadas de crematorios (chips ULTRA)
                insts_res = await evo_client.fetch_instances()
                if insts_res.get("success"):
                    for inst in insts_res.get("instances", []):
                        iname = inst.get("name")
                        if iname and iname != EVOLUTION_INSTANCE:
                            await evo_client.ensure_webhook_and_settings(iname)
            except Exception as e:
                print("[AUTO-WEBHOOK] Auto-registro en segundo plano omitido:", e)
            await asyncio.sleep(300)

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
