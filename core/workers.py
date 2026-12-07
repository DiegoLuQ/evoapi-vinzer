"""
Workers asíncronos, cola de mensajes, webhooks salientes (HMAC) y alertas SMTP.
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
from core.security import _get_order_lock
from core.templates import *
from core.templates import _resolve_tz
from database import *

# --- Funciones de Alerta de Desvinculación de QR (Escenario 2) ---

def _send_smtp_sync(host, port, user, password, msg, recipient):
    import smtplib
    with smtplib.SMTP(host, port, timeout=10) as server:
        server.starttls()
        server.login(user, password)
        server.sendmail(user, recipient, msg.as_string())

async def send_disconnection_email_alert(instance_name: str, reason: str, recipient: str):
    """Envía un correo de alerta formal al dueño cuando WhatsApp se desconecta (Escenario 2)."""
    subject = f"⚠️ [ALERTA WHATSAPP] Desvinculación de QR en sesión '{instance_name}'"
    timestamp = datetime.now().strftime("%Y-%m-%d %H:%M:%S")

    html_content = f"""
    <div style="font-family: Arial, sans-serif; background-color: #0f172a; color: #f8fafc; padding: 24px; border-radius: 12px; max-width: 600px; margin: auto; border: 1px solid #334155;">
        <h2 style="color: #f59e0b; margin-top: 0;">⚠️ Alerta de Sistema: Tu WhatsApp se ha desconectado</h2>
        <p style="font-size: 14px; color: #94a3b8;">
            Se ha detectado la desconexión de la sesión <strong>{instance_name}</strong> a las {timestamp}.
        </p>
        <div style="background-color: #1e293b; border-left: 4px solid #f59e0b; padding: 14px; margin: 16px 0; border-radius: 6px;">
            <p style="margin: 0; font-size: 13px; color: #cbd5e1;"><strong>Causa técnica:</strong> {reason}</p>
            <p style="margin: 8px 0 0 0; font-size: 12px; color: #94a3b8;">
                <strong>Protocolo de Cuidado (Escenario 2):</strong> WhatsApp Web desvincula dispositivos si el teléfono físico pasa más de 14 días sin conectarse a internet o si la app de WhatsApp se actualizó.
            </p>
        </div>
        <p style="font-size: 13px; color: #e2e8f0;">
            <strong>Consecuencia:</strong> Los mensajes automáticos del crematorio se han pausado preventivamente.
        </p>
        <p style="font-size: 13px; color: #e2e8f0;">
            <strong>Solución requerida:</strong> Abre el panel de control y vuelve a escanear el código QR con el celular madre.
        </p>
        <div style="margin-top: 24px; text-align: center;">
            <a href="{BASE_URL}" style="background-color: #10b981; color: white; padding: 12px 24px; text-decoration: none; border-radius: 8px; font-weight: bold; font-size: 14px; display: inline-block;">
                📲 Abrir Panel y Escanear QR Ahora
            </a>
        </div>
    </div>
    """

    if SMTP_HOST and SMTP_USER and SMTP_PASS:
        try:
            from email.mime.multipart import MIMEMultipart
            from email.mime.text import MIMEText

            msg = MIMEMultipart("alternative")
            msg["Subject"] = subject
            msg["From"] = SMTP_USER
            msg["To"] = recipient
            msg.attach(MIMEText(html_content, "html"))

            loop = asyncio.get_event_loop()
            await loop.run_in_executor(None, lambda: _send_smtp_sync(SMTP_HOST, SMTP_PORT, SMTP_USER, SMTP_PASS, msg, recipient))
            print(f"[ALERTA EMAIL SMTP] Correo enviado exitosamente a {recipient} para sesión {instance_name}")
        except Exception as e:
            print(f"[ALERTA EMAIL SMTP ERROR] Fallo al enviar vía SMTP: {e}")
    else:
        print(f"📧 [ALERTA DE EMAIL AUDITADA] Destinatario: {recipient} | Asunto: {subject} | Instancia: {instance_name} | (Registrado en base de datos)")

async def handle_session_disconnection(instance_name: str, reason: str = ""):
    """Procesa el evento de desvinculación o apagón: guarda en DB, audita en bitácora y envía correo."""
    is_protocol_outage = any(code in str(reason) for code in ["405", "515", "outage", "deprecated"])

    if is_protocol_outage:
        alert_type = "protocol_outage"
        alert_title = f"🚨 APAGÓN DE PROTOCOLO META (Escenario 1): Error detectado en [{instance_name}]"
        alert_msg = (
            f"La sesión '{instance_name}' fue rechazada por Meta ({reason}). "
            f"Meta ha depreciado la versión de WhatsApp Web simulada. "
            f"Solución requerida: Actualiza la imagen Docker ejecutando 'docker compose pull && docker compose up -d'."
        )
        forensic_tag = "[ESCENARIO 1: APAGÓN DE PROTOCOLO]"
    else:
        alert_type = "qr_disconnected"
        alert_title = f"⚠️ Tu WhatsApp se desconectó, vuelve a escanear el QR [{instance_name}]"
        alert_msg = (
            f"La sesión '{instance_name}' se cerró ({reason}). "
            f"Posible caducidad de 14 días o actualización en el celular físico. Vuelve a escanear el QR."
        )
        forensic_tag = "[ESCENARIO 2: DESVINCULACIÓN QR]"

    admin_email = ADMIN_ALERT_EMAIL

    # 1. Registrar alerta en base de datos
    alert_id = create_system_alert(
        instance=instance_name,
        alert_type=alert_type,
        severity="critical",
        title=alert_title,
        message=alert_msg,
        email_sent=1,
        recipient_email=admin_email
    )

    # 2. Registrar en la bitácora forense de WhatsAppShield
    shield.log_message(
        recipient="ADMIN",
        message_type="system_alert",
        spintax_variation=f"{forensic_tag} en {instance_name} ({reason}). Correo emitido a {admin_email}",
        delay_applied_ms=0,
        status="alert_dispatched"
    )

    # 3. Disparar correo de alerta
    await send_disconnection_email_alert(instance_name, f"{forensic_tag} {reason}", admin_email)
    return alert_id

def render_strict_snake_case_template(template_text: str, variables: Dict[str, Any]) -> str:
    """
    Renderiza exclusivamente variables en sintaxis única `{snake_case}`.
    Si existe una variable desconocida o sin valor provisto, lanza HTTP 400
    en lugar de enviar texto literal roto a la familia.
    """
    placeholders = re.findall(r"\{([^{}]+)\}", template_text)
    unknown = []
    invalid_syntax = []

    for ph in placeholders:
        if not re.match(r"^[a-z][a-z0-9_]*$", ph):
            invalid_syntax.append(ph)
        elif ph not in variables or variables[ph] is None or str(variables[ph]).strip() == "":
            unknown.append(ph)

    if invalid_syntax:
        raise HTTPException(
            status_code=400,
            detail={
                "error": "invalid_variable_syntax",
                "message": "Solo se admite sintaxis {snake_case} en variables.",
                "invalid_variables": sorted(set(invalid_syntax))
            }
        )

    if unknown:
        raise HTTPException(
            status_code=400,
            detail={
                "error": "missing_or_unknown_variables",
                "message": "La plantilla contiene variables desconocidas o vacías.",
                "missing_variables": sorted(set(unknown))
            }
        )

    rendered = template_text
    for ph in set(placeholders):
        rendered = rendered.replace(f"{{{ph}}}", str(variables[ph]).strip())
    return rendered.strip()

async def _dispatch_webhook_with_retries(
    target_url: str,
    raw_body_bytes: bytes,
    headers: Dict[str, str],
    event_type: str,
    event_id: str
):
    # Esquema de reintentos hasta 24 h: inmediato, 30s, 2m, 10m, 1h, 6h, 24h
    delays = [0, 30, 120, 600, 3600, 21600, 86400]
    last_err = ""
    for attempt, delay in enumerate(delays, 1):
        if delay > 0:
            await asyncio.sleep(delay)
        try:
            async with httpx.AsyncClient(timeout=10.0) as client:
                resp = await client.post(target_url, content=raw_body_bytes, headers=headers)
                if resp.status_code < 400:
                    update_v1_event_status(event_id, "delivered", attempt)
                    return
                last_err = f"HTTP {resp.status_code}"
                # Error 4xx (salvo 429 Too Many Requests): error permanente de firma/payload, no reintentar
                if 400 <= resp.status_code < 500 and resp.status_code != 429:
                    update_v1_event_status(event_id, "failed_permanent", attempt, last_err)
                    print(f"[VINZER WEBHOOK PERMANENT FAIL] {event_type} ({event_id}) -> {target_url} respondió {last_err}")
                    return
                update_v1_event_status(event_id, "retrying", attempt, last_err)
                print(f"[VINZER WEBHOOK WARN] {event_type} ({event_id}) [Intento {attempt}/{len(delays)}] -> {target_url} respondió {last_err}")
        except Exception as ex:
            last_err = str(ex)
            update_v1_event_status(event_id, "retrying", attempt, last_err)
            print(f"[VINZER WEBHOOK ERROR] {event_type} ({event_id}) [Intento {attempt}/{len(delays)}] -> {target_url}: {ex}")

    update_v1_event_status(event_id, "failed", len(delays), last_err)

async def emit_vinzer_webhook(
    event_type: str,
    data: Dict[str, Any],
    account: Optional[Dict[str, Any]] = None
):
    """
    Dispara un webhook saliente hacia Vinzer firmado con HMAC-SHA256 (V2.9.1):
    - Envelope canónico: `event_id`, `event_type`, `occurred_at` (ISO-8601 sin ms), `account_code` y `data`.
    - Opción A de firma (Epoch en segundos): `X-Evo-Timestamp` = segundos Unix,
      `X-Evo-Signature` = `sha256=` + HMAC_SHA256(secret, f"{X-Evo-Timestamp}.{raw_body}").
    - Por defecto despacha a la URL y secreto global de plataforma (`VINZER_GLOBAL_WEBHOOK_URL` / `VINZER_GLOBAL_WEBHOOK_SECRET`),
      permitiendo override por cuenta si se configuró específicamente.
    """
    event_id = f"evt_{secrets.token_hex(8)}"
    occurred_at = now_santiago_iso()
    acc_code = (account.get("account_code") if account else None) or data.get("account_code")

    envelope = {
        "event_id": event_id,
        "event_type": event_type,
        "event": event_type,
        "occurred_at": occurred_at,
        "timestamp": occurred_at,
        "account_code": acc_code,
        "data": data
    }
    raw_body_str = json.dumps(envelope, ensure_ascii=False, separators=(",", ":"))
    raw_body_bytes = raw_body_str.encode("utf-8")

    create_v1_event(event_id, event_type, acc_code, raw_body_str)

    target_url = ""
    secret = ""
    secret_fb = ""

    # 1. Prioridad Máxima: Si la cuenta específica tiene webhook_url y webhook_secret propio en BD
    if account and account.get("webhook_url"):
        target_url = str(account.get("webhook_url")).strip()
        if account.get("webhook_secret"):
            secret = str(account.get("webhook_secret")).strip()
        if account.get("webhook_secret_fallback"):
            secret_fb = str(account.get("webhook_secret_fallback")).strip()

    # 2. SSOT (Base de Datos): Obtener URL y secreto oficial de la plataforma B2B activa (api_clients)
    if not target_url or not secret:
        try:
            active_clients = list_api_clients()
            active_cli = next((c for c in active_clients if c.get("status") == "active"), None)
            if active_cli:
                if not target_url and active_cli.get("webhook_url"):
                    target_url = active_cli["webhook_url"].strip()
                if not secret and active_cli.get("webhook_secret"):
                    secret = active_cli["webhook_secret"].strip()
                if not secret_fb and active_cli.get("webhook_secret_fallback"):
                    secret_fb = active_cli["webhook_secret_fallback"].strip()
        except Exception:
            pass

    # 3. Fallback auxiliar a .env únicamente si la BD no tuviera configuración
    if not target_url:
        target_url = (VINZER_GLOBAL_WEBHOOK_URL or VINZER_WEBHOOK_URL or "").strip()
    if not secret:
        secret = (VINZER_GLOBAL_WEBHOOK_SECRET or VINZER_WEBHOOK_SECRET or "").strip()
    if not secret_fb:
        secret_fb = (VINZER_GLOBAL_WEBHOOK_SECRET_FALLBACK or "").strip()

    if not target_url:
        return

    epoch_timestamp = str(int(datetime.now().timestamp()))
    payload_to_sign = f"{epoch_timestamp}.{raw_body_str}".encode("utf-8")
    signature = hmac.new(secret.encode("utf-8"), payload_to_sign, hashlib.sha256).hexdigest()

    headers = {
        "Content-Type": "application/json",
        "X-Evo-Event": event_type,
        "X-Evo-Event-Id": event_id,
        "X-Evo-Timestamp": epoch_timestamp,
        "X-Evo-Signature": f"sha256={signature}"
    }
    if secret_fb:
        sig_fb = hmac.new(secret_fb.encode("utf-8"), payload_to_sign, hashlib.sha256).hexdigest()
        headers["X-Evo-Signature-Fallback"] = f"sha256={sig_fb}"

    asyncio.create_task(_dispatch_webhook_with_retries(target_url, raw_body_bytes, headers, event_type, event_id))

def compute_quiet_hours_schedule(account: Dict[str, Any], tz_override: Optional[str] = None) -> Optional[str]:
    """
    Evalúa si la hora actual en `timezone` (por defecto America/Santiago) está fuera del horario permitido (08:30 a 21:30).
    Incluye un jitter estocástico suave (0 a 180s) para evitar ráfagas exactas en el segundo 08:30:00.
    """
    from datetime import timedelta
    start_str, end_str = "08:30", "21:30"
    qh_raw = account.get("quiet_hours_json")
    if qh_raw:
        try:
            qh = json.loads(qh_raw) if isinstance(qh_raw, str) else qh_raw
            if qh.get("disabled") is True or qh.get("mode") == "24_7":
                return None
            start_str = qh.get("start", "08:30")
            end_str = qh.get("end", "21:30")
        except Exception:
            pass

    tz = _resolve_tz(tz_override)
    sh, sm = [int(x) for x in start_str.split(":")]
    eh, em = [int(x) for x in end_str.split(":")]

    now_dt = datetime.now(tz)
    start_dt = now_dt.replace(hour=sh, minute=sm, second=0, microsecond=0)
    end_dt = now_dt.replace(hour=eh, minute=em, second=0, microsecond=0)

    if start_dt <= now_dt <= end_dt:
        return None
    base_dt = start_dt if now_dt < start_dt else (start_dt + timedelta(days=1))
    # Jitter estocástico real (0 a 180 segundos) para distribuir ráfagas de las 08:30 y prevenir bloqueos
    import random
    base_dt = base_dt + timedelta(seconds=random.randint(0, 180))
    return base_dt.replace(microsecond=0).isoformat()

async def _process_v1_sandbox_worker(message_id: str, account: Dict[str, Any], delay_seconds: float = 0):
    """Worker de simulación Sandbox: no envía WhatsApp reales y emite eventos sent -> delivered -> read (o failed)."""
    if delay_seconds > 0:
        await asyncio.sleep(delay_seconds)

    msg = get_v1_message(message_id)
    if not msg or msg.get("status") in ("sent", "delivered", "read", "superseded"):
        return

    # Re-chequeo de baja que pudo llegar mientras el aviso esperaba en cola/diferido
    msg_meta = msg.get("metadata") or {"order_id": msg.get("order_id"), "event_at": msg.get("event_at")}
    chan_used = msg.get("channel_used") or "shared_pro"
    fb_applied = bool(msg.get("fallback_applied"))

    if is_contact_opted_out_for_account(msg["account_code"], msg["to_phone"]):
        err_msg = "El contacto solicitó BAJA mientras el aviso estaba en cola."
        update_v1_message_status(message_id, status="failed", error_detail=f"contact_opted_out: {err_msg}", increment_attempts=True)
        await emit_vinzer_webhook("message.failed", {
            "message_id": message_id,
            "account_code": msg["account_code"],
            "external_ref": msg["external_ref"],
            "to": msg["to_phone"],
            "phone": msg["to_phone"],
            "status": "failed",
            "channel_used": chan_used,
            "fallback_applied": fb_applied,
            "error_code": "contact_opted_out",
            "error": err_msg,
            "sandbox": True,
            "metadata": msg_meta
        }, account=account)
        return

    if msg["to_phone"] in ("56900000000", "56900000001"):
        await asyncio.sleep(0.3)
        sim_code = "no_whatsapp" if msg["to_phone"] == "56900000000" else "channel_unavailable"
        err_msg = "Número simulado sin cuenta de WhatsApp activa." if sim_code == "no_whatsapp" else "Canal simulado desconectado o no disponible."
        update_v1_message_status(message_id, status="failed", error_detail=f"{sim_code}: {err_msg}", increment_attempts=True)
        await emit_vinzer_webhook("message.failed", {
            "message_id": message_id,
            "account_code": msg["account_code"],
            "external_ref": msg["external_ref"],
            "to": msg["to_phone"],
            "phone": msg["to_phone"],
            "status": "failed",
            "channel_used": chan_used,
            "fallback_applied": fb_applied,
            "error_code": sim_code,
            "error": err_msg,
            "sandbox": True,
            "metadata": msg_meta
        }, account=account)
        return

    await asyncio.sleep(0.3)
    prov_id = f"SANDBOX_{secrets.token_hex(6).upper()}"
    upd_sent = update_v1_message_status(message_id, status="sent", provider_message_id=prov_id, increment_attempts=True)
    await emit_vinzer_webhook("message.sent", {
        "message_id": message_id,
        "account_code": msg["account_code"],
        "external_ref": msg["external_ref"],
        "to": msg["to_phone"],
        "phone": msg["to_phone"],
        "status": "sent",
        "channel_used": chan_used,
        "fallback_applied": fb_applied,
        "error_code": None,
        "sent_at": upd_sent.get("sent_at") if upd_sent else now_santiago_iso(),
        "sandbox": True,
        "metadata": msg_meta
    }, account=account)

    is_group_msg = str(msg["to_phone"]).endswith("@g.us")

    # Vinzer Pedido 7: En grupos de WhatsApp no se emiten ni esperan eventos delivered ni read
    if not is_group_msg:
        await asyncio.sleep(0.4)
        upd_deliv = update_v1_message_status(message_id, status="delivered")
        await emit_vinzer_webhook("message.delivered", {
            "message_id": message_id,
            "account_code": msg["account_code"],
            "external_ref": msg["external_ref"],
            "to": msg["to_phone"],
            "phone": msg["to_phone"],
            "status": "delivered",
            "channel_used": chan_used,
            "fallback_applied": fb_applied,
            "error_code": None,
            "delivered_at": upd_deliv.get("delivered_at") if upd_deliv else now_santiago_iso(),
            "sandbox": True,
            "metadata": msg_meta
        }, account=account)

        await asyncio.sleep(0.4)
        upd_read = update_v1_message_status(message_id, status="read")
        await emit_vinzer_webhook("message.read", {
            "message_id": message_id,
            "account_code": msg["account_code"],
            "external_ref": msg["external_ref"],
            "to": msg["to_phone"],
            "phone": msg["to_phone"],
            "status": "read",
            "channel_used": chan_used,
            "fallback_applied": fb_applied,
            "error_code": None,
            "read_at": upd_read.get("read_at") if upd_read else now_santiago_iso(),
            "sandbox": True,
            "metadata": msg_meta
        }, account=account)

async def _process_v1_message_worker(message_id: str, account: Dict[str, Any], delay_seconds: float = 0):
    """
    Worker asíncrono de despacho para /v1/messages:
    - Si tiene `delay_seconds > 0` (diferido por horario nocturno), espera hasta el horario hábil y verifica no haber sido `superseded`.
    - Mantiene orden FIFO estricto por `(account_code, order_id)` para que una etapa posterior no adelante a una anterior en reintento.
    - Usa Rate Limiting secuencial por canal (2.5-4.5s) y candado por teléfono (8s).
    - Envía con `delay_ms=0` (simulación de 'escribiendo...' 100% desactivada).
    - Reintenta automáticamente hasta 2 veces ante errores transitorios de red.
    - Notifica el resultado real a Vinzer vía webhook firmado (`message.sent` o `message.failed` con `error_code` cerrado).
    """
    if delay_seconds > 0:
        await asyncio.sleep(delay_seconds)

    msg = get_v1_message(message_id)
    if not msg or msg.get("status") in ("sent", "delivered", "read", "superseded"):
        return

    order_lock = _get_order_lock(msg["account_code"], msg.get("order_id"))

    async def _run_dispatch():
        msg_meta = msg.get("metadata") or {"order_id": msg.get("order_id"), "event_at": msg.get("event_at")}
        chan_used = msg.get("channel_used") or "shared_pro"
        fb_applied = bool(msg.get("fallback_applied"))

        # Re-chequeo de baja que pudo llegar mientras el aviso esperaba en cola/diferido
        if is_contact_opted_out_for_account(msg["account_code"], msg["to_phone"]):
            err_msg = "El contacto solicitó BAJA mientras el aviso estaba en cola."
            update_v1_message_status(message_id, status="failed", error_detail=f"contact_opted_out: {err_msg}")
            await emit_vinzer_webhook("message.failed", {
                "message_id": message_id,
                "account_code": msg["account_code"],
                "external_ref": msg["external_ref"],
                "to": msg["to_phone"],
                "phone": msg["to_phone"],
                "status": "failed",
                "channel_used": chan_used,
                "fallback_applied": fb_applied,
                "error_code": "contact_opted_out",
                "error": err_msg,
                "metadata": msg_meta
            }, account=account)
            return

        max_attempts = 2
        last_err = ""
        target_inst = msg["channel_name"]
        if not target_inst or target_inst == "sandbox_wsp":
            target_inst = cfg.ACTIVE_SHARED_INSTANCE

        is_group_msg = str(msg["to_phone"]).endswith("@g.us")
        if is_group_msg:
            # Pedido Vinzer 1.1: PROHIBIDO fallback a compartido para mensajes a grupos
            fb_applied = False
            chan_used = "dedicated_ultra"
            st_res = await evo_client.get_connection_state(target_inst)
            if st_res.get("state") != "open":
                err_msg = "El chip del crematorio no está conectado."
                update_v1_message_status(message_id, status="failed", error_detail=f"channel_disconnected: {err_msg}")
                await emit_vinzer_webhook("message.failed", {
                    "message_id": message_id,
                    "account_code": msg["account_code"],
                    "external_ref": msg["external_ref"],
                    "to": msg["to_phone"],
                    "phone": msg["to_phone"],
                    "status": "failed",
                    "channel_used": chan_used,
                    "fallback_applied": False,
                    "error_code": "channel_disconnected",
                    "error": err_msg,
                    "metadata": msg_meta
                }, account=account)
                return

        for attempt in range(1, max_attempts + 1):
            try:
                async with shield.dispatch_guard(target_inst, mode="transactional", phone=msg["to_phone"]):
                    send_res = await evo_client.send_text_message(
                        instance_name=target_inst,
                        phone=msg["to_phone"],
                        message=msg["rendered_text"],
                        delay_ms=0,
                        quoted_message_id=msg.get("quoted_message_id")
                    )

                if send_res.get("success"):
                    raw_data = send_res.get("data") or {}
                    prov_id = ""
                    if isinstance(raw_data, dict):
                        prov_id = (raw_data.get("key") or {}).get("id") or raw_data.get("id") or ""

                    updated = update_v1_message_status(
                        message_id, status="sent", provider_message_id=prov_id, increment_attempts=True
                    )
                    shield.log_message(
                        msg["to_phone"], "v1_notification",
                        f"[{account['tenant_name']} • {message_id}] {msg['rendered_text']}",
                        0, "sent"
                    )
                    save_chat_message(msg["to_phone"], direction="outgoing", content_text=msg["rendered_text"], media_type="text")
                    await emit_vinzer_webhook("message.sent", {
                        "message_id": message_id,
                        "account_code": msg["account_code"],
                        "external_ref": msg["external_ref"],
                        "to": msg["to_phone"],
                        "phone": msg["to_phone"],
                        "status": "sent",
                        "channel_used": chan_used,
                        "fallback_applied": fb_applied,
                        "error_code": None,
                        "sent_at": updated.get("sent_at") if updated else None,
                        "metadata": msg_meta
                    }, account=account)
                    return

                last_err = str(send_res.get("error") or send_res.get("data") or "Error de despacho en canal WhatsApp")
            except Exception as ex:
                last_err = str(ex)

            update_v1_message_status(message_id, status="queued", error_detail=last_err, increment_attempts=True)
            if attempt < max_attempts:
                await asyncio.sleep(3.0 * attempt)

        err_code = classify_v1_error(last_err)
        if err_code in ("network_error", "rate_limit_exceeded"):
            err_code = "retries_exhausted"
        update_v1_message_status(message_id, status="failed", error_detail=f"{err_code}: {last_err}")
        shield.log_message(
            msg["to_phone"], "v1_notification",
            f"[{account['tenant_name']} • {message_id}] {msg['rendered_text']}",
            0, "failed", last_err
        )
        await emit_vinzer_webhook("message.failed", {
            "message_id": message_id,
            "account_code": msg["account_code"],
            "external_ref": msg["external_ref"],
            "to": msg["to_phone"],
            "phone": msg["to_phone"],
            "status": "failed",
            "channel_used": chan_used,
            "fallback_applied": fb_applied,
            "error_code": err_code,
            "error": last_err,
            "metadata": msg_meta
        }, account=account)

    if order_lock:
        async with order_lock:
            await _run_dispatch()
    else:
        await _run_dispatch()

async def _scheduled_queue_poller():
    """
    Poller en segundo plano continuo:
    - Recupera mensajes 'queued' o 'deferred' cuyo 'scheduled_for' ya venció.
    - Garantiza que tras un reinicio de FastAPI o corte de luz, ningún mensaje quede abandonado en la BD.
    - Se ejecuta cada 15 segundos con intervalo seguro.
    """
    await asyncio.sleep(5)
    while True:
        try:
            now_iso = now_santiago_iso()
            conn = get_db()
            cursor = conn.cursor()
            cursor.execute("""
                SELECT message_id, account_code, status, scheduled_for, channel_name
                FROM v1_messages
                WHERE (status = 'queued' AND (scheduled_for IS NULL OR scheduled_for <= ?))
                   OR (status = 'deferred' AND scheduled_for <= ?)
                ORDER BY created_at ASC
                LIMIT 10
            """, (now_iso, now_iso))
            rows = cursor.fetchall()
            conn.close()

            if rows:
                for row in rows:
                    m_id = row["message_id"]
                    acc_code = row["account_code"]
                    acc = get_account(acc_code)
                    if not acc:
                        continue
                    # Marcar como 'processing' para evitar que otra iteración lo tome concurrentemente
                    update_v1_message_status(m_id, status="processing")
                    if acc.get("environment") == "sandbox":
                        asyncio.create_task(_process_v1_sandbox_worker(m_id, acc, delay_seconds=0))
                    else:
                        asyncio.create_task(_process_v1_message_worker(m_id, acc, delay_seconds=0))
        except asyncio.CancelledError:
            break
        except Exception as ex:
            print("[SCHEDULED POLLER ERROR]:", ex)
        await asyncio.sleep(15)

async def _periodic_db_maintenance_worker():
    """
    Worker en segundo plano para mantenimiento y poda técnica de la base de datos:
    - Ejecuta prune_old_technical_logs cada 24 horas.
    - Purga eventos y logs técnicos antiguos (>90 días) sin tocar tablas de cumplimiento legal (Ley 21.719).
    """
    await asyncio.sleep(60)
    while True:
        try:
            purged = prune_old_technical_logs(retention_days=90)
            if any(purged.values()):
                print(f"[DB AUTO-MAINTENANCE] Purga preventiva completada: {purged}")
        except asyncio.CancelledError:
            break
        except Exception as ex:
            print("[DB AUTO-MAINTENANCE ERROR]:", ex)
        await asyncio.sleep(86400)

