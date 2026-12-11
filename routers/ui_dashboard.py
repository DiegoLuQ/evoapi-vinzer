"""
Router de Panel UI React (/api/ui/*), Chat Interactivo y Laboratorio Multimedia.
"""
import os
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

router = APIRouter(tags=["UI Dashboard & Chat"])

# Endpoints para la interfaz web (Dashboard UI)
@router.get("/api/ui/clients")
async def ui_list_api_clients():
    return list_api_clients()

@router.get("/api/ui/accounts")
async def ui_list_accounts():
    """Lista todas las cuentas de crematorios conectadas por Vinzer SaaS para el panel visual de EvoAPI."""
    accs = list_accounts()
    deferred_map = count_deferred_messages_by_account()
    safe = []
    for a in accs:
        item = {k: v for k, v in a.items() if k not in ("webhook_secret", "webhook_secret_fallback")}
        item["deferred_count"] = deferred_map.get(a["account_code"], 0)
        safe.append(item)
    return safe


@router.post("/api/ui/accounts/{account_code}/flush-deferred")
async def ui_flush_deferred_messages(account_code: str):
    """Libera y despacha de inmediato todos los mensajes diferidos (en espera nocturna) de una cuenta."""
    acc = get_account(account_code)
    if not acc:
        raise HTTPException(status_code=404, detail="Cuenta no encontrada.")
    released = release_deferred_messages(account_code=account_code)
    for m in released:
        asyncio.create_task(_process_v1_message_worker(m["message_id"], acc, delay_seconds=0))
    return {
        "success": True,
        "released_count": len(released),
        "message_ids": [m["message_id"] for m in released],
        "message": (
            f"Se liberaron y enviaron {len(released)} mensaje(s) pendiente(s) de {acc['tenant_name']}."
            if released else f"{acc['tenant_name']} no tiene mensajes diferidos pendientes."
        )
    }

@router.delete("/api/ui/accounts")
async def ui_clear_accounts():
    """Limpia todas las cuentas de crematorios para pruebas limpias."""
    conn = get_db()
    cursor = conn.cursor()
    cursor.execute("DELETE FROM accounts;")
    cursor.execute("DELETE FROM account_opt_outs;")
    conn.commit()
    conn.close()
    return {"success": True, "message": "Todas las cuentas de crematorios fueron eliminadas."}

@router.delete("/api/ui/accounts/{account_code}")
async def ui_delete_single_account(account_code: str):
    """Elimina una cuenta de crematorio específica."""
    conn = get_db()
    cursor = conn.cursor()
    cursor.execute("DELETE FROM accounts WHERE account_code = ?;", (account_code.strip(),))
    cursor.execute("DELETE FROM account_opt_outs WHERE account_code = ?;", (account_code.strip(),))
    conn.commit()
    conn.close()
    return {"success": True, "message": f"Cuenta '{account_code}' eliminada."}

@router.post("/api/ui/clients", status_code=201)
async def ui_create_api_client(payload: CreateApiClientRequest):
    client = create_api_client(
        name=payload.name,
        category=payload.category or "crematorios",
        webhook_url=payload.webhook_url,
        assigned_channel=payload.assigned_channel or "vinzer_pro_shared",
        assigned_number=payload.assigned_number or os.getenv("BOT_PHONE", "")
    )
    return {"success": True, "client": client}

@router.patch("/api/ui/clients/{client_code}/status")
async def ui_update_api_client_status(client_code: str, payload: UpdateApiClientStatusRequest):
    ok = update_api_client_status(client_code, payload.status)
    if not ok:
        raise HTTPException(status_code=404, detail="Cliente no encontrado.")
    return {"success": True, "client_code": client_code, "status": payload.status}

@router.post("/api/ui/clients/{client_code}/regenerate-keys")
async def ui_regenerate_api_client_keys(client_code: str, payload: RegenerateApiClientKeysRequest):
    updated = regenerate_api_client_keys(
        client_code=client_code,
        regenerate_api=payload.regenerate_api if payload.regenerate_api is not None else True,
        regenerate_admin=payload.regenerate_admin or False,
        regenerate_webhook=payload.regenerate_webhook or False
    )
    if not updated:
        raise HTTPException(status_code=404, detail="Cliente no encontrado.")
    return {"success": True, "client": updated}


@router.put("/api/ui/clients/{client_code}")
async def ui_update_api_client(client_code: str, payload: UpdateApiClientRequest):
    updated = update_api_client(client_code, payload.dict(exclude_unset=True))
    if not updated:
        raise HTTPException(status_code=404, detail="Cliente no encontrado.")
    return {"success": True, "client": updated}


@router.delete("/api/ui/clients/{client_code}")
async def ui_delete_api_client(client_code: str):
    """Elimina definitivamente una plataforma B2B y sus credenciales asociadas."""
    ok = delete_api_client(client_code)
    if not ok:
        raise HTTPException(status_code=404, detail="Plataforma no encontrada.")
    return {"success": True, "message": f"Plataforma '{client_code}' eliminada correctamente."}

@router.put("/v1/system/clients/{client_code}")
async def v1_update_api_client(
    client_code: str,
    payload: UpdateApiClientRequest,
    _auth: bool = Depends(verify_v1_admin_key)
):
    updated = update_api_client(client_code, payload.dict(exclude_unset=True))
    if not updated:
        raise HTTPException(status_code=404, detail="Cliente no encontrado.")
    return {"success": True, "client": updated}


# --- Endpoints de Gestión de Whitelist de Pruebas en Vivo (UI) ---

class AddWhitelistNumberRequest(BaseModel):
    phone: str
    label: Optional[str] = "Número de Prueba"

@router.get("/api/ui/whitelist")
async def ui_get_whitelist():
    """Retorna la lista de números autorizados en tiempo real desde PostgreSQL."""
    return {"success": True, "whitelist": get_whitelist_numbers()}

@router.post("/api/ui/whitelist")
async def ui_add_whitelist(payload: AddWhitelistNumberRequest):
    """Agrega un número autorizado de pruebas a la base de datos."""
    try:
        res = add_whitelist_number(payload.phone, payload.label or "Número de Prueba")
        return {"success": True, "item": res}
    except Exception as e:
        raise HTTPException(status_code=400, detail=str(e))

@router.delete("/api/ui/whitelist/{phone}")
async def ui_remove_whitelist(phone: str):
    """Elimina un número de la whitelist."""
    ok = remove_whitelist_number(phone)
    if not ok:
        raise HTTPException(status_code=404, detail="Número no encontrado en whitelist.")
    return {"success": True, "message": f"Número '{phone}' removido de la whitelist."}

@router.patch("/api/ui/whitelist/{phone}/toggle")
async def ui_toggle_whitelist(phone: str):
    """Pausa o activa un número en la whitelist."""
    res = toggle_whitelist_number(phone)
    if not res:
        raise HTTPException(status_code=404, detail="Número no encontrado en whitelist.")
    return {"success": True, "item": res}

@router.post("/api/ui/reset-sandbox-context")
async def ui_reset_sandbox_context(phone: Optional[str] = Query(default=None)):
    """
    Limpia la memoria de pruebas, cooldowns de auto-reply, opt-outs e historial de chat
    para los números de la Whitelist o para un número específico.
    """
    try:
        res = reset_sandbox_test_context(phone=phone)
        return res
    except Exception as ex:
        logger.error(f"Error reseteando contexto de pruebas: {ex}")
        raise HTTPException(status_code=500, detail=f"Error al resetear contexto de pruebas: {str(ex)}")

@router.post("/api/ui/clients/{client_code}/test-send")
async def ui_test_send_client(client_code: str):
    """Envía un mensaje de prueba desde el canal asignado a la plataforma hacia el número activo en la Whitelist."""
    client = get_api_client_by_code(client_code)
    if not client:
        raise HTTPException(status_code=404, detail="Plataforma B2B no encontrada.")

    channel = (client.get("assigned_channel") or "").strip()
    if not channel:
        raise HTTPException(status_code=400, detail="La plataforma no tiene un canal WhatsApp asignado. Vincula un canal activo primero.")

    # Obtener números activos en la Whitelist
    whitelist = [item for item in get_whitelist_numbers() if item.get("is_active")]
    if not whitelist:
        raise HTTPException(
            status_code=400,
            detail="No hay números activos en la Whitelist de Pruebas. Agrega o activa tu celular en el botón 'Whitelist' de la barra superior."
        )

    target_phone = whitelist[0]["phone"]
    target_label = whitelist[0].get("label") or "Destinatario de Pruebas"

    test_msg = (
        f"✅ *EvoAPI Gateway - Prueba de Enlace Exitosa*\n\n"
        f"• *Plataforma:* {client.get('name')}\n"
        f"• *Canal:* {channel}\n"
        f"• *Línea WhatsApp:* {client.get('assigned_number') or channel}\n"
        f"• *Destino Whitelist:* +{target_phone} ({target_label})\n\n"
        f"El socket de conexión, el proxy y la API Key se encuentran 100% operativos para despachar notificaciones."
    )

    try:
        await evo_client.send_text_message(
            instance_name=channel,
            phone=target_phone,
            message=test_msg,
            delay_ms=0
        )
        save_chat_message(target_phone, direction="outgoing", content_text=f"🧪 [PRUEBA WHITELIST {client.get('name')}] {test_msg}", media_type="text")
        shield.log_message(
            recipient=target_phone,
            message_type="whitelist_test",
            spintax_variation=f"Prueba de enlace para plataforma {client.get('name')} vía {channel}.",
            delay_applied_ms=0,
            status="delivered"
        )
        return {
            "success": True,
            "target_phone": target_phone,
            "target_label": target_label,
            "channel": channel,
            "message": f"Mensaje de prueba enviado con éxito a +{target_phone} ({target_label})."
        }
    except Exception as ex:
        raise HTTPException(status_code=500, detail=f"Error al enviar mensaje por WhatsApp: {str(ex)}")

# --- Asignación de Canal / Chip Dedicado a Crematorio ---

class AssignAccountChannelRequest(BaseModel):
    channel_mode: str  # 'shared_pro' | 'dedicated_ultra'
    channel_name: Optional[str] = None
    fallback_to_shared: Optional[bool] = False
    tenant_phone: Optional[str] = None
    schedule_mode: Optional[str] = "diurnal"  # 'diurnal' | '24_7'
    environment: Optional[str] = None  # 'sandbox' | 'production'

class AccountEnvironmentRequest(BaseModel):
    environment: Optional[str] = None

@router.put("/api/ui/accounts/{account_code}/channel")
async def ui_assign_account_channel(account_code: str, payload: AssignAccountChannelRequest):
    """Asigna o actualiza el modo de canal, horario, entorno y la instancia de un crematorio."""
    eff_phone = payload.tenant_phone
    if payload.channel_mode == "dedicated_ultra" and payload.channel_name:
        try:
            await evo_client.ensure_webhook_and_settings(payload.channel_name)
            insts_res = await evo_client.fetch_instances()
            if insts_res.get("success"):
                match = next((i for i in insts_res.get("instances", []) if i.get("name") == payload.channel_name), None)
                if match and match.get("phone_number"):
                    eff_phone = match["phone_number"]
        except Exception as ex_sync_ph:
            print(f"[ui_assign_account_channel] Warning al auto-extraer teléfono de instancia: {ex_sync_ph}")

    acc = update_account_channel(
        account_code=account_code,
        channel_mode=payload.channel_mode,
        channel_name=payload.channel_name,
        fallback_to_shared=payload.fallback_to_shared or False,
        tenant_phone=eff_phone,
        schedule_mode=payload.schedule_mode or "diurnal",
        environment=payload.environment
    )
    if not acc:
        raise HTTPException(status_code=404, detail="Cuenta de crematorio no encontrada.")
    return {"success": True, "account": acc}

@router.patch("/api/ui/accounts/{account_code}/environment")
async def ui_toggle_account_environment(account_code: str, payload: Optional[AccountEnvironmentRequest] = None):
    """Alterna el entorno de un crematorio entre 'sandbox' (Pruebas) y 'production' (En Vivo)."""
    env_req = payload.environment if payload else None
    res = toggle_account_environment(account_code, env_req)
    if not res:
        raise HTTPException(status_code=404, detail="Cuenta de crematorio no encontrada.")
    return {"success": True, "account": res}

@router.post("/api/ui/accounts/{account_code}/test-send")
async def ui_test_send_account(account_code: str):
    """Envía un mensaje de prueba con la identidad del crematorio hacia el número activo en la Whitelist."""
    acc = get_account(account_code)
    if not acc:
        raise HTTPException(status_code=404, detail="Cuenta de crematorio no encontrada.")

    default_chan = cfg.ACTIVE_SHARED_INSTANCE
    target_channel = (acc.get("channel_name") or default_chan).strip()
    if acc.get("channel_mode") == "shared_pro":
        target_channel = default_chan

    whitelist = [item for item in get_whitelist_numbers() if item.get("is_active")]
    if not whitelist:
        raise HTTPException(
            status_code=400,
            detail="No hay números activos en la Whitelist de Pruebas. Agrega o activa tu celular en el botón 'Whitelist' de la barra superior."
        )

    target_phone = whitelist[0]["phone"]
    target_label = whitelist[0].get("label") or "Destinatario de Pruebas"
    bot_name = acc.get("bot_name") or "Moon"
    is_prod = acc.get("environment") == "production"
    env_label = "🚀 PRODUCCIÓN (En Vivo)" if is_prod else "🧪 MODO PRUEBAS (Sandbox)"

    test_msg = (
        f"🐾 *EvoAPI - Prueba de Flujo para Crematorio*\n\n"
        f"• *Crematorio:* {acc.get('tenant_name')}\n"
        f"• *Bot Asignado:* {bot_name}\n"
        f"• *Canal de Envío:* {target_channel} ({acc.get('channel_mode', 'shared_pro').upper()})\n"
        f"• *Modo de Operación:* {env_label}\n"
        f"• *Destino Whitelist:* +{target_phone} ({target_label})\n\n"
        f"¡Hola! Soy *{bot_name}*, el asistente virtual de {acc.get('tenant_name')}. Este mensaje confirma que el canal, las plantillas y el entorno de este crematorio están funcionando a la perfección."
    )

    try:
        await evo_client.send_text_message(
            instance_name=target_channel,
            phone=target_phone,
            message=test_msg,
            delay_ms=0
        )
        save_chat_message(target_phone, direction="outgoing", content_text=f"🧪 [PRUEBA CREMATORIO {acc.get('tenant_name')}] {test_msg}", media_type="text")
        create_v1_message(
            account_code=acc["account_code"],
            external_ref=acc.get("external_ref") or "",
            order_id=None,
            channel_name=target_channel,
            to_phone=target_phone,
            template_name="test_flow",
            rendered_text=test_msg,
            event_at=None,
            status="delivered",
            channel_used=acc.get("channel_mode", "shared_pro"),
            metadata_json=json.dumps({"test": True, "tenant_name": acc.get("tenant_name")})
        )
        shield.log_message(
            recipient=target_phone,
            message_type="whitelist_test",
            spintax_variation=f"Prueba de crematorio {acc.get('tenant_name')} con bot {bot_name} vía {target_channel}.",
            delay_applied_ms=0,
            status="delivered"
        )
        return {
            "success": True,
            "target_phone": target_phone,
            "target_label": target_label,
            "bot_name": bot_name,
            "channel": target_channel,
            "message": f"Mensaje de prueba enviado con éxito a +{target_phone} ({target_label})."
        }
    except Exception as ex:
        logger.error(f"Error enviando mensaje de prueba para cuenta {account_code}: {ex}")
        raise HTTPException(status_code=500, detail=f"Error al enviar mensaje de prueba: {str(ex)}")

    return {"success": True, "account": acc}


@router.get("/api/ui/workflow-accounts")
async def api_get_workflow_accounts():
    """Retorna Vinzer Base más la lista de crematorios/cuentas registradas."""
    accounts = list_accounts()
    res = [
        {
            "code": "vinzer_base",
            "name": "Vinzer SaaS (Plantilla Base / General)",
            "channel_mode": "shared_pro",
            "is_base": True
        }
    ]
    for acc in accounts:
        res.append({
            "code": acc["account_code"],
            "name": acc["tenant_name"],
            "external_ref": acc["external_ref"],
            "channel_mode": acc.get("channel_mode", "shared_pro"),
            "channel_name": acc.get("channel_name"),
            "tenant_phone": acc.get("tenant_phone"),
            "is_base": False
        })
    return {"success": True, "accounts": res}

@router.get("/api/workflow-stages")
@router.get("/api/ui/workflow-stages")
async def list_workflow_stages_api(
    tenant_code: Optional[str] = "vinzer_base",
    target_code: Optional[str] = None
):
    """Retorna las etapas dinámicas y pie STOPNOT para el crematorio seleccionado o plantilla base."""
    code = (target_code or tenant_code or "vinzer_base").strip()
    data = get_account_workflow(code)
    return {"success": True, **data}

class SaveWorkflowStagesUIRequest(BaseModel):
    account_code: str
    opt_out_keyword: Optional[str] = "STOPNOT"
    opt_out_footer_template: Optional[str] = None
    stages: List[Dict[str, Any]]

@router.put("/api/ui/workflow-stages")
async def api_save_workflow_stages_ui(payload: SaveWorkflowStagesUIRequest):
    """Guarda o actualiza las etapas y regla STOPNOT desde la interfaz web."""
    save_account_workflow_stages(
        account_code=payload.account_code,
        stages=payload.stages,
        opt_out_footer=payload.opt_out_footer_template,
        opt_out_keyword=payload.opt_out_keyword
    )
    return {"success": True, "message": "Etapas y pie STOPNOT actualizados correctamente."}

class SaveSystemMessagesUIRequest(BaseModel):
    account_code: str
    messages: Dict[str, str]

@router.put("/api/ui/workflow-system-messages")
async def api_save_system_messages_ui(payload: SaveSystemMessagesUIRequest):
    """Guarda o actualiza los mensajes automáticos del bot (Bienvenida, Desconocidos, STOPNOT, ALTA)."""
    save_account_system_messages(payload.account_code, payload.messages)
    return {"success": True, "message": "Mensajes automáticos del sistema actualizados correctamente."}

@router.post("/v1/events/{event_id}/retry")
async def v1_retry_event(event_id: str, _auth: bool = Depends(verify_v1_api_key)):
    """Fuerza el reenvío inmediato de un evento fallido hacia el webhook de la cuenta."""
    ev = get_v1_event(event_id)
    if not ev:
        raise HTTPException(status_code=404, detail="Evento no encontrado.")
    acc = get_account(ev["account_code"]) if ev.get("account_code") else None
    default_url = (VINZER_GLOBAL_WEBHOOK_URL or VINZER_WEBHOOK_URL or "").strip()
    default_secret = (VINZER_GLOBAL_WEBHOOK_SECRET or VINZER_WEBHOOK_SECRET or "").strip()
    target_url = ((acc.get("webhook_url") if acc else None) or default_url).strip()
    if not target_url:
        raise HTTPException(status_code=400, detail="No hay webhook_url configurado.")

    secret = ((acc.get("webhook_secret") if acc else None) or default_secret).strip()
    raw_body_str = ev["payload_json"]
    epoch_timestamp = str(int(datetime.now().timestamp()))
    payload_to_sign = f"{epoch_timestamp}.{raw_body_str}".encode("utf-8")
    signature = hmac.new(secret.encode("utf-8"), payload_to_sign, hashlib.sha256).hexdigest()
    headers = {
        "Content-Type": "application/json",
        "X-Evo-Event": ev["event_type"],
        "X-Evo-Event-Id": ev["event_id"],
        "X-Evo-Timestamp": epoch_timestamp,
        "X-Evo-Signature": f"sha256={signature}"
    }
    asyncio.create_task(_dispatch_webhook_with_retries(target_url, raw_body_str.encode("utf-8"), headers, ev["event_type"], ev["event_id"]))
    return {"success": True, "event_id": ev["event_id"], "status": "retrying"}

@router.post("/v1/accounts/{account_code}/opt-outs/{phone}")
async def v1_account_opt_out(
    account_code: str,
    phone: str,
    payload: Optional[V1OptOutRequest] = None,
    _auth: bool = Depends(verify_v1_api_key)
):
    """Registra baja de notificaciones de un teléfono EXCLUSIVAMENTE para el crematorio `account_code`."""
    acc = get_account(account_code)
    if not acc:
        raise HTTPException(status_code=404, detail="Cuenta no encontrada.")
    kw = (payload.keyword if payload and payload.keyword else "BAJA").strip().upper()
    rec = set_account_opt_out(account_code, phone, opted_out=True, keyword_used=kw)
    return {"success": True, "opt_out": rec}

@router.delete("/v1/accounts/{account_code}/opt-outs/{phone}")
async def v1_account_opt_in(
    account_code: str,
    phone: str,
    _auth: bool = Depends(verify_v1_api_key)
):
    """Reactiva notificaciones de un teléfono para el crematorio `account_code`."""
    acc = get_account(account_code)
    if not acc:
        raise HTTPException(status_code=404, detail="Cuenta no encontrada.")
    rec = set_account_opt_out(account_code, phone, opted_out=False)
    return {"success": True, "opt_out": rec}

@router.post("/api/clients/{client_id}/review")
async def trigger_client_review(client_id: int, from_instance: Optional[str] = None):
    """Envía solicitud de reseña con Spintax y enlace rastreado."""
    conn = get_db()
    cursor = conn.cursor()
    cursor.execute("SELECT * FROM clients_orders WHERE id = ?", (client_id,))
    order = cursor.fetchone()
    if not order:
        conn.close()
        raise HTTPException(status_code=404, detail="Cliente no encontrado")

    order_dict = dict(order)
    conn.close()

    click_token = secrets.token_urlsafe(8)
    review_track_url = f"{BASE_URL}/r/{click_token}"

    raw_template = (
        "{Hola|Estimado/a|Buen día} {cliente}! ⭐ {Esperamos que todo haya sido reconfortante|Deseamos que te encuentres bien en este momento}. "
        "{Tu opinión nos ayuda a seguir mejorando|Tu valoración es invaluable para nuestro equipo}. "
        "¿Nos apoyarías con {una breve reseña|un comentario} en Google? Toma 1 minuto:\n"
        f"{review_track_url}\n\n"
        "{Muchas gracias por tu confianza|Gracias por permitirnos acompañarte}. 🐾"
    )

    context = {"cliente": order_dict["client_name"], "mascota": order_dict["pet_name"]}
    final_message = shield.resolve_spintax(raw_template, context)
    delay_ms = shield.calculate_text_delay(final_message)
    target_instance = (from_instance or EVOLUTION_INSTANCE).strip()

    async with shield.dispatch_guard(target_instance):
        send_res = await evo_client.send_text_message(
            instance_name=target_instance,
            phone=order_dict["client_phone"],
            message=final_message,
            delay_ms=delay_ms
        )

    status = "sent" if send_res.get("success") else "failed"
    err_detail = None if send_res.get("success") else str(send_res.get("error") or send_res.get("data") or "")
    shield.log_message(order_dict["client_phone"], "text", f"[{target_instance}] {final_message}", delay_ms, status, err_detail, client_id, click_token)

    if send_res.get("success"):
        save_chat_message(order_dict["client_phone"], direction="outgoing", content_text=final_message, media_type="text")

    return {"success": send_res.get("success", False), "review_url": review_track_url, "delay_ms": delay_ms, "from_instance": target_instance}

# --- Endpoints Laboratorio Multimedia (Multi-Sesión: Origen -> Destino) ---

@router.post("/api/media/audio")
async def send_media_audio(payload: SendMediaRequest):
    """Envía Nota de Voz Nativa (PTT con ondas y micrófono azul) desde la sesión elegida al número destino."""
    phone = sanitize_phone(payload.phone)
    target_instance = (payload.from_instance or EVOLUTION_INSTANCE).strip()
    audio_path = os.path.join(BASE_DIR, "static", "assets", "sample_audio.mp3")
    if not os.path.exists(audio_path):
        raise HTTPException(status_code=404, detail="Archivo de audio no encontrado")

    with open(audio_path, "rb") as f:
        audio_b64 = base64.b64encode(f.read()).decode("utf-8")

    delay_ms = shield.calculate_audio_delay()
    async with shield.dispatch_guard(target_instance):
        send_res = await evo_client.send_whatsapp_audio(target_instance, phone, audio_b64, delay_ms=delay_ms)

    status = "sent" if send_res.get("success") else "failed"
    shield.log_message(phone, "audio", f"[Desde: {target_instance}] Nota de voz grabada PTT", delay_ms, status, str(send_res.get("error", "")))
    if send_res.get("success"):
        save_chat_message(phone, direction="outgoing", content_text=f"[Nota de voz nativa enviada 🎙️ • Desde: {target_instance}]", media_type="audio")
    return {"success": send_res.get("success", False), "delay_ms": delay_ms, "from_instance": target_instance, "to_phone": phone}

@router.post("/api/media/image")
async def send_media_image(payload: SendMediaRequest):
    """Envía Imagen de Homenaje con Caption Spintax desde la sesión elegida al número destino."""
    phone = sanitize_phone(payload.phone)
    target_instance = (payload.from_instance or EVOLUTION_INSTANCE).strip()
    img_path = os.path.join(BASE_DIR, "static", "assets", "sample_memorial.jpg")
    if not os.path.exists(img_path):
        raise HTTPException(status_code=404, detail="Imagen no encontrada")

    with open(img_path, "rb") as f:
        img_b64 = base64.b64encode(f.read()).decode("utf-8")

    caption = payload.caption or "{Homenaje en memoria|Un hermoso recuerdo|Tarjeta conmemorativa} 🕊️"
    final_caption = shield.resolve_spintax(caption)
    delay_ms = shield.calculate_text_delay(final_caption)

    async with shield.dispatch_guard(target_instance):
        send_res = await evo_client.send_media_message(
            target_instance, phone, img_b64, mediatype="image", caption=final_caption, filename="Homenaje.jpg", delay_ms=delay_ms
        )
    status = "sent" if send_res.get("success") else "failed"
    shield.log_message(phone, "image", f"[Desde: {target_instance}] {final_caption}", delay_ms, status, str(send_res.get("error", "")))
    if send_res.get("success"):
        save_chat_message(phone, direction="outgoing", content_text=f"[Imagen enviada 📷 • Desde: {target_instance}]: {final_caption}", media_type="image")
    return {"success": send_res.get("success", False), "caption": final_caption, "from_instance": target_instance, "to_phone": phone}

@router.post("/api/media/video")
async def send_media_video(payload: SendMediaRequest):
    """Envía Video de Cápsula de Despedida con Caption desde la sesión elegida al número destino."""
    phone = sanitize_phone(payload.phone)
    target_instance = (payload.from_instance or EVOLUTION_INSTANCE).strip()
    vid_path = os.path.join(BASE_DIR, "static", "assets", "sample_video.mp4")
    if not os.path.exists(vid_path):
        raise HTTPException(status_code=404, detail="Video no encontrado")

    with open(vid_path, "rb") as f:
        vid_b64 = base64.b64encode(f.read()).decode("utf-8")

    caption = payload.caption or "{Registro de homenaje|Cápsula audiovisual de despedida} ✨"
    final_caption = shield.resolve_spintax(caption)
    delay_ms = shield.calculate_text_delay(final_caption)

    async with shield.dispatch_guard(target_instance):
        send_res = await evo_client.send_media_message(
            target_instance, phone, vid_b64, mediatype="video", caption=final_caption, filename="Capsula.mp4", delay_ms=delay_ms
        )
    status = "sent" if send_res.get("success") else "failed"
    shield.log_message(phone, "video", f"[Desde: {target_instance}] {final_caption}", delay_ms, status, str(send_res.get("error", "")))
    if send_res.get("success"):
        save_chat_message(phone, direction="outgoing", content_text=f"[Video enviado 🎬 • Desde: {target_instance}]: {final_caption}", media_type="video")
    return {"success": send_res.get("success", False), "caption": final_caption, "from_instance": target_instance, "to_phone": phone}

@router.post("/api/media/pdf")
async def send_media_pdf(payload: SendMediaRequest):
    """Envía Certificado de Cremación en formato PDF desde la sesión elegida al número destino."""
    phone = sanitize_phone(payload.phone)
    target_instance = (payload.from_instance or EVOLUTION_INSTANCE).strip()
    pdf_path = os.path.join(BASE_DIR, "static", "assets", "sample_certificado.pdf")
    with open(pdf_path, "rb") as f:
        pdf_b64 = base64.b64encode(f.read()).decode("utf-8")

    caption = payload.caption or "Certificado Oficial de Cremación"
    delay_ms = 2200
    async with shield.dispatch_guard(target_instance):
        send_res = await evo_client.send_media_message(
            target_instance, phone, pdf_b64, mediatype="document", caption=caption, filename="Certificado_Cremacion.pdf", delay_ms=delay_ms
        )
    status = "sent" if send_res.get("success") else "failed"
    shield.log_message(phone, "pdf", f"[Desde: {target_instance}] {caption}", delay_ms, status, str(send_res.get("error", "")))
    if send_res.get("success"):
        save_chat_message(phone, direction="outgoing", content_text=f"[Certificado PDF enviado 📄: Certificado_Cremacion.pdf • Desde: {target_instance}]", media_type="document")
    return {"success": send_res.get("success", False), "from_instance": target_instance, "to_phone": phone}

@router.post("/api/media/contact")
async def send_media_contact(payload: SendMediaRequest):
    """Envía ficha vCard del crematorio para que el cliente lo agende en 1 toque."""
    phone = sanitize_phone(payload.phone)
    target_instance = (payload.from_instance or EVOLUTION_INSTANCE).strip()
    async with shield.dispatch_guard(target_instance):
        send_res = await evo_client.send_contact(
            target_instance, phone, 
            contact_name="Crematorio de Mascotas Oficial", 
            contact_phone=BOT_PHONE, 
            org="SaaS Crematorio"
        )
    status = "sent" if send_res.get("success") else "failed"
    shield.log_message(phone, "contact", f"[Desde: {target_instance}] Ficha vCard para Agendar", 1500, status)
    if send_res.get("success"):
        save_chat_message(phone, direction="outgoing", content_text=f"[Ficha de Contacto vCard enviada 📇 • Desde: {target_instance}]", media_type="contact")
    return {"success": send_res.get("success", False), "from_instance": target_instance, "to_phone": phone}

@router.post("/api/media/poll")
async def send_media_poll(payload: SendMediaRequest):
    """Envía Encuesta Nativa Interactiva."""
    phone = sanitize_phone(payload.phone)
    target_instance = (payload.from_instance or EVOLUTION_INSTANCE).strip()
    options = ["⭐⭐⭐⭐⭐ Excelente acompañamiento", "⭐⭐⭐⭐ Muy buena atención", "⭐⭐⭐ Regular"]
    async with shield.dispatch_guard(target_instance):
        send_res = await evo_client.send_poll(
            target_instance, phone, 
            name=payload.caption or "¿Cómo calificarías el servicio recibido?", 
            values=options, 
            selectable_count=1
        )
    status = "sent" if send_res.get("success") else "failed"
    shield.log_message(phone, "poll", f"[Desde: {target_instance}] Encuesta nativa de satisfacción", 1500, status)
    if send_res.get("success"):
        save_chat_message(phone, direction="outgoing", content_text=f"[Encuesta de satisfacción enviada 📊 • Desde: {target_instance}]", media_type="poll")
    return {"success": send_res.get("success", False), "from_instance": target_instance, "to_phone": phone}

# --- Endpoints Chat Interactivo en Vivo ---

@router.get("/api/chats")
async def list_chats():
    """Lista todas las conversaciones activas con su último mensaje y metadatos."""
    conn = get_db()
    cursor = conn.cursor()
    cursor.execute("""
        SELECT 
            all_phones.phone as phone,
            COALESCE(o.client_name, c.name, 'Contacto') as client_name,
            COALESCE(o.pet_name, 'Mascota') as pet_name,
            COALESCE(o.tracking_code, '') as tracking_code,
            COALESCE(c.is_bidirectional, 0) as is_bidirectional,
            last_m.content_text as last_message,
            last_m.direction as last_direction,
            last_m.created_at as last_message_at,
            COALESCE(last_m.total, 0) as total_messages
        FROM (
            SELECT DISTINCT phone FROM chat_messages
            UNION
            SELECT client_phone as phone FROM clients_orders
        ) all_phones
        LEFT JOIN clients_orders o ON o.id = (
            SELECT MAX(o2.id) FROM clients_orders o2 WHERE o2.client_phone = all_phones.phone
        )
        LEFT JOIN contacts c ON all_phones.phone = c.phone
        LEFT JOIN (
            SELECT m1.phone, m1.content_text, m1.direction, m1.created_at, m2.total
            FROM chat_messages m1
            INNER JOIN (
                SELECT phone, MAX(id) as max_id, COUNT(*) as total
                FROM chat_messages
                GROUP BY phone
            ) m2 ON m1.id = m2.max_id
        ) last_m ON all_phones.phone = last_m.phone
        ORDER BY COALESCE(last_m.created_at, o.created_at) DESC
    """)
    rows = cursor.fetchall()
    conn.close()
    return [dict(r) for r in rows]

@router.get("/api/chat/{phone}")
async def get_chat_messages(phone: str):
    """Obtiene el historial de chat cronológico para un cliente."""
    clean = sanitize_phone(phone)
    history = get_chat_history(clean)
    return history

class ToggleBlockRequest(BaseModel):
    block: Optional[bool] = None

@router.get("/api/ui/accounts/{account_code}/chats")
async def get_account_chats_endpoint(account_code: str):
    """Retorna la lista de clientes/conversaciones asociadas a este crematorio con estado de bloqueo y último mensaje."""
    clean_acc = account_code.strip()
    conn = get_db()
    cursor = conn.cursor()
    cursor.execute("""
        SELECT to_phone, order_id, metadata_json, created_at, rendered_text
        FROM v1_messages
        WHERE account_code = ?
        ORDER BY created_at DESC
        LIMIT 500
    """, (clean_acc,))
    v1_rows = cursor.fetchall()
    
    phones_map = {}
    for r in v1_rows:
        p = sanitize_phone(r["to_phone"])
        if not p:
            continue
        if p not in phones_map:
            meta = {}
            if r.get("metadata_json"):
                try:
                    meta = json.loads(r["metadata_json"]) if isinstance(r["metadata_json"], str) else (r["metadata_json"] or {})
                except Exception:
                    meta = {}
            
            client_name = meta.get("client_name") or meta.get("first_name") or "Familia"
            pet_name = meta.get("pet_name") or ""
            order_id = r.get("order_id") or meta.get("order_id")
            
            phones_map[p] = {
                "phone": p,
                "client_name": client_name,
                "pet_name": pet_name,
                "order_id": order_id,
                "last_message": r.get("rendered_text") or "",
                "last_message_at": r.get("created_at") or "",
                "last_direction": "outgoing",
                "total_messages": 0
            }

    if not phones_map:
        cursor.execute("SELECT DISTINCT phone FROM chat_messages ORDER BY id DESC LIMIT 10")
        for sp in cursor.fetchall():
            p = sanitize_phone(sp["phone"])
            if p and p not in phones_map:
                phones_map[p] = {
                    "phone": p,
                    "client_name": "Contacto",
                    "pet_name": "",
                    "order_id": None,
                    "last_message": "",
                    "last_message_at": "",
                    "last_direction": "incoming",
                    "total_messages": 0
                }

    conversations = []
    for p, conv in phones_map.items():
        cursor.execute("""
            SELECT content_text, direction, created_at 
            FROM chat_messages 
            WHERE phone = ? 
            ORDER BY id DESC LIMIT 1
        """, (p,))
        last_m = cursor.fetchone()
        if last_m:
            conv["last_message"] = last_m["content_text"]
            conv["last_direction"] = last_m["direction"]
            conv["last_message_at"] = str(last_m["created_at"])
            
        cursor.execute("SELECT COUNT(*) as cnt FROM chat_messages WHERE phone = ?", (p,))
        cnt_row = cursor.fetchone()
        conv["total_messages"] = cnt_row["cnt"] if cnt_row else 0
        
        opt = is_contact_opted_out_for_account(clean_acc, p)
        conv["is_blocked"] = bool(opt and opt.get("opted_out") == 1)
        conv["blocked_at"] = opt.get("opted_out_at") if opt else None
        
        conversations.append(conv)
        
    conn.close()
    conversations.sort(key=lambda x: str(x.get("last_message_at") or ""), reverse=True)
    return conversations

@router.get("/api/ui/accounts/{account_code}/chats/{phone}")
async def get_account_chat_history_endpoint(account_code: str, phone: str):
    """Obtiene el historial de conversación completo y el estado de bloqueo de un cliente con este crematorio."""
    clean_acc = account_code.strip()
    clean_phone = sanitize_phone(phone)
    conn = get_db()
    cursor = conn.cursor()
    cursor.execute("""
        SELECT id, phone, direction, content_text, media_type, created_at
        FROM chat_messages
        WHERE phone = ?
        ORDER BY id ASC
    """, (clean_phone,))
    rows = cursor.fetchall()
    conn.close()
    
    opt = is_contact_opted_out_for_account(clean_acc, clean_phone)
    is_blocked = bool(opt and opt.get("opted_out") == 1)
    
    return {
        "account_code": clean_acc,
        "phone": clean_phone,
        "is_blocked": is_blocked,
        "blocked_at": opt.get("opted_out_at") if opt else None,
        "keyword_used": opt.get("keyword_used") if opt else None,
        "messages": [dict(r) for r in rows]
    }

@router.post("/api/ui/accounts/{account_code}/contacts/{phone}/toggle-block")
async def toggle_account_contact_block_endpoint(account_code: str, phone: str, body: Optional[ToggleBlockRequest] = None):
    """Bloquea o desbloquea las notificaciones de un crematorio hacia un cliente."""
    clean_acc = account_code.strip()
    clean_phone = sanitize_phone(phone)
    
    opt = is_contact_opted_out_for_account(clean_acc, clean_phone)
    currently_blocked = bool(opt and opt.get("opted_out") == 1)
    
    target_block = not currently_blocked if (body is None or body.block is None) else body.block
    
    set_account_opt_out(
        account_code=clean_acc,
        phone=clean_phone,
        opted_out=target_block,
        keyword_used="MANUAL_BLOCKED" if target_block else "MANUAL_UNBLOCKED"
    )
    
    conn = get_db()
    cursor = conn.cursor()
    cursor.execute("UPDATE contacts SET opted_out = ? WHERE phone = ?", (1 if target_block else 0, clean_phone))
    conn.commit()
    conn.close()
    
    return {
        "success": True,
        "account_code": clean_acc,
        "phone": clean_phone,
        "is_blocked": target_block,
        "message": f"Número {'bloqueado' if target_block else 'desbloqueado'} con éxito para este crematorio."
    }

@router.post("/api/chat/{phone}/send")
async def send_direct_chat_message(phone: str, body: SendDirectChatRequest):
    """Permite al operador responder al cliente directamente desde el visor de chat.

    Con `account_code` responde desde la línea de ese crematorio y respeta sus bloqueos y su modo pruebas.
    """
    clean = sanitize_phone(phone)
    if not clean:
        raise HTTPException(status_code=400, detail="Teléfono inválido")
    raw_text = body.message.strip()
    if not raw_text:
        raise HTTPException(status_code=400, detail="Mensaje vacío")

    target_instance = (body.from_instance or cfg.ACTIVE_SHARED_INSTANCE).strip()
    if body.account_code:
        acc = get_account(body.account_code)
        if not acc:
            raise HTTPException(status_code=404, detail="Cuenta de crematorio no encontrada.")
        opt = is_contact_opted_out_for_account(acc["account_code"], clean)
        if opt and opt.get("opted_out") == 1:
            raise HTTPException(status_code=409, detail="El número está bloqueado o dado de baja para este crematorio.")
        if (acc.get("environment") or "sandbox").strip().lower() == "sandbox" and not is_phone_whitelisted(clean):
            raise HTTPException(status_code=403, detail="El crematorio está en modo pruebas y el número no está en la Whitelist.")
        if acc.get("channel_mode") == "shared_pro":
            target_instance = cfg.ACTIVE_SHARED_INSTANCE
        else:
            target_instance = (acc.get("channel_name") or cfg.ACTIVE_SHARED_INSTANCE).strip()

    final_message = shield.resolve_spintax(raw_text)
    delay_ms = shield.calculate_text_delay(final_message)

    async with shield.dispatch_guard(target_instance):
        send_res = await evo_client.send_text_message(
            instance_name=target_instance,
            phone=clean,
            message=final_message,
            delay_ms=delay_ms
        )

    status = "sent" if send_res.get("success") else "failed"
    shield.log_message(clean, "direct_chat", f"[Desde: {target_instance}] {final_message}", delay_ms, status)

    if send_res.get("success"):
        save_chat_message(clean, direction="outgoing", content_text=final_message, media_type="text")

    return {"success": send_res.get("success", False), "message": final_message, "delay_ms": delay_ms}

# --- Endpoints Gestión de Grupos ---

@router.get("/api/groups")
async def list_groups():
    """Lista los grupos gestionados en SQLite."""
    conn = get_db()
    cursor = conn.cursor()
    cursor.execute("SELECT * FROM managed_groups ORDER BY id DESC")
    rows = cursor.fetchall()
    conn.close()
    return [dict(row) for row in rows]

@router.post("/api/groups")
async def create_whatsapp_group(payload: CreateGroupRequest):
    """Crea grupo de WhatsApp y almacena su enlace de invitación seguro."""
    res = await evo_client.create_group(
        instance_name=EVOLUTION_INSTANCE,
        subject=payload.subject,
        participants=payload.participants,
        description=payload.description or "Grupo de coordinación"
    )
    if not res.get("success"):
        return JSONResponse(status_code=500, content={"error": "No se pudo crear grupo en WhatsApp", "detail": res})

    data = res.get("data", {})
    group_jid = data.get("id") or data.get("groupJid") or data.get("gid", "")

    invite_url = ""
    if group_jid:
        invite_res = await evo_client.get_group_invite_code(EVOLUTION_INSTANCE, group_jid)
        invite_url = invite_res.get("inviteUrl", "")

    now_str = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    conn = get_db()
    cursor = conn.cursor()
    cursor.execute("""
        INSERT INTO managed_groups (group_jid, subject, description, invite_url, created_at)
        VALUES (?, ?, ?, ?, ?)
    """, (group_jid, payload.subject, payload.description, invite_url, now_str))
    conn.commit()
    conn.close()

    return {"success": True, "group_jid": group_jid, "invite_url": invite_url}

@router.post("/api/groups/alert")
async def send_group_alert(payload: SendGroupAlertRequest):
    """Envía alerta al grupo de WhatsApp."""
    send_res = await evo_client.send_text_message(
        instance_name=EVOLUTION_INSTANCE,
        phone=payload.group_jid,
        message=payload.message,
        delay_ms=1800
    )
    status = "sent" if send_res.get("success") else "failed"
    shield.log_message(payload.group_jid, "group_alert", payload.message, 1800, status)
    return {"success": send_res.get("success", False)}

@router.get("/api/logs")
async def list_logs():
    """Retorna bitácora forense con detalles anti-bloqueo y compatibilidad de campos para UI."""
    conn = get_db()
    cursor = conn.cursor()
    cursor.execute("""
        SELECT l.*, c.name as contact_name, c.is_bidirectional, o.client_name, o.pet_name
        FROM message_logs l
        LEFT JOIN contacts c ON l.recipient = c.phone
        LEFT JOIN clients_orders o ON l.order_id = o.id
        ORDER BY l.id DESC LIMIT 50
    """)
    rows = cursor.fetchall()
    conn.close()

    action_names = {
        "v1_notification": "Aviso de Etapa",
        "subscription_inbound": "Suscripción QR",
        "system_event": "Evento de Sistema",
        "opt_out": "Baja (Opt-Out)",
        "reaction": "Reacción Visual",
        "direct_chat": "Chat Directo",
        "group_alert": "Alerta a Grupo"
    }

    enriched = []
    for r in rows:
        d = dict(r)
        m_type = d.get("message_type") or "notificacion"
        d["action"] = action_names.get(m_type, m_type.replace("_", " ").title())
        d["content"] = d.get("spintax_variation") or ""
        d["delay_ms"] = d.get("delay_applied_ms") if d.get("delay_applied_ms") is not None else 0
        enriched.append(d)

    return enriched

@router.post("/v1/system/prune-logs")
async def v1_system_prune_logs_endpoint(
    retention_days: Optional[int] = Query(default=90, ge=7, le=365),
    _auth: bool = Depends(verify_v1_admin_key)
):
    """
    Endpoint administrativo para purga técnica de logs y eventos antiguos.
    No elimina datos requeridos por la Ley 21.719 (opt-outs y bloqueos legales).
    """
    purged = prune_old_technical_logs(retention_days=retention_days)
    return {
        "success": True,
        "retention_days": retention_days,
        "purged_records": purged,
        "message": f"Purga de base de datos completada (registros > {retention_days} días)."
    }

@router.get("/api/ui/database/backup")
async def ui_download_db_backup():
    """Genera y descarga un volcado SQL de la base de datos para la interfaz administrativa."""
    try:
        sql_dump = generate_db_backup_sql()
        engine_type = "postgres" if is_using_postgres() else "sqlite"
        timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        filename = f"backup_{engine_type}_{timestamp}.sql"
        return Response(
            content=sql_dump,
            media_type="application/sql",
            headers={
                "Content-Disposition": f'attachment; filename="{filename}"'
            }
        )
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Error generando backup de BD: {str(e)}")

@router.get("/v1/system/database/backup")
async def v1_system_download_db_backup(_auth: bool = Depends(verify_v1_admin_key)):
    """Endpoint API administrativo autenticado para descargar volcado SQL de la base de datos."""
    return await ui_download_db_backup()


class FactoryResetRequest(BaseModel):
    confirm_text: str
    wipe_clients: bool = False
    wipe_ai_providers: bool = False
    wipe_whitelist: bool = False


@router.post("/api/ui/system/factory-reset")
async def ui_system_factory_reset(payload: FactoryResetRequest):
    """
    Elimina sesiones de WhatsApp en Evolution API y limpia grupos, cuentas, mensajes y logs
    para empezar desde cero sin borrar el usuario admin ni las plantillas base.
    """
    if (payload.confirm_text or "").strip().upper() != "REINICIAR":
        raise HTTPException(
            status_code=400,
            detail="Debes escribir exactamente 'REINICIAR' para confirmar esta acción.",
        )

    instances_deleted = 0
    inst_errors: List[str] = []
    try:
        inst_res = await evo_client.fetch_instances()
        for inst in inst_res.get("instances", []) if inst_res.get("success") else []:
            name = (inst.get("name") or "").strip()
            if not name:
                continue
            try:
                await evo_client.logout_instance(name)
            except Exception:
                pass
            try:
                del_res = await evo_client.delete_instance(name)
                if del_res.get("success"):
                    instances_deleted += 1
                else:
                    inst_errors.append(f"{name}: {del_res.get('error') or del_res.get('status_code')}")
            except Exception as ex_del:
                inst_errors.append(f"{name}: {ex_del}")
    except Exception as ex_fetch:
        inst_errors.append(f"fetch_instances: {ex_fetch}")

    tables_to_clear = [
        "broadcast_dispatches",
        "broadcast_pull_tasks",
        "broadcast_groups",
        "managed_groups",
        "v1_messages",
        "v1_events",
        "message_logs",
        "chat_messages",
        "clients_orders",
        "completed_orders",
        "inbound_auto_replies",
        "system_alerts",
        "contacts",
        "account_opt_outs",
        "opt_out_suppression",
        "accounts",
        "tenants",
    ]
    if payload.wipe_clients:
        tables_to_clear.append("api_clients")
    if payload.wipe_ai_providers:
        tables_to_clear.append("ai_providers")
    if payload.wipe_whitelist:
        tables_to_clear.append("test_whitelist")

    conn = get_db()
    rows_deleted = 0
    try:
        cursor = conn.cursor()
        for tbl in tables_to_clear:
            try:
                cursor.execute(f"DELETE FROM {tbl}")
                if cursor.rowcount and cursor.rowcount > 0:
                    rows_deleted += cursor.rowcount
            except Exception:
                pass
        try:
            cursor.execute("DELETE FROM workflow_stages WHERE account_code != ?", ("vinzer_base",))
            if cursor.rowcount and cursor.rowcount > 0:
                rows_deleted += cursor.rowcount
        except Exception:
            pass
        conn.commit()
    finally:
        conn.close()

    return {
        "success": True,
        "instances_deleted": instances_deleted,
        "rows_deleted": rows_deleted,
        "instance_errors": inst_errors,
        "message": f"Reinicio completado: {instances_deleted} sesión(es) de WhatsApp y {rows_deleted} registro(s) eliminados.",
    }


@router.get("/api/ui/system/diagnostics")
async def ui_system_diagnostics():
    """
    Ejecuta un chequeo en vivo de Evolution API, sesiones WhatsApp, Plataformas B2B,
    Cuentas/Tenants y Grupos de Broadcast para detectar cualquier desconexión o falta de configuración.
    """
    checks: List[Dict[str, Any]] = []

    # 1. Motor Evolution API & Sesiones WhatsApp
    evo_reachable = False
    instances: List[Dict[str, Any]] = []
    evo_error = ""
    try:
        inst_res = await evo_client.fetch_instances()
        if inst_res.get("success"):
            evo_reachable = True
            instances = inst_res.get("instances", []) or []
        else:
            evo_error = str(inst_res.get("error") or inst_res.get("status_code") or "Sin respuesta")
    except Exception as ex:
        evo_error = str(ex)

    inst_state_map: Dict[str, str] = {}
    open_instances: List[str] = []
    disconnected_instances: List[str] = []
    for inst in instances:
        name = (inst.get("name") or "").strip()
        if not name:
            continue
        state = str(inst.get("connectionStatus") or inst.get("state") or "close").lower()
        inst_state_map[name] = state
        if state == "open":
            open_instances.append(name)
        else:
            disconnected_instances.append(name)

    if not evo_reachable:
        checks.append({
            "id": "evolution_engine",
            "status": "error",
            "title": "Motor Evolution API sin conexión",
            "detail": f"No se pudo conectar con Evolution API ({evo_error}). Verifica que el contenedor Docker 'evolution_api' esté encendido.",
            "target_tab": "sessions",
        })
    elif len(instances) == 0:
        checks.append({
            "id": "whatsapp_sessions",
            "status": "warn",
            "title": "No hay números de WhatsApp conectados",
            "detail": "Crea una conexión en 'Conexiones WhatsApp' y escanea el código QR para empezar a enviar.",
            "target_tab": "sessions",
        })
    elif disconnected_instances:
        checks.append({
            "id": "whatsapp_sessions",
            "status": "warn",
            "title": f"{len(disconnected_instances)} sesión(es) de WhatsApp desconectada(s)",
            "detail": f"Desconectadas: {', '.join(disconnected_instances)}. Escanea el QR nuevamente para restablecer el envío.",
            "target_tab": "sessions",
        })
    else:
        checks.append({
            "id": "whatsapp_sessions",
            "status": "ok",
            "title": f"{len(open_instances)} sesión(es) WhatsApp conectada(s)",
            "detail": f"Activas: {', '.join(open_instances)}.",
            "target_tab": "sessions",
        })

    # 2. Plataformas B2B (api_clients)
    clients = list_api_clients() or []
    active_clients = [c for c in clients if c.get("status") == "active"]
    clients_no_channel = [c["name"] for c in active_clients if not (c.get("assigned_channel") or "").strip()]
    clients_bad_channel = [
        f"{c['name']} ({c['assigned_channel']})"
        for c in active_clients
        if (c.get("assigned_channel") or "").strip()
        and evo_reachable
        and inst_state_map.get((c.get("assigned_channel") or "").strip()) != "open"
    ]
    if not active_clients:
        checks.append({
            "id": "b2b_clients",
            "status": "warn",
            "title": "Sin Plataformas B2B registradas",
            "detail": "Registra al menos una plataforma (Vinzer, Colegio, Clínica) para generar su API Key.",
            "target_tab": "clients",
        })
    elif clients_no_channel:
        checks.append({
            "id": "b2b_clients",
            "status": "warn",
            "title": f"Plataforma(s) sin número WhatsApp asignado",
            "detail": f"Falta vincular canal en: {', '.join(clients_no_channel)}.",
            "target_tab": "clients",
        })
    elif clients_bad_channel:
        checks.append({
            "id": "b2b_clients",
            "status": "error",
            "title": "Plataforma(s) B2B con su número WhatsApp desconectado",
            "detail": f"El canal asignado no está abierto en: {', '.join(clients_bad_channel)}.",
            "target_tab": "sessions",
        })
    else:
        checks.append({
            "id": "b2b_clients",
            "status": "ok",
            "title": f"{len(active_clients)} Plataforma(s) B2B operativa(s)",
            "detail": "Todas tienen un número WhatsApp activo asignado.",
            "target_tab": "clients",
        })

    # 3. Cuentas / Tenants
    accounts = list_accounts() or []
    bad_accounts = []
    for acc in accounts:
        if acc.get("status") != "active":
            continue
        if acc.get("channel_mode") == "dedicated_ultra":
            ch = (acc.get("channel_name") or "").strip()
            if not ch or (evo_reachable and inst_state_map.get(ch) != "open"):
                bad_accounts.append(f"{acc.get('tenant_name')} ({ch or 'sin chip'})")
    if bad_accounts:
        checks.append({
            "id": "tenants",
            "status": "warn",
            "title": f"{len(bad_accounts)} tenant(s) ULTRA con chip desconectado o sin asignar",
            "detail": f"Revisar: {', '.join(bad_accounts)}.",
            "target_tab": "sessions",
        })
    elif accounts:
        checks.append({
            "id": "tenants",
            "status": "ok",
            "title": f"{len(accounts)} cuenta(s) / tenant(s) configurada(s)",
            "detail": "Canales PRO/ULTRA verificados.",
            "target_tab": "clients",
        })

    # 4. Grupos de Broadcast
    groups = list_broadcast_groups() or []
    bad_groups = [
        f"{g.get('subject') or g.get('group_code')} ({g.get('instance_name')})"
        for g in groups
        if evo_reachable and inst_state_map.get((g.get("instance_name") or "").strip()) != "open"
    ]
    if bad_groups:
        checks.append({
            "id": "broadcast_groups",
            "status": "warn",
            "title": f"{len(bad_groups)} grupo(s) con sesión Admin desconectada",
            "detail": f"No podrán publicar hasta reconectar: {', '.join(bad_groups)}.",
            "target_tab": "broadcast",
        })
    elif groups:
        checks.append({
            "id": "broadcast_groups",
            "status": "ok",
            "title": f"{len(groups)} grupo(s) Broadcast listo(s)",
            "detail": "Sus sesiones administradoras están conectadas.",
            "target_tab": "broadcast",
        })

    has_error = any(c["status"] == "error" for c in checks)
    has_warn = any(c["status"] == "warn" for c in checks)
    overall = "error" if has_error else ("warn" if has_warn else "ok")

    return {
        "success": True,
        "overall": overall,
        "evo_reachable": evo_reachable,
        "open_instances": open_instances,
        "disconnected_instances": disconnected_instances,
        "instance_states": inst_state_map,
        "checks": checks,
    }


