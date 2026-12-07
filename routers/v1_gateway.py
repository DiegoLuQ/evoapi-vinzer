"""
Router Gateway Empresarial B2B /v1 para Vinzer SaaS.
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
from core.templates import _resolve_tz
from database import *

from core.workers import (
    _send_smtp_sync, send_disconnection_email_alert, handle_session_disconnection,
    render_strict_snake_case_template, _dispatch_webhook_with_retries, emit_vinzer_webhook,
    compute_quiet_hours_schedule, _process_v1_sandbox_worker, _process_v1_message_worker,
    _scheduled_queue_poller, _periodic_db_maintenance_worker
)

router = APIRouter(tags=["V1 B2B Gateway"])

# --- Contrato Gateway Empresarial /v1 para Vinzer SaaS (Push Puro, Asíncrono 202, Auth Bearer & Webhooks HMAC) ---

@router.get("/v1/health")
async def v1_gateway_health(_auth: bool = Depends(verify_v1_api_key)):
    """Estado de salud del Gateway /v1 para Vinzer (requiere Bearer API Key)."""
    try:
        res = await asyncio.wait_for(evo_client.fetch_instances(), timeout=2.0)
        instances = res.get("instances", [])
    except Exception:
        instances = []

    return {
        "status": "ok",
        "database": "postgresql" if is_using_postgres() else "sqlite",
        "typing_simulation": False,
        "rotating_residential_proxy": False,
        "network_mode": "dedicated_static_cl_isp",
        "active_shared_channel": cfg.ACTIVE_SHARED_INSTANCE,
        "backup_shared_channel": VINZER_SHARED_BACKUP_INSTANCE,
        "sandbox_mode_default": SANDBOX_MODE,
        "rate_limiting": {"channel_gap_seconds": "2.5-4.5", "per_phone_gap_seconds": 8, "api_rpm_limit": 60},
        "channels": [
            {"name": i["name"], "state": i["state"], "phone": i.get("phone_number")}
            for i in instances
        ]
    }

def _normalize_channel_mode(mode: Optional[str]) -> Optional[str]:
    if mode is None:
        return None
    m = mode.strip().lower()
    if m in ("shared", "shared_pro", "pro"):
        return "shared_pro"
    if m in ("dedicated", "dedicated_ultra", "ultra"):
        return "dedicated_ultra"
    return m

@router.post("/v1/accounts", status_code=201)
async def v1_upsert_account(
    payload: V1CreateAccountRequest,
    response: Response,
    _auth: bool = Depends(verify_v1_api_or_admin_key)
):
    """
    Registra o actualiza una cuenta de crematorio con identidad inmutable (`account_code: acc_...`)
    vinculada al ID real de Vinzer (`external_ref`).
    Responde 200 OK si ya existía (alta idempotente) o 201 Created si es nueva.
    """
    if not payload.external_ref.strip() or not payload.tenant_name.strip():
        raise HTTPException(status_code=400, detail="external_ref y tenant_name son obligatorios.")

    existing_acc = get_account_by_external_ref(payload.external_ref.strip())
    if existing_acc:
        response.status_code = 200

    acc = upsert_account(
        external_ref=payload.external_ref,
        tenant_name=payload.tenant_name,
        channel_mode=_normalize_channel_mode(payload.channel_mode) or "shared_pro",
        channel_name=payload.channel_name,
        webhook_url=payload.webhook_url,
        webhook_secret=payload.webhook_secret,
        webhook_secret_fallback=payload.webhook_secret_fallback,
        status=payload.status or "active",
        tenant_phone=payload.tenant_phone,
        fallback_to_shared=bool(payload.fallback_to_shared),
        quiet_hours_json=payload.quiet_hours_json,
        template_set=payload.template_set or "clasico_v1",
        bot_name=payload.bot_name,
        environment=payload.environment or "sandbox"
    )
    if payload.stages:
        save_account_workflow_stages(
            account_code=acc["account_code"],
            stages=payload.stages,
            opt_out_footer=payload.opt_out_footer_template,
            opt_out_keyword=payload.opt_out_keyword
        )

    safe_acc = {k: v for k, v in acc.items() if k not in ("webhook_secret", "webhook_secret_fallback")}
    return {"success": True, "account": safe_acc}

@router.put("/v1/accounts/{account_code}/workflow")
async def v1_sync_account_workflow(
    account_code: str,
    payload: V1AccountWorkflowSyncRequest,
    _auth: bool = Depends(verify_v1_api_or_admin_key)
):
    """
    Sincronización en tiempo real del catálogo de etapas dinámicas y regla STOPNOT de un crematorio.
    Vinzer envía este endpoint cada vez que el crematorio modifique su flujo operativo en el SaaS.
    """
    acc = get_account(account_code) or get_account_by_external_ref(account_code)
    if not acc:
        raise HTTPException(status_code=404, detail=f"Cuenta de crematorio '{account_code}' no encontrada.")

    save_account_workflow_stages(
        account_code=acc["account_code"],
        stages=payload.stages,
        opt_out_footer=payload.opt_out_footer_template,
        opt_out_keyword=payload.opt_out_keyword
    )
    return {
        "success": True,
        "account_code": acc["account_code"],
        "tenant_name": acc["tenant_name"],
        "stages_count": len(payload.stages),
        "message": f"Flujo operativo y {len(payload.stages)} etapas actualizadas en tiempo real para {acc['tenant_name']}."
    }

@router.patch("/v1/accounts/{account_code}")
async def v1_patch_account(account_code: str, payload: V1PatchAccountRequest, _auth: bool = Depends(verify_v1_api_or_admin_key)):
    """
    Actualiza parcialmente una cuenta de crematorio (Sección 3.1.a):
    - tenant_name: Cambio de nombre comercial
    - channel_mode: shared_pro ⇄ dedicated_ultra (también acepta 'shared' / 'dedicated')
    - channel_name: Instancia dedicada (ej. slug 'san_roque')
    - status: active / suspended (plan vencido/impago)
    - tenant_phone: Teléfono de contacto oficial del crematorio
    - fallback_to_shared: true/false si el chip ULTRA se desconecta
    - webhook_url / webhook_secret / webhook_secret_fallback: Rotación de credenciales
    """
    acc = get_account(account_code)
    if not acc:
        raise HTTPException(status_code=404, detail="Cuenta no encontrada.")
    patch_dict = payload.dict(exclude_unset=True)
    if "channel_mode" in patch_dict and patch_dict["channel_mode"] is not None:
        patch_dict["channel_mode"] = _normalize_channel_mode(patch_dict["channel_mode"])
    updated = patch_account(account_code, patch_dict)
    safe_acc = {k: v for k, v in updated.items() if k not in ("webhook_secret", "webhook_secret_fallback")}
    return {"success": True, "account": safe_acc}

@router.get("/v1/accounts")
async def v1_list_accounts(external_ref: Optional[str] = None, _auth: bool = Depends(verify_v1_api_key)):
    """Lista todas las cuentas de crematorios registradas en el gateway (filtro opcional por external_ref)."""
    accs = [{k: v for k, v in a.items() if k != "webhook_secret"} for a in list_accounts()]
    if external_ref:
        accs = [a for a in accs if a.get("external_ref") == external_ref.strip()]
    return {"success": True, "accounts": accs}

@router.get("/v1/accounts/{account_code}")
async def v1_get_account(account_code: str, _auth: bool = Depends(verify_v1_api_key)):
    """Obtiene los detalles de una cuenta por su código inmutable `acc_...`."""
    acc = get_account(account_code)
    if not acc:
        raise HTTPException(status_code=404, detail="Cuenta no encontrada.")
    safe_acc = {k: v for k, v in acc.items() if k != "webhook_secret"}
    return {"success": True, "account": safe_acc}

@router.post("/v1/accounts/{account_code}/channel/connect")
async def v1_account_channel_connect(account_code: str, _auth: bool = Depends(verify_v1_api_key)):
    """
    Crea o reconecta la instancia del chip ULTRA y devuelve el QR en base64 (Sección 3.1.b).
    Exclusivo para SuperAdmin de Vinzer al vincular el chip de un crematorio.
    """
    acc = get_account(account_code)
    if not acc:
        raise HTTPException(status_code=404, detail="Cuenta no encontrada.")
    chan = acc.get("channel_name") or f"ultra_{acc['account_code']}"

    st_resp = await evo_client.get_connection_state(chan)
    if st_resp.get("state") == "not_created":
        await evo_client.create_instance(chan)
    await evo_client.ensure_webhook_and_settings(chan)

    qr_resp = await evo_client.get_qr_code(chan)
    qr_b64 = ""
    if isinstance(qr_resp.get("qrcode"), dict):
        qr_b64 = qr_resp.get("qrcode", {}).get("base64") or ""
    elif isinstance(qr_resp.get("base64"), str):
        qr_b64 = qr_resp.get("base64")

    return {
        "success": True,
        "account_code": account_code,
        "channel_name": chan,
        "qr_base64": qr_b64,
        "expires_in": 60
    }

@router.get("/v1/accounts/{account_code}/channel")
async def v1_account_channel_status(account_code: str, _auth: bool = Depends(verify_v1_api_key)):
    """
    Consulta el estado del chip dedicado ULTRA (Sección 3.1.b):
    Retorna 'connected' / 'disconnected' / 'qr_pending', número vinculado y last_seen.
    """
    acc = get_account(account_code)
    if not acc:
        raise HTTPException(status_code=404, detail="Cuenta no encontrada.")
    chan = acc.get("channel_name")
    if not chan:
        return {"success": True, "status": "disconnected", "detail": "Canal no configurado"}

    st_resp = await evo_client.get_connection_state(chan)
    raw_state = st_resp.get("state", "disconnected")
    status_str = "connected" if raw_state == "open" else ("qr_pending" if raw_state in ["connecting", "qrcode"] else "disconnected")

    return {
        "success": True,
        "account_code": account_code,
        "channel_name": chan,
        "status": status_str,
        "state": raw_state,
        "phone_number": st_resp.get("phone_number") or st_resp.get("phone")
    }

@router.post("/v1/accounts/{account_code}/channel/disconnect")
async def v1_account_channel_disconnect(account_code: str, _auth: bool = Depends(verify_v1_api_key)):
    """Desvincula el chip ULTRA de un crematorio (Sección 3.1.b)."""
    acc = get_account(account_code)
    if not acc:
        raise HTTPException(status_code=404, detail="Cuenta no encontrada.")
    chan = acc.get("channel_name")
    if not chan:
        return {"success": True, "status": "disconnected"}
    logout_res = await evo_client.logout_instance(chan)
    return {"success": True, "account_code": account_code, "channel_name": chan, "result": logout_res}

@router.get("/v1/accounts/{account_code}/groups")
async def v1_list_account_groups(
    account_code: str,
    _auth: bool = Depends(verify_v1_api_key)
):
    """
    Lista todos los grupos de WhatsApp disponibles para el crematorio:
    1. Grupos de Difusión B2B creados y asignados en EvoAPI (broadcast_groups con client_code).
    2. Grupos nativos de WhatsApp donde el chip ULTRA es miembro (si está en modo dedicated_ultra).
    """
    acc = get_account(account_code)
    if not acc:
        raise HTTPException(status_code=404, detail="Cuenta de crematorio no encontrada.")

    # Vinzer Pedido 2.1: Solo para cuentas dedicated_ultra. En otro modo: 409 group_alerts_not_available
    if acc.get("channel_mode") != "dedicated_ultra":
        return JSONResponse(
            status_code=409,
            content={
                "success": False,
                "error_code": "group_alerts_not_available",
                "message": "Las alertas a grupos de WhatsApp solo están disponibles para el plan ULTRA (número dedicado)."
            }
        )

    cleaned_groups = []
    seen_jids = set()

    # 1. Grupos gestionados en EvoAPI asignados a esta cuenta / tenant
    candidates = list(filter(None, [account_code, acc.get("external_ref"), acc.get("name")]))
    for cand in candidates:
        for bg in list_broadcast_groups(client_code=cand):
            g_jid = bg.get("group_jid", "")
            if g_jid not in seen_jids:
                seen_jids.add(g_jid)
                p_list = bg.get("participants") or []
                cleaned_groups.append({
                    "group_code": bg.get("group_code"),
                    "jid": g_jid,
                    "name": bg.get("subject") or "Canal de Difusión",
                    "subject": bg.get("subject") or "Canal de Difusión",
                    "invite_url": bg.get("invite_url"),
                    "announce_only": bool(bg.get("announce_only", 1)),
                    "participants": len(p_list) if isinstance(p_list, list) else 2,
                    "is_admin": True,
                    "is_managed_broadcast": True
                })

    # 2. Si cuenta con chip ULTRA dedicado, consultar también los grupos vivos en Baileys
    if acc.get("channel_mode") == "dedicated_ultra":
        inst_name = acc.get("channel_name")
        if inst_name:
            try:
                st_res = await evo_client.get_connection_state(inst_name)
                if st_res.get("state") == "open":
                    res = await evo_client.fetch_all_groups(inst_name, get_participants=False)
                    if res.get("success"):
                        for g in res.get("groups", []):
                            if not isinstance(g, dict):
                                continue
                            g_jid = str(g.get("id") or g.get("jid") or "").strip()
                            if not g_jid.endswith("@g.us") or g_jid in seen_jids:
                                continue
                            seen_jids.add(g_jid)
                            g_name = str(g.get("subject") or g.get("name") or "Grupo sin nombre").strip()
                            participants = g.get("participants", [])
                            p_count = len(participants) if isinstance(participants, list) else (g.get("size") or 0)
                            is_admin = bool(g.get("isAdmin", False) or g.get("admin", False))
                            inv_url = None
                            if is_admin:
                                try:
                                    inv_res = await evo_client.get_group_invite_code(inst_name, g_jid)
                                    if inv_res.get("success") and inv_res.get("inviteUrl"):
                                        inv_url = inv_res["inviteUrl"]
                                except Exception:
                                    pass

                            cleaned_groups.append({
                                "group_code": f"jid_{g_jid.split('@')[0]}",
                                "jid": g_jid,
                                "name": g_name,
                                "subject": g_name,
                                "participants": p_count,
                                "is_admin": is_admin,
                                "invite_url": inv_url,
                                "announce_only": bool(g.get("announce", False)),
                                "is_managed_broadcast": False
                            })
            except Exception as e:
                print(f"[v1_list_account_groups] Warning consultando grupos nativos de chip: {e}")

    return {
        "success": True,
        "account_code": account_code,
        "total": len(cleaned_groups),
        "groups": cleaned_groups
    }

@router.get("/v1/accounts/{account_code}/groups/{group_jid:path}")
async def v1_get_account_group(
    account_code: str,
    group_jid: str,
    _auth: bool = Depends(verify_v1_api_key)
):
    """
    Valida un JID o group_code específico para una cuenta de crematorio.
    Retorna el grupo si existe y está asignado, o 404 not_group_member si no está.
    """
    acc = get_account(account_code)
    if not acc:
        raise HTTPException(status_code=404, detail="Cuenta de crematorio no encontrada.")

    # Vinzer Pedido 2.1: Solo para cuentas dedicated_ultra
    if acc.get("channel_mode") != "dedicated_ultra":
        return JSONResponse(
            status_code=409,
            content={
                "success": False,
                "error_code": "group_alerts_not_available",
                "message": "Las alertas a grupos de WhatsApp solo están disponibles para el plan ULTRA (número dedicado)."
            }
        )

    clean_jid = group_jid.strip()

    # 1. Verificar si coincide con un grupo de difusión gestionado en EvoAPI
    candidates = list(filter(None, [account_code, acc.get("external_ref"), acc.get("name")]))
    for cand in candidates:
        for bg in list_broadcast_groups(client_code=cand):
            if bg.get("group_code") == clean_jid or bg.get("group_jid") == clean_jid:
                return {
                    "success": True,
                    "group": {
                        "group_code": bg.get("group_code"),
                        "jid": bg.get("group_jid"),
                        "name": bg.get("subject") or "Canal de Difusión",
                        "subject": bg.get("subject") or "Canal de Difusión",
                        "invite_url": bg.get("invite_url"),
                        "announce_only": bool(bg.get("announce_only", 1)),
                        "is_admin": True,
                        "is_managed_broadcast": True
                    }
                }

    # 2. Si cuenta con chip ULTRA dedicado, verificar en grupos nativos de Baileys
    if acc.get("channel_mode") == "dedicated_ultra":
        inst_name = acc.get("channel_name")
        if inst_name:
            try:
                res = await evo_client.fetch_all_groups(inst_name, get_participants=False)
                if res.get("success"):
                    for g in res.get("groups", []):
                        if not isinstance(g, dict):
                            continue
                        g_jid = str(g.get("id") or g.get("jid") or "").strip()
                        if g_jid.lower() == clean_jid.lower():
                            p_list = g.get("participants", [])
                            is_admin = bool(g.get("isAdmin", False) or g.get("admin", False))
                            inv_url = None
                            if is_admin:
                                try:
                                    inv_res = await evo_client.get_group_invite_code(inst_name, g_jid)
                                    if inv_res.get("success") and inv_res.get("inviteUrl"):
                                        inv_url = inv_res["inviteUrl"]
                                except Exception:
                                    pass
                            return {
                                "success": True,
                                "group": {
                                    "group_code": f"jid_{g_jid.split('@')[0]}",
                                    "jid": g_jid,
                                    "name": str(g.get("subject") or g.get("name") or "Grupo sin nombre").strip(),
                                    "participants": len(p_list) if isinstance(p_list, list) else (g.get("size") or 0),
                                    "is_admin": is_admin,
                                    "invite_url": inv_url,
                                    "announce_only": bool(g.get("announce", False)),
                                    "is_managed_broadcast": False
                                }
                            }
            except Exception as e:
                print(f"[v1_get_account_group] Error consultando Baileys: {e}")

    return JSONResponse(
        status_code=404,
        content={
            "success": False,
            "error_code": "not_group_member",
            "message": f"El grupo '{group_jid}' no está asignado ni disponible para esta cuenta."
        }
    )

@router.get("/v1/templates")
async def v1_list_templates(_auth: bool = Depends(verify_v1_api_key)):
    """Catálogo de juegos de plantillas disponibles en EvoAPI (Sección 3.2 V2.10)."""
    return {
        "success": True,
        "default_template_set": "clasico_v1",
        "template_sets": [
            {
                "set_id": "clasico_v1",
                "name": "Clásico V1",
                "description": "Textos estándar sobrios y directos para notificaciones operativas",
                "templates": V1_TEMPLATE_SETS["clasico_v1"]
            },
            {
                "set_id": "angelito_v1",
                "name": "El Angelito V1",
                "description": "Voz cálida de asistente virtual empático para crematorios de mascotas",
                "templates": V1_TEMPLATE_SETS["angelito_v1"]
            }
        ]
    }

@router.get("/v1/channels/active")
async def v1_get_active_channel(
    account_code: Optional[str] = None,
    _auth: bool = Depends(verify_v1_api_key)
):
    """
    Retorna el canal activo y el número telefónico para armar el enlace wa.me (Sección 3.6 V2.10).
    Ligero y cacheable por Vinzer cada 5 minutos.
    """
    acc = get_account(account_code) if account_code else None
    default_chan = cfg.ACTIVE_SHARED_INSTANCE

    if acc and acc.get("channel_mode") == "dedicated_ultra":
        chan = acc.get("channel_name")
        if chan:
            try:
                st = await evo_client.get_connection_state(chan)
                if st.get("state") == "open":
                    return {
                        "success": True,
                        "account_code": account_code,
                        "channel": "dedicated_ultra",
                        "channel_name": chan,
                        "phone": st.get("phone_number") or acc.get("tenant_phone") or BOT_PHONE,
                        "state": "open",
                        "status": "connected"
                    }
            except Exception:
                pass
        if acc.get("fallback_to_shared"):
            return {
                "success": True,
                "account_code": account_code,
                "channel": "shared_pro",
                "channel_name": default_chan,
                "phone": BOT_PHONE,
                "state": "open",
                "status": "connected",
                "fallback_applied": True
            }
        return {
            "success": True,
            "account_code": account_code,
            "channel": "dedicated_ultra",
            "channel_name": chan or "ultra_unknown",
            "phone": acc.get("tenant_phone") or BOT_PHONE,
            "state": "disconnected",
            "status": "disconnected"
        }

    # Canal Compartido PRO
    real_phone = BOT_PHONE
    real_state = "open"
    real_status = "connected"
    target_name = default_chan
    try:
        inst_res = await evo_client.fetch_instances()
        raw_instances = inst_res.get("instances", [])
        if raw_instances:
            found = next((x for x in raw_instances if x["name"] == default_chan), None)
            if not found:
                found = next((x for x in raw_instances if x.get("state") == "open"), raw_instances[0])
            if found:
                target_name = found.get("name", default_chan)
                real_state = found.get("state", "disconnected")
                real_status = "connected" if real_state == "open" else "disconnected"
                if found.get("phone_number"):
                    real_phone = found["phone_number"]
        else:
            real_state = "disconnected"
            real_status = "disconnected"
            real_phone = None
    except Exception:
        pass

    return {
        "success": True,
        "account_code": account_code,
        "channel": "shared_pro",
        "channel_name": target_name,
        "phone": real_phone,
        "state": real_state,
        "status": real_status
    }

@router.post("/v1/contacts/{phone}/opt-in")
async def v1_contact_opt_in_endpoint(
    phone: str,
    payload: Optional[V1OptInRequest] = None,
    _auth: bool = Depends(verify_v1_api_key)
):
    """
    Reactiva notificaciones de un contacto exclusivamente para la cuenta especificada (Sección 3.4 V2.10).
    Aplica a la cuenta del crematorio cuando una familia con baja previa vuelve a escribir con un código de activación.
    """
    if not payload or not payload.account_code or not payload.account_code.strip():
        return JSONResponse(
            status_code=422,
            content={
                "success": False,
                "error_code": "account_code_required",
                "message": "Es obligatorio especificar 'account_code' para limitar la reactivación estrictamente al crematorio correspondiente y evitar reactivaciones globales erróneas."
            }
        )

    clean_p = sanitize_phone(phone)
    acc_code = payload.account_code.strip()
    acc_obj = get_account(acc_code)
    if not acc_obj:
        return JSONResponse(
            status_code=404,
            content={
                "success": False,
                "error_code": "account_not_found",
                "message": f"La cuenta '{acc_code}' no existe."
            }
        )

    was_opted_out = bool(is_contact_opted_out_for_account(acc_code, clean_p))
    set_account_opt_out(acc_code, clean_p, opted_out=False)

    occ_now = now_santiago_iso()
    await emit_vinzer_webhook("contact.opted_in", {
        "account_code": acc_code,
        "external_ref": acc_obj.get("external_ref"),
        "phone": clean_p,
        "keyword": "OPT_IN",
        "occurred_at": occ_now,
        "scope": "order",
        "reason": payload.reason if payload and payload.reason else "family_activation",
        "inbound_message_id": payload.inbound_message_id if payload else None
    }, account=acc_obj)

    return {
        "success": True,
        "phone": clean_p,
        "account_code": acc_code,
        "status": "opted_in",
        "previously_opted_out": was_opted_out,
        "message": f"Contacto reactivado exitosamente para la cuenta {acc_code}."
    }

@router.get("/v1/accounts/{account_code}/stats")
async def v1_account_stats(
    account_code: str,
    from_date: Optional[str] = None,
    to_date: Optional[str] = None,
    _auth: bool = Depends(verify_v1_api_key)
):
    """Métricas por cuenta para limitar y cobrar por plan en Vinzer (Sección 4.5)."""
    acc = get_account(account_code)
    if not acc:
        raise HTTPException(status_code=404, detail="Cuenta no encontrada.")
    return {"success": True, **get_account_stats(account_code, from_date, to_date)}

@router.post("/v1/messages", status_code=202)
async def v1_enqueue_message(
    payload: V1SendMessageRequest,
    idempotency_key: Optional[str] = Header(default=None, alias="Idempotency-Key"),
    x_sandbox_mode: Optional[str] = Header(default=None, alias="X-Sandbox-Mode"),
    _auth: bool = Depends(verify_v1_api_key)
):
    """
    Despacho asíncrono (202 Accepted) de notificaciones Vinzer -> EvoAPI:
    - Control de Idempotencia estricto por clave (TTL 24h).
    - Validación de estado de cuenta (423 si 'suspended').
    - Validación de formato telefónico estricto 569XXXXXXXX (422 invalid_number).
    - Cortafuegos Opt-Out inmediato (409 contact_opted_out).
    - Modo Sandbox (X-Sandbox-Mode: true o prefijo sandbox_ o rango 5690000XXXX).
    - Extracción automática de `{event_time}` desde `metadata.event_at` (America/Santiago).
    - Coalescencia nocturna con emisión de webhook `message.superseded`.
    """
    # 1. Control estricto de Idempotencia (con verificación de payload_hash)
    req_hash = hashlib.sha256(
        json.dumps(payload.dict(exclude_unset=True), sort_keys=True, ensure_ascii=False).encode("utf-8")
    ).hexdigest()

    if idempotency_key:
        existing_msg = get_v1_message_by_idempotency(idempotency_key)
        if existing_msg:
            if existing_msg.get("payload_hash") and existing_msg["payload_hash"] != req_hash:
                return JSONResponse(
                    status_code=422,
                    content={
                        "success": False,
                        "error_code": "idempotency_conflict",
                        "message": "La clave Idempotency-Key ya fue utilizada en las últimas 24h con un payload diferente."
                    }
                )
            return JSONResponse(
                status_code=202,
                content={
                    "success": True,
                    "idempotent_replay": True,
                    "message_id": existing_msg["message_id"],
                    "status": existing_msg["status"],
                    "account_code": existing_msg["account_code"],
                    "channel_used": existing_msg.get("channel_used") or "shared_pro",
                    "fallback_applied": bool(existing_msg.get("fallback_applied")),
                    "metadata": existing_msg.get("metadata") or {
                        "order_id": existing_msg.get("order_id"),
                        "event_at": existing_msg.get("event_at")
                    }
                }
            )

    # 2. Resolver cuenta inmutable (`account_code` o `external_ref`)
    account = None
    if payload.account_code:
        account = get_account(payload.account_code)
    elif payload.external_ref:
        account = get_account_by_external_ref(payload.external_ref)

    if not account:
        raise HTTPException(
            status_code=404,
            detail="Cuenta de crematorio no encontrada. Regístrala primero en POST /v1/accounts."
        )

    # 2.A Rate Limit por cuenta (60 peticiones/minuto -> 429 con Retry-After: 5)
    if not check_account_rate_limit(account["account_code"], max_rpm=60):
        return JSONResponse(
            status_code=429,
            headers={"Retry-After": "5"},
            content={
                "success": False,
                "error_code": "rate_limit_exceeded",
                "message": "Límite de 60 peticiones por minuto superado para esta cuenta. Reintenta en 5 segundos."
            }
        )

    # 2.B Validación de Estado de Cuenta (active / suspended - Sección 3.1.a)
    if (account.get("status") or "active").lower() == "suspended":
        return JSONResponse(
            status_code=423,
            content={
                "success": False,
                "error_code": "account_suspended",
                "message": "La cuenta del crematorio se encuentra suspendida por plan inactivo o pago pendiente."
            }
        )

    # 3. Validación de Destino (569XXXXXXXX o JID de Grupo @g.us)
    raw_to = str(payload.to).strip()
    is_group = raw_to.endswith("@g.us")

    if is_group:
        # Alertas a grupos solo permitidas en plan ULTRA con chip propio (Pedido Vinzer 1)
        if account.get("channel_mode") != "dedicated_ultra":
            return JSONResponse(
                status_code=409,
                content={
                    "success": False,
                    "error_code": "group_alerts_not_available",
                    "message": "Las alertas a grupos de WhatsApp solo están disponibles para el plan ULTRA (número dedicado)."
                }
            )
        phone = raw_to
    else:
        if not (raw_to.isdigit() and len(raw_to) == 11 and raw_to.startswith("569")):
            return JSONResponse(
                status_code=422,
                content={
                    "success": False,
                    "error_code": "invalid_number",
                    "message": f"El formato requerido es 569XXXXXXXX (11 dígitos, solo números, comenzando con 569). Recibido: '{payload.to}'."
                }
            )
        phone = raw_to

    # 3.B Validación de Sandbox en Producción
    wants_sandbox = (
        (x_sandbox_mode and x_sandbox_mode.strip().lower() == "true")
        or account["account_code"].startswith("sandbox_")
        or (account.get("external_ref") or "").startswith("sandbox_")
        or phone.startswith("5690000")
    )
    if wants_sandbox and not ALLOW_SANDBOX:
        return JSONResponse(
            status_code=400,
            content={
                "success": False,
                "error_code": "sandbox_disabled_in_production",
                "message": "El modo Sandbox está deshabilitado en el ambiente de producción."
            }
        )

    # 4. Cortafuegos Opt-Out y Orden Finalizada (Solo para chats individuales con tutores, no para grupos de staff)
    order_id = payload.metadata.get("order_id") if isinstance(payload.metadata, dict) else (payload.metadata.order_id if payload.metadata else None)
    if not is_group:
        opt_out_rec = is_contact_opted_out_for_account(account["account_code"], phone)
        if opt_out_rec:
            return JSONResponse(
                status_code=409,
                content={
                    "success": False,
                    "error_code": "contact_opted_out",
                    "account_code": account["account_code"],
                    "external_ref": account["external_ref"],
                    "phone": phone,
                    "opted_out_at": opt_out_rec.get("opted_out_at"),
                    "keyword": opt_out_rec.get("keyword_used") or "BAJA",
                    "message": f"El contacto solicitó baja de notificaciones para {account['tenant_name']} (opt-out activo)."
                }
            )

        if order_id and is_v1_order_completed(account["account_code"], order_id):
            return JSONResponse(
                status_code=409,
                content={
                    "success": False,
                    "error_code": "order_completed",
                    "account_code": account["account_code"],
                    "order_id": order_id,
                    "message": (
                        f"La orden {order_id} ya se encuentra finalizada y entregada. El servicio concluyó "
                        "y no se envían más notificaciones para respetar a la familia. "
                        f"Para reabrirla usa DELETE /v1/accounts/{account['account_code']}/orders/{order_id}/completion."
                    )
                }
            )

    # 5. Selección de canal y gestión de Fallback en ULTRA (Sección 3.1.d)
    default_chan = cfg.ACTIVE_SHARED_INSTANCE
    target_channel = (account.get("channel_name") or default_chan).strip()
    if account.get("channel_mode") == "shared_pro":
        target_channel = default_chan
    channel_used = "shared_pro" if account.get("channel_mode") == "shared_pro" else "dedicated_ultra"
    fell_back_to_shared = False

    if account.get("channel_mode") == "dedicated_ultra":
        is_open = False
        try:
            st_res = await evo_client.get_connection_state(target_channel)
            is_open = (st_res.get("state") == "open")
        except Exception:
            is_open = False

        if not is_open:
            if is_group:
                # Pedido Vinzer 1.1: PROHIBIDO fallback a compartido para mensajes a grupos
                return JSONResponse(
                    status_code=409,
                    content={
                        "success": False,
                        "error_code": "channel_disconnected",
                        "message": "El chip del crematorio no está conectado."
                    }
                )
            if account.get("fallback_to_shared") is True or account.get("fallback_to_shared") == 1:
                target_channel = default_chan
                channel_used = "shared_pro"
                fell_back_to_shared = True

        # Pedido Vinzer 1.2: Validar si el chip es miembro del grupo
        if is_group and is_open:
            try:
                grps_res = await evo_client.fetch_all_groups(target_channel, get_participants=False)
                if grps_res.get("success"):
                    member_jids = [
                        str(g.get("id") or g.get("jid") or "").strip().lower()
                        for g in grps_res.get("groups", [])
                        if isinstance(g, dict)
                    ]
                    if member_jids and phone.lower() not in member_jids:
                        return JSONResponse(
                            status_code=404,
                            content={
                                "success": False,
                                "error_code": "not_group_member",
                                "message": "El número no es miembro del grupo indicado."
                            }
                        )
            except Exception:
                pass

    # 6. Regla de Canal Compartido (Plan PRO = Siempre Plantilla):
    # Si sale por el número compartido (PRO o fallback desde ULTRA), se exige plantilla estándar `step_update`.
    effective_template = payload.template
    if channel_used == "shared_pro" and not effective_template:
        if fell_back_to_shared and payload.variables:
            # En fallback ULTRA -> PRO, ignoramos el texto libre del operador y forzamos la plantilla segura step_update
            effective_template = "step_update"
        else:
            return JSONResponse(
                status_code=422,
                content={
                    "success": False,
                    "error_code": "template_required",
                    "message": (
                        "En el canal compartido (Plan PRO o fallback a PRO) es obligatorio el uso de plantilla estándar "
                        "(ej. 'template': 'step_update') para proteger el número común de Vinzer. "
                        "El texto libre está reservado exclusivamente para canales dedicados (Plan ULTRA)."
                    )
                }
            )

    # 6.B Protección de Ambiente de Pruebas: Whitelist por Crematorio (Sandbox vs Producción)
    acc_env = (account.get("environment") or "sandbox").strip().lower()
    if acc_env == "sandbox" and not wants_sandbox and not is_group and not is_phone_whitelisted(phone):
        allowed_list = [item["phone"] for item in get_whitelist_numbers() if item.get("is_active")]
        return JSONResponse(
            status_code=422,
            content={
                "success": False,
                "error_code": "sandbox_recipient_not_allowed",
                "account_code": account["account_code"],
                "account_environment": "sandbox",
                "message": (
                    f"Ambiente de pruebas protegido: el crematorio '{account['tenant_name']}' se encuentra en MODO PRUEBAS (Sandbox). "
                    f"El destinatario '{phone}' no está en la Whitelist autorizada ({', '.join(allowed_list)}). "
                    "Para realizar pruebas, agrega este número a la Whitelist en el panel de EvoAPI, "
                    "o pasa el crematorio a MODO PRODUCCIÓN desde la pestaña Cuentas & Negocios para despachar a familias reales."
                )
            }
        )

    # 7. Resolver texto de plantilla o mensaje (Soporte V2.10 Template Sets)
    raw_text = ""
    tpl_used = None
    tset_used = (payload.template_set or account.get("template_set") or "clasico_v1").strip().lower()
    active_set = V1_TEMPLATE_SETS.get(tset_used, V1_TEMPLATE_SETS["clasico_v1"])

    if effective_template:
        tpl_key = effective_template.strip().lower()

        # Extraemos posibles nombres o códigos de etapa enviados en variables o metadata
        vars_dict = payload.variables or {}
        meta_dict = payload.metadata if isinstance(payload.metadata, dict) else (payload.metadata.dict() if payload.metadata and hasattr(payload.metadata, "dict") else {})
        candidate_stage = str(
            vars_dict.get("step_name")
            or vars_dict.get("stage_name")
            or vars_dict.get("stage")
            or vars_dict.get("stage_code")
            or vars_dict.get("fase")
            or meta_dict.get("step_name")
            or meta_dict.get("stage_name")
            or meta_dict.get("stage")
            or meta_dict.get("stage_code")
            or ""
        ).strip().lower()

        # 7.A Buscar plantilla en las etapas operativas personalizadas del crematorio
        conn_st = get_db()
        cur_st = conn_st.cursor()
        st_row = None

        # 1. Si viene un nombre/código de etapa específico (ej. "Solicitud", "vz_step_38"), priorizamos esa etapa
        if candidate_stage:
            cur_st.execute("""
                SELECT message_template FROM workflow_stages
                WHERE tenant_code = ? AND (LOWER(stage_name) = ? OR LOWER(stage_code) = ?)
                LIMIT 1
            """, (account["account_code"], candidate_stage, candidate_stage))
            st_row = cur_st.fetchone()

        # 2. Si no encontró por variable, busca por el tpl_key en etapas del crematorio
        if not st_row:
            cur_st.execute("""
                SELECT message_template FROM workflow_stages
                WHERE tenant_code = ? AND (LOWER(stage_code) = ? OR LOWER(stage_code) = ? OR LOWER(stage_name) = ?)
                LIMIT 1
            """, (account["account_code"], tpl_key, f"fase_{tpl_key}", tpl_key))
            st_row = cur_st.fetchone()

        # 3. Si no hay etapa propia pero viene candidate_stage, buscar en default
        if not st_row and candidate_stage:
            cur_st.execute("""
                SELECT message_template FROM workflow_stages
                WHERE tenant_code = 'default' AND (LOWER(stage_name) = ? OR LOWER(stage_code) = ?)
                LIMIT 1
            """, (candidate_stage, candidate_stage))
            st_row = cur_st.fetchone()

        # 4. Fallback a default por tpl_key
        if not st_row:
            cur_st.execute("""
                SELECT message_template FROM workflow_stages
                WHERE tenant_code = 'default' AND (LOWER(stage_code) = ? OR LOWER(stage_code) = ?)
                LIMIT 1
            """, (tpl_key, f"step_{tpl_key}"))
            st_row = cur_st.fetchone()
        conn_st.close()

        # 7.B Revisar si el crematorio tiene un mensaje del sistema personalizado en accounts.system_messages_json
        custom_sys_msg = None
        if account.get("system_messages_json"):
            try:
                c_msgs = json.loads(account["system_messages_json"]) if isinstance(account["system_messages_json"], str) else account["system_messages_json"]
                if isinstance(c_msgs, dict) and c_msgs.get(tpl_key) and str(c_msgs[tpl_key]).strip():
                    custom_sys_msg = str(c_msgs[tpl_key]).strip()
            except Exception:
                pass

        if st_row and st_row.get("message_template"):
            raw_text = st_row["message_template"]
            tpl_used = tpl_key
        elif custom_sys_msg:
            raw_text = custom_sys_msg
            tpl_used = tpl_key
        elif tpl_key in active_set:
            raw_text = active_set[tpl_key]
            tpl_used = tpl_key
        else:
            return JSONResponse(
                status_code=422,
                content={
                    "success": False,
                    "error_code": "template_not_found",
                    "template": tpl_key,
                    "template_set": tset_used,
                    "message": f"Plantilla o etapa '{tpl_key}' no encontrada para el crematorio {account['tenant_name']}. Claves disponibles: {list(active_set.keys())}"
                }
            )
        tpl_used = tpl_key
    elif payload.message and payload.message.strip():
        raw_text = payload.message.strip()
    else:
        return JSONResponse(
            status_code=422,
            content={
                "success": False,
                "error_code": "template_required",
                "message": "Debes enviar 'template' o 'message'."
            }
        )

    # 7.B Cooldown estricto Anti-Spam para plantillas de auto-reply (máximo 1 cada 1 hora por número)
    if tpl_used in ("auto_reply", "unknown_reply"):
        if is_internal_system_phone(phone):
            return JSONResponse(
                status_code=202,
                content={
                    "success": True,
                    "suppressed": True,
                    "status": "suppressed",
                    "account_code": account["account_code"],
                    "to": phone,
                    "message": "Auto-reply silenciado por regla anti-bucle: el destinatario es un número de chip interno del sistema."
                }
            )
        if not should_send_inbound_auto_reply(phone, target_channel, throttle_hours=1.0):
            return JSONResponse(
                status_code=202,
                content={
                    "success": True,
                    "throttled": True,
                    "status": "throttled",
                    "account_code": account["account_code"],
                    "to": phone,
                    "message": "Auto-reply silenciado por cooldown anti-spam (máximo 1 respuesta automática cada 1 hora por número)."
                }
            )
        record_inbound_auto_reply(phone, target_channel, account["account_code"])

    # 8. Horario Permitido (08:30 a 21:30 en `timezone`)
    is_immediate_tpl = tpl_used in ("welcome", "code_invalid", "auto_reply")
    is_send_now = bool(is_group or payload.send_now or is_immediate_tpl or (isinstance(payload.metadata, dict) and payload.metadata.get("send_now")) or (hasattr(payload.metadata, "send_now") and payload.metadata.send_now))
    is_order_final = bool(payload.is_final or (isinstance(payload.metadata, dict) and payload.metadata.get("is_final")) or (hasattr(payload.metadata, "is_final") and payload.metadata.is_final))
    tz_eff = payload.timezone or "America/Santiago"
    scheduled_for = None if is_send_now else compute_quiet_hours_schedule(account, tz_override=tz_eff)
    ref_dispatch_dt = datetime.fromisoformat(scheduled_for) if scheduled_for else datetime.now(_resolve_tz(tz_eff))

    # 9. Renderizado V2.10
    vars_dict = dict(payload.variables or {})
    raw_meta_dict = dict(payload.metadata) if isinstance(payload.metadata, dict) else (payload.metadata.dict(exclude_unset=True) if payload.metadata else {})
    event_at = raw_meta_dict.get("event_at")
    if event_at:
        vars_dict.setdefault("event_at", event_at)
        vars_dict.setdefault("event_time", format_santiago_event_time(event_at, tz_name=tz_eff, reference_dt=ref_dispatch_dt))
    else:
        vars_dict.setdefault("event_time", format_santiago_event_time(None, tz_name=tz_eff, reference_dt=ref_dispatch_dt))

    rendered = render_template_v210(raw_text, vars_dict, account=account)

    # 10. Pie de baja opcional (solo para chats individuales con familias, nunca en alertas internas de grupos)
    if not is_group and payload.include_opt_out_footer:
        has_prior = has_order_sent_previous_notifications(account["account_code"], order_id) if order_id else False
        if not has_prior and "baja" not in rendered.lower():
            footer_text = active_set.get("opt_out_confirm", V1_OPT_OUT_FOOTER_DEFAULT)
            rendered = f"{rendered}\n\n{footer_text}"

    # 11. Validar enlaces seguros (soporta URLs largas de hasta 500 caracteres)
    is_safe, link_err = shield.validate_safe_links(rendered)
    if not is_safe:
        raise HTTPException(status_code=400, detail={"error_code": "unsafe_links", "message": link_err})

    superseded_rows = []
    if scheduled_for:
        msg_status = "deferred"
        if order_id:
            superseded_rows = supersede_deferred_messages(account["account_code"], order_id)
        delay_seconds = max(0.0, (datetime.fromisoformat(scheduled_for) - datetime.now(_resolve_tz(tz_eff))).total_seconds())
    else:
        msg_status = "queued"
        delay_seconds = 0.0

    # 12. Persistir en cola asíncrona con metadata íntegra y responder 202 Accepted inmediato
    meta_json_str = json.dumps(raw_meta_dict, ensure_ascii=False)
    queued_msg = create_v1_message(
        account_code=account["account_code"],
        external_ref=account["external_ref"],
        order_id=order_id,
        channel_name=target_channel,
        to_phone=phone,
        template_name=tpl_used,
        rendered_text=rendered,
        event_at=event_at,
        idempotency_key=idempotency_key.strip() if idempotency_key else None,
        channel_used=channel_used,
        quoted_message_id=payload.reply_to.strip() if payload.reply_to else None,
        status=msg_status,
        scheduled_for=scheduled_for,
        metadata_json=meta_json_str,
        fallback_applied=fell_back_to_shared,
        payload_hash=req_hash
    )

    for sup in superseded_rows:
        await emit_vinzer_webhook("message.superseded", {
            "message_id": sup["message_id"],
            "superseded_by_message_id": queued_msg["message_id"],
            "account_code": account["account_code"],
            "external_ref": account["external_ref"],
            "order_id": order_id,
            "phone": sup["to_phone"],
            "to": sup["to_phone"],
            "status": "superseded",
            "channel_used": sup.get("channel_used") or "shared_pro",
            "fallback_applied": bool(sup.get("fallback_applied")),
            "error_code": None,
            "reason": "superseded_by_newer_order_event",
            "metadata": sup.get("metadata") or {"order_id": order_id}
        }, account=account)

    # Si la etapa es explícitamente la final (is_final is True), marcar la orden como completada
    if order_id and is_order_final:
        mark_v1_order_completed(account["account_code"], order_id, phone)

    is_sandbox = (
        SANDBOX_MODE
        or (x_sandbox_mode and x_sandbox_mode.strip().lower() == "true")
        or account["account_code"].startswith("sandbox_")
        or (account.get("external_ref") or "").startswith("sandbox_")
        or phone.startswith("5690000")
    )

    if is_sandbox:
        asyncio.create_task(_process_v1_sandbox_worker(queued_msg["message_id"], account, delay_seconds=delay_seconds))
    else:
        asyncio.create_task(_process_v1_message_worker(queued_msg["message_id"], account, delay_seconds=delay_seconds))

    resp_content = {
        "success": True,
        "message_id": queued_msg["message_id"],
        "status": msg_status,
        "account_code": account["account_code"],
        "external_ref": account["external_ref"],
        "channel_used": channel_used,
        "fallback_applied": fell_back_to_shared,
        "sandbox": bool(is_sandbox),
        "metadata": raw_meta_dict
    }
    if scheduled_for:
        resp_content["scheduled_for"] = scheduled_for

    return JSONResponse(status_code=202, content=resp_content)

@router.get("/v1/messages/{message_id}")
async def v1_get_message_status(message_id: str, _auth: bool = Depends(verify_v1_api_key)):
    """Consulta el estado actual (`queued`, `deferred`, `superseded`, `sent`, `delivered`, `read`, `failed`) de un mensaje."""
    msg = get_v1_message(message_id)
    if not msg:
        raise HTTPException(status_code=404, detail="Mensaje no encontrado.")
    return {"success": True, "message": msg}

@router.delete("/v1/accounts/{account_code}/orders/{order_id}/completion")
async def v1_reopen_order(account_code: str, order_id: str, _auth: bool = Depends(verify_v1_api_key)):
    """
    Endpoint único para reabrir una orden finalizada en la cuenta `account_code` (Sección 3.3).
    """
    acc = get_account(account_code)
    if not acc:
        raise HTTPException(status_code=404, detail="Cuenta no encontrada.")
    clean_ord = order_id.strip()
    deleted = delete_completed_order(account_code.strip(), clean_ord)
    return {
        "success": True,
        "account_code": account_code.strip(),
        "order_id": clean_ord,
        "status": "reopened",
        "was_completed": deleted,
        "message": f"Orden {clean_ord} reabierta con éxito para {acc['tenant_name']}. Se permiten nuevos despachos."
    }

@router.get("/v1/events")
async def v1_list_events(
    since: Optional[str] = None,
    cursor: Optional[str] = None,
    account_code: Optional[str] = None,
    limit: int = 100,
    _auth: bool = Depends(verify_v1_api_key)
):
    """
    Endpoint de recuperación de eventos salientes ante caídas de Vinzer (Sección 5).
    Soporta paginación determinista por cursor (`cursor` / `next_cursor`) y retención de 90 días.
    """
    page = list_v1_events(since=since, cursor_str=cursor, account_code=account_code, limit=limit)
    parsed = []
    for ev in page["items"]:
        try:
            body_obj = json.loads(ev.get("payload_json") or "{}")
        except Exception:
            body_obj = {}
        parsed.append({
            "event_id": ev["event_id"],
            "event_type": ev["event_type"],
            "account_code": ev.get("account_code"),
            "status": ev["status"],
            "attempts": ev.get("attempts", 0),
            "last_error": ev.get("last_error"),
            "created_at": ev["created_at"],
            "delivered_at": ev.get("delivered_at"),
            "payload": body_obj
        })
    return {
        "success": True,
        "count": len(parsed),
        "has_more": page["has_more"],
        "next_cursor": page["next_cursor"],
        "events": parsed
    }

@router.post("/v1/sandbox/simulate-inbound")
async def v1_sandbox_simulate_inbound(
    payload: V1SandboxInboundRequest,
    _auth: bool = Depends(verify_v1_api_key)
):
    """Simula un mensaje entrante de familia sin enviar WhatsApps reales (solo en ambiente Sandbox)."""
    if not ALLOW_SANDBOX:
        return JSONResponse(
            status_code=400,
            content={
                "success": False,
                "error_code": "sandbox_disabled_in_production",
                "message": "La simulación Sandbox está deshabilitada en el ambiente de producción."
            }
        )
    raw_p = payload.phone or payload.from_phone or "56912345678"
    clean_phone = sanitize_phone(raw_p)
    inst = (payload.instance or payload.channel or cfg.ACTIVE_SHARED_INSTANCE).strip()
    routed = resolve_inbound_routing(
        clean_phone,
        inst,
        quoted_stanza_id=payload.quoted_message_id,
        shared_channels=list(SHARED_CHANNELS_POOL)
    )
    if payload.account_code and not routed.get("account_code"):
        routed["account_code"] = payload.account_code
        acc_manual = get_account(payload.account_code)
        if acc_manual:
            routed["external_ref"] = acc_manual.get("external_ref")

    save_chat_message(clean_phone, direction="incoming", content_text=payload.text, media_type="text")
    opt_match = check_inbound_opt_out_match(payload.text)

    if opt_match:
        kw_used = opt_match.get("opt_out_keyword", "BAJA")
        affected = []
        if routed.get("account_code"):
            set_account_opt_out(routed["account_code"], clean_phone, opted_out=True, keyword_used=kw_used)
            acc = get_account(routed["account_code"])
            if acc:
                affected.append(acc)
        else:
            for ac_code in get_accounts_messaging_phone_in_days(clean_phone, inst, days=30):
                set_account_opt_out(ac_code, clean_phone, opted_out=True, keyword_used=kw_used)
                acc = get_account(ac_code)
                if acc:
                    affected.append(acc)
        opt_scope = "order" if routed.get("account_code") else "ambiguous"
        occ_sb = now_santiago_iso()
        for aff in affected:
            await emit_vinzer_webhook("contact.opted_out", {
                "account_code": aff["account_code"],
                "external_ref": aff.get("external_ref"),
                "phone": clean_phone,
                "keyword": kw_used,
                "occurred_at": occ_sb,
                "scope": opt_scope,
                "routing": routed.get("routing"),
                "sandbox": True,
                "metadata": {"order_id": routed.get("order_id")}
            }, account=aff)
        return {
            "success": True,
            "sandbox": True,
            "simulated": True,
            "action": "contact_opted_out",
            "event_type": "contact.opted_out",
            "scope": opt_scope,
            "affected_accounts": len(affected),
            "routing": routed
        }

    acc = get_account(routed["account_code"]) if routed.get("account_code") else None
    rec_sb = now_santiago_iso()
    msg_id = f"in_sim_{secrets.token_hex(6)}"
    event_data = {
        "message_id": msg_id,
        "account_code": routed.get("account_code"),
        "external_ref": routed.get("external_ref"),
        "phone": clean_phone,
        "from": clean_phone,
        "push_name": payload.push_name or "Familia",
        "type": "text",
        "text": payload.text,
        "channel": "shared_pro" if inst in SHARED_CHANNELS_POOL else "dedicated_ultra",
        "channel_name": inst,
        "routing": routed.get("routing"),
        "in_reply_to": routed.get("quoted_message_id"),
        "quoted_message_id": routed.get("quoted_message_id"),
        "received_at": rec_sb,
        "sandbox": True,
        "metadata": {"order_id": routed.get("order_id")}
    }

    await emit_vinzer_webhook("message.inbound", event_data, account=acc)

    return {
        "success": True,
        "sandbox": True,
        "simulated": True,
        "action": "message.inbound",
        "event_type": "message.inbound",
        "message_id": msg_id,
        "routing": routed,
        "data": event_data
    }

@router.post("/v1/templates/preview")
async def v1_preview_template(
    payload: V1TemplatePreviewRequest,
    _auth: bool = Depends(verify_v1_api_key)
):
    """Genera la vista previa exacta del texto de una plantilla (con `event_at`, `timezone` y `template_set`)."""
    tpl_key = payload.template.strip().lower()
    acc = get_account(payload.account_code) if payload.account_code else None
    tset_id = (payload.template_set or (acc.get("template_set") if acc else None) or "clasico_v1").strip().lower()

    active_set = V1_TEMPLATE_SETS.get(tset_id, V1_TEMPLATE_SETS["clasico_v1"])

    # Buscar primero en las etapas personalizadas del crematorio si viene step_name / stage
    vars_dict = dict(payload.variables)
    candidate_stage = str(
        vars_dict.get("step_name")
        or vars_dict.get("stage_name")
        or vars_dict.get("stage")
        or vars_dict.get("stage_code")
        or vars_dict.get("fase")
        or ""
    ).strip().lower()

    raw_tpl = None
    if acc:
        conn_st = get_db()
        cur_st = conn_st.cursor()
        if candidate_stage:
            cur_st.execute("""
                SELECT message_template FROM workflow_stages
                WHERE tenant_code = ? AND (LOWER(stage_name) = ? OR LOWER(stage_code) = ?)
                LIMIT 1
            """, (acc["account_code"], candidate_stage, candidate_stage))
            st_row = cur_st.fetchone()
            if st_row:
                raw_tpl = st_row["message_template"]
        if not raw_tpl:
            cur_st.execute("""
                SELECT message_template FROM workflow_stages
                WHERE tenant_code = ? AND (LOWER(stage_code) = ? OR LOWER(stage_code) = ? OR LOWER(stage_name) = ?)
                LIMIT 1
            """, (acc["account_code"], tpl_key, f"fase_{tpl_key}", tpl_key))
            st_row = cur_st.fetchone()
            if st_row:
                raw_tpl = st_row["message_template"]
        conn_st.close()

    if not raw_tpl:
        if tpl_key in active_set:
            raw_tpl = active_set[tpl_key]
        else:
            return JSONResponse(
                status_code=422,
                content={
                    "success": False,
                    "error_code": "template_not_found",
                    "template": tpl_key,
                    "template_set": tset_id,
                    "message": f"Plantilla '{tpl_key}' no encontrada en el juego '{tset_id}'. Claves disponibles: {list(active_set.keys())}"
                }
            )

    eff_tenant = payload.tenant_name or (acc["tenant_name"] if acc else "Vinzer Pet")
    vars_dict.setdefault("tenant_name", eff_tenant)
    vars_dict.setdefault("client_name", vars_dict.get("first_name", "estimada familia"))
    if "url_tracking" in vars_dict and "tracking_url" not in vars_dict:
        vars_dict["tracking_url"] = vars_dict["url_tracking"]

    tz_eff = payload.timezone or "America/Santiago"
    ev_at = payload.event_at or vars_dict.get("event_at")
    sched = compute_quiet_hours_schedule(acc or {}, tz_override=tz_eff) if acc else None
    ref_dt = datetime.fromisoformat(sched) if sched else datetime.now(_resolve_tz(tz_eff))
    vars_dict.setdefault("event_time", format_santiago_event_time(ev_at, tz_name=tz_eff, reference_dt=ref_dt))

    rendered = render_template_v210(raw_tpl, vars_dict, account=acc)
    if payload.include_opt_out_footer and "baja" not in rendered.lower():
        footer_text = active_set.get("opt_out_confirm", V1_OPT_OUT_FOOTER_DEFAULT)
        rendered = f"{rendered}\n\n{footer_text}"

    return {
        "success": True,
        "template": tpl_key,
        "template_set": tset_id,
        "rendered_text": rendered,
        "char_count": len(rendered)
    }

@router.post("/v1/contacts/delete-data")
async def v1_delete_contact_data_post(
    payload: Dict[str, str],
    _admin: bool = Depends(verify_v1_admin_key)
):
    """Cumplimiento Ley 21.719 (Derecho al Olvido): Elimina datos con el teléfono en el body JSON."""
    raw_phone = payload.get("phone", "")
    if not raw_phone:
        raise HTTPException(status_code=400, detail={"error_code": "missing_phone", "message": "El campo 'phone' es obligatorio."})
    clean = sanitize_phone(raw_phone)
    counts = delete_contact_data(clean)
    return {
        "success": True,
        "phone": clean,
        "deleted_records": counts,
        "suppression_list_preserved": True,
        "message": "Datos del contacto eliminados en cumplimiento de la Ley 21.719 (bajas preservadas en lista de supresión con hash)."
    }

@router.post("/v1/admin/shared-channel/switch")
async def v1_admin_switch_shared_channel(
    payload: V1SharedSwitchRequest,
    _admin: bool = Depends(verify_v1_admin_key)
):
    """SuperAdmin: Conmuta en caliente el canal compartido PRO hacia la instancia de respaldo sin reiniciar EvoAPI."""
    # dynamic config update
    prev = cfg.ACTIVE_SHARED_INSTANCE
    cfg.ACTIVE_SHARED_INSTANCE = payload.target_instance.strip()
    SHARED_CHANNELS_POOL.add(cfg.ACTIVE_SHARED_INSTANCE)

    active_phone = None
    try:
        res = await asyncio.wait_for(evo_client.fetch_instances(), timeout=2.0)
        for inst in res.get("instances", []):
            if inst.get("name") == cfg.ACTIVE_SHARED_INSTANCE:
                active_phone = inst.get("phone_number")
                break
    except Exception:
        pass

    await emit_vinzer_webhook("channel.status", {
        "account_code": None,
        "channel": cfg.ACTIVE_SHARED_INSTANCE,
        "active_phone": active_phone,
        "previous_channel": prev,
        "status": "switched_to_backup",
        "reason": "manual_superadmin_failover"
    }, account=None)
    return {
        "success": True,
        "previous_channel": prev,
        "active_shared_channel": cfg.ACTIVE_SHARED_INSTANCE,
        "active_phone": active_phone
    }

@router.delete("/v1/accounts/{account_code}")
async def v1_delete_account(
    account_code: str,
    _admin: bool = Depends(verify_v1_admin_key)
):
    """Cumplimiento Ley 21.719: Elimina definitivamente una cuenta (conservando lista mínima de supresión). Requiere X-Evo-Admin-Key."""
    acc = get_account(account_code)
    if not acc:
        raise HTTPException(status_code=404, detail="Cuenta no encontrada.")
    counts = delete_account_data(account_code)
    return {
        "success": True,
        "account_code": account_code,
        "deleted_records": counts,
        "suppression_list_preserved": True,
        "message": "Cuenta eliminada en cumplimiento de la Ley 21.719 (bajas preservadas en lista de supresión con hash)."
    }

@router.delete("/v1/contacts/{phone}/data")
async def v1_delete_contact_data(
    phone: str,
    _admin: bool = Depends(verify_v1_admin_key)
):
    """Cumplimiento Ley 21.719 (Derecho al Olvido): Elimina datos del teléfono conservando bajas con hash. Requiere X-Evo-Admin-Key."""
    clean = sanitize_phone(phone)
    counts = delete_contact_data(clean)
    return {
        "success": True,
        "phone": clean,
        "deleted_records": counts,
        "suppression_list_preserved": True,
        "message": "Datos del contacto eliminados en cumplimiento de la Ley 21.719 (bajas preservadas en lista de supresión con hash)."
    }

# --- Endpoints de Gestión de Plataformas B2B & API Keys (DB) ---

@router.get("/v1/system/clients")
async def v1_list_api_clients(_auth: bool = Depends(verify_v1_admin_key)):
    """Lista todas las plataformas B2B registradas en Base de Datos."""
    return {"clients": list_api_clients()}

@router.post("/v1/system/clients", status_code=201)
async def v1_create_api_client(payload: CreateApiClientRequest, _auth: bool = Depends(verify_v1_admin_key)):
    """Crea una nueva plataforma B2B y genera automáticamente sus llaves en Base de Datos."""
    client = create_api_client(
        name=payload.name,
        category=payload.category or "crematorios",
        webhook_url=payload.webhook_url,
        assigned_channel=payload.assigned_channel or "vinzer_pro_shared",
        assigned_number=payload.assigned_number or os.getenv("BOT_PHONE", "")
    )
    return {"success": True, "client": client}

@router.patch("/v1/system/clients/{client_code}/status")
async def v1_update_api_client_status(
    client_code: str,
    payload: UpdateApiClientStatusRequest,
    _auth: bool = Depends(verify_v1_admin_key)
):
    """Actualiza el estado de una plataforma (active, suspended, revoked)."""
    ok = update_api_client_status(client_code, payload.status)
    if not ok:
        raise HTTPException(status_code=404, detail="Cliente no encontrado.")
    return {"success": True, "client_code": client_code, "status": payload.status}

@router.post("/v1/system/clients/{client_code}/regenerate-keys")
async def v1_regenerate_api_client_keys(
    client_code: str,
    payload: RegenerateApiClientKeysRequest,
    _auth: bool = Depends(verify_v1_admin_key)
):
    """Regenera las API keys de una plataforma directamente en Base de Datos."""
    updated = regenerate_api_client_keys(
        client_code=client_code,
        regenerate_api=payload.regenerate_api if payload.regenerate_api is not None else True,
        regenerate_admin=payload.regenerate_admin or False,
        regenerate_webhook=payload.regenerate_webhook or False
    )
    if not updated:
        raise HTTPException(status_code=404, detail="Cliente no encontrado.")
    return {"success": True, "client": updated}


