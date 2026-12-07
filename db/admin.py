"""
Gestión de Clientes API B2B, Whitelist de pruebas, Chips asignados y Usuarios con Bcrypt.
"""
import os
import json
import secrets
import bcrypt
from datetime import datetime
from typing import List, Dict, Any, Optional

from db.connection import get_db, now_santiago_iso, sanitize_phone

def hash_password(password: str) -> str:
    """Genera hash Bcrypt seguro con salt para almacenamiento en BD."""
    return bcrypt.hashpw(password.encode("utf-8"), bcrypt.gensalt()).decode("utf-8")

def verify_password(plain_password: str, hashed_password: str) -> bool:
    """Verifica contraseña en texto plano contra su hash Bcrypt."""
    try:
        return bcrypt.checkpw(plain_password.encode("utf-8"), hashed_password.encode("utf-8"))
    except Exception:
        return False

def list_api_clients() -> List[Dict[str, Any]]:
    conn = get_db()
    cursor = conn.cursor()
    cursor.execute("SELECT * FROM api_clients ORDER BY id ASC")
    rows = cursor.fetchall()
    conn.close()
    return [dict(r) for r in rows]

def get_api_client_by_code(client_code: str) -> Optional[Dict[str, Any]]:
    conn = get_db()
    cursor = conn.cursor()
    cursor.execute("SELECT * FROM api_clients WHERE client_code = ?", (client_code.strip(),))
    row = cursor.fetchone()
    conn.close()
    return dict(row) if row else None

def get_api_client_by_api_key(api_key: str) -> Optional[Dict[str, Any]]:
    conn = get_db()
    cursor = conn.cursor()
    cursor.execute("SELECT * FROM api_clients WHERE api_key = ?", (api_key.strip(),))
    row = cursor.fetchone()
    conn.close()
    return dict(row) if row else None

def get_api_client_by_admin_key(admin_key: str) -> Optional[Dict[str, Any]]:
    conn = get_db()
    cursor = conn.cursor()
    cursor.execute("SELECT * FROM api_clients WHERE admin_key = ?", (admin_key.strip(),))
    row = cursor.fetchone()
    conn.close()
    return dict(row) if row else None

def create_api_client(
    name: str,
    category: str = "crematorios",
    webhook_url: Optional[str] = None,
    assigned_channel: str = "vinzer_pro_shared",
    assigned_number: str = "",
    api_key: Optional[str] = None,
    admin_key: Optional[str] = None,
    webhook_secret: Optional[str] = None
) -> Dict[str, Any]:
    import secrets
    now_str = now_santiago_iso()
    client_code = f"cli_{secrets.token_hex(6)}"
    api_key = (api_key or f"evo_live_{secrets.token_hex(24)}").strip()
    admin_key = (admin_key or f"evo_admin_{secrets.token_hex(24)}").strip()
    webhook_secret = (webhook_secret or f"whsec_{secrets.token_hex(24)}").strip()
    url_clean = (webhook_url or "").strip()

    conn = get_db()
    cursor = conn.cursor()
    cursor.execute("""
        INSERT INTO api_clients (
            client_code, name, category, api_key, admin_key,
            webhook_url, webhook_secret, assigned_channel, assigned_number,
            status, created_at, updated_at
        ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, 'active', ?, ?)
    """, (
        client_code, name.strip(), category.strip(),
        api_key, admin_key, url_clean, webhook_secret,
        assigned_channel.strip(), assigned_number.strip(),
        now_str, now_str
    ))
    conn.commit()
    conn.close()
    return {
        "client_code": client_code,
        "name": name.strip(),
        "category": category.strip(),
        "api_key": api_key,
        "admin_key": admin_key,
        "webhook_url": url_clean,
        "webhook_secret": webhook_secret,
        "assigned_channel": assigned_channel.strip(),
        "assigned_number": assigned_number.strip(),
        "status": "active",
        "created_at": now_str,
        "updated_at": now_str
    }

def update_api_client_status(client_code: str, status: str) -> bool:
    clean_code = client_code.strip()
    clean_status = status.strip().lower()
    if clean_status not in {"active", "suspended", "revoked"}:
        return False
    now_str = now_santiago_iso()
    conn = get_db()
    cursor = conn.cursor()
    cursor.execute("""
        UPDATE api_clients
        SET status = ?, updated_at = ?
        WHERE client_code = ?
    """, (clean_status, now_str, clean_code))
    conn.commit()
    affected = cursor.rowcount > 0
    conn.close()
    return affected

def regenerate_api_client_keys(
    client_code: str,
    regenerate_api: bool = True,
    regenerate_admin: bool = False,
    regenerate_webhook: bool = False
) -> Optional[Dict[str, Any]]:
    import secrets
    client = get_api_client_by_code(client_code)
    if not client:
        return None
    now_str = now_santiago_iso()
    new_api_key = f"evo_live_{secrets.token_hex(24)}" if regenerate_api else client["api_key"]
    new_admin_key = f"evo_admin_{secrets.token_hex(24)}" if regenerate_admin else client["admin_key"]
    new_wh_secret = f"whsec_{secrets.token_hex(24)}" if regenerate_webhook else client["webhook_secret"]

    conn = get_db()
    cursor = conn.cursor()
    cursor.execute("""
        UPDATE api_clients
        SET api_key = ?, admin_key = ?, webhook_secret = ?, updated_at = ?
        WHERE client_code = ?
    """, (new_api_key, new_admin_key, new_wh_secret, now_str, client_code.strip()))
    conn.commit()
    conn.close()
    return get_api_client_by_code(client_code)

def update_api_client(client_code: str, data: Dict[str, Any]) -> Optional[Dict[str, Any]]:
    client = get_api_client_by_code(client_code)
    if not client:
        return None
    now_str = now_santiago_iso()

    fields = []
    params = []
    allowed_keys = [
        "name", "category", "assigned_channel", "assigned_number",
        "webhook_url", "webhook_secret", "proxy_enabled", "proxy_host",
        "proxy_port", "proxy_protocol", "proxy_username", "proxy_password", "status"
    ]
    for k in allowed_keys:
        if k in data:
            fields.append(f"{k} = ?")
            val = data[k]
            if k == "proxy_enabled":
                val = 1 if bool(val) else 0
            params.append(val if val is not None else "")

    if not fields:
        return client

    fields.append("updated_at = ?")
    params.append(now_str)
    params.append(client_code.strip())

    sql = f"UPDATE api_clients SET {', '.join(fields)} WHERE client_code = ?"
    conn = get_db()
    cursor = conn.cursor()
    cursor.execute(sql, tuple(params))
    conn.commit()
    conn.close()
    return get_api_client_by_code(client_code)

def delete_api_client(client_code: str) -> bool:
    """Elimina definitivamente una plataforma B2B de la base de datos."""
    clean_code = client_code.strip()
    conn = get_db()
    cursor = conn.cursor()
    cursor.execute("DELETE FROM api_clients WHERE client_code = ?", (clean_code,))
    conn.commit()
    affected = cursor.rowcount > 0
    conn.close()
    return affected

# --- Gestión de Whitelist de Destinatarios de Prueba ---

def get_whitelist_numbers() -> List[Dict[str, Any]]:
    """Retorna la lista de números autorizados en ambiente de pruebas."""
    conn = get_db()
    cursor = conn.cursor()
    cursor.execute("SELECT phone, label, is_active, created_at FROM test_whitelist ORDER BY created_at DESC")
    rows = cursor.fetchall()
    conn.close()
    return [dict(r) for r in rows]

def add_whitelist_number(phone: str, label: str = "") -> Dict[str, Any]:
    """Agrega o reactiva un número a la whitelist de pruebas."""
    cleaned = sanitize_phone(phone)
    if len(cleaned) < 8:
        raise ValueError("Número de teléfono demasiado corto o inválido.")
    clean_label = label.strip() if label else "Número de Prueba"
    now_str = now_santiago_iso()
    conn = get_db()
    cursor = conn.cursor()
    cursor.execute("""
        INSERT INTO test_whitelist (phone, label, is_active, created_at)
        VALUES (?, ?, 1, ?)
        ON CONFLICT (phone) DO UPDATE SET label = EXCLUDED.label, is_active = 1
    """, (cleaned, clean_label, now_str))
    conn.commit()
    conn.close()
    return {"phone": cleaned, "label": clean_label, "is_active": 1, "created_at": now_str}

def remove_whitelist_number(phone: str) -> bool:
    """Elimina un número de la whitelist."""
    cleaned = sanitize_phone(phone)
    conn = get_db()
    cursor = conn.cursor()
    cursor.execute("DELETE FROM test_whitelist WHERE phone = ?", (cleaned,))
    conn.commit()
    affected = cursor.rowcount > 0
    conn.close()
    return affected

def toggle_whitelist_number(phone: str) -> Optional[Dict[str, Any]]:
    """Activa o pausa un número en la whitelist."""
    cleaned = sanitize_phone(phone)
    conn = get_db()
    cursor = conn.cursor()
    cursor.execute("SELECT phone, label, is_active, created_at FROM test_whitelist WHERE phone = ?", (cleaned,))
    row = cursor.fetchone()
    if not row:
        conn.close()
        return None
    new_active = 0 if row["is_active"] else 1
    cursor.execute("UPDATE test_whitelist SET is_active = ? WHERE phone = ?", (new_active, cleaned))
    conn.commit()
    conn.close()
    return {"phone": cleaned, "is_active": new_active}

def is_phone_whitelisted(phone: str) -> bool:
    """Verifica si un número está autorizado en la whitelist (consulta DB en tiempo real)."""
    cleaned = sanitize_phone(phone)
    conn = get_db()
    cursor = conn.cursor()
    cursor.execute("SELECT phone FROM test_whitelist WHERE phone = ? AND is_active = 1", (cleaned,))
    row = cursor.fetchone()
    conn.close()
    if row:
        return True

    # Respaldo secundario desde .env
    env_raw = os.getenv("TEST_RECIPIENT_WHITELIST", "").strip()
    if env_raw:
        env_list = [sanitize_phone(p) for p in env_raw.replace(",", " ").split() if p.strip()]
        return cleaned in env_list
    return True



def update_account_channel(
    account_code: str,
    channel_mode: str,
    channel_name: Optional[str] = None,
    fallback_to_shared: bool = False,
    tenant_phone: Optional[str] = None,
    schedule_mode: str = "diurnal",
    environment: Optional[str] = None
) -> Optional[Dict[str, Any]]:
    """Asigna o modifica el modo de canal (PRO vs ULTRA), horario (diurno vs 24/7), entorno y la instancia asignada a un crematorio."""
    clean_code = account_code.strip()
    clean_mode = "dedicated_ultra" if channel_mode == "dedicated_ultra" else "shared_pro"
    target_channel = channel_name.strip() if channel_name else ("vinzer_pro_shared" if clean_mode == "shared_pro" else "ultra_custom")
    clean_phone = sanitize_phone(tenant_phone) if tenant_phone else None
    now_str = now_santiago_iso()

    if schedule_mode == "24_7":
        qh_json = json.dumps({"mode": "24_7", "disabled": True})
    else:
        qh_json = json.dumps({"mode": "diurnal", "start": "08:30", "end": "21:30", "disabled": False})

    conn = get_db()
    cursor = conn.cursor()
    if environment:
        clean_env = "production" if environment.strip().lower() == "production" else "sandbox"
        cursor.execute("""
            UPDATE accounts
            SET channel_mode = ?, channel_name = ?, fallback_to_shared = ?, tenant_phone = ?, quiet_hours_json = ?, environment = ?, updated_at = ?
            WHERE account_code = ?
        """, (clean_mode, target_channel, 1 if fallback_to_shared else 0, clean_phone, qh_json, clean_env, now_str, clean_code))
    else:
        cursor.execute("""
            UPDATE accounts
            SET channel_mode = ?, channel_name = ?, fallback_to_shared = ?, tenant_phone = ?, quiet_hours_json = ?, updated_at = ?
            WHERE account_code = ?
        """, (clean_mode, target_channel, 1 if fallback_to_shared else 0, clean_phone, qh_json, now_str, clean_code))
    conn.commit()
    conn.close()
    from db.v1_gateway import get_account
    return get_account(clean_code)

def toggle_account_environment(account_code: str, target_environment: Optional[str] = None) -> Optional[Dict[str, Any]]:
    """Alterna o establece el entorno ('sandbox' vs 'production') para un crematorio."""
    clean_code = account_code.strip()
    conn = get_db()
    cursor = conn.cursor()
    cursor.execute("SELECT environment FROM accounts WHERE account_code = ?", (clean_code,))
    row = cursor.fetchone()
    if not row:
        conn.close()
        return None
    curr_env = (row["environment"] or "sandbox").strip().lower()
    if target_environment:
        new_env = "production" if target_environment.strip().lower() == "production" else "sandbox"
    else:
        new_env = "production" if curr_env == "sandbox" else "sandbox"

    now_str = now_santiago_iso()
    cursor.execute("""
        UPDATE accounts
        SET environment = ?, updated_at = ?
        WHERE account_code = ?
    """, (new_env, now_str, clean_code))
    conn.commit()
    cursor.execute("SELECT * FROM accounts WHERE account_code = ?", (clean_code,))
    updated_row = cursor.fetchone()
    conn.close()
    return format_account_output(dict(updated_row)) if updated_row else None



def get_dashboard_user_by_username(username: str) -> Optional[Dict[str, Any]]:
    clean_user = username.strip().lower()
    conn = get_db()
    cursor = conn.cursor()
    cursor.execute("SELECT id, username, password_hash, role, created_at, updated_at FROM dashboard_users WHERE LOWER(username) = ?", (clean_user,))
    row = cursor.fetchone()
    conn.close()
    return dict(row) if row else None

def authenticate_dashboard_user(username: str, plain_password: str) -> Optional[Dict[str, Any]]:
    """Autentica contra la BD y retorna el usuario sin su hash si es válido."""
    user = get_dashboard_user_by_username(username)
    if not user:
        return None
    if verify_password(plain_password, user["password_hash"]):
        return {
            "id": user["id"],
            "username": user["username"],
            "role": user.get("role", "admin"),
            "created_at": user.get("created_at")
        }
    return None

def update_dashboard_user_password(username: str, new_password: str) -> None:
    """Guarda el hash de la nueva contraseña de un usuario del panel."""
    conn = get_db()
    try:
        cursor = conn.cursor()
        cursor.execute(
            "UPDATE dashboard_users SET password_hash = ?, updated_at = ? WHERE username = ?",
            (hash_password(new_password), now_santiago_iso(), username)
        )
        conn.commit()
    finally:
        conn.close()
