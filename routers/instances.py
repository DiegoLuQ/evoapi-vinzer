"""
Router de Vistas Públicas, Sesiones WhatsApp, Categorías, Etapas y Sandbox CRM.
"""
import os
import shutil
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

from fastapi import APIRouter, Request, HTTPException, Header, Depends, Response, Query
from fastapi.responses import HTMLResponse, RedirectResponse, JSONResponse

import core.config as cfg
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

from core.workers import (
    _send_smtp_sync, send_disconnection_email_alert, handle_session_disconnection,
    render_strict_snake_case_template, _dispatch_webhook_with_retries, emit_vinzer_webhook,
    compute_quiet_hours_schedule, _process_v1_sandbox_worker, _process_v1_message_worker,
    _scheduled_queue_poller, _periodic_db_maintenance_worker
)

router = APIRouter(tags=["Instances & Sandbox CRM"])

# --- Vistas Públicas ---

@router.get("/", response_class=HTMLResponse)
async def dashboard_view(request: Request):
    """Panel de Control Moderno React + TypeScript."""
    dist_index = os.path.join(BASE_DIR, "frontend", "dist", "index.html")
    if os.path.exists(dist_index):
        with open(dist_index, "r", encoding="utf-8") as f:
            return HTMLResponse(content=f.read(), status_code=200)
    return templates.TemplateResponse("index.html", {
        "request": request,
        "base_url": BASE_URL,
        "instance_name": EVOLUTION_INSTANCE,
        "bot_phone": BOT_PHONE,
        "db_provider": "PostgreSQL 16 (saas_crm)" if is_using_postgres() else "SQLite (sandbox.db)"
    })

@router.get("/legacy", response_class=HTMLResponse)
async def legacy_dashboard_view(request: Request):
    """Vista previa del panel tradicional monolítico."""
    return templates.TemplateResponse("index.html", {
        "request": request,
        "base_url": BASE_URL,
        "instance_name": EVOLUTION_INSTANCE,
        "bot_phone": BOT_PHONE,
        "db_provider": "PostgreSQL 16 (saas_crm)" if is_using_postgres() else "SQLite (sandbox.db)"
    })

@router.get("/tracking/{tracking_code}", response_class=HTMLResponse)
async def public_tracking_view(request: Request, tracking_code: str):
    """Página pública de seguimiento con etapas dinámicas del crematorio y botón wa.me."""
    conn = get_db()
    cursor = conn.cursor()
    cursor.execute("SELECT * FROM clients_orders WHERE tracking_code = ?", (tracking_code,))
    order = cursor.fetchone()
    conn.close()

    if not order:
        raise HTTPException(status_code=404, detail="Código de seguimiento no encontrado")

    order_dict = dict(order)
    cat_key = order_dict.get("category_key") or "crematorio"
    t_code = order_dict.get("tenant_code") or "san_roque"
    stages = get_workflow_stages(cat_key, t_code)
    try:
        stages_history = json.loads(order_dict.get("stages_history_json") or "{}")
    except Exception:
        stages_history = {}

    # Compatibilidad con órdenes previas que tenían phase1_at..phase5_at
    for idx, st in enumerate(stages, start=1):
        st_code = st["stage_code"]
        st_id_str = str(st["id"])
        legacy_ts = order_dict.get(f"phase{idx}_at")
        st["completed_at"] = stages_history.get(st_code) or stages_history.get(st_id_str) or legacy_ts
        st["is_reached"] = (st["stage_order"] <= (order_dict.get("current_phase") or 1)) or bool(st["completed_at"])

    bot_number = BOT_PHONE
    optin_text = f"{OPT_IN_REACTIVATION_PHRASE} del seguimiento de mi mascota {order_dict['pet_name']} (Código: {order_dict['tracking_code']})"
    wa_me_optin_url = f"https://wa.me/{bot_number}?text={requests_quote(optin_text)}"

    return templates.TemplateResponse("tracking.html", {
        "request": request,
        "order": order_dict,
        "stages": stages,
        "wa_me_url": wa_me_optin_url
    })

def requests_quote(text: str) -> str:
    import urllib.parse
    return urllib.parse.quote(text)

@router.api_route("/r/{click_token}", methods=["GET", "HEAD"])
async def redirect_review_tracker(request: Request, click_token: str):
    """Rastreador de clics de reseñas en Google con filtro de bots."""
    user_agent = request.headers.get("user-agent", "")
    method = request.method

    bot_signatures = [
        "whatsapp", "facebookexternalhit", "facebot", "twitterbot",
        "googlebot", "bingbot", "slackbot", "telegrambot", "skypeuripreview"
    ]
    is_bot = any(sig in user_agent.lower() for sig in bot_signatures) or method == "HEAD"

    if not is_bot and method == "GET":
        now_str = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
        conn = get_db()
        cursor = conn.cursor()
        cursor.execute("""
            UPDATE message_logs 
            SET clicked_at = ? 
            WHERE click_token = ? AND clicked_at IS NULL
        """, (now_str, click_token))
        conn.commit()
        conn.close()

    return RedirectResponse(url=GOOGLE_REVIEW_URL, status_code=302)

# --- Endpoints API Evolution WhatsApp, Multi-Sesión, Proxy ISP & Shield ---

@router.get("/api/wsp/status")
async def get_wsp_status(instance: Optional[str] = None):
    """Consulta estado de la instancia activa o especificada."""
    target = (instance or EVOLUTION_INSTANCE).strip()
    result = await evo_client.get_connection_state(target)
    return result

@router.get("/api/wsp/connect")
async def connect_wsp(instance: Optional[str] = None):
    """Devuelve QR en base64 para vincular WhatsApp."""
    target = (instance or EVOLUTION_INSTANCE).strip()
    status_resp = await evo_client.get_connection_state(target)
    if status_resp.get("state") == "not_created":
        await evo_client.create_instance(target)
    qr_resp = await evo_client.get_qr_code(target)
    return qr_resp

@router.post("/api/wsp/logout")
async def logout_wsp(instance: Optional[str] = None):
    """Cierra la sesión de WhatsApp."""
    target = (instance or EVOLUTION_INSTANCE).strip()
    return await evo_client.logout_instance(target)

@router.get("/api/instances")
async def list_whatsapp_instances():
    """Lista todas las sesiones de WhatsApp configuradas con su estado, número, Proxy ISP o IP del Servidor y Settings."""
    res = await evo_client.fetch_instances()
    server_host = BASE_URL.replace("http://", "").replace("https://", "").split(":")[0]
    instances = res.get("instances", [])
    active_alerts = get_active_alerts()
    active_alert_instances = {a["instance"] for a in active_alerts}

    for inst in instances:
        inst["server_ip"] = server_host
        inst["is_default"] = (inst["name"] == EVOLUTION_INSTANCE)
        # Si la instancia se detecta en 'close' o 'refused' y no tenía alerta previa activa, registrarla
        if inst["state"] in ["close", "refused"] and inst["name"] not in active_alert_instances:
            await handle_session_disconnection(inst["name"], reason=f"Estado de conexión: {inst['state']}")
        elif inst["state"] == "open" and inst["name"] in active_alert_instances:
            resolve_alerts_for_instance(inst["name"], alert_type="qr_disconnected")

    return {
        "success": res.get("success", False),
        "default_instance": EVOLUTION_INSTANCE,
        "server_ip": server_host,
        "instances": instances,
        "active_alerts": get_active_alerts()
    }

@router.get("/api/alerts/active")
async def get_active_system_alerts_api():
    """Retorna las alertas críticas activas (Escenario 2: Desvinculación de QR)."""
    return {
        "success": True,
        "alerts": get_active_alerts(),
        "admin_email": ADMIN_ALERT_EMAIL
    }

@router.post("/api/alerts/{alert_id}/resolve")
async def resolve_system_alert_api(alert_id: int):
    """Marca una alerta como resuelta manualmente."""
    resolve_alert_by_id(alert_id)
    return {"success": True}

@router.post("/api/test/simulate-disconnect")
async def simulate_disconnect_test(payload: SimulateDisconnectRequest):
    """Prueba interactiva del Escenario 2: simula la desconexión, activa banner y despacha correo."""
    target = (payload.instance_name or EVOLUTION_INSTANCE).strip()
    alert_id = await handle_session_disconnection(target, reason=payload.reason or "Simulación interactiva (Escenario 2: 14 días)")
    return {
        "success": True,
        "alert_id": alert_id,
        "instance": target,
        "admin_email": ADMIN_ALERT_EMAIL,
        "message": f"Alerta activada para '{target}'. Banner y correo emitidos."
    }

@router.post("/api/test/simulate-outage")
async def simulate_protocol_outage_test(payload: SimulateDisconnectRequest):
    """Prueba interactiva del Escenario 1: simula un Apagón de Protocolo Meta (Error 405/515)."""
    target = (payload.instance_name or EVOLUTION_INSTANCE).strip()
    reason = payload.reason or "Error 405: Meta deprecated WhatsApp Web protocol version 2.3000.xxxx"
    alert_id = await handle_session_disconnection(target, reason=reason)
    return {
        "success": True,
        "alert_id": alert_id,
        "instance": target,
        "admin_email": ADMIN_ALERT_EMAIL,
        "message": f"Simulación de Apagón Meta (Error 405) activada para '{target}'. Banner y alerta de actualización emitidos."
    }

@router.get("/api/engine/version-check")
async def check_engine_version(force: bool = False):
    """Consulta la versión actual del motor Evolution API y verifica en GitHub si hay nuevas versiones (Escenario 1)."""
    info = await evo_client.check_github_releases(force_refresh=force)
    # En producción el gateway corre sin acceso a Docker: el motor se actualiza desde el servidor.
    return {**info, "can_self_update": shutil.which("docker") is not None}

@router.post("/api/engine/update")
async def trigger_engine_update():
    """Ejecuta docker compose pull y docker compose up -d para actualizar Evolution API."""
    import subprocess
    if shutil.which("docker") is None:
        raise HTTPException(status_code=409, detail="El motor se actualiza desde el servidor, cambiando su versión en docker-compose.prod.yml.")
    try:
        proc = subprocess.run(
            ["docker", "compose", "pull"],
            capture_output=True, text=True, timeout=180
        )
        proc2 = subprocess.run(
            ["docker", "compose", "up", "-d"],
            capture_output=True, text=True, timeout=90
        )
        new_info = await evo_client.check_github_releases(force_refresh=True)
        return {
            "success": proc2.returncode == 0,
            "engine": new_info,
            "message": "Evolution API actualizado y reiniciado con éxito." if proc2.returncode == 0 else "Error durante la actualización."
        }
    except Exception as ex:
        return {"success": False, "error": str(ex)}

@router.post("/api/instances")
async def create_whatsapp_instance(payload: CreateInstanceRequest):
    """Crea una nueva sesión de WhatsApp aplicando antes del QR sus reglas Anti-Ban y su Proxy ISP (o IP del Servidor)."""
    clean_name = "".join(c for c in payload.instance_name.strip() if c.isalnum() or c in ["_", "-"]).lower()
    if not clean_name:
        raise HTTPException(status_code=400, detail="Nombre de sesión inválido (usa letras, números o guión bajo)")

    # 1. Crear instancia en Evolution API
    create_res = await evo_client.create_instance(
        instance_name=clean_name,
        reject_call=payload.reject_call,
        msg_call=payload.msg_call or ""
    )

    # 2. Aplicar Settings Anti-Detección obligatorios
    settings_payload = {
        "rejectCall": bool(payload.reject_call),
        "msgCall": payload.msg_call or "",
        "groupsIgnore": True,
        "alwaysOnline": False,
        "readMessages": False,
        "readStatus": False,
        "syncFullHistory": False
    }
    await evo_client.set_settings(clean_name, settings_payload)

    # 3. Aplicar Proxy ISP si se activó, o dejar desactivado para usar la IP del Servidor
    if payload.proxy_enabled and payload.proxy_host and payload.proxy_port:
        await evo_client.set_proxy(
            instance_name=clean_name,
            enabled=True,
            host=payload.proxy_host,
            port=payload.proxy_port,
            protocol=payload.proxy_protocol or "http",
            username=payload.proxy_username or "",
            password=payload.proxy_password or ""
        )
    else:
        await evo_client.set_proxy(instance_name=clean_name, enabled=False)

    # 4. Registrar Webhook bidireccional y configuración anti-baneo
    await evo_client.ensure_webhook_and_settings(clean_name)

    return {"success": create_res.get("success", True), "instance_name": clean_name, "data": create_res}

@router.post("/api/instances/{instance_name}/config")
async def update_whatsapp_instance_config(instance_name: str, payload: UpdateInstanceConfigRequest):
    """Actualiza en caliente el Proxy ISP (o IP directa del servidor) y los protocolos de privacidad de una sesión."""
    settings_payload = {
        "rejectCall": bool(payload.reject_call),
        "msgCall": payload.msg_call or "",
        "groupsIgnore": bool(payload.groups_ignore),
        "alwaysOnline": bool(payload.always_online),
        "readMessages": bool(payload.read_messages),
        "readStatus": bool(payload.read_status),
        "syncFullHistory": bool(payload.sync_full_history)
    }
    try:
        set_res = await evo_client.set_settings(instance_name, settings_payload)
    except Exception as e:
        set_res = {"success": False, "error": str(e)}

    proxy_res = await evo_client.set_proxy(
        instance_name=instance_name,
        enabled=payload.proxy_enabled,
        host=payload.proxy_host or "",
        port=payload.proxy_port or "",
        protocol=payload.proxy_protocol or "http",
        username=payload.proxy_username or "",
        password=payload.proxy_password or ""
    )

    # El cambio es exitoso si el proxy se aplicó correctamente
    overall_success = proxy_res.get("success", False)
    return {
        "success": overall_success,
        "settings_result": set_res,
        "proxy_result": proxy_res
    }

@router.get("/api/instances/{instance_name}/connect")
async def connect_specific_instance(instance_name: str):
    """Genera/Obtiene el código QR para vincular una sesión específica."""
    return await evo_client.get_qr_code(instance_name)

@router.post("/api/instances/{instance_name}/logout")
async def logout_specific_instance(instance_name: str):
    """Desconecta el WhatsApp vinculado en una sesión específica."""
    return await evo_client.logout_instance(instance_name)

@router.delete("/api/instances/{instance_name}")
async def delete_specific_instance(instance_name: str):
    """Elimina una sesión de Evolution API."""
    return await evo_client.delete_instance(instance_name)

# --- Endpoints Internos del Panel Sandbox Local (/api/tenants) ---

@router.get("/api/tenants")
async def list_tenants_api(category: Optional[str] = None):
    """Lista local de tenants para el panel sandbox."""
    return {"success": True, "tenants": get_all_tenants(category)}

@router.get("/api/tenants/{tenant_code}")
async def get_single_tenant_api(tenant_code: str):
    """Detalle local de tenant para el panel sandbox."""
    return {"success": True, "tenant": get_tenant(tenant_code)}

@router.post("/api/tenants/{tenant_code}/sync-from-vinzer")
async def sync_tenant_workflow_local(tenant_code: str, payload: SyncVinzerEndpointRequest):
    """Solo recibe JSON directo en el sandbox local (sin llamadas GET salientes para prevenir SSRF)."""
    clean_code = tenant_code.strip().lower()
    if not payload.workflow_json:
        raise HTTPException(status_code=400, detail="Por seguridad (prevención SSRF), solo se acepta workflow_json por empuje directo.")
    synced_tenant = sync_tenant_from_vinzer_json(clean_code, payload.workflow_json, endpoint_url=None)
    return {
        "success": True,
        "message": f"Configuración local actualizada para '{synced_tenant['tenant_name']}'.",
        "tenant": synced_tenant
    }

# --- Endpoints de Categorías Dinámicas (Crematorio Principal), Etapas Personalizables y Opt-Out (STOPNOT) ---

@router.get("/api/categories")
async def list_categories_with_stages():
    """Retorna todas las categorías (Crematorio, Colegio, etc.) con su código dinámico de baja y sus etapas."""
    cats = get_all_categories()
    for c in cats:
        c["stages"] = get_workflow_stages(c["category_key"])
    return {"success": True, "categories": cats}

@router.get("/api/categories/{category_key}")
async def get_single_category_api(category_key: str):
    """Retorna la configuración y etapas dinámicas de una categoría específica (ej: 'crematorio')."""
    cfg = get_category_config(category_key)
    cfg["stages"] = get_workflow_stages(cfg["category_key"])
    return {"success": True, "category": cfg}

@router.put("/api/categories/{category_key}")
async def update_category_config_api(category_key: str, payload: UpdateCategoryConfigRequest):
    """Actualiza en tiempo real el nombre del crematorio, código dinámico de baja (ej: STOPNOT), pie de mensaje y reglas."""
    updated = update_category_config(category_key, payload.dict(exclude_unset=True))
    updated["stages"] = get_workflow_stages(category_key)
    return {"success": True, "category": updated}

@router.post("/api/categories/{category_key}/stages")
async def create_dynamic_stage_api(category_key: str, payload: CreateStageRequest):
    """Agrega una nueva etapa dinámica al flujo del crematorio (tenant) o categoría seleccionada."""
    if not payload.stage_name.strip() or not payload.message_template.strip():
        raise HTTPException(status_code=400, detail="El nombre de la etapa y la plantilla son obligatorios")
    t_code = (payload.tenant_code or "san_roque").strip().lower()
    stage = create_workflow_stage(
        category_key=category_key,
        stage_name=payload.stage_name.strip(),
        stage_description=(payload.stage_description or "").strip(),
        message_template=payload.message_template.strip(),
        stage_code=payload.stage_code,
        stage_order=payload.stage_order,
        is_final=1 if payload.is_final else 0,
        tenant_code=t_code
    )
    return {"success": True, "stage": stage, "stages": get_workflow_stages(category_key, t_code)}

@router.put("/api/stages/{stage_id}")
async def update_dynamic_stage_api(stage_id: int, payload: UpdateStageRequest):
    """Actualiza el nombre, orden, plantilla o marca de finalización de una etapa dinámica."""
    updated = update_workflow_stage(stage_id, payload.dict(exclude_unset=True))
    if not updated:
        raise HTTPException(status_code=404, detail="Etapa no encontrada")
    return {"success": True, "stage": updated, "stages": get_workflow_stages(updated["category_key"], updated.get("tenant_code"))}

@router.delete("/api/stages/{stage_id}")
async def delete_dynamic_stage_api(stage_id: int):
    """Elimina una etapa dinámica del flujo."""
    existing = get_workflow_stage_by_id(stage_id)
    if not existing:
        raise HTTPException(status_code=404, detail="Etapa no encontrada")
    cat_key = existing["category_key"]
    t_code = existing.get("tenant_code")
    delete_workflow_stage(stage_id)
    return {"success": True, "stages": get_workflow_stages(cat_key, t_code)}

@router.post("/api/contacts/{phone}/opt-out")
async def opt_out_contact_api(phone: str, keyword: Optional[str] = None):
    """Da de baja (o simula la baja) para un número de contacto en el sandbox local."""
    cat_cfg = get_category_config("crematorio")
    kw = (keyword or cat_cfg.get("opt_out_keyword") or "BAJA").strip().upper()
    contact = set_contact_opt_out(phone, opted_out=True, keyword_used=kw)
    shield.log_message(
        recipient=sanitize_phone(phone),
        message_type="opt_out",
        spintax_variation=f"Baja de notificaciones activada (Código: '{kw}')",
        delay_applied_ms=0,
        status="opted_out"
    )
    return {"success": True, "contact": contact}

@router.post("/api/contacts/{phone}/opt-in")
async def opt_in_contact_api(phone: str):
    """Reactiva el envío de notificaciones automáticas para un contacto que se había dado de baja."""
    contact = set_contact_opt_out(phone, opted_out=False)
    shield.log_message(
        recipient=sanitize_phone(phone),
        message_type="opt_in",
        spintax_variation="Notificaciones reactivadas para este contacto",
        delay_applied_ms=0,
        status="active"
    )
    return {"success": True, "contact": contact}

# --- Endpoints Clientes & Etapas Dinámicas por Crematorio ---

@router.get("/api/clients")
async def list_clients():
    """Devuelve clientes con estado de orden, etapa dinámica actual, bidireccionalidad y estado de baja (Opt-Out)."""
    conn = get_db()
    cursor = conn.cursor()
    cursor.execute("""
        SELECT o.*,
               COALESCE(c.is_bidirectional, 0) as is_bidirectional,
               c.first_interaction_at,
               COALESCE(c.opted_out, 0) as opted_out,
               c.opted_out_at,
               c.opt_out_keyword_used
        FROM clients_orders o
        LEFT JOIN contacts c ON o.client_phone = c.phone
        ORDER BY o.id DESC
    """)
    rows = cursor.fetchall()
    conn.close()
    return [dict(row) for row in rows]

@router.post("/api/clients")
async def create_client(payload: CreateClientRequest):
    """Crea nuevo cliente/orden asociándolo a su categoría (por defecto 'crematorio') y su primera etapa dinámica."""
    phone = sanitize_phone(payload.client_phone)
    if not phone or len(phone) < 8:
        raise HTTPException(status_code=400, detail="Número de WhatsApp inválido")

    get_or_create_contact(phone, payload.client_name)

    cat_key = (payload.category_key or "crematorio").strip().lower()
    t_code = (payload.tenant_code or "san_roque").strip().lower()
    tenant_obj = get_tenant(t_code)
    cat_cfg = get_category_config(cat_key)
    stages = get_workflow_stages(cat_key, t_code)
    first_stage = stages[0] if stages else {
        "id": 1, "stage_order": 1, "stage_code": "step_reception", "stage_name": "Recepción e Ingreso"
    }
    tenant_name = (payload.tenant_name or tenant_obj.get("tenant_name") or cat_cfg.get("tenant_name") or "Crematorio San Roque").strip()

    tracking_code = secrets.token_hex(4).upper()
    now_str = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    initial_history = json.dumps({
        str(first_stage["id"]): now_str,
        first_stage["stage_code"]: now_str
    })

    conn = get_db()
    cursor = conn.cursor()
    cursor.execute("""
        INSERT INTO clients_orders (
            tracking_code, client_name, client_phone, pet_name,
            current_phase, phase1_at, category_key, tenant_code, tenant_name,
            current_stage_code, current_stage_name, stages_history_json,
            created_at, updated_at
        )
        VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
    """, (
        tracking_code, payload.client_name, phone, payload.pet_name,
        first_stage["stage_order"], now_str, cat_key, t_code, tenant_name,
        first_stage["stage_code"], first_stage["stage_name"], initial_history,
        now_str, now_str
    ))
    order_id = cursor.lastrowid
    conn.commit()
    conn.close()

    optin_text = f"{OPT_IN_REACTIVATION_PHRASE} del seguimiento de mi mascota {payload.pet_name} (Código: {tracking_code})"
    wa_me_url = f"https://wa.me/{BOT_PHONE}?text={requests_quote(optin_text)}"

    return {
        "success": True, 
        "id": order_id, 
        "tracking_code": tracking_code,
        "category_key": cat_key,
        "tenant_code": t_code,
        "tenant_name": tenant_name,
        "wa_me_url": wa_me_url
    }

async def _dispatch_order_stage_notification(
    client_id: int,
    stage: Dict[str, Any],
    body: PhaseTriggerRequest
) -> Dict[str, Any]:
    """Lógica unificada para despachar cualquier etapa dinámica de un crematorio/categoría, validando Opt-Out e inyectando el pie STOPNOT."""
    conn = get_db()
    cursor = conn.cursor()
    cursor.execute("""
        SELECT o.*, COALESCE(c.opted_out, 0) as opted_out, c.opt_out_keyword_used
        FROM clients_orders o
        LEFT JOIN contacts c ON o.client_phone = c.phone
        WHERE o.id = ?
    """, (client_id,))
    order = cursor.fetchone()
    if not order:
        conn.close()
        raise HTTPException(status_code=404, detail="Servicio/Cliente no encontrado")

    order_dict = dict(order)
    cat_key = order_dict.get("category_key") or "crematorio"
    cat_cfg = get_category_config(cat_key)

    # 1. CORTAFUEGOS DE BAJA (OPT-OUT / STOPNOT)
    if order_dict.get("opted_out") == 1:
        conn.close()
        kw = order_dict.get("opt_out_keyword_used") or cat_cfg.get("opt_out_keyword") or "STOPNOT"
        err_msg = (
            f"Envío bloqueado (409 Opt-Out): El cliente envió '{kw}'. "
            f"EvoAPI solo volverá a enviarle mensajes si el cliente envía por WhatsApp: \"{OPT_IN_REACTIVATION_PHRASE}\"."
        )
        shield.log_message(
            order_dict["client_phone"], "blocked_opt_out",
            f"[BLOQUEADO POR BAJA '{kw}'] Etapa: {stage['stage_name']}",
            0, "opted_out", err_msg, client_id
        )
        return {
            "success": False,
            "opted_out": True,
            "status": "opted_out",
            "error": err_msg
        }

    now_str = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    stage_order = int(stage.get("stage_order") or 1)
    is_completed = 1 if stage.get("is_final") else order_dict.get("is_completed", 0)
    tenant_name = (body.tenant_name or order_dict.get("tenant_name") or cat_cfg.get("tenant_name") or "Crematorio Vinzer Pet").strip()

    try:
        history = json.loads(order_dict.get("stages_history_json") or "{}")
    except Exception:
        history = {}
    history[str(stage["id"])] = now_str
    history[stage["stage_code"]] = now_str
    history_json = json.dumps(history)

    # Mantener compatibilidad si stage_order está entre 1 y 5
    legacy_col_sql = f", phase{stage_order}_at = ?" if 1 <= stage_order <= 5 else ""
    params = [
        stage_order, stage["stage_code"], stage["stage_name"],
        tenant_name, history_json, is_completed, now_str
    ]
    if legacy_col_sql:
        params.append(now_str)
    params.append(client_id)

    cursor.execute(f"""
        UPDATE clients_orders
        SET current_phase = ?,
            current_stage_code = ?,
            current_stage_name = ?,
            tenant_name = ?,
            stages_history_json = ?,
            is_completed = ?,
            updated_at = ?
            {legacy_col_sql}
        WHERE id = ?
    """, tuple(params))
    conn.commit()
    conn.close()

    tracking_url = f"{BASE_URL}/tracking/{order_dict['tracking_code']}"
    raw_text = body.custom_message.strip() if body.custom_message else stage["message_template"]

    context = {
        "cliente": order_dict["client_name"],
        "mascota": order_dict["pet_name"],
        "codigo": order_dict["tracking_code"],
        "codigo_orden": order_dict["tracking_code"],
        "tenant_name": tenant_name,
        "etapa": stage["stage_name"],
        "tracking_url": tracking_url
    }

    # Resolver variables (y Spintax solo si está habilitado; en crematorio sale limpio y solemne)
    final_message = shield.resolve_spintax(raw_text, context)
    if tracking_url not in final_message:
        final_message += f"\n\n🔗 Seguimiento en vivo: {tracking_url}"

    # 2. INYECCIÓN AUTOMÁTICA DEL PIE DE PÁGINA CON EL CÓDIGO DINÁMICO (ej: STOPNOT)
    final_message = append_dynamic_opt_out_footer(final_message, cat_cfg)

    is_safe, err = shield.validate_safe_links(final_message)
    if not is_safe:
        shield.log_message(order_dict["client_phone"], "text", final_message, 0, "failed", err, client_id)
        return {"success": False, "error": err}

    delay_ms = 1200 if not cat_cfg.get("enable_spintax") else shield.calculate_text_delay(final_message)
    target_instance = (body.from_instance or EVOLUTION_INSTANCE).strip()

    wsp_state = await evo_client.get_connection_state(target_instance)
    if wsp_state.get("state") != "open":
        err_msg = f"La sesión '{target_instance}' no está vinculada. Escanea el código QR en el panel."
        shield.log_message(order_dict["client_phone"], "text", final_message, delay_ms, "failed", err_msg, client_id)
        return {"success": False, "error": err_msg}

    async with shield.dispatch_guard(target_instance):
        send_res = await evo_client.send_text_message(
            instance_name=target_instance,
            phone=order_dict["client_phone"],
            message=final_message,
            delay_ms=delay_ms
        )

    status = "sent" if send_res.get("success") else "failed"
    err_detail = None if send_res.get("success") else str(send_res.get("error") or send_res.get("data") or "")
    shield.log_message(order_dict["client_phone"], "text", f"[{target_instance} • {stage['stage_name']}] {final_message}", delay_ms, status, err_detail, client_id)

    if send_res.get("success"):
        save_chat_message(order_dict["client_phone"], direction="outgoing", content_text=final_message, media_type="text")

    return {
        "success": send_res.get("success", False),
        "status": status,
        "stage_id": stage["id"],
        "stage_name": stage["stage_name"],
        "delay_ms": delay_ms,
        "message": final_message,
        "opt_out_keyword": cat_cfg.get("opt_out_keyword", "STOPNOT"),
        "from_instance": target_instance
    }

@router.post("/api/clients/{client_id}/stage/{stage_id}")
async def trigger_client_dynamic_stage(client_id: int, stage_id: int, body: PhaseTriggerRequest):
    """Dispara una etapa dinámica por su ID único (permite que cada crematorio tenga N etapas personalizadas)."""
    stage = get_workflow_stage_by_id(stage_id)
    if not stage:
        raise HTTPException(status_code=404, detail="Etapa dinámica no encontrada")
    return await _dispatch_order_stage_notification(client_id, stage, body)

@router.post("/api/clients/{client_id}/phase/{phase_number}")
async def trigger_client_phase(client_id: int, phase_number: int, body: PhaseTriggerRequest):
    """Compatibilidad con disparo por número de orden de etapa o stage_id."""
    if body.stage_id:
        stage = get_workflow_stage_by_id(body.stage_id)
        if stage:
            return await _dispatch_order_stage_notification(client_id, stage, body)

    conn = get_db()
    cursor = conn.cursor()
    cursor.execute("SELECT category_key FROM clients_orders WHERE id = ?", (client_id,))
    row = cursor.fetchone()
    conn.close()
    cat_key = (row["category_key"] if row and row.get("category_key") else "crematorio")
    stages = get_workflow_stages(cat_key)

    matched = next((s for s in stages if s["stage_order"] == phase_number), None)
    if not matched and stages:
        idx = min(max(phase_number - 1, 0), len(stages) - 1)
        matched = stages[idx]
    if not matched:
        raise HTTPException(status_code=400, detail="No hay etapas configuradas para esta categoría")

    return await _dispatch_order_stage_notification(client_id, matched, body)

