"""
Gestión de Cuentas B2B Vinzer SaaS, Mensajería V1, Deduplicación, Eventos y Backup de BD.
"""
import os
from env_required import require_env
import json
import uuid
import hashlib
from datetime import datetime, timedelta
from typing import List, Dict, Any, Optional

from db.connection import get_db, now_santiago_iso, sanitize_phone, SANTIAGO_TZ, is_using_postgres, DB_PATH


def format_account_output(acc: Optional[Dict[str, Any]]) -> Optional[Dict[str, Any]]:
    """Asegura que los campos booleanos se serialicen como tipos booleanos nativos (true/false)."""
    if not acc:
        return None
    d = dict(acc)
    d["fallback_to_shared"] = bool(d.get("fallback_to_shared", 0))
    return d

# --- Funciones Gateway Empresarial V2 (Cuentas Inmutables, Opt-Out por Crematorio, Cola Asíncrona e Idempotencia) ---

def _generate_prefixed_id(prefix: str) -> str:
    import secrets as _sec
    return f"{prefix}_{_sec.token_hex(8)}"

def upsert_account(
    external_ref: str,
    tenant_name: str,
    channel_mode: str = "shared_pro",
    channel_name: Optional[str] = None,
    webhook_url: Optional[str] = None,
    webhook_secret: Optional[str] = None,
    webhook_secret_fallback: Optional[str] = None,
    status: str = "active",
    tenant_phone: Optional[str] = None,
    fallback_to_shared: bool = False,
    quiet_hours_json: Optional[str] = None,
    template_set: Optional[str] = "clasico_v1",
    bot_name: Optional[str] = None,
    environment: Optional[str] = "sandbox"
) -> Dict[str, Any]:
    """Registra o actualiza una cuenta inmutable (acc_...) vinculada al ID real de Vinzer (external_ref)."""
    conn = get_db()
    cursor = conn.cursor()
    now_str = now_santiago_iso()
    ext_ref = external_ref.strip()
    t_name = tenant_name.strip()
    c_mode = channel_mode.strip().lower() if channel_mode else "shared_pro"
    default_chan = os.getenv("EVOLUTION_INSTANCE", "vinzer_pro_shared")
    c_name = (channel_name or default_chan).strip()
    st = status.strip().lower() if status else "active"
    t_phone = sanitize_phone(tenant_phone) if tenant_phone else None
    fb = 1 if fallback_to_shared else 0
    t_set = (template_set or "clasico_v1").strip().lower()
    effective_bot_name = "Moon" if c_mode == "shared_pro" else (bot_name.strip() if bot_name else "Moon")

    cursor.execute("SELECT * FROM accounts WHERE external_ref = ?", (ext_ref,))
    existing = cursor.fetchone()
    if existing:
        acc_code = existing["account_code"]
        new_wh_url = webhook_url if webhook_url is not None else existing.get("webhook_url")
        new_wh_sec = webhook_secret if webhook_secret is not None else existing.get("webhook_secret")
        new_wh_fb = webhook_secret_fallback if webhook_secret_fallback is not None else existing.get("webhook_secret_fallback")
        new_t_phone = t_phone if t_phone is not None else existing.get("tenant_phone")
        new_fb = fb if fallback_to_shared is not None else (existing.get("fallback_to_shared") or 0)
        new_st = st if status is not None else (existing.get("status") or "active")
        new_qh = quiet_hours_json if quiet_hours_json is not None else existing.get("quiet_hours_json")
        new_tset = t_set if template_set is not None else (existing.get("template_set") or "clasico_v1")
        new_bname = effective_bot_name if bot_name is not None else (existing.get("bot_name") or "Moon")
        new_env = environment.strip().lower() if environment is not None else (existing.get("environment") or "sandbox")

        cursor.execute("""
            UPDATE accounts
            SET tenant_name = ?, channel_mode = ?, channel_name = ?,
                status = ?, tenant_phone = ?, fallback_to_shared = ?, quiet_hours_json = ?,
                webhook_url = ?, webhook_secret = ?, webhook_secret_fallback = ?, template_set = ?,
                bot_name = ?, environment = ?, updated_at = ?
            WHERE account_code = ?
        """, (t_name, c_mode, c_name, new_st, new_t_phone, new_fb, new_qh, new_wh_url, new_wh_sec, new_wh_fb, new_tset, new_bname, new_env, now_str, acc_code))
    else:
        acc_code = _generate_prefixed_id("acc")
        new_env = environment.strip().lower() if environment is not None else "sandbox"
        cursor.execute("""
            INSERT INTO accounts (
                account_code, external_ref, tenant_name, channel_mode,
                channel_name, status, tenant_phone, fallback_to_shared, quiet_hours_json,
                webhook_url, webhook_secret, webhook_secret_fallback, template_set, bot_name, environment, created_at, updated_at
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
        """, (acc_code, ext_ref, t_name, c_mode, c_name, st, t_phone, fb, quiet_hours_json, webhook_url, webhook_secret, webhook_secret_fallback, t_set, effective_bot_name, new_env, now_str, now_str))
    conn.commit()
    cursor.execute("SELECT * FROM accounts WHERE account_code = ?", (acc_code,))
    row = cursor.fetchone()
    conn.close()
    return format_account_output(dict(row)) if row else {}

def patch_account(account_code: str, data: Dict[str, Any]) -> Optional[Dict[str, Any]]:
    """Actualiza parcialmente los campos de una cuenta (PATCH /v1/accounts/{code})."""
    existing = get_account(account_code)
    if not existing:
        return None

    conn = get_db()
    cursor = conn.cursor()
    now_str = now_santiago_iso()

    t_name = data.get("tenant_name", existing["tenant_name"]).strip()
    c_mode = data.get("channel_mode", existing.get("channel_mode") or "shared_pro").strip().lower()
    c_name = data.get("channel_name", existing.get("channel_name") or "vinzer_pro_shared").strip()
    st = data.get("status", existing.get("status") or "active").strip().lower()
    t_phone = sanitize_phone(data.get("tenant_phone")) if "tenant_phone" in data else existing.get("tenant_phone")
    fb = 1 if data.get("fallback_to_shared", existing.get("fallback_to_shared", False)) else 0
    wh_url = data.get("webhook_url", existing.get("webhook_url"))
    wh_sec = data.get("webhook_secret", existing.get("webhook_secret"))
    wh_fb = data.get("webhook_secret_fallback", existing.get("webhook_secret_fallback"))
    qh = data.get("quiet_hours_json", existing.get("quiet_hours_json"))
    t_set = data.get("template_set", existing.get("template_set") or "clasico_v1")
    b_name = "Moon" if c_mode == "shared_pro" else (data.get("bot_name", existing.get("bot_name") or "Moon").strip() if data.get("bot_name") else existing.get("bot_name") or "Moon")
    env = data.get("environment", existing.get("environment") or "sandbox").strip().lower() if "environment" in data else (existing.get("environment") or "sandbox")

    cursor.execute("""
        UPDATE accounts
        SET tenant_name = ?, channel_mode = ?, channel_name = ?,
            status = ?, tenant_phone = ?, fallback_to_shared = ?, quiet_hours_json = ?,
            webhook_url = ?, webhook_secret = ?, webhook_secret_fallback = ?, template_set = ?,
            bot_name = ?, environment = ?, updated_at = ?
        WHERE account_code = ?
    """, (t_name, c_mode, c_name, st, t_phone, fb, qh, wh_url, wh_sec, wh_fb, t_set, b_name, env, now_str, account_code.strip()))
    conn.commit()
    cursor.execute("SELECT * FROM accounts WHERE account_code = ?", (account_code.strip(),))
    row = cursor.fetchone()
    conn.close()
    return format_account_output(dict(row)) if row else None

def get_account(account_code: str) -> Optional[Dict[str, Any]]:
    conn = get_db()
    cursor = conn.cursor()
    cursor.execute("SELECT * FROM accounts WHERE account_code = ?", (account_code.strip(),))
    row = cursor.fetchone()
    conn.close()
    return format_account_output(dict(row)) if row else None

def get_account_by_external_ref(external_ref: str) -> Optional[Dict[str, Any]]:
    conn = get_db()
    cursor = conn.cursor()
    cursor.execute("SELECT * FROM accounts WHERE external_ref = ?", (external_ref.strip(),))
    row = cursor.fetchone()
    conn.close()
    return format_account_output(dict(row)) if row else None

def get_account_by_channel_name(channel_name: str) -> Optional[Dict[str, Any]]:
    if not channel_name:
        return None
    clean = channel_name.strip()
    conn = get_db()
    cursor = conn.cursor()
    cursor.execute("SELECT * FROM accounts WHERE channel_name = ? LIMIT 1", (clean,))
    row = cursor.fetchone()
    if not row:
        alt = clean.replace("vinzer_", "") if clean.startswith("vinzer_") else f"vinzer_{clean}"
        cursor.execute("SELECT * FROM accounts WHERE channel_name = ? LIMIT 1", (alt,))
        row = cursor.fetchone()
    if not row:
        # Fallback sin guiones bajos ni prefijos
        core_slug = clean.replace("vinzer_", "").replace("ultra_", "").replace("_", "").lower()
        cursor.execute("""
            SELECT * FROM accounts
            WHERE LOWER(REPLACE(REPLACE(REPLACE(channel_name, 'vinzer_', ''), 'ultra_', ''), '_', '')) = ?
               OR LOWER(REPLACE(REPLACE(REPLACE(account_code, 'acc_', ''), 'vinzer_', ''), '_', '')) = ?
               OR LOWER(REPLACE(external_ref, '_', '')) = ?
            LIMIT 1
        """, (core_slug, core_slug, core_slug))
        row = cursor.fetchone()
    conn.close()
    return format_account_output(dict(row)) if row else None

def get_account_by_name(tenant_name: str) -> Optional[Dict[str, Any]]:
    """Busca una cuenta por nombre comercial (ej. 'Vinzer Pet', 'Garritas al Cielo')."""
    if not tenant_name:
        return None
    clean = tenant_name.strip()
    conn = get_db()
    cursor = conn.cursor()
    cursor.execute("SELECT * FROM accounts WHERE LOWER(tenant_name) = LOWER(?) LIMIT 1", (clean,))
    row = cursor.fetchone()
    if not row:
        cursor.execute("SELECT * FROM accounts WHERE LOWER(tenant_name) LIKE LOWER(?) LIMIT 1", (f"%{clean}%",))
        row = cursor.fetchone()
    conn.close()
    return format_account_output(dict(row)) if row else None

def list_accounts() -> List[Dict[str, Any]]:
    conn = get_db()
    cursor = conn.cursor()
    cursor.execute("SELECT * FROM accounts ORDER BY created_at DESC")
    rows = cursor.fetchall()
    conn.close()
    return [format_account_output(dict(r)) for r in rows]

def get_account_stats(account_code: str, from_date: Optional[str] = None, to_date: Optional[str] = None) -> Dict[str, Any]:
    """Métricas por cuenta (queued, sent, delivered, read, failed, inbound, opted_out)."""
    acc = get_account(account_code)
    if not acc:
        return {}

    conn = get_db()
    cursor = conn.cursor()
    time_filter = ""
    params = [account_code]
    if from_date:
        time_filter += " AND created_at >= ?"
        params.append(from_date)
    if to_date:
        time_filter += " AND created_at <= ?"
        params.append(to_date)

    cursor.execute(f"""
        SELECT 
            COUNT(*) as total,
            SUM(CASE WHEN status = 'queued' THEN 1 ELSE 0 END) as queued,
            SUM(CASE WHEN status = 'deferred' THEN 1 ELSE 0 END) as deferred,
            SUM(CASE WHEN status = 'sent' THEN 1 ELSE 0 END) as sent,
            SUM(CASE WHEN status = 'delivered' THEN 1 ELSE 0 END) as delivered,
            SUM(CASE WHEN status = 'read' THEN 1 ELSE 0 END) as read,
            SUM(CASE WHEN status = 'failed' THEN 1 ELSE 0 END) as failed
        FROM v1_messages
        WHERE account_code = ? {time_filter}
    """, tuple(params))
    r = cursor.fetchone()
    msg_stats = dict(r) if r else {}

    cursor.execute("SELECT COUNT(*) as opted_out_total FROM account_opt_outs WHERE account_code = ? AND opted_out = 1", (account_code,))
    opt_r = cursor.fetchone()
    opt_total = (opt_r.get("opted_out_total") if opt_r else 0) or 0

    ev_params = [account_code]
    ev_filter = ""
    if from_date:
        ev_filter += " AND created_at >= ?"
        ev_params.append(from_date)
    if to_date:
        ev_filter += " AND created_at <= ?"
        ev_params.append(to_date)
    cursor.execute(f"SELECT COUNT(*) as inbound_total FROM v1_events WHERE account_code = ? AND event_type = 'message.inbound' {ev_filter}", tuple(ev_params))
    inb_r = cursor.fetchone()
    inbound_total = (inb_r.get("inbound_total") if inb_r else 0) or 0

    conn.close()
    return {
        "account_code": account_code,
        "tenant_name": acc.get("tenant_name"),
        "channel_mode": acc.get("channel_mode"),
        "channel_name": acc.get("channel_name"),
        "from": from_date,
        "to": to_date,
        "stats": {
            "total_messages": msg_stats.get("total") or 0,
            "queued": msg_stats.get("queued") or 0,
            "deferred": msg_stats.get("deferred") or 0,
            "sent": msg_stats.get("sent") or 0,
            "delivered": msg_stats.get("delivered") or 0,
            "read": msg_stats.get("read") or 0,
            "failed": msg_stats.get("failed") or 0,
            "inbound": inbound_total,
            "opted_out": opt_total
        }
    }

def hash_phone_for_suppression(phone: str) -> str:
    """Hash irreversible SHA-256 + pepper para lista mínima de supresión (Ley 21.719)."""
    import hashlib as _hl
    clean = sanitize_phone(phone)
    pepper = require_env("OPT_OUT_PEPPER")
    return _hl.sha256(f"{pepper}:{clean}".encode("utf-8")).hexdigest()

def set_account_opt_out(account_code: str, phone: str, opted_out: bool, keyword_used: str = "BAJA") -> Dict[str, Any]:
    """Registra baja o reactivación EXCLUSIVA para el par (account_code, phone) y sincroniza lista mínima de supresión."""
    clean = sanitize_phone(phone)
    acc = account_code.strip()
    now_str = now_santiago_iso()
    val = 1 if opted_out else 0
    kw = keyword_used.strip().upper() if opted_out else None
    p_hash = hash_phone_for_suppression(clean)

    conn = get_db()
    cursor = conn.cursor()
    cursor.execute("SELECT id FROM account_opt_outs WHERE account_code = ? AND phone = ?", (acc, clean))
    existing = cursor.fetchone()
    if existing:
        if opted_out:
            cursor.execute("""
                UPDATE account_opt_outs
                SET opted_out = 1, keyword_used = ?, opted_out_at = ?
                WHERE account_code = ? AND phone = ?
            """, (kw, now_str, acc, clean))
        else:
            cursor.execute("""
                UPDATE account_opt_outs
                SET opted_out = 0, opted_in_at = ?
                WHERE account_code = ? AND phone = ?
            """, (now_str, acc, clean))
    else:
        cursor.execute("""
            INSERT INTO account_opt_outs (account_code, phone, opted_out, keyword_used, opted_out_at, opted_in_at)
            VALUES (?, ?, ?, ?, ?, ?)
        """, (acc, clean, val, kw, now_str if opted_out else None, None if opted_out else now_str))

    if opted_out:
        cursor.execute("SELECT id FROM opt_out_suppression WHERE phone_hash = ? AND account_code = ?", (p_hash, acc))
        if cursor.fetchone():
            cursor.execute("UPDATE opt_out_suppression SET opted_out_at = ? WHERE phone_hash = ? AND account_code = ?", (now_str, p_hash, acc))
        else:
            cursor.execute("INSERT INTO opt_out_suppression (phone_hash, account_code, opted_out_at) VALUES (?, ?, ?)", (p_hash, acc, now_str))
    else:
        cursor.execute("DELETE FROM opt_out_suppression WHERE phone_hash = ? AND account_code = ?", (p_hash, acc))

    conn.commit()
    cursor.execute("SELECT * FROM account_opt_outs WHERE account_code = ? AND phone = ?", (acc, clean))
    row = cursor.fetchone()
    conn.close()
    return dict(row) if row else {}

def is_contact_opted_out_for_account(account_code: str, phone: str) -> Optional[Dict[str, Any]]:
    """Retorna el registro de opt-out si el cliente está dado de baja (tabla normal o lista de supresión con hash)."""
    clean = sanitize_phone(phone)
    acc = account_code.strip()
    p_hash = hash_phone_for_suppression(clean)
    conn = get_db()
    cursor = conn.cursor()
    cursor.execute("""
        SELECT * FROM account_opt_outs
        WHERE account_code = ? AND phone = ? AND opted_out = 1
    """, (acc, clean))
    row = cursor.fetchone()
    if row:
        conn.close()
        return dict(row)

    cursor.execute("""
        SELECT * FROM opt_out_suppression
        WHERE phone_hash = ? AND account_code = ?
    """, (p_hash, acc))
    sup_row = cursor.fetchone()
    conn.close()
    if sup_row:
        r_dict = dict(sup_row)
        r_dict["keyword_used"] = "SUPPRESSION_LIST"
        return r_dict
    return None

def _enrich_v1_message(row: Optional[Dict[str, Any]]) -> Optional[Dict[str, Any]]:
    if not row:
        return None
    d = dict(row)
    d["fallback_applied"] = bool(d.get("fallback_applied"))
    err_det = d.get("error_detail") or ""
    if ":" in err_det and d.get("status") == "failed":
        d["error_code"] = err_det.split(":", 1)[0].strip()
    else:
        d["error_code"] = None
    raw_meta = d.get("metadata_json")
    if raw_meta:
        try:
            d["metadata"] = json.loads(raw_meta) if isinstance(raw_meta, str) else raw_meta
        except Exception:
            d["metadata"] = {"order_id": d.get("order_id"), "event_at": d.get("event_at")}
    else:
        d["metadata"] = {"order_id": d.get("order_id"), "event_at": d.get("event_at")}
    return d

def supersede_deferred_messages(account_code: str, order_id: str) -> List[Dict[str, Any]]:
    """Marca mensajes 'deferred' previos de la misma (account_code, order_id) como 'superseded' y los retorna."""
    if not account_code or not order_id:
        return []
    conn = get_db()
    cursor = conn.cursor()
    cursor.execute("""
        SELECT *
        FROM v1_messages
        WHERE account_code = ? AND order_id = ? AND status = 'deferred'
    """, (account_code.strip(), order_id.strip()))
    rows = [_enrich_v1_message(dict(r)) for r in cursor.fetchall()]
    if rows:
        now_str = now_santiago_iso()
        cursor.execute("""
            UPDATE v1_messages
            SET status = 'superseded', updated_at = ?
            WHERE account_code = ? AND order_id = ? AND status = 'deferred'
        """, (now_str, account_code.strip(), order_id.strip()))
        conn.commit()
    conn.close()
    return [r for r in rows if r]

def create_v1_message(
    account_code: str,
    external_ref: str,
    order_id: Optional[str],
    channel_name: str,
    to_phone: str,
    template_name: Optional[str],
    rendered_text: str,
    event_at: Optional[str],
    idempotency_key: Optional[str] = None,
    channel_used: str = "shared_pro",
    quoted_message_id: Optional[str] = None,
    status: str = "queued",
    scheduled_for: Optional[str] = None,
    metadata_json: Optional[str] = None,
    fallback_applied: bool = False,
    payload_hash: Optional[str] = None
) -> Dict[str, Any]:
    msg_id = _generate_prefixed_id("msg")
    now_str = now_santiago_iso()
    clean = sanitize_phone(to_phone)
    fb_val = 1 if fallback_applied else 0
    conn = get_db()
    cursor = conn.cursor()
    cursor.execute("""
        INSERT INTO v1_messages (
            message_id, idempotency_key, account_code, external_ref, order_id,
            channel_name, channel_used, to_phone, template_name, rendered_text, event_at,
            status, provider_message_id, quoted_message_id, scheduled_for,
            metadata_json, fallback_applied, payload_hash, attempts, created_at, updated_at
        ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, NULL, ?, ?, ?, ?, ?, 0, ?, ?)
    """, (
        msg_id, idempotency_key, account_code, external_ref, order_id,
        channel_name, channel_used, clean, template_name, rendered_text, event_at,
        status, quoted_message_id, scheduled_for,
        metadata_json, fb_val, payload_hash, now_str, now_str
    ))
    conn.commit()
    cursor.execute("SELECT * FROM v1_messages WHERE message_id = ?", (msg_id,))
    row = cursor.fetchone()
    conn.close()
    return _enrich_v1_message(dict(row)) if row else {}

def get_v1_message_by_idempotency(idempotency_key: str) -> Optional[Dict[str, Any]]:
    """Retorna el mensaje si la Idempotency-Key existe y fue creada hace menos de 24 horas (TTL 24h)."""
    if not idempotency_key:
        return None
    from datetime import timedelta
    cutoff = (datetime.now(SANTIAGO_TZ) - timedelta(hours=24)).replace(microsecond=0).isoformat()
    conn = get_db()
    cursor = conn.cursor()
    cursor.execute(
        "SELECT * FROM v1_messages WHERE idempotency_key = ? AND created_at >= ?",
        (idempotency_key.strip(), cutoff)
    )
    row = cursor.fetchone()
    conn.close()
    return _enrich_v1_message(dict(row)) if row else None

def get_v1_message(message_id: str) -> Optional[Dict[str, Any]]:
    conn = get_db()
    cursor = conn.cursor()
    cursor.execute("SELECT * FROM v1_messages WHERE message_id = ?", (message_id.strip(),))
    row = cursor.fetchone()
    conn.close()
    return _enrich_v1_message(dict(row)) if row else None

def update_v1_message_status(
    message_id: str,
    status: str,
    provider_message_id: Optional[str] = None,
    error_detail: Optional[str] = None,
    increment_attempts: bool = False,
    scheduled_for: Optional[str] = None
) -> Optional[Dict[str, Any]]:
    now_str = now_santiago_iso()
    conn = get_db()
    cursor = conn.cursor()
    cursor.execute("SELECT * FROM v1_messages WHERE message_id = ?", (message_id,))
    existing = cursor.fetchone()
    if not existing:
        conn.close()
        return None

    attempts = (existing.get("attempts") or 0) + (1 if increment_attempts else 0)
    sent_at = now_str if status == "sent" and not existing.get("sent_at") else existing.get("sent_at")
    delivered_at = now_str if status == "delivered" and not existing.get("delivered_at") else existing.get("delivered_at")
    read_at = now_str if status == "read" and not existing.get("read_at") else existing.get("read_at")
    prov_id = provider_message_id or existing.get("provider_message_id")
    err = error_detail if error_detail is not None else existing.get("error_detail")
    sched = scheduled_for if scheduled_for is not None else existing.get("scheduled_for")

    cursor.execute("""
        UPDATE v1_messages
        SET status = ?, provider_message_id = ?, error_detail = ?,
            attempts = ?, sent_at = ?, delivered_at = ?, read_at = ?, scheduled_for = ?, updated_at = ?
        WHERE message_id = ?
    """, (status, prov_id, err, attempts, sent_at, delivered_at, read_at, sched, now_str, message_id))
    conn.commit()
    cursor.execute("SELECT * FROM v1_messages WHERE message_id = ?", (message_id,))
    row = cursor.fetchone()
    conn.close()
    return _enrich_v1_message(dict(row)) if row else None

def get_v1_message_by_provider_id(provider_message_id: str) -> Optional[Dict[str, Any]]:
    if not provider_message_id:
        return None
    conn = get_db()
    cursor = conn.cursor()
    cursor.execute("SELECT * FROM v1_messages WHERE provider_message_id = ? OR message_id = ?", (provider_message_id.strip(), provider_message_id.strip()))
    row = cursor.fetchone()
    conn.close()
    return _enrich_v1_message(dict(row)) if row else None

def get_last_v1_context_for_phone(phone: str, channel_name: Optional[str] = None) -> Optional[Dict[str, Any]]:
    """Resuelve el último mensaje despachado a `phone`."""
    clean = sanitize_phone(phone)
    conn = get_db()
    cursor = conn.cursor()
    if channel_name:
        cursor.execute("""
            SELECT * FROM v1_messages
            WHERE to_phone = ? AND channel_name = ?
            ORDER BY created_at DESC LIMIT 1
        """, (clean, channel_name.strip()))
    else:
        cursor.execute("""
            SELECT * FROM v1_messages
            WHERE to_phone = ?
            ORDER BY created_at DESC LIMIT 1
        """, (clean,))
    row = cursor.fetchone()
    conn.close()
    return dict(row) if row else None

def resolve_inbound_routing(
    phone: str,
    channel_name: str,
    quoted_stanza_id: Optional[str] = None,
    shared_channels: Optional[List[str]] = None
) -> Dict[str, Any]:
    """
    Ruteo de respuestas en el número compartido PRO (y tras failover a backup):
    1. Si cita un mensaje, gana el crematorio de ese mensaje (100% fidelidad).
    2. Si no, busca el último aviso a ese teléfono en un plazo máximo de 30 días (en todo el pool compartido si aplica).
    3. Si dos crematorios distintos avisaron en ese plazo o han pasado > 30 días: routing = 'ambiguous'.
    """
    clean = sanitize_phone(phone)
    conn = get_db()
    cursor = conn.cursor()

    # 1. Mensaje citado
    if quoted_stanza_id:
        cursor.execute("""
            SELECT * FROM v1_messages 
            WHERE provider_message_id = ? OR message_id = ?
            LIMIT 1
        """, (quoted_stanza_id.strip(), quoted_stanza_id.strip()))
        quoted_msg = cursor.fetchone()
        if quoted_msg:
            conn.close()
            return {
                "account_code": quoted_msg["account_code"],
                "external_ref": quoted_msg.get("external_ref"),
                "order_id": quoted_msg.get("order_id"),
                "routing": "quoted",
                "quoted_message_id": quoted_stanza_id
            }

    # 2. Ventana de 30 días
    from datetime import datetime, timedelta
    cutoff = (datetime.now() - timedelta(days=30)).strftime("%Y-%m-%d %H:%M:%S")
    is_shared_pool = bool(shared_channels and channel_name.strip() in shared_channels)

    if is_shared_pool:
        cursor.execute("""
            SELECT DISTINCT account_code 
            FROM v1_messages 
            WHERE to_phone = ? AND channel_used = 'shared_pro' AND created_at >= ?
        """, (clean, cutoff))
    else:
        cursor.execute("""
            SELECT DISTINCT account_code 
            FROM v1_messages 
            WHERE to_phone = ? AND channel_name = ? AND created_at >= ?
        """, (clean, channel_name.strip(), cutoff))
    recent_accounts = cursor.fetchall()

    if len(recent_accounts) == 1:
        target_acc = recent_accounts[0]["account_code"]
        if is_shared_pool:
            cursor.execute("""
                SELECT * FROM v1_messages 
                WHERE to_phone = ? AND channel_used = 'shared_pro' AND account_code = ? AND created_at >= ?
                ORDER BY created_at DESC LIMIT 1
            """, (clean, target_acc, cutoff))
        else:
            cursor.execute("""
                SELECT * FROM v1_messages 
                WHERE to_phone = ? AND channel_name = ? AND account_code = ? AND created_at >= ?
                ORDER BY created_at DESC LIMIT 1
            """, (clean, channel_name.strip(), target_acc, cutoff))
        last_m = cursor.fetchone()
        conn.close()
        return {
            "account_code": target_acc,
            "external_ref": last_m.get("external_ref") if last_m else None,
            "order_id": last_m.get("order_id") if last_m else None,
            "routing": "recent_30d",
            "quoted_message_id": None
        }

    conn.close()
    return {
        "account_code": None,
        "external_ref": None,
        "order_id": None,
        "routing": "ambiguous",
        "quoted_message_id": None
    }

def should_send_inbound_auto_reply(phone: str, channel_name: str, throttle_days: float = 7, throttle_hours: Optional[float] = None) -> bool:
    """Verifica si corresponde enviar la respuesta automática (cooldown anti-bucle por horas o días)."""
    clean = sanitize_phone(phone)
    from datetime import datetime, timedelta
    if throttle_hours is not None:
        cutoff = (datetime.now() - timedelta(hours=throttle_hours)).strftime("%Y-%m-%d %H:%M:%S")
    else:
        cutoff = (datetime.now() - timedelta(days=throttle_days)).strftime("%Y-%m-%d %H:%M:%S")

    conn = get_db()
    cursor = conn.cursor()
    cursor.execute("""
        SELECT id FROM inbound_auto_replies
        WHERE phone = ? AND channel_name = ? AND replied_at >= ?
        LIMIT 1
    """, (clean, channel_name.strip(), cutoff))
    row = cursor.fetchone()
    conn.close()
    return row is None

def record_inbound_auto_reply(phone: str, channel_name: str, account_code: Optional[str] = None):
    clean = sanitize_phone(phone)
    now_str = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    conn = get_db()
    cursor = conn.cursor()
    cursor.execute("""
        INSERT INTO inbound_auto_replies (phone, channel_name, account_code, replied_at)
        VALUES (?, ?, ?, ?)
    """, (clean, channel_name.strip(), account_code, now_str))
    conn.commit()
    conn.close()

def has_customer_interacted_in_last_24h(phone: str) -> bool:
    """Valida si el cliente ha enviado un mensaje entrante en las últimas 24 horas (abriendo ventana de texto libre)."""
    clean = sanitize_phone(phone)
    from datetime import datetime, timedelta
    cutoff = (datetime.now() - timedelta(hours=24)).strftime("%Y-%m-%d %H:%M:%S")

    conn = get_db()
    cursor = conn.cursor()
    cursor.execute("""
        SELECT id FROM chat_messages
        WHERE phone = ? AND direction = 'incoming' AND created_at >= ?
        LIMIT 1
    """, (clean, cutoff))
    row = cursor.fetchone()
    conn.close()
    return row is not None

def get_accounts_messaging_phone_in_days(phone: str, channel_name: Optional[str] = None, days: int = 30) -> List[str]:
    """Retorna todos los account_code que escribieron a `phone` en los últimos N días (para bajas ambiguas)."""
    clean = sanitize_phone(phone)
    from datetime import timedelta
    cutoff = (datetime.now(SANTIAGO_TZ) - timedelta(days=days)).replace(microsecond=0).isoformat()
    conn = get_db()
    cursor = conn.cursor()
    if channel_name:
        cursor.execute("""
            SELECT DISTINCT account_code FROM v1_messages
            WHERE to_phone = ? AND channel_name = ? AND created_at >= ?
        """, (clean, channel_name.strip(), cutoff))
    else:
        cursor.execute("""
            SELECT DISTINCT account_code FROM v1_messages
            WHERE to_phone = ? AND created_at >= ?
        """, (clean, cutoff))
    rows = cursor.fetchall()
    conn.close()
    return [r["account_code"] for r in rows if r.get("account_code")]

def create_v1_event(
    event_id: str,
    event_type: str,
    account_code: Optional[str],
    payload_json: str
) -> Dict[str, Any]:
    now_str = now_santiago_iso()
    conn = get_db()
    cursor = conn.cursor()
    cursor.execute("""
        INSERT INTO v1_events (event_id, event_type, account_code, payload_json, status, attempts, created_at)
        VALUES (?, ?, ?, ?, 'pending', 0, ?)
    """, (event_id, event_type, account_code, payload_json, now_str))
    conn.commit()
    conn.close()
    return {
        "event_id": event_id,
        "event_type": event_type,
        "account_code": account_code,
        "status": "pending",
        "created_at": now_str
    }

def update_v1_event_status(
    event_id: str,
    status: str,
    attempts: int,
    last_error: Optional[str] = None
):
    now_str = now_santiago_iso()
    delivered_at = now_str if status == "delivered" else None
    conn = get_db()
    cursor = conn.cursor()
    cursor.execute("""
        UPDATE v1_events
        SET status = ?, attempts = ?, last_error = ?, delivered_at = COALESCE(?, delivered_at)
        WHERE event_id = ?
    """, (status, attempts, last_error, delivered_at, event_id))
    conn.commit()
    conn.close()

def list_v1_events(
    since: Optional[str] = None,
    cursor_str: Optional[str] = None,
    account_code: Optional[str] = None,
    limit: int = 100
) -> Dict[str, Any]:
    """
    Lista eventos salientes para recuperación ante caídas (GET /v1/events) con:
    - Retención máxima de 90 días.
    - Paginación determinista por cursor `(created_at, event_id)` para evitar saltos si hay >100 eventos/seg.
    """
    import base64 as _b64
    from datetime import timedelta
    cutoff_90d = (datetime.now(SANTIAGO_TZ) - timedelta(days=90)).replace(microsecond=0).isoformat()

    conn = get_db()
    cursor = conn.cursor()
    query = "SELECT * FROM v1_events WHERE created_at >= ?"
    params: List[Any] = [cutoff_90d]

    if since:
        query += " AND created_at >= ?"
        params.append(since.strip())
    if account_code:
        query += " AND account_code = ?"
        params.append(account_code.strip())
    if cursor_str:
        try:
            decoded = _b64.urlsafe_b64decode(cursor_str.strip().encode("utf-8")).decode("utf-8")
            c_ts, c_id = decoded.split("|", 1)
            query += " AND (created_at < ? OR (created_at = ? AND event_id < ?))"
            params.extend([c_ts, c_ts, c_id])
        except Exception:
            pass

    safe_limit = min(max(1, limit), 500)
    query += " ORDER BY created_at DESC, event_id DESC LIMIT ?"
    params.append(safe_limit + 1)
    cursor.execute(query, tuple(params))
    rows = [dict(r) for r in cursor.fetchall()]
    conn.close()

    has_more = len(rows) > safe_limit
    items = rows[:safe_limit]
    next_cursor = None
    if has_more and items:
        last_item = items[-1]
        raw_cur = f"{last_item['created_at']}|{last_item['event_id']}"
        next_cursor = _b64.urlsafe_b64encode(raw_cur.encode("utf-8")).decode("utf-8")

    return {
        "items": items,
        "next_cursor": next_cursor,
        "has_more": has_more
    }

def get_v1_event(event_id: str) -> Optional[Dict[str, Any]]:
    conn = get_db()
    cursor = conn.cursor()
    cursor.execute("SELECT * FROM v1_events WHERE event_id = ?", (event_id.strip(),))
    row = cursor.fetchone()
    conn.close()
    return dict(row) if row else None

def delete_account_data(account_code: str) -> Dict[str, int]:
    """Cumplimiento Ley 21.719: elimina la cuenta y todo su historial asociado."""
    clean_acc = account_code.strip()
    conn = get_db()
    cursor = conn.cursor()
    counts: Dict[str, int] = {}
    for tbl in ["v1_events", "v1_messages", "account_opt_outs", "completed_orders", "inbound_auto_replies", "accounts"]:
        cursor.execute(f"DELETE FROM {tbl} WHERE account_code = ?", (clean_acc,))
        counts[tbl] = cursor.rowcount if cursor.rowcount and cursor.rowcount > 0 else 0
    conn.commit()
    conn.close()
    return counts


def delete_contact_data(phone: str) -> Dict[str, int]:
    """Cumplimiento Ley 21.719 (Derecho al Olvido): elimina todos los registros asociados a un teléfono."""
    clean = sanitize_phone(phone)
    conn = get_db()
    cursor = conn.cursor()
    counts: Dict[str, int] = {}
    for tbl, col in [
        ("v1_messages", "to_phone"),
        ("account_opt_outs", "phone"),
        ("inbound_auto_replies", "phone"),
        ("completed_orders", "phone"),
        ("chat_messages", "phone"),
        ("contacts", "phone"),
    ]:
        cursor.execute(f"DELETE FROM {tbl} WHERE {col} = ?", (clean,))
        counts[tbl] = cursor.rowcount if cursor.rowcount and cursor.rowcount > 0 else 0
    conn.commit()
    conn.close()
    return counts

def prune_old_technical_logs(retention_days: int = 90) -> Dict[str, int]:
    """
    Purga técnica periódica de logs antiguos para evitar crecimiento indefinido de la base de datos:
    - v1_events: purga eventos completados ('delivered', 'ignored') con más de `retention_days` días.
    - message_logs: purga registros de auditoría y delay con más de `retention_days` días.
    - inbound_auto_replies: purga cooldowns resueltos con más de 30 días.
    - chat_messages: purga mensajes de chat con más de 180 días.
    - IMPORTANTE: Respeta íntegramente las tablas de Opt-Out (account_opt_outs, opt_out_suppression)
      exigidas por Ley 21.719, las cuales NUNCA se eliminan.
    """
    from datetime import datetime, timedelta
    cutoff_90 = (datetime.now() - timedelta(days=retention_days)).strftime("%Y-%m-%d %H:%M:%S")
    cutoff_90_iso = (datetime.now(SANTIAGO_TZ) - timedelta(days=retention_days)).replace(microsecond=0).isoformat()
    cutoff_30 = (datetime.now() - timedelta(days=30)).strftime("%Y-%m-%d %H:%M:%S")
    cutoff_180 = (datetime.now() - timedelta(days=180)).strftime("%Y-%m-%d %H:%M:%S")

    conn = get_db()
    cursor = conn.cursor()
    counts: Dict[str, int] = {}
    try:
        cursor.execute("""
            DELETE FROM v1_events 
            WHERE status IN ('delivered', 'ignored') 
              AND (created_at < ? OR created_at < ?)
        """, (cutoff_90, cutoff_90_iso))
        counts["v1_events"] = cursor.rowcount if cursor.rowcount and cursor.rowcount > 0 else 0

        cursor.execute("DELETE FROM message_logs WHERE created_at < ?", (cutoff_90,))
        counts["message_logs"] = cursor.rowcount if cursor.rowcount and cursor.rowcount > 0 else 0

        cursor.execute("DELETE FROM inbound_auto_replies WHERE replied_at < ?", (cutoff_30,))
        counts["inbound_auto_replies"] = cursor.rowcount if cursor.rowcount and cursor.rowcount > 0 else 0

        cursor.execute("DELETE FROM chat_messages WHERE created_at < ?", (cutoff_180,))
        counts["chat_messages"] = cursor.rowcount if cursor.rowcount and cursor.rowcount > 0 else 0

        cursor.execute("DELETE FROM broadcast_dispatches WHERE created_at < ? OR created_at < ?", (cutoff_90, cutoff_90_iso))
        counts["broadcast_dispatches"] = cursor.rowcount if cursor.rowcount and cursor.rowcount > 0 else 0

        conn.commit()
    except Exception as ex:
        print("[PRUNE_LOGS ERROR]:", ex)
    finally:
        conn.close()

    return counts

def generate_db_backup_sql() -> str:
    """
    Genera un script SQL completo con estructura y datos de la base de datos actual.
    Compatible con PostgreSQL (vía pg_dump en docker o local) y SQLite (vía iterdump).
    """
    if is_using_postgres():
        db_url = os.getenv("DATABASE_URL", DATABASE_URL)
        from urllib.parse import urlparse
        import subprocess
        parsed = urlparse(db_url)
        user = parsed.username or os.getenv("POSTGRES_USER", "usuario_pro")
        dbname = parsed.path.lstrip("/") or os.getenv("POSTGRES_DB", "saas_crm")

        # 1. Intentar dump vía contenedor docker postgres_db
        try:
            cmd = ["docker", "exec", "postgres_db", "pg_dump", "-U", user, "-d", dbname, "--clean", "--if-exists"]
            res = subprocess.run(cmd, stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True, encoding="utf-8", timeout=45)
            if res.returncode == 0 and res.stdout and len(res.stdout) > 200:
                return res.stdout
            else:
                if res.stderr:
                    print("[BACKUP DB WARNING] docker pg_dump stderr:", res.stderr.strip())
        except Exception as e:
            print("[BACKUP DB WARNING] No se pudo ejecutar pg_dump en docker:", e)

        # 2. Intentar pg_dump local en PATH del sistema
        try:
            env = os.environ.copy()
            if parsed.password:
                env["PGPASSWORD"] = parsed.password
            cmd_local = ["pg_dump", "-h", parsed.hostname or "127.0.0.1", "-p", str(parsed.port or 5432), "-U", user, "-d", dbname, "--clean", "--if-exists"]
            res = subprocess.run(cmd_local, stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True, encoding="utf-8", env=env, timeout=45)
            if res.returncode == 0 and res.stdout and len(res.stdout) > 200:
                return res.stdout
        except Exception as e:
            print("[BACKUP DB WARNING] No se pudo ejecutar pg_dump local:", e)

    # 3. Fallback SQLite: genera script SQL con tablas e inserts completos
    conn = sqlite3.connect(DB_PATH)
    try:
        return "\n".join(conn.iterdump())
    finally:
        conn.close()

def is_internal_system_phone(phone: str) -> bool:
    """Verifica si el teléfono corresponde a una línea/chip interna del sistema (anti-bucle)."""
    if not phone:
        return False
    clean = sanitize_phone(phone)
    if not clean:
        return False
    import core.config as cfg
    if getattr(cfg, "BOT_PHONE", None) and sanitize_phone(cfg.BOT_PHONE) == clean:
        return True
    try:
        conn = get_db()
        cursor = conn.cursor()
        cursor.execute("SELECT tenant_phone FROM accounts WHERE tenant_phone IS NOT NULL AND tenant_phone != ''")
        rows = cursor.fetchall()
        conn.close()
        for r in rows:
            val = r.get("tenant_phone") if isinstance(r, dict) else r[0]
            if val and sanitize_phone(val) == clean:
                return True
    except Exception as ex:
        print("[IS_INTERNAL_SYSTEM_PHONE ERROR]", ex)
    return False

def reset_sandbox_test_context(phone: Optional[str] = None) -> Dict[str, Any]:
    """
    Limpia la memoria de pruebas, historiales cruzados y cooldowns
    para un número específico o para toda la Whitelist de pruebas.
    """
    conn = get_db()
    cursor = conn.cursor()

    target_phones = []
    if phone:
        target_phones = [sanitize_phone(phone)]
    else:
        try:
            cursor.execute("SELECT phone FROM test_whitelist WHERE is_active = 1")
            target_phones = [sanitize_phone(r.get("phone") if isinstance(r, dict) else r[0]) for r in cursor.fetchall()]
        except Exception:
            target_phones = []

    target_phones = [p for p in target_phones if p]
    if not target_phones:
        conn.close()
        return {"success": True, "cleaned_phones": [], "message": "No hay números de prueba activos para resetear."}

    placeholders = ",".join(["?"] * len(target_phones))

    # Limpiar cooldowns de auto-respuesta
    cursor.execute(f"DELETE FROM inbound_auto_replies WHERE phone IN ({placeholders})", tuple(target_phones))
    ar_deleted = cursor.rowcount

    # Limpiar opt-outs / opt-ins de prueba
    cursor.execute(f"DELETE FROM account_opt_outs WHERE phone IN ({placeholders})", tuple(target_phones))
    opt_deleted = cursor.rowcount

    # Limpiar mensajes en v1_messages para desvincular el ruteo de 30 días
    cursor.execute(f"DELETE FROM v1_messages WHERE to_phone IN ({placeholders})", tuple(target_phones))
    v1_deleted = cursor.rowcount

    # Limpiar historial de chat_messages de prueba
    cursor.execute(f"DELETE FROM chat_messages WHERE phone IN ({placeholders})", tuple(target_phones))
    chat_deleted = cursor.rowcount

    conn.commit()
    conn.close()

    return {
        "success": True,
        "cleaned_phones": target_phones,
        "records_deleted": {
            "v1_messages": max(0, v1_deleted),
            "chat_messages": max(0, chat_deleted),
            "inbound_auto_replies": max(0, ar_deleted),
            "account_opt_outs": max(0, opt_deleted)
        },
        "message": f"Contexto de pruebas limpiado exitosamente para {len(target_phones)} número(s) de Whitelist."
    }


def count_deferred_messages_by_account() -> Dict[str, int]:
    """Cuenta cuántos mensajes diferidos (en espera nocturna) tiene cada cuenta."""
    conn = get_db()
    cursor = conn.cursor()
    cursor.execute("""
        SELECT account_code, COUNT(*) as cnt
        FROM v1_messages
        WHERE status = 'deferred'
        GROUP BY account_code
    """)
    rows = cursor.fetchall()
    conn.close()
    res: Dict[str, int] = {}
    for r in rows:
        acc_code = r["account_code"] if isinstance(r, dict) else r[0]
        cnt = r["cnt"] if isinstance(r, dict) else r[1]
        if acc_code:
            res[acc_code] = int(cnt or 0)
    return res


def release_deferred_messages(account_code: Optional[str] = None) -> List[Dict[str, Any]]:
    """
    Libera los mensajes diferidos (status='deferred') pasándolos a 'queued' con scheduled_for=NULL
    para su despacho inmediato. Retorna los mensajes liberados.
    """
    conn = get_db()
    cursor = conn.cursor()
    now_str = now_santiago_iso()
    if account_code:
        cursor.execute("""
            SELECT message_id, account_code, to_phone, template_name
            FROM v1_messages
            WHERE status = 'deferred' AND account_code = ?
            ORDER BY created_at ASC
        """, (account_code.strip(),))
    else:
        cursor.execute("""
            SELECT message_id, account_code, to_phone, template_name
            FROM v1_messages
            WHERE status = 'deferred'
            ORDER BY created_at ASC
        """)
    rows = [dict(r) for r in cursor.fetchall()]
    if rows:
        if account_code:
            cursor.execute("""
                UPDATE v1_messages
                SET status = 'queued', scheduled_for = NULL, updated_at = ?
                WHERE status = 'deferred' AND account_code = ?
            """, (now_str, account_code.strip()))
        else:
            cursor.execute("""
                UPDATE v1_messages
                SET status = 'queued', scheduled_for = NULL, updated_at = ?
                WHERE status = 'deferred'
            """, (now_str,))
        conn.commit()
    conn.close()
    return rows



