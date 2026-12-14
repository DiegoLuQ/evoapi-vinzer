"""
Router de Difusión Corporativa (Broadcast) y Módulo PUSH / PULL.
Gestiona grupos de anuncios, renderizado de reportes a PNG y tareas programadas.
"""
import os
import re
import time
import hmac
import hashlib
import base64
import secrets
import asyncio
from datetime import datetime
from typing import Optional, List, Dict, Any
from urllib.parse import urlsplit
from zoneinfo import ZoneInfo
import httpx
from fastapi import APIRouter, HTTPException, Depends, Query, Request, Header
from fastapi.responses import JSONResponse
from pydantic import BaseModel

from schemas.models import (
    CreateBroadcastGroupPayload,
    BroadcastInviteEmailPayload,
    BroadcastTemplatePayload,
    BroadcastPublishPayload,
    BroadcastPullTaskCreatePayload,
    BroadcastPullTaskUpdatePayload,
    PullEndpointTestPayload,
)
from env_required import require_env
from core.security import verify_v1_api_key
from evolution_client import EvolutionClient
from broadcast_service import (
    extract_report_structure,
    render_report_image_png,
    render_report_text,
    generate_group_qr_base64,
    send_group_invite_email,
)
from database import (
    list_broadcast_groups,
    get_broadcast_group,
    create_broadcast_group_record,
    update_broadcast_group_record,
    delete_broadcast_group_record,
    list_broadcast_templates,
    get_broadcast_template,
    upsert_broadcast_template,
    record_broadcast_dispatch,
    list_broadcast_dispatches,
    get_broadcast_dispatch_by_idempotency,
    list_accounts,
    get_account,
    get_account_by_external_ref,
    list_broadcast_pull_tasks,
    get_broadcast_pull_task,
    create_broadcast_pull_task,
    update_broadcast_pull_task,
    delete_broadcast_pull_task,
    record_pull_task_execution,
    sanitize_phone,
    now_santiago_iso,
)
from core.config import VINZER_GLOBAL_WEBHOOK_SECRET
from core.workers import emit_vinzer_webhook

EVOLUTION_API_URL = os.getenv("EVOLUTION_API_URL", "http://127.0.0.1:8085")
EVOLUTION_API_KEY = require_env("EVOLUTION_API_KEY")
EVOLUTION_INSTANCE = os.getenv("EVOLUTION_INSTANCE", "vinzer_pro_shared")
SANDBOX_MODE = os.getenv("SANDBOX_MODE", "false").lower() == "true"

SMTP_HOST = os.getenv("SMTP_HOST", "")
SMTP_PORT = int(os.getenv("SMTP_PORT", "587"))
SMTP_USER = os.getenv("SMTP_USER", "")
SMTP_PASS = os.getenv("SMTP_PASS", "")

SANTIAGO_TZ = ZoneInfo("America/Santiago")

evo_client = EvolutionClient(base_url=EVOLUTION_API_URL, api_key=EVOLUTION_API_KEY)

router = APIRouter(tags=["Broadcast & Reportes"])


# ==============================================================================
# Helpers Core
# ==============================================================================

async def _provision_broadcast_group_core(payload: CreateBroadcastGroupPayload) -> Dict[str, Any]:
    """Crea y confirma un grupo corporativo en WhatsApp en vivo."""
    clean_subject = payload.subject.strip()
    if not clean_subject:
        raise HTTPException(status_code=400, detail="El nombre del grupo (subject) es obligatorio.")

    target_instance = (payload.instance_name or EVOLUTION_INSTANCE).strip()

    inst_resp = await evo_client.fetch_instances()
    inst_list = inst_resp.get("instances", []) if inst_resp.get("success") else []

    matched_inst = None
    if target_instance:
        matched_inst = next((i for i in inst_list if i.get("name") == target_instance), None)
    else:
        matched_inst = next((i for i in inst_list if str(i.get("connectionStatus") or i.get("state") or "").lower() == "open"), None)
        if matched_inst:
            target_instance = matched_inst.get("name")

    if not matched_inst:
        raise HTTPException(
            status_code=400,
            detail=f"No se encontró la sesión de WhatsApp '{target_instance}'. Debes registrar una sesión en 'Sesiones WhatsApp'."
        )

    conn_status = str(matched_inst.get("connectionStatus") or matched_inst.get("state") or "").lower()
    owner_phone = matched_inst.get("phone_number") or ""
    if not owner_phone and matched_inst.get("owner_jid") and "@" in matched_inst.get("owner_jid"):
        owner_phone = matched_inst["owner_jid"].split("@")[0]
    if not owner_phone and matched_inst.get("number"):
        owner_phone = str(matched_inst["number"])
    owner_phone = re.sub(r"\D", "", owner_phone)

    if conn_status != "open" or not owner_phone:
        raise HTTPException(
            status_code=400,
            detail=f"La sesión '{target_instance}' no tiene un número escaneado o está desconectada (Estado: {conn_status or 'desconectado'})."
        )

    if payload.group_code and payload.group_code.strip():
        g_code = re.sub(r"[^a-zA-Z0-9_-]", "_", payload.group_code.strip().lower())
    else:
        slug = re.sub(r"[^a-zA-Z0-9]+", "_", clean_subject.lower()).strip("_")[:24]
        g_code = f"grp_{slug}_{secrets.token_hex(2)}"

    group_jid = (payload.group_jid or "").strip()
    invite_code = ""
    invite_url = ""

    clean_participants = [sanitize_phone(p) for p in (payload.participants or []) if sanitize_phone(p)]

    if not group_jid:
        participants_payload = clean_participants if clean_participants else [owner_phone]
        create_res = await evo_client.create_group(
            instance_name=target_instance,
            subject=clean_subject,
            participants=participants_payload,
            description=payload.description or "Canal Corporativo Oficial"
        )
        if not create_res.get("success"):
            err_data = create_res.get("data")
            if isinstance(err_data, dict):
                err_msg = str(err_data.get("response", {}).get("message") or err_data.get("error") or err_data.get("message") or err_data)
            else:
                err_msg = str(create_res.get("error") or err_data or "Error desconocido al crear grupo en WhatsApp")
            raise HTTPException(status_code=400, detail=f"WhatsApp no pudo crear el grupo: {err_msg}")

        data = create_res.get("data", {})
        if isinstance(data, dict):
            group_jid = data.get("id") or data.get("groupJid") or data.get("gid") or ""

    if not group_jid or not group_jid.endswith("@g.us"):
        raise HTTPException(status_code=502, detail="WhatsApp no devolvió un identificador de grupo válido (@g.us).")

    if payload.announce_only:
        await evo_client.update_group_setting(target_instance, group_jid, action="announcement")
        await evo_client.update_group_setting(target_instance, group_jid, action="locked")
    else:
        await evo_client.update_group_setting(target_instance, group_jid, action="not_announcement")
        await evo_client.update_group_setting(target_instance, group_jid, action="unlocked")

    inv_res = await evo_client.get_group_invite_code(target_instance, group_jid)
    if inv_res.get("success"):
        invite_code = inv_res.get("inviteCode") or ""
        invite_url = inv_res.get("inviteUrl") or (f"https://chat.whatsapp.com/{invite_code}" if invite_code else "")

    if not invite_url:
        raise HTTPException(status_code=502, detail="El grupo fue creado pero no se pudo generar el enlace de invitación.")

    record = create_broadcast_group_record(
        group_code=g_code,
        group_jid=group_jid,
        instance_name=target_instance,
        subject=clean_subject,
        description=payload.description or "",
        client_code=payload.client_code or "global",
        invite_code=invite_code,
        invite_url=invite_url,
        announce_only=bool(payload.announce_only),
        default_template_code=payload.default_template_code or "asistencia_sedes",
        invited_emails=payload.invite_emails or []
    )

    qr_base64 = generate_group_qr_base64(invite_url)
    email_result = None
    if payload.invite_emails:
        email_result = send_group_invite_email(
            recipients=payload.invite_emails,
            group_subject=clean_subject,
            group_description=payload.description or "",
            invite_url=invite_url,
            smtp_host=SMTP_HOST,
            smtp_port=SMTP_PORT,
            smtp_user=SMTP_USER,
            smtp_pass=SMTP_PASS
        )

    return {
        "success": True,
        "live_whatsapp_group": True,
        "announcement_mode_active": bool(payload.announce_only),
        "group": {
            **record,
            "qr_base64": qr_base64,
            "email_status": email_result,
        }
    }


async def _preview_or_publish_broadcast_core(
    payload: BroadcastPublishPayload,
    publish: bool = True,
    idempotency_key: Optional[str] = None
) -> Dict[str, Any]:
    """Previsualiza o publica un reporte en un grupo corporativo de WhatsApp."""
    # 0. Idempotencia en publicación
    eff_idemp = (
        idempotency_key
        or getattr(payload, "idempotency_key", None)
        or (payload.metadata.get("alert_id") if isinstance(payload.metadata, dict) else None)
    )
    if publish and eff_idemp:
        existing = get_broadcast_dispatch_by_idempotency(eff_idemp)
        if existing:
            return {
                "success": True,
                "idempotent_replayed": True,
                "dispatch": existing,
                "rendered_text": existing.get("rendered_text"),
                "render_time_ms": existing.get("render_time_ms", 0),
                "image_base64": None
            }

    raw_code = (payload.group_code or "").strip()
    raw_jid = (payload.group_jid or "").strip()

    # Si group_code viene como JID de WhatsApp (@g.us), usarlo como JID
    if raw_code.endswith("@g.us"):
        raw_jid = raw_code
    elif raw_code.startswith("jid_") and "@" not in raw_code:
        raw_jid = f"{raw_code[4:]}@g.us"

    grp = None
    if raw_code and not raw_code.endswith("@g.us"):
        grp = get_broadcast_group(raw_code)
    if not grp and raw_jid:
        grp = get_broadcast_group(raw_jid)

    acc_ref = (
        payload.account_code
        or (payload.metadata.get("account_code") if isinstance(payload.metadata, dict) else None)
        or (payload.metadata.get("tenant_ref") if isinstance(payload.metadata, dict) else None)
    )
    acc = None
    if acc_ref:
        acc = get_account(acc_ref)

    if not grp and acc_ref:
        acc_groups = list_broadcast_groups(client_code=acc_ref)
        if not acc_groups and acc and acc.get("external_ref"):
            acc_groups = list_broadcast_groups(client_code=acc.get("external_ref"))
        if acc_groups:
            grp = acc_groups[0]

    if publish and not grp and not raw_jid:
        raise HTTPException(
            status_code=404,
            detail={"error_code": "not_group_member", "message": "Grupo de difusión no encontrado."}
        )

    target_group_code = grp["group_code"] if grp else (raw_code or "direct_jid")
    target_group_jid = grp["group_jid"] if grp else raw_jid
    target_instance = (payload.instance_name or (grp.get("instance_name") if grp else None) or EVOLUTION_INSTANCE).strip()

    if acc:
        if acc.get("channel_mode") != "dedicated_ultra" and not grp:
            raise HTTPException(
                status_code=409,
                detail={"error_code": "needs_dedicated", "message": "Las alertas a grupos de WhatsApp solo están disponibles para el plan ULTRA (número dedicado)."}
            )
        if not payload.instance_name and not (grp and grp.get("instance_name")) and acc.get("channel_name"):
            target_instance = acc["channel_name"]

        # Validar aislamiento: si el grupo está asignado a un dueño específico, debe coincidir con la cuenta;
        # si el grupo es 'global' (compartido multi-empresa/multi-programa), se permite con trazabilidad.
        if grp:
            allowed_codes = {acc["account_code"], acc.get("external_ref"), acc.get("name"), "global"}
            grp_client = (grp.get("client_code") or "").strip()
            if grp_client and grp_client not in allowed_codes:
                raise HTTPException(
                    status_code=403,
                    detail={
                        "error_code": "group_not_assigned",
                        "message": "El grupo indicado está asignado a otra cuenta o empresa.",
                    },
                )

        if publish:
            try:
                st_res = await evo_client.get_connection_state(target_instance)
                if st_res.get("state") != "open":
                    raise HTTPException(
                        status_code=409,
                        detail={"error_code": "channel_disconnected", "message": "El chip del crematorio no está conectado."}
                    )
            except HTTPException:
                raise
            except Exception:
                pass
    tpl_code = (payload.template_code or (grp.get("default_template_code") if grp else None) or "asistencia_sedes").strip()

    tpl = get_broadcast_template(tpl_code)
    theme_cfg = tpl.get("theme_config", {}) if tpl else {}

    raw_input_data = payload.json_payload if payload.json_payload is not None else payload.data
    merged_data = dict(raw_input_data or {})
    if payload.title:
        merged_data["title"] = payload.title
    if payload.subtitle:
        merged_data["subtitle"] = payload.subtitle

    default_title = (payload.title or (tpl.get("name") if tpl else None) or (grp.get("subject") if grp else None) or "Reporte Ejecutivo")
    company_name = (
        (acc.get("tenant_name") if acc else None)
        or merged_data.get("subtitle")
        or None
    )
    is_test_msg = bool(isinstance(payload.metadata, dict) and payload.metadata.get("test"))

    html_source = payload.custom_html or (tpl.get("html_template") if tpl and not merged_data else None)
    structure = extract_report_structure(
        data=merged_data,
        custom_html=html_source,
        default_title=default_title,
        theme_config=theme_cfg,
        company_name=company_name,
        is_test=is_test_msg,
    )

    rendered_text = render_report_text(
        structure=structure,
        data=merged_data,
        text_template=tpl.get("text_template") if tpl else None,
        custom_text=payload.custom_text
    )

    chosen_mode = payload.send_mode or payload.mode
    group_pref_mode = (grp.get("default_send_mode") or "").strip().lower() if grp else ""
    if publish and group_pref_mode in ("text", "image"):
        # Si el administrador configuró el grupo explícitamente como Solo Texto o Solo Imagen, respetarlo
        send_mode = group_pref_mode
    else:
        send_mode = (chosen_mode or group_pref_mode or (tpl.get("render_mode") if tpl else "both") or "both").lower()
    if send_mode not in ("image", "text", "both"):
        send_mode = "both"

    png_bytes = b""
    render_time_ms = 0
    image_b64_uri = ""

    if send_mode in ("image", "both"):
        png_bytes, render_time_ms = render_report_image_png(structure)
        b64_raw = base64.b64encode(png_bytes).decode("utf-8")
        image_b64_uri = f"data:image/png;base64,{b64_raw}"

    if not publish:
        return {
            "success": True,
            "preview": True,
            "send_mode": send_mode,
            "render_time_ms": render_time_ms,
            "structure": structure,
            "rendered_text": rendered_text,
            "image_base64": image_b64_uri
        }

    dispatch_id = f"brd_{secrets.token_hex(6)}"
    provider_msg_id = ""
    status = "simulated"
    error_detail = ""

    is_sandbox_group = target_group_jid.startswith("sandbox_") or SANDBOX_MODE
    if not is_sandbox_group:
        if send_mode in ("image", "both"):
            caption_to_send = rendered_text if send_mode == "both" else ""
            send_res = await evo_client.send_media_message(
                instance_name=target_instance,
                phone=target_group_jid,
                media_url_or_base64=image_b64_uri,
                mediatype="image",
                caption=caption_to_send,
                filename=f"reporte_{target_group_code}.png",
                delay_ms=1200
            )
        else:
            send_res = await evo_client.send_text_message(
                instance_name=target_instance,
                phone=target_group_jid,
                message=rendered_text,
                delay_ms=1200
            )

        if send_res.get("success"):
            status = "sent"
            res_data = send_res.get("data")
            if isinstance(res_data, dict):
                provider_msg_id = res_data.get("key", {}).get("id") or res_data.get("id") or ""
        else:
            status = "failed"
            error_detail = str(send_res.get("error") or send_res.get("data") or "Error al enviar al grupo")
    else:
        status = "simulated"
        provider_msg_id = f"sim_{secrets.token_hex(4)}"

    dispatch_rec = record_broadcast_dispatch(
        dispatch_id=dispatch_id,
        group_code=target_group_code,
        group_jid=target_group_jid,
        instance_name=target_instance,
        send_mode=send_mode,
        payload_data=merged_data if merged_data else {"custom_html": bool(payload.custom_html)},
        rendered_text=rendered_text,
        render_time_ms=render_time_ms,
        status=status,
        template_code=tpl_code,
        provider_message_id=provider_msg_id,
        error_detail=error_detail,
        idempotency_key=eff_idemp
    )

    if publish and not is_sandbox_group and acc:
        if status == "sent":
            try:
                await emit_vinzer_webhook("message.sent", {
                    "message_id": provider_msg_id or dispatch_id,
                    "provider_message_id": provider_msg_id,
                    "dispatch_id": dispatch_id,
                    "account_code": acc["account_code"],
                    "external_ref": acc.get("external_ref"),
                    "to": target_group_jid,
                    "phone": target_group_jid,
                    "group_code": target_group_code,
                    "status": "sent",
                    "channel_used": "dedicated_ultra",
                    "fallback_applied": False,
                    "error_code": None,
                    "sent_at": now_santiago_iso(),
                    "metadata": payload.metadata or {}
                }, account=acc)
            except Exception as ex_wh:
                print(f"[BROADCAST PUBLISH] Error emitiendo webhook message.sent: {ex_wh}")
        elif status == "failed":
            try:
                await emit_vinzer_webhook("message.failed", {
                    "message_id": provider_msg_id or dispatch_id,
                    "provider_message_id": provider_msg_id,
                    "dispatch_id": dispatch_id,
                    "account_code": acc["account_code"],
                    "external_ref": acc.get("external_ref"),
                    "to": target_group_jid,
                    "phone": target_group_jid,
                    "group_code": target_group_code,
                    "status": "failed",
                    "channel_used": "dedicated_ultra",
                    "fallback_applied": False,
                    "error_code": "group_send_failed",
                    "error": error_detail,
                    "failed_at": now_santiago_iso(),
                    "metadata": payload.metadata or {}
                }, account=acc)
            except Exception as ex_wh:
                print(f"[BROADCAST PUBLISH] Error emitiendo webhook message.failed: {ex_wh}")

    return {
        "success": status in ("sent", "simulated"),
        "dispatch": dispatch_rec,
        "rendered_text": rendered_text,
        "render_time_ms": render_time_ms,
        "image_base64": image_b64_uri
    }


def _build_pull_hmac_headers(url: str, method: str, existing_headers: Dict[str, Any]) -> Dict[str, str]:
    """Agrega firma HMAC-SHA256 saliente (`X-Evo-Timestamp`, `X-Evo-Signature`) si hay secreto configurado."""
    out = {str(k): str(v) for k, v in (existing_headers or {}).items()}
    if any(k.lower() == "x-evo-signature" for k in out):
        return out

    secret = ""
    path = urlsplit(url).path or "/"
    m_acc = re.search(r"/accounts/([^/]+)/", path)
    if m_acc:
        acc = _resolve_account_any(m_acc.group(1))
        if acc and acc.get("webhook_secret"):
            secret = str(acc["webhook_secret"]).strip()
    if not secret:
        secret = (VINZER_GLOBAL_WEBHOOK_SECRET or "").strip()

    if secret:
        ts = str(int(time.time()))
        msg = f"{ts}.{method.upper()}.{path}"
        sig = hmac.new(secret.encode("utf-8"), msg.encode("utf-8"), hashlib.sha256).hexdigest()
        out["X-Evo-Timestamp"] = ts
        out["X-Evo-Signature"] = f"sha256={sig}"
    return out


async def execute_broadcast_pull_task(task_code: str, force: bool = False) -> Dict[str, Any]:
    """Ejecuta una tarea PULL (consulta al endpoint externo con 1 reintento y firma HMAC, y publica en WhatsApp)."""
    task = get_broadcast_pull_task(task_code)
    if not task:
        raise HTTPException(status_code=404, detail="Tarea PULL no encontrada")
    if not task.get("is_active") and not force:
        return {"success": False, "message": "Tarea inactiva"}

    url = (task.get("endpoint_url") or "").strip()
    if not url:
        record_pull_task_execution(task_code, status="error", result_summary="URL de endpoint vacía")
        return {"success": False, "error": "URL vacía"}

    method = (task.get("http_method") or "GET").upper()
    raw_headers = task.get("headers") or {}
    payload = task.get("payload") or {}

    t0 = time.perf_counter()
    status_code = 0
    raw_data = None
    err_detail = ""

    for attempt in range(2):
        headers = _build_pull_hmac_headers(url, method, raw_headers)
        err_detail = ""
        try:
            async with httpx.AsyncClient(timeout=15.0, verify=False) as client:
                if method == "POST":
                    resp = await client.post(url, headers=headers, json=payload)
                else:
                    resp = await client.get(url, headers=headers)
                status_code = resp.status_code
                try:
                    raw_data = resp.json()
                except Exception:
                    raw_data = {"response_text": resp.text[:1000]}
                if status_code < 400:
                    break
                err_detail = f"Endpoint respondió HTTP {status_code}: {resp.text[:200]}"
                if status_code < 500:
                    break
        except Exception as e:
            err_detail = f"Conexión fallida ({type(e).__name__}): {str(e)[:250]}"
        if attempt == 0:
            await asyncio.sleep(2)

    elapsed_ms = int((time.perf_counter() - t0) * 1000)

    if err_detail:
        record_pull_task_execution(task_code, status="error", result_summary=f"HTTP {status_code} ({elapsed_ms}ms): {err_detail}")
        return {"success": False, "error": err_detail, "status_code": status_code, "elapsed_ms": elapsed_ms}

    report_data = raw_data if isinstance(raw_data, dict) else {"data": raw_data}

    # Reglas de silencio para digests (ej. Vinzer open-orders)
    if report_data.get("enabled") is False:
        record_pull_task_execution(task_code, status="skipped", result_summary=f"HTTP {status_code} ({elapsed_ms}ms) -> Omitido (enabled=false)")
        return {"success": True, "skipped": True, "reason": "disabled", "status_code": status_code, "elapsed_ms": elapsed_ms}
    if report_data.get("total") == 0:
        record_pull_task_execution(task_code, status="skipped", result_summary=f"HTTP {status_code} ({elapsed_ms}ms) -> Omitido (0 órdenes abiertas)")
        return {"success": True, "skipped": True, "reason": "empty", "status_code": status_code, "elapsed_ms": elapsed_ms}

    target_group_code = (report_data.get("group_code") or task.get("group_code") or "").strip()
    dedupe_key = str(report_data.get("dedupe_key") or "").strip() or None
    summary_text = str(report_data.get("summary_text") or "").strip()
    send_mode = task.get("send_mode") or "both"
    if summary_text and not report_data.get("kpis") and not report_data.get("rows"):
        send_mode = "text"

    pub_payload = BroadcastPublishPayload(
        group_code=target_group_code,
        account_code=report_data.get("account_code"),
        template_code=task.get("template_code") or "asistencia_sedes",
        mode=send_mode,
        data=report_data,
        custom_text=summary_text or None,
    )

    publish_res = await _preview_or_publish_broadcast_core(pub_payload, publish=True, idempotency_key=dedupe_key)
    is_ok = bool(publish_res.get("success"))
    status_str = "success" if is_ok else "error"
    dispatch_id = publish_res.get("dispatch", {}).get("dispatch_id", "N/A")
    summary = f"HTTP {status_code} ({elapsed_ms}ms) -> Dispatch: {dispatch_id}"
    if not is_ok:
        summary += f" | {publish_res.get('error', 'Fallo de entrega')}"

    record_pull_task_execution(task_code, status=status_str, result_summary=summary)

    if dedupe_key or report_data.get("account_code"):
        acc_obj = _resolve_account_any(report_data.get("account_code"))
        asyncio.create_task(
            emit_vinzer_webhook(
                event_type="message.sent" if is_ok else "message.failed",
                data={
                    "group_code": target_group_code,
                    "dispatch_id": dispatch_id,
                    "status": "sent" if is_ok else "failed",
                    "metadata": {
                        "kind": "open_orders_digest",
                        "alert_key": dedupe_key or dispatch_id,
                    },
                },
                account=acc_obj,
            )
        )

    return {
        "success": is_ok,
        "task_code": task_code,
        "status_code": status_code,
        "elapsed_ms": elapsed_ms,
        "dispatch_id": dispatch_id,
        "publish_result": publish_res
    }


def _normalize_hhmm_slots(raw_schedule: str) -> set[str]:
    slots: set[str] = set()
    for part in str(raw_schedule or "08:00").split(","):
        s = part.strip()
        if not s:
            continue
        m = re.match(r"^(\d{1,2}):(\d{2})$", s)
        if m:
            hh, mm = int(m.group(1)), int(m.group(2))
            if 0 <= hh <= 23 and 0 <= mm <= 59:
                slots.add(f"{hh:02d}:{mm:02d}")
    return slots or {"08:00"}


async def _broadcast_pull_scheduler_worker():
    """Worker en segundo plano para tareas PULL recurrentes (soporta múltiples horarios en America/Santiago)."""
    await asyncio.sleep(8)
    print("[PULL-SCHEDULER] Worker de consulta periódica PULL iniciado (Timezone: America/Santiago).")
    while True:
        try:
            now_dt = datetime.now(SANTIAGO_TZ)
            curr_time = now_dt.strftime("%H:%M")
            curr_day = str(now_dt.isoweekday())
            minute_prefix = now_dt.strftime("%Y-%m-%dT%H:%M")

            active_tasks = list_broadcast_pull_tasks(only_active=True)
            for t in active_tasks:
                sched_slots = _normalize_hhmm_slots(t.get("schedule_time") or "08:00")
                sched_days = [d.strip() for d in (t.get("schedule_days") or "1,2,3,4,5,6,7").split(",") if d.strip()]
                last_run = str(t.get("last_run_at") or "")

                if curr_time in sched_slots and curr_day in sched_days:
                    if not last_run.startswith(minute_prefix):
                        print(f"[PULL-SCHEDULER] Disparando tarea automática '{t['name']}' ({t['task_code']}) a las {curr_time}...")
                        try:
                            await execute_broadcast_pull_task(t["task_code"])
                        except Exception as te:
                            print(f"[PULL-SCHEDULER] Error ejecutando {t['task_code']}: {te}")
        except Exception as ex:
            print("[PULL-SCHEDULER] Error en ciclo del worker:", ex)
        await asyncio.sleep(30)


# ==============================================================================
# Endpoints B2B Externos (/v1/broadcast/...)
# ==============================================================================


@router.post("/v1/broadcast/groups/{group_code}/invite-email")
async def v1_send_broadcast_group_email(
    group_code: str,
    payload: BroadcastInviteEmailPayload,
    _auth: bool = Depends(verify_v1_api_key)
):
    """Envía por correo el enlace de invitación y el código QR del grupo."""
    grp = get_broadcast_group(group_code)
    if not grp:
        raise HTTPException(status_code=404, detail="Grupo no encontrado")
    res = send_group_invite_email(
        recipients=payload.emails,
        group_subject=grp["subject"],
        group_description=grp.get("description") or "",
        invite_url=grp.get("invite_url") or "",
        smtp_host=SMTP_HOST,
        smtp_port=SMTP_PORT,
        smtp_user=SMTP_USER,
        smtp_pass=SMTP_PASS
    )
    update_broadcast_group_record(grp["group_code"], invited_emails=payload.emails)
    return res


@router.post("/v1/broadcast/preview")
async def v1_preview_broadcast_report(
    payload: BroadcastPublishPayload,
    _auth: bool = Depends(verify_v1_api_key)
):
    """Previsualiza la imagen PNG generada desde JSON o HTML sin enviarla a WhatsApp."""
    return await _preview_or_publish_broadcast_core(payload, publish=False)


@router.post("/v1/broadcast/publish")
async def v1_publish_broadcast_report(
    payload: BroadcastPublishPayload,
    request: Request,
    idempotency_key: Optional[str] = Header(default=None, alias="Idempotency-Key"),
    _auth: bool = Depends(verify_v1_api_key)
):
    """Recibe JSON o HTML de una plataforma externa, genera la Imagen PNG y la publica en el grupo."""
    return await _preview_or_publish_broadcast_core(payload, publish=True, idempotency_key=idempotency_key)


class V1CreateBroadcastGroupPayload(BaseModel):
    name: Optional[str] = None
    subject: Optional[str] = None
    account_code: Optional[str] = None
    description: Optional[str] = ""
    announce_only: bool = True
    instance_name: Optional[str] = None


class V1AssignBroadcastGroupPayload(BaseModel):
    account_code: Optional[str] = None
    force: bool = False


def _build_accounts_lookup() -> Dict[str, Dict[str, Any]]:
    lookup: Dict[str, Dict[str, Any]] = {}
    for acc in list_accounts() or []:
        for key in (acc.get("account_code"), acc.get("external_ref"), acc.get("tenant_name"), acc.get("name")):
            if key:
                lookup[str(key).strip()] = acc
    return lookup


def _format_v1_broadcast_group(bg: Dict[str, Any], accounts_lookup: Optional[Dict[str, Dict[str, Any]]] = None) -> Dict[str, Any]:
    lookup = accounts_lookup if accounts_lookup is not None else _build_accounts_lookup()
    cc = (bg.get("client_code") or "").strip()
    assigned_acc = lookup.get(cc) if cc and cc != "global" else None
    p_list = bg.get("participants") or []
    return {
        "group_code": bg.get("group_code"),
        "name": bg.get("subject") or "Canal de Difusión",
        "subject": bg.get("subject") or "Canal de Difusión",
        "jid": bg.get("group_jid") or "",
        "invite_url": bg.get("invite_url") or "",
        "participants": len(p_list) if isinstance(p_list, list) else 0,
        "announce_only": bool(bg.get("announce_only", 1)),
        "is_managed_broadcast": True,
        "assigned": {
            "account_code": assigned_acc["account_code"],
            "external_ref": assigned_acc.get("external_ref"),
            "tenant_name": assigned_acc.get("tenant_name"),
        } if assigned_acc else None,
    }


def _resolve_account_any(ref: Optional[str]) -> Optional[Dict[str, Any]]:
    clean = (ref or "").strip()
    if not clean:
        return None
    return get_account(clean) or get_account_by_external_ref(clean)


def _schedule_group_assignment_webhook(
    event_type: str,
    group_code: str,
    account: Dict[str, Any],
):
    asyncio.create_task(
        emit_vinzer_webhook(
            event_type=event_type,
            data={
                "group_code": group_code,
                "account_code": account["account_code"],
                "external_ref": account.get("external_ref"),
                "tenant_name": account.get("tenant_name"),
            },
            account=account,
        )
    )


@router.get("/v1/broadcast/groups")
async def v1_list_broadcast_groups(
    assigned: Optional[bool] = Query(default=None),
    client_code: Optional[str] = Query(default=None),
    _auth: bool = Depends(verify_v1_api_key),
):
    """Lista todos los grupos administrados por EvoAPI y el tenant asignado (si tiene)."""
    lookup = _build_accounts_lookup()
    formatted = [_format_v1_broadcast_group(bg, lookup) for bg in list_broadcast_groups(client_code=client_code)]
    if assigned is True:
        formatted = [g for g in formatted if g["assigned"] is not None]
    elif assigned is False:
        formatted = [g for g in formatted if g["assigned"] is None]
    return {"success": True, "total": len(formatted), "groups": formatted}


@router.post("/v1/broadcast/groups", status_code=201)
async def v1_create_broadcast_group(
    payload: V1CreateBroadcastGroupPayload,
    _auth: bool = Depends(verify_v1_api_key),
):
    """Crea un grupo de WhatsApp con la sesión Admin y opcionalmente lo asigna a un tenant."""
    group_name = (payload.name or payload.subject or "").strip()
    if not group_name:
        raise HTTPException(status_code=400, detail={"error_code": "invalid_name", "message": "El campo 'name' es obligatorio."})

    target_acc = None
    client_code = "global"
    if payload.account_code and payload.account_code.strip():
        target_acc = _resolve_account_any(payload.account_code)
        if not target_acc:
            raise HTTPException(
                status_code=404,
                detail={"error_code": "account_not_found", "message": f"Cuenta '{payload.account_code}' no encontrada."},
            )
        client_code = target_acc.get("external_ref") or target_acc["account_code"]

    create_payload = CreateBroadcastGroupPayload(
        subject=group_name,
        client_code=client_code,
        description=payload.description or f"Canal Oficial de Alertas - {group_name}",
        announce_only=payload.announce_only,
        instance_name=payload.instance_name or EVOLUTION_INSTANCE,
    )
    res = await _provision_broadcast_group_core(create_payload)
    grp = res.get("group") or get_broadcast_group(res.get("group_code", ""))
    formatted = _format_v1_broadcast_group(grp)
    if target_acc and grp:
        _schedule_group_assignment_webhook("group.assigned", grp["group_code"], target_acc)
    return {"success": True, "group": formatted}


@router.patch("/v1/broadcast/groups/{group_code}")
async def v1_assign_broadcast_group(
    group_code: str,
    payload: V1AssignBroadcastGroupPayload,
    _auth: bool = Depends(verify_v1_api_key),
):
    """Asigna un grupo administrado a un único crematorio o lo deja libre (`account_code: null`)."""
    grp = get_broadcast_group(group_code)
    if not grp:
        raise HTTPException(
            status_code=404,
            detail={"error_code": "group_not_found", "message": f"Grupo '{group_code}' no encontrado."},
        )

    lookup = _build_accounts_lookup()
    prev_cc = (grp.get("client_code") or "").strip()
    prev_acc = lookup.get(prev_cc) if prev_cc and prev_cc != "global" else None

    # Desasignar (dejar libre)
    if payload.account_code is None or not str(payload.account_code).strip():
        updated = update_broadcast_group_record(group_code=group_code, client_code="global")
        if prev_acc:
            _schedule_group_assignment_webhook("group.unassigned", group_code, prev_acc)
        return {"success": True, "group": _format_v1_broadcast_group(updated)}

    # Asignar a un tenant
    target_acc = _resolve_account_any(payload.account_code)
    if not target_acc:
        raise HTTPException(
            status_code=404,
            detail={"error_code": "account_not_found", "message": f"Cuenta '{payload.account_code}' no encontrada."},
        )

    if prev_acc and prev_acc["account_code"] != target_acc["account_code"] and not payload.force:
        raise HTTPException(
            status_code=409,
            detail={
                "error_code": "group_already_assigned",
                "message": f"El grupo ya está asignado a {prev_acc.get('tenant_name') or prev_acc['account_code']}.",
            },
        )

    new_cc = target_acc.get("external_ref") or target_acc["account_code"]
    updated = update_broadcast_group_record(group_code=group_code, client_code=new_cc)
    if prev_acc and prev_acc["account_code"] != target_acc["account_code"]:
        _schedule_group_assignment_webhook("group.unassigned", group_code, prev_acc)
    if not prev_acc or prev_acc["account_code"] != target_acc["account_code"]:
        _schedule_group_assignment_webhook("group.assigned", group_code, target_acc)

    return {"success": True, "group": _format_v1_broadcast_group(updated)}


# ==============================================================================
# Endpoints UI Dashboard (/api/ui/broadcast/...)
# ==============================================================================

@router.get("/api/ui/broadcast/groups")
async def ui_list_broadcast_groups():
    groups = list_broadcast_groups()
    for g in groups:
        g["qr_base64"] = generate_group_qr_base64(g.get("invite_url", ""))
    return groups


@router.post("/api/ui/broadcast/groups")
async def ui_create_broadcast_group(payload: CreateBroadcastGroupPayload):
    return await _provision_broadcast_group_core(payload)


@router.delete("/api/ui/broadcast/groups/{group_code}")
async def ui_delete_broadcast_group(group_code: str):
    deleted = delete_broadcast_group_record(group_code)
    if not deleted:
        raise HTTPException(status_code=404, detail="Grupo no encontrado")
    return {"success": True, "message": "Grupo eliminado exitosamente de la base de datos"}


@router.put("/api/ui/broadcast/groups/{group_code}")
async def ui_update_broadcast_group(group_code: str, payload: Dict[str, Any]):
    """Permite editar el nombre, empresa cliente asociada, descripción o permisos de un grupo existente."""
    try:
        grp = get_broadcast_group(group_code)
        if not grp:
            raise HTTPException(status_code=404, detail="Grupo no encontrado")

        lookup = _build_accounts_lookup()
        prev_cc = (grp.get("client_code") or "").strip()
        prev_acc = lookup.get(prev_cc) if prev_cc and prev_cc != "global" else None

        updated = update_broadcast_group_record(
            group_code=group_code,
            client_code=payload.get("client_code"),
            subject=payload.get("subject"),
            description=payload.get("description"),
            announce_only=payload.get("announce_only"),
            instance_name=payload.get("instance_name"),
            default_template_code=payload.get("default_template_code"),
            default_send_mode=payload.get("default_send_mode")
        )

        if "client_code" in payload:
            new_cc = (updated.get("client_code") or "").strip()
            new_acc = lookup.get(new_cc) if new_cc and new_cc != "global" else None
            if prev_acc and (not new_acc or prev_acc["account_code"] != new_acc["account_code"]):
                _schedule_group_assignment_webhook("group.unassigned", group_code, prev_acc)
            if new_acc and (not prev_acc or prev_acc["account_code"] != new_acc["account_code"]):
                _schedule_group_assignment_webhook("group.assigned", group_code, new_acc)

        return {"success": True, "message": "Grupo actualizado exitosamente", "group": updated}
    except HTTPException:
        raise
    except Exception as e:
        import traceback
        traceback.print_exc()
        return JSONResponse(status_code=500, content={"error": str(e), "trace": traceback.format_exc()})


@router.post("/api/ui/broadcast/groups/{group_code}/invite-email")
async def ui_send_broadcast_group_email(group_code: str, payload: BroadcastInviteEmailPayload):
    grp = get_broadcast_group(group_code)
    if not grp:
        raise HTTPException(status_code=404, detail="Grupo no encontrado")
    res = send_group_invite_email(
        recipients=payload.emails,
        group_subject=grp["subject"],
        group_description=grp.get("description") or "",
        invite_url=grp.get("invite_url") or "",
        smtp_host=SMTP_HOST,
        smtp_port=SMTP_PORT,
        smtp_user=SMTP_USER,
        smtp_pass=SMTP_PASS
    )
    update_broadcast_group_record(grp["group_code"], invited_emails=payload.emails)
    return res


@router.post("/api/ui/broadcast/groups/{group_code}/sync")
async def ui_sync_broadcast_group_members(group_code: str):
    grp = get_broadcast_group(group_code)
    if not grp:
        raise HTTPException(status_code=404, detail="Grupo no encontrado")
    group_jid = grp.get("group_jid")
    instance = grp.get("instance_name") or EVOLUTION_INSTANCE
    if not group_jid or not group_jid.endswith("@g.us"):
        return {"success": False, "message": "El grupo no tiene un JID válido en WhatsApp"}
    res = await evo_client.fetch_all_groups(instance, get_participants=True)
    if not res.get("success"):
        return {"success": False, "message": "No se pudo sincronizar con WhatsApp"}
    target = next((g for g in res.get("groups", []) if g.get("id") == group_jid or g.get("jid") == group_jid), None)
    if not target:
        return {"success": False, "message": "Grupo no encontrado en la sesión activa"}
    participants = target.get("participants", [])
    p_numbers = [p.get("id", "").split("@")[0] for p in participants if isinstance(p, dict) and p.get("id")]
    update_broadcast_group_record(group_code, participants=p_numbers)
    return {"success": True, "count": len(p_numbers), "participants": p_numbers}


async def _get_group_participants_enriched(group_code: str) -> Dict[str, Any]:
    grp = get_broadcast_group(group_code)
    if not grp:
        raise HTTPException(status_code=404, detail="Grupo no encontrado")
    group_jid = grp.get("group_jid") or ""
    instance = grp.get("instance_name") or EVOLUTION_INSTANCE
    if not group_jid.endswith("@g.us"):
        raise HTTPException(status_code=400, detail="El grupo no tiene un JID válido de WhatsApp.")

    res = await evo_client.get_group_participants(instance, group_jid)
    if not res.get("success"):
        raise HTTPException(status_code=502, detail=res.get("error") or "No se pudo obtener la lista de miembros desde WhatsApp.")

    accounts = list_accounts() or []
    phone_to_tenant: Dict[str, Dict[str, Any]] = {}
    for acc in accounts:
        t_phone = "".join(ch for ch in str(acc.get("tenant_phone") or "") if ch.isdigit())
        if t_phone:
            phone_to_tenant[t_phone] = {
                "account_code": acc.get("account_code"),
                "external_ref": acc.get("external_ref"),
                "tenant_name": acc.get("tenant_name"),
            }

    enriched_members = []
    p_numbers = []
    for p in res.get("participants", []):
        phone = p.get("phone") or ""
        if phone:
            p_numbers.append(phone)
        tenant_match = phone_to_tenant.get(phone)
        if not tenant_match and len(phone) >= 8:
            tail = phone[-8:]
            tenant_match = next((v for k, v in phone_to_tenant.items() if k.endswith(tail)), None)
        enriched_members.append({
            **p,
            "tenant": tenant_match,
        })

    if p_numbers:
        update_broadcast_group_record(group_code, participants=p_numbers)

    return {
        "success": True,
        "group_code": group_code,
        "client_code": grp.get("client_code") or "global",
        "subject": res.get("subject") or grp.get("subject"),
        "count": len(enriched_members),
        "participants": enriched_members,
    }


@router.get("/api/ui/broadcast/groups/{group_code}/participants")
async def ui_get_broadcast_group_participants(group_code: str):
    """Lista los miembros actuales del grupo en vivo (con rol admin y cruce de tenants)."""
    return await _get_group_participants_enriched(group_code)


@router.post("/api/ui/broadcast/groups/{group_code}/participants")
async def ui_update_broadcast_group_participant(group_code: str, payload: Dict[str, Any]):
    """Agrega, elimina o cambia rol de administrador de un miembro en el grupo."""
    grp = get_broadcast_group(group_code)
    if not grp:
        raise HTTPException(status_code=404, detail="Grupo no encontrado")
    group_jid = grp.get("group_jid") or ""
    instance = grp.get("instance_name") or EVOLUTION_INSTANCE
    action = str(payload.get("action") or "").strip().lower()
    phone = str(payload.get("phone") or "").strip()

    res = await evo_client.update_group_participant(instance, group_jid, action, [phone])
    if not res.get("success"):
        raise HTTPException(
            status_code=400,
            detail=res.get("error") or "No se pudo actualizar el participante (verifica que el bot sea Admin del grupo).",
        )
    return await _get_group_participants_enriched(group_code)


@router.get("/v1/broadcast/groups/{group_code}/participants")
async def v1_get_broadcast_group_participants(
    group_code: str,
    _auth: bool = Depends(verify_v1_api_key),
):
    """Endpoint B2B para que Vinzer u otra plataforma consulte los miembros y tenants presentes en un grupo."""
    return await _get_group_participants_enriched(group_code)


@router.get("/api/ui/broadcast/live-groups")
async def ui_fetch_live_groups(instance: Optional[str] = Query(default=None)):
    target = instance or EVOLUTION_INSTANCE
    res = await evo_client.fetch_all_groups(target, get_participants=False)
    return res


@router.get("/api/ui/broadcast/templates")
async def ui_list_broadcast_templates():
    return list_broadcast_templates()


@router.post("/api/ui/broadcast/templates")
async def ui_save_broadcast_template(payload: BroadcastTemplatePayload):
    tpl = upsert_broadcast_template(
        template_code=payload.template_code,
        name=payload.name,
        category=payload.category or "empresarial",
        render_mode=payload.render_mode or "both",
        text_template=payload.text_template,
        html_template=payload.html_template or "",
        theme_config=payload.theme_config or {},
        sample_payload=payload.sample_payload or {}
    )
    return {"success": True, "template": tpl}


@router.post("/api/ui/broadcast/preview")
async def ui_preview_broadcast_report(payload: BroadcastPublishPayload):
    return await _preview_or_publish_broadcast_core(payload, publish=False)


@router.post("/api/ui/broadcast/publish")
async def ui_publish_broadcast_report(payload: BroadcastPublishPayload):
    return await _preview_or_publish_broadcast_core(payload, publish=True)


@router.get("/api/ui/broadcast/dispatches")
async def ui_list_broadcast_dispatches(
    group_code: Optional[str] = Query(default=None),
    limit: Optional[int] = Query(default=50)
):
    return list_broadcast_dispatches(group_code=group_code, limit=limit or 50)


# ==============================================================================
# Endpoints UI Módulo PULL (/api/ui/broadcast/pull-tasks/...)
# ==============================================================================

@router.get("/api/ui/broadcast/pull-tasks")
async def ui_list_broadcast_pull_tasks(group_code: Optional[str] = Query(default=None)):
    return list_broadcast_pull_tasks(group_code=group_code)


@router.post("/api/ui/broadcast/pull-tasks")
async def ui_create_broadcast_pull_task(payload: BroadcastPullTaskCreatePayload):
    task = create_broadcast_pull_task(
        group_code=payload.group_code,
        name=payload.name,
        endpoint_url=payload.endpoint_url,
        http_method=payload.http_method or "GET",
        headers=payload.headers,
        payload=payload.payload,
        schedule_time=payload.schedule_time or "08:00",
        schedule_days=payload.schedule_days or "1,2,3,4,5,6,7",
        timezone=payload.timezone or "America/Santiago",
        template_code=payload.template_code or "asistencia_sedes",
        send_mode=payload.send_mode or "both",
        is_active=True if payload.is_active is None else bool(payload.is_active)
    )
    return {"success": True, "task": task}


@router.put("/api/ui/broadcast/pull-tasks/{task_code}")
async def ui_update_broadcast_pull_task(task_code: str, payload: BroadcastPullTaskUpdatePayload):
    updated = update_broadcast_pull_task(
        task_code=task_code,
        name=payload.name,
        endpoint_url=payload.endpoint_url,
        http_method=payload.http_method,
        headers=payload.headers,
        payload=payload.payload,
        schedule_time=payload.schedule_time,
        schedule_days=payload.schedule_days,
        timezone=payload.timezone,
        template_code=payload.template_code,
        send_mode=payload.send_mode,
        is_active=payload.is_active
    )
    if not updated:
        raise HTTPException(status_code=404, detail="Tarea PULL no encontrada")
    return {"success": True, "task": updated}


@router.delete("/api/ui/broadcast/pull-tasks/{task_code}")
async def ui_delete_broadcast_pull_task(task_code: str):
    deleted = delete_broadcast_pull_task(task_code)
    if not deleted:
        raise HTTPException(status_code=404, detail="Tarea PULL no encontrada")
    return {"success": True, "message": "Tarea eliminada exitosamente"}


@router.post("/api/ui/broadcast/pull-tasks/{task_code}/run")
async def ui_run_broadcast_pull_task(task_code: str):
    res = await execute_broadcast_pull_task(task_code, force=True)
    return res


@router.post("/api/ui/broadcast/pull-tasks/test-endpoint")
async def ui_test_pull_endpoint(payload: PullEndpointTestPayload):
    url = (payload.endpoint_url or "").strip()
    if not url:
        raise HTTPException(status_code=400, detail="La URL del endpoint no puede estar vacía")

    method = (payload.http_method or "GET").upper()
    headers = _build_pull_hmac_headers(url, method, payload.headers or {})
    t0 = time.perf_counter()
    status_code = 0
    elapsed_ms = 0
    raw_data = None
    err_detail = ""

    try:
        async with httpx.AsyncClient(timeout=20.0, verify=False) as client:
            if method == "POST":
                resp = await client.post(url, headers=headers, json=payload.payload or {})
            else:
                resp = await client.get(url, headers=headers)
            status_code = resp.status_code
            elapsed_ms = int((time.perf_counter() - t0) * 1000)
            try:
                raw_data = resp.json()
            except Exception:
                raw_data = {"response_text": resp.text[:1000]}
            if status_code >= 400:
                err_detail = f"Endpoint respondió HTTP {status_code}: {resp.text[:300]}"
    except Exception as e:
        elapsed_ms = int((time.perf_counter() - t0) * 1000)
        err_detail = f"Error al conectar con endpoint ({type(e).__name__}): {str(e)[:300]}"

    if err_detail:
        return {
            "success": False,
            "status_code": status_code,
            "elapsed_ms": elapsed_ms,
            "error": err_detail,
            "raw_data": raw_data
        }

    preview_res = None
    try:
        report_data = raw_data if isinstance(raw_data, dict) else {"data": raw_data}
        pub_payload = BroadcastPublishPayload(
            group_code=payload.group_code or "direct_jid",
            template_code=payload.template_code or "asistencia_sedes",
            mode=payload.send_mode or "both",
            data=report_data
        )
        preview_res = await _preview_or_publish_broadcast_core(pub_payload, publish=False)
    except Exception as pe:
        preview_res = {"render_error": str(pe)}

    return {
        "success": True,
        "status_code": status_code,
        "elapsed_ms": elapsed_ms,
        "raw_data": raw_data,
        "preview": preview_res
    }
