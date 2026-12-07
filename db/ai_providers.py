"""
CRUD de Proveedores de Inteligencia Artificial (Gemini, OpenAI, Claude, OpenRouter, DeepSeek, NVIDIA, Groq, Mistral, Custom).
Almacena API Keys, modelos, URLs base y parámetros de inferencia en la base de datos.
"""
import json
import secrets
import re
from typing import Optional, List, Dict, Any

from db.connection import get_db, now_santiago_iso


def _mask_api_key(raw_key: str) -> str:
    k = (raw_key or "").strip()
    if not k:
        return ""
    if len(k) <= 8:
        return "•" * len(k)
    return f"{k[:4]}{'•' * 8}{k[-4:]}"


def _format_ai_provider_row(row: Any, mask_key: bool = True) -> Dict[str, Any]:
    d = dict(row)
    raw_key = d.get("api_key") or ""
    d["api_key_masked"] = _mask_api_key(raw_key)
    d["has_api_key"] = bool(raw_key.strip())
    if mask_key:
        d["api_key"] = d["api_key_masked"]
    try:
        d["extra_config"] = json.loads(d.get("extra_config_json") or "{}")
    except Exception:
        d["extra_config"] = {}
    d["is_active"] = bool(d.get("is_active", 1))
    d["is_default"] = bool(d.get("is_default", 0))
    d["temperature"] = float(d.get("temperature", 0.2))
    d["max_tokens"] = int(d.get("max_tokens", 1500))
    return d


def list_ai_providers(mask_key: bool = True) -> List[Dict[str, Any]]:
    conn = get_db()
    cursor = conn.cursor()
    cursor.execute("SELECT * FROM ai_providers ORDER BY is_default DESC, id DESC")
    rows = cursor.fetchall()
    conn.close()
    return [_format_ai_provider_row(r, mask_key=mask_key) for r in rows]


def get_ai_provider(provider_code: str, mask_key: bool = False) -> Optional[Dict[str, Any]]:
    if not provider_code:
        return None
    conn = get_db()
    cursor = conn.cursor()
    cursor.execute("SELECT * FROM ai_providers WHERE provider_code = ?", (provider_code.strip(),))
    row = cursor.fetchone()
    conn.close()
    return _format_ai_provider_row(row, mask_key=mask_key) if row else None


def get_default_ai_provider() -> Optional[Dict[str, Any]]:
    conn = get_db()
    cursor = conn.cursor()
    cursor.execute("SELECT * FROM ai_providers WHERE is_active = 1 AND is_default = 1 ORDER BY id DESC LIMIT 1")
    row = cursor.fetchone()
    if not row:
        cursor.execute("SELECT * FROM ai_providers WHERE is_active = 1 ORDER BY id DESC LIMIT 1")
        row = cursor.fetchone()
    conn.close()
    return _format_ai_provider_row(row, mask_key=False) if row else None


def upsert_ai_provider(
    provider_type: str,
    name: str,
    model_name: str,
    api_key: str = "",
    base_url: str = "",
    temperature: float = 0.2,
    max_tokens: int = 1500,
    extra_config: Optional[Dict[str, Any]] = None,
    is_active: bool = True,
    is_default: bool = False,
    provider_code: Optional[str] = None,
) -> Dict[str, Any]:
    now_str = now_santiago_iso()
    clean_type = re.sub(r"[^a-z0-9_-]", "", (provider_type or "custom").strip().lower()) or "custom"
    clean_code = (provider_code or "").strip()
    if not clean_code:
        clean_code = f"ai_{clean_type}_{secrets.token_hex(3)}"

    extra_json = json.dumps(extra_config or {}, ensure_ascii=False)
    active_int = 1 if is_active else 0
    default_int = 1 if is_default else 0

    conn = get_db()
    cursor = conn.cursor()

    if is_default:
        cursor.execute("UPDATE ai_providers SET is_default = 0")

    cursor.execute("SELECT * FROM ai_providers WHERE provider_code = ?", (clean_code,))
    existing = cursor.fetchone()

    if existing:
        existing_key = dict(existing).get("api_key") or ""
        clean_new_key = (api_key or "").strip()
        # Si viene vacío o enmascarado con '••••', conservar la API key guardada
        final_key = existing_key if (not clean_new_key or "•" in clean_new_key) else clean_new_key
        cursor.execute("""
            UPDATE ai_providers
            SET provider_type = ?, name = ?, api_key = ?, base_url = ?, model_name = ?,
                temperature = ?, max_tokens = ?, extra_config_json = ?,
                is_active = ?, is_default = ?, updated_at = ?
            WHERE provider_code = ?
        """, (
            clean_type, name.strip(), final_key, (base_url or "").strip(), model_name.strip(),
            float(temperature), int(max_tokens), extra_json,
            active_int, default_int, now_str, clean_code
        ))
    else:
        # Si es el primer proveedor en la BD, hacerlo default automáticamente
        cursor.execute("SELECT COUNT(*) as cnt FROM ai_providers")
        cnt_row = cursor.fetchone()
        cnt_val = (cnt_row["cnt"] if isinstance(cnt_row, dict) else cnt_row[0]) if cnt_row else 0
        if cnt_val == 0:
            default_int = 1

        cursor.execute("""
            INSERT INTO ai_providers (
                provider_code, provider_type, name, api_key, base_url, model_name,
                temperature, max_tokens, extra_config_json, is_active, is_default,
                created_at, updated_at
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
        """, (
            clean_code, clean_type, name.strip(), (api_key or "").strip(),
            (base_url or "").strip(), model_name.strip(),
            float(temperature), int(max_tokens), extra_json,
            active_int, default_int, now_str, now_str
        ))

    conn.commit()
    conn.close()
    return get_ai_provider(clean_code, mask_key=True) or {}


def set_default_ai_provider(provider_code: str) -> Optional[Dict[str, Any]]:
    clean = provider_code.strip()
    conn = get_db()
    cursor = conn.cursor()
    cursor.execute("SELECT id FROM ai_providers WHERE provider_code = ?", (clean,))
    if not cursor.fetchone():
        conn.close()
        return None
    cursor.execute("UPDATE ai_providers SET is_default = 0")
    cursor.execute("UPDATE ai_providers SET is_default = 1, is_active = 1, updated_at = ? WHERE provider_code = ?", (now_santiago_iso(), clean))
    conn.commit()
    conn.close()
    return get_ai_provider(clean, mask_key=True)


def delete_ai_provider(provider_code: str) -> bool:
    conn = get_db()
    cursor = conn.cursor()
    cursor.execute("DELETE FROM ai_providers WHERE provider_code = ?", (provider_code.strip(),))
    deleted = (cursor.rowcount or 0) > 0
    conn.commit()
    conn.close()
    return deleted
