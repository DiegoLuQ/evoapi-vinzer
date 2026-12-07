"""
Router Webhook de Evolution API (/api/webhook/evolution).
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
from evolution_client import WEBHOOK_TOKEN_HEADER, build_webhook_token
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

router = APIRouter(tags=["Evolution Webhook"])

_DEDUP_PROCESSED_WEBHOOK_IDS: Dict[str, float] = {}

def is_duplicate_webhook_msg(msg_id: str) -> bool:
    if not msg_id:
        return False
    import time
    now_ts = time.time()
    if len(_DEDUP_PROCESSED_WEBHOOK_IDS) > 5000:
        for k in list(_DEDUP_PROCESSED_WEBHOOK_IDS.keys())[:2000]:
            if now_ts - _DEDUP_PROCESSED_WEBHOOK_IDS[k] > 3600:
                _DEDUP_PROCESSED_WEBHOOK_IDS.pop(k, None)
    if msg_id in _DEDUP_PROCESSED_WEBHOOK_IDS:
        return True
    _DEDUP_PROCESSED_WEBHOOK_IDS[msg_id] = now_ts
    return False

# --- Webhook de Evolution API (Ruteo Multi-Tenant, Delivery/Read Receipts y Opt-Out por Crematorio) ---

@router.post("/api/webhook/evolution")
async def evolution_webhook_receiver(request: Request):
    """
    Recibe eventos de Evolution API.
    1. Filtra mensajes salientes y grupos (solo procesa números individuales directos).
    2. Deduplica eventos por ID de mensaje para no re-procesar reintentos de Baileys.
    3. Si el cliente envía texto: guarda el texto real en el chat.
    4. Si el cliente envía imagen, video, audio o PDF: NO guarda el archivo binario,
       solo registra una etiqueta descriptiva limpia '[Cliente envió un Video 🎬]'.
    5. Marca el contacto como 'Bidireccional / Seguro' y reacciona con un emoji.
    6. Escenario 2: Captura CONNECTION_UPDATE close -> activa alerta y despacha correo.
    Solo acepta peticiones con el token que el gateway registra en Evolution.
    """
    received = request.headers.get(WEBHOOK_TOKEN_HEADER, "")
    if not hmac.compare_digest(received.encode("utf-8"), build_webhook_token(EVOLUTION_API_KEY).encode("utf-8")):
        raise HTTPException(status_code=401, detail="Token de webhook inválido.")

    try:
        payload = await request.json()
        event = payload.get("event")
        data = payload.get("data", {})

        if event in ["messages.upsert", "MESSAGES_UPSERT"]:
            message_obj = data.get("message", {}) or data
            key = data.get("key", {}) or message_obj.get("key", {})
            from_me = key.get("fromMe", False)
            remote_jid = key.get("remoteJid", "")
            message_id = key.get("id", "")

            # Deduplicación: descartar retransmisiones duplicadas de Baileys
            if message_id and is_duplicate_webhook_msg(message_id):
                return {"status": "ignored", "reason": "duplicate_message_id"}

            # FILTRO ESTRICTO: Solo procesar si NO es enviado por nosotros y es un chat individual
            if not from_me and remote_jid and remote_jid.endswith("@s.whatsapp.net"):
                phone = remote_jid.split("@")[0]
                mark_contact_bidirectional(phone)

                # Extraer contenido sin descargar ni almacenar archivos binarios pesados
                content_text = ""
                media_type = "text"
                msg_body = data.get("message", {}) or {}

                if "conversation" in msg_body:
                    content_text = msg_body.get("conversation", "")
                elif "extendedTextMessage" in msg_body:
                    content_text = msg_body.get("extendedTextMessage", {}).get("text", "")
                elif "imageMessage" in msg_body:
                    media_type = "image"
                    caption = msg_body.get("imageMessage", {}).get("caption", "")
                    content_text = "[Cliente envió una Imagen 📷]" + (f": {caption}" if caption else "")
                elif "audioMessage" in msg_body:
                    media_type = "audio"
                    content_text = "[Cliente envió una Nota de Voz 🎙️]"
                elif "videoMessage" in msg_body:
                    media_type = "video"
                    caption = msg_body.get("videoMessage", {}).get("caption", "")
                    content_text = "[Cliente envió un Video 🎬]" + (f": {caption}" if caption else "")
                elif "documentMessage" in msg_body:
                    media_type = "document"
                    filename = msg_body.get("documentMessage", {}).get("fileName", "Documento")
                    content_text = f"[Cliente envió un Documento 📄: {filename}]"
                elif "locationMessage" in msg_body:
                    media_type = "location"
                    content_text = "[Cliente envió una Ubicación GPS 📍]"
                elif "contactMessage" in msg_body or "contactsArrayMessage" in msg_body:
                    media_type = "contact"
                    content_text = "[Cliente envió una Ficha de Contacto 📇]"
                elif "reactionMessage" in msg_body:
                    media_type = "reaction"
                    emoji = msg_body.get("reactionMessage", {}).get("text", "🤍")
                    content_text = f"[Cliente reaccionó con {emoji}]"
                else:
                    content_text = "[Mensaje recibido del cliente]"

                # Guardar en el hilo del chat
                save_chat_message(phone, direction="incoming", content_text=content_text, media_type=media_type)

                # Extraer mensaje citado si existe (contextInfo.stanzaId)
                quoted_stanza_id = (
                    msg_body.get("extendedTextMessage", {}).get("contextInfo", {}).get("stanzaId")
                    or (data.get("message", {}) or {}).get("extendedTextMessage", {}).get("contextInfo", {}).get("stanzaId")
                )

                instance_for_reply = payload.get("instance") or data.get("instance") or EVOLUTION_INSTANCE
                routed = resolve_inbound_routing(
                    phone,
                    channel_name=instance_for_reply,
                    quoted_stanza_id=quoted_stanza_id,
                    shared_channels=list(SHARED_CHANNELS_POOL)
                )
                v1_account = get_account(routed["account_code"]) if routed.get("account_code") else None
                if not v1_account and instance_for_reply not in SHARED_CHANNELS_POOL:
                    v1_account = get_account_by_channel_name(instance_for_reply)

                # 1. DETECCIÓN DE PALABRA DE BAJA (Solo si el mensaje completo es BAJA / STOP / DETENER / STOPNOT)
                matched_opt_out_cat = check_inbound_opt_out_match(content_text) if media_type == "text" else None

                if matched_opt_out_cat:
                    kw_used = matched_opt_out_cat.get("opt_out_keyword", "BAJA")
                    affected_accounts = []
                    if v1_account:
                        set_account_opt_out(v1_account["account_code"], phone, opted_out=True, keyword_used=kw_used)
                        affected_accounts.append(v1_account)
                        confirm_msg = (
                            f"Entendido con mucho respeto y cariño. No te enviaremos más avisos sobre el proceso de tu mascota. "
                            f"Te enviamos un abrazo y mucha paz de parte de todo el equipo de {v1_account['tenant_name']} en este momento tan delicado. 🕊️\n\n"
                            "(Si en algún momento necesitas reactivarlos, solo responde ALTA)."
                        )
                    else:
                        # Ruteo ambiguo en número compartido: aplicar baja a TODOS los crematorios que escribieron en los últimos 30 días
                        recent_acc_codes = get_accounts_messaging_phone_in_days(phone, instance_for_reply, days=30)
                        if recent_acc_codes:
                            for ac_code in recent_acc_codes:
                                set_account_opt_out(ac_code, phone, opted_out=True, keyword_used=kw_used)
                                ac_obj = get_account(ac_code)
                                if ac_obj:
                                    affected_accounts.append(ac_obj)
                        else:
                            set_contact_opt_out(phone, opted_out=True, keyword_used=kw_used)

                        confirm_msg = (
                            "Entendido con mucho respeto y cariño. No te enviaremos más avisos sobre este servicio. "
                            "Te enviamos un abrazo y mucha paz en este momento tan delicado. 🕊️\n\n"
                            "(Si en algún momento necesitas reactivarlos, solo responde ALTA)."
                        )

                    try:
                        await evo_client.send_text_message(
                            instance_name=instance_for_reply,
                            phone=phone,
                            message=confirm_msg,
                            delay_ms=0
                        )
                    except Exception as ex_opt:
                        print("Error al enviar confirmación de baja:", ex_opt)

                    save_chat_message(
                        phone,
                        direction="outgoing",
                        content_text=f"🚫 [BAJA AUTOMÁTICA '{kw_used}'] {confirm_msg}",
                        media_type="text"
                    )
                    shield.log_message(
                        recipient=mask_phone(phone),
                        message_type="opt_out",
                        spintax_variation=f"Contacto solicitó baja con '{kw_used}' (Cuentas afectadas: {len(affected_accounts) or 'local'}).",
                        delay_applied_ms=0,
                        status="opted_out"
                    )
                    opt_scope = "order" if v1_account else "ambiguous"
                    occ_now = now_santiago_iso()
                    if affected_accounts:
                        for aff in affected_accounts:
                            await emit_vinzer_webhook("contact.opted_out", {
                                "account_code": aff["account_code"],
                                "external_ref": aff.get("external_ref"),
                                "phone": phone,
                                "keyword": kw_used,
                                "occurred_at": occ_now,
                                "scope": opt_scope,
                                "routing": routed.get("routing"),
                                "metadata": {"order_id": routed.get("order_id")}
                            }, account=aff)
                    else:
                        await emit_vinzer_webhook("contact.opted_out", {
                            "account_code": None,
                            "external_ref": None,
                            "phone": phone,
                            "keyword": kw_used,
                            "occurred_at": occ_now,
                            "scope": "ambiguous",
                            "routing": routed.get("routing"),
                            "metadata": {"order_id": None}
                        })
                    return {"status": "success", "action": "contact_opted_out", "keyword": kw_used, "affected_accounts": len(affected_accounts)}

                # 1.B SOLICITUD DE SUSCRIPCIÓN VÍA BOTÓN WA.ME (Opt-In Inbound del Tutor)
                initial_tracking = check_inbound_initial_tracking_opt_in(content_text) if media_type == "text" else None
                if initial_tracking:
                    # Si no teníamos v1_account por contexto de mensaje previo, intentamos resolverla por el crematorio indicado
                    if not v1_account and initial_tracking.get("tenant_name"):
                        v1_account = get_account_by_name(initial_tracking["tenant_name"])

                    if v1_account:
                        set_account_opt_out(v1_account["account_code"], phone, opted_out=False)
                    else:
                        set_contact_opt_out(phone, opted_out=False)

                    mark_contact_bidirectional(phone)

                    pet_name = initial_tracking.get("pet_name") or ""
                    sub_code = initial_tracking.get("subscription_code") or ""
                    tutor_name = initial_tracking.get("tutor_name") or "Familia"
                    tenant_disp = v1_account["tenant_name"] if v1_account else (initial_tracking.get("tenant_name") or "Vinzer Pet")
                    bot_name = (v1_account.get("bot_name") or "Moon") if v1_account else "Moon"
                    tenant_phone_str = (v1_account.get("tenant_phone") or "").strip() if v1_account else ""

                    # Confirmación silenciosa de EvoAPI: Delegamos el saludo formal enriquecido (welcome)
                    # a Vinzer SaaS, ya que Vinzer posee el resumen de la orden (summary_lines), valor total
                    # y enlaces de tracking oficiales (EVOAPI_ACTIVACION_Y_SALUDO.md).
                    inbound_msg_id = f"in_{message_id or secrets.token_hex(6)}"
                    occurred_now = now_santiago_iso()
                    push_name = data.get("pushName") or tutor_name or "Familia"

                    shield.log_message(
                        recipient=phone,
                        message_type="subscription_inbound",
                        spintax_variation=f"Suscripción técnica silenciosa (Código: {sub_code}, Mascota: {pet_name}). Saludo delegado a Vinzer.",
                        delay_applied_ms=0,
                        status="subscribed"
                    )

                    # 1. Evento canónico contact.subscribed con message_id para reply_to en Vinzer
                    await emit_vinzer_webhook("contact.subscribed", {
                        "account_code": v1_account["account_code"] if v1_account else routed.get("account_code"),
                        "external_ref": v1_account.get("external_ref") if v1_account else routed.get("external_ref"),
                        "phone": phone,
                        "from": phone,
                        "message_id": inbound_msg_id,
                        "provider_message_id": message_id,
                        "subscription_code": sub_code,
                        "pet_name": pet_name,
                        "tutor_name": tutor_name,
                        "raw_text": content_text,
                        "channel": instance_for_reply,
                        "occurred_at": occurred_now,
                        "metadata": {"order_id": routed.get("order_id")}
                    }, account=v1_account)

                    # 2. Evento message.inbound complementario de respaldo
                    await emit_vinzer_webhook("message.inbound", {
                        "message_id": inbound_msg_id,
                        "channel": "shared_pro" if instance_for_reply in SHARED_CHANNELS_POOL else "dedicated_ultra",
                        "channel_name": instance_for_reply,
                        "from": phone,
                        "phone": phone,
                        "push_name": push_name,
                        "type": media_type,
                        "text": content_text,
                        "in_reply_to": quoted_stanza_id or None,
                        "account_code": v1_account["account_code"] if v1_account else routed.get("account_code"),
                        "external_ref": v1_account.get("external_ref") if v1_account else routed.get("external_ref"),
                        "routing": routed.get("routing"),
                        "subscription_code": sub_code,
                        "received_at": occurred_now,
                        "metadata": {"order_id": routed.get("order_id")}
                    }, account=v1_account)

                    return {
                        "status": "success",
                        "action": "contact_subscribed",
                        "subscription_code": sub_code,
                        "pet_name": pet_name,
                        "message_id": inbound_msg_id
                    }

                # 1.C DETECCIÓN DE FRASE DE REACTIVACIÓN / CONSENTIMIENTO ("ALTA" o frase de confirmación)
                if media_type == "text" and check_inbound_opt_in_reactivation(content_text):
                    if v1_account:
                        # Si citó un mensaje previo o es chip dedicado ULTRA: reactiva para esta cuenta específica
                        occ_in = now_santiago_iso()
                        set_account_opt_out(v1_account["account_code"], phone, opted_out=False)
                        reactivation_reply = (
                            f"Gracias. Hemos registrado su confirmación y reactivado las notificaciones automáticas para {v1_account['tenant_name']}."
                        )
                        try:
                            await evo_client.send_text_message(
                                instance_name=instance_for_reply,
                                phone=phone,
                                message=reactivation_reply,
                                delay_ms=0
                            )
                        except Exception as ex_in:
                            print("Error al enviar confirmación de reactivación Opt-In:", ex_in)

                        save_chat_message(
                            phone,
                            direction="outgoing",
                            content_text=f"🟢 [NOTIFICACIONES ACTIVADAS] {reactivation_reply}",
                            media_type="text"
                        )
                        shield.log_message(
                            recipient=phone,
                            message_type="opt_in",
                            spintax_variation=f"Cliente reactivó notificaciones ({v1_account['tenant_name']}).",
                            delay_applied_ms=0,
                            status="opted_in"
                        )
                        await emit_vinzer_webhook("contact.opted_in", {
                            "account_code": v1_account["account_code"],
                            "external_ref": v1_account.get("external_ref"),
                            "phone": phone,
                            "keyword": content_text.strip().upper()[:32],
                            "occurred_at": occ_in,
                            "scope": "order",
                            "routing": routed.get("routing"),
                            "metadata": {"order_id": routed.get("order_id")}
                        }, account=v1_account)
                        return {"status": "success", "action": "contact_opted_in"}
                    else:
                        # En número compartido sin cita previa: "ALTA" suelta NO reactiva por su cuenta.
                        # Se deja continuar para que se emita message.inbound con routing: "ambiguous" y account_code: null
                        print(f"[OPT-IN AMBIGUOUS] 'ALTA' suelta en número compartido {instance_for_reply} desde {phone}. Se reenvía a Vinzer como ambiguous.")

                # 1.C.2 REGLA ANTI-BUCLE ENTRE BOTS (Protección contra bucle infinito entre chips del sistema)
                if is_internal_system_phone(phone):
                    print(f"[ANTI-LOOP] Mensaje entrante proviene de un chip interno propio ({phone}). Auto-responder y reenvío suprimidos para evitar ping-pong entre bots.")
                    return {"status": "success", "action": "internal_loop_suppressed"}

                # 1.C.3 SILENCIAR CORTESÍAS / ACUSES DE RECIBO / SALUDOS BREVES
                # Evita respuestas robóticas secas ("Soy un asistente automático...") cuando una familia responde "Gracias", "Ok", "Muchas gracias", "Hola" o emojis.
                if media_type == "text" and is_courtesy_or_acknowledgment(content_text):
                    print(f"[SILENT COURTESY] Mensaje de cortesía/acuse de {phone} ('{content_text[:40]}'). Guardado en chat sin disparar auto-reply.")
                    return {"status": "success", "action": "courtesy_silenced"}

                # 1.D AUTO-RESPONDER / DESCONOCIDOS
                # En Plan PRO (número compartido): SILENCIADO por diseño para no generar respuestas robóticas
                # ni bucles cuando el cliente responde "gracias" o escribe de forma libre.
                # En Plan ULTRA (canal dedicado): se responde solo si el crematorio configuró explícitamente un texto.
                if v1_account and v1_account.get("channel_mode") == "dedicated_ultra":
                    sys_msgs_data = get_account_system_messages(v1_account["account_code"], v1_account)
                    ultra_unknown_text = (sys_msgs_data.get("messages") or {}).get("unknown_reply", "").strip()
                    if ultra_unknown_text and should_send_inbound_auto_reply(phone, instance_for_reply, throttle_hours=1.0):
                        tenant_phone_fmt = v1_account.get("tenant_phone") or "su línea oficial"
                        reply_formatted = ultra_unknown_text.replace("[nombre de empresa]", v1_account["tenant_name"])\
                                                            .replace("[telefono crematorio]", tenant_phone_fmt)
                        try:
                            await evo_client.send_text_message(
                                instance_name=instance_for_reply,
                                phone=phone,
                                message=reply_formatted,
                                delay_ms=0
                            )
                            record_inbound_auto_reply(phone, instance_for_reply, routed.get("account_code"))
                            save_chat_message(phone, direction="outgoing", content_text=f"🤖 [AUTO-RESPONDER] {reply_formatted}", media_type="text")
                        except Exception as ex_ar:
                            print("Error al despachar auto-responder en Ultra:", ex_ar)

                # 1.D RUTEO DE RESPUESTA ENTRANTE HACIA VINZER (message.inbound con formato canónico V2.10)
                # Silenciar reacciones: Un emoji visual (👍, ❤️, etc.) no debe enviarse a Vinzer como mensaje entrante para no disparar respuestas robóticas de auto-reply
                if media_type != "reaction":
                    rec_at = now_santiago_iso()
                    push_name = data.get("pushName") or "Familia"
                    await emit_vinzer_webhook("message.inbound", {
                        "message_id": f"in_{message_id or secrets.token_hex(6)}",
                        "channel": "shared_pro" if instance_for_reply in SHARED_CHANNELS_POOL else "dedicated_ultra",
                        "channel_name": instance_for_reply,
                        "from": phone,
                        "phone": phone,
                        "push_name": push_name,
                        "type": media_type,
                        "text": content_text,
                        "in_reply_to": quoted_stanza_id or None,
                        "account_code": routed.get("account_code"),
                        "external_ref": routed.get("external_ref"),
                        "routing": routed.get("routing"),
                        "received_at": rec_at,
                        "metadata": {"order_id": routed.get("order_id")}
                    }, account=v1_account)

                # 2. Reacción automática SOLO si la categoría activa del contacto tiene enable_auto_reactions = 1
                # (En Crematorio de Mascotas está DESACTIVADO por defecto para mantener solemnidad y respeto)
                cat_cfg = get_category_config("crematorio")
                if cat_cfg.get("enable_auto_reactions", 0) == 1:
                    try:
                        await asyncio.sleep(2.0)
                        reaction_emojis = ["🤍", "❤️", "💚", "💜"]
                        chosen_emoji = random.choice(reaction_emojis)

                        await evo_client.send_reaction(
                            instance_name=EVOLUTION_INSTANCE,
                            remote_jid=remote_jid,
                            message_id=message_id,
                            emoji=chosen_emoji
                        )
                        save_chat_message(phone, direction="outgoing", content_text=f"Reacción con emoji {chosen_emoji} al mensaje del cliente", media_type="reaction", reaction_emoji=chosen_emoji)
                        shield.log_message(
                            recipient=phone,
                            message_type="reaction",
                            spintax_variation=f"Emoji {chosen_emoji} humanizado (+2s delay)",
                            delay_applied_ms=2000,
                            status="sent"
                        )
                    except Exception as ex:
                        print("Error al enviar reacción:", ex)

        # Captura de confirmaciones de entrega y lectura (DELIVERY_ACK / READ) para webhooks V1
        elif event in ["messages.update", "MESSAGES_UPDATE"]:
            updates = data if isinstance(data, list) else [data]
            for upd in updates:
                if not isinstance(upd, dict):
                    continue
                key_obj = upd.get("key") or {}
                prov_id = key_obj.get("id") or upd.get("keyId") or upd.get("id") or ""
                raw_status = str(upd.get("status") or (upd.get("update") or {}).get("status") or "").upper()
                mapped_status = None
                if raw_status in ["3", "DELIVERY_ACK", "DELIVERED", "SERVER_ACK"]:
                    mapped_status = "delivered"
                elif raw_status in ["4", "5", "READ", "PLAYED"]:
                    mapped_status = "read"

                if prov_id and mapped_status:
                    v1_msg = get_v1_message_by_provider_id(prov_id)
                    if v1_msg:
                        updated_msg = update_v1_message_status(v1_msg["message_id"], status=mapped_status)
                        acc = get_account(v1_msg["account_code"])
                        await emit_vinzer_webhook(f"message.{mapped_status}", {
                            "message_id": v1_msg["message_id"],
                            "account_code": v1_msg["account_code"],
                            "external_ref": v1_msg.get("external_ref"),
                            "to": v1_msg["to_phone"],
                            "phone": v1_msg["to_phone"],
                            "status": mapped_status,
                            "channel_used": v1_msg.get("channel_used") or "shared_pro",
                            "fallback_applied": bool(v1_msg.get("fallback_applied")),
                            "error_code": None,
                            "delivered_at": updated_msg.get("delivered_at") if updated_msg else None,
                            "read_at": updated_msg.get("read_at") if updated_msg else None,
                            "metadata": v1_msg.get("metadata") or {"order_id": v1_msg.get("order_id"), "event_at": v1_msg.get("event_at")}
                        }, account=acc)
                    else:
                        brd_dispatch = get_broadcast_dispatch_by_provider_id(prov_id)
                        if brd_dispatch:
                            update_broadcast_dispatch_status(brd_dispatch["dispatch_id"], mapped_status)
                            grp = get_broadcast_group(brd_dispatch.get("group_code"))
                            acc_cand = (grp.get("client_code") if grp else None)
                            acc = get_account(acc_cand) if acc_cand else None
                            if not acc:
                                acc = get_account_by_channel_name(brd_dispatch.get("instance_name"))

                            p_data = brd_dispatch.get("payload_data") or {}
                            meta = p_data.get("metadata") or {}
                            occ_time = now_santiago_iso()

                            await emit_vinzer_webhook(f"message.{mapped_status}", {
                                "message_id": prov_id,
                                "provider_message_id": prov_id,
                                "dispatch_id": brd_dispatch["dispatch_id"],
                                "account_code": acc.get("account_code") if acc else None,
                                "external_ref": acc.get("external_ref") if acc else None,
                                "to": brd_dispatch.get("group_jid"),
                                "phone": brd_dispatch.get("group_jid"),
                                "group_code": brd_dispatch.get("group_code"),
                                "status": mapped_status,
                                "channel_used": "dedicated_ultra",
                                "fallback_applied": False,
                                "error_code": None,
                                "delivered_at": occ_time if mapped_status == "delivered" else None,
                                "read_at": occ_time if mapped_status == "read" else None,
                                "metadata": meta
                            }, account=acc)

        # Captura de Desconexión / Caducidad de Sesión (Escenario 2) + Webhook channel.status hacia Vinzer
        elif event in ["connection.update", "CONNECTION_UPDATE"]:
            instance_name = payload.get("instance") or data.get("instance") or EVOLUTION_INSTANCE
            state = data.get("state") or data.get("connection") or ""
            status_reason = data.get("statusReason") or data.get("statusCode") or ""
            print(f"[WEBHOOK CONNECTION_UPDATE] Instancia: {instance_name} | Estado: {state} | Código: {status_reason}")

            if state in ["close", "refused"]:
                await handle_session_disconnection(instance_name, reason=f"Estado: {state}, Código: {status_reason}")
                chan_account = get_account_by_channel_name(instance_name)
                await emit_vinzer_webhook("channel.status", {
                    "account_code": chan_account.get("account_code") if chan_account else None,
                    "channel": instance_name,
                    "status": "disconnected",
                    "reason": f"state={state}, code={status_reason}"
                }, account=chan_account)
            elif state == "open":
                await evo_client.ensure_webhook_and_settings(instance_name)
                resolve_alerts_for_instance(instance_name, alert_type="qr_disconnected")
                shield.log_message(
                    recipient=instance_name,
                    message_type="system_event",
                    spintax_variation=f"Sesión '{instance_name}' conectada y en línea (QR activo)",
                    delay_applied_ms=0,
                    status="connected"
                )
                chan_account = get_account_by_channel_name(instance_name)
                await emit_vinzer_webhook("channel.status", {
                    "account_code": chan_account.get("account_code") if chan_account else None,
                    "channel": instance_name,
                    "status": "connected",
                    "reason": "session_open"
                }, account=chan_account)

        return {"status": "success"}
    except Exception as e:
        import traceback
        traceback.print_exc()
        return {"status": "error", "message": str(e)}

