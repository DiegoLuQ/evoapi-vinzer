"""
Módulo Empresarial B2B: Grupos de Difusión, Plantillas Visuales, Despachos y Tareas PULL.
"""
import os
import json
import re
from datetime import datetime
from typing import List, Dict, Any, Optional

from db.connection import get_db, now_santiago_iso, SANTIAGO_TZ

def list_broadcast_templates() -> List[Dict[str, Any]]:
    conn = get_db()
    cursor = conn.cursor()
    cursor.execute("SELECT * FROM broadcast_templates ORDER BY id ASC")
    rows = cursor.fetchall()
    conn.close()
    result = []
    for r in rows:
        d = dict(r)
        try:
            d["theme_config"] = json.loads(d.get("theme_config_json") or "{}")
        except Exception:
            d["theme_config"] = {}
        try:
            d["sample_payload"] = json.loads(d.get("sample_payload_json") or "{}")
        except Exception:
            d["sample_payload"] = {}
        result.append(d)
    return result


def get_broadcast_template(template_code: str) -> Optional[Dict[str, Any]]:
    if not template_code:
        return None
    conn = get_db()
    cursor = conn.cursor()
    cursor.execute("SELECT * FROM broadcast_templates WHERE template_code = ?", (template_code.strip(),))
    row = cursor.fetchone()
    conn.close()
    if not row:
        return None
    d = dict(row)
    try:
        d["theme_config"] = json.loads(d.get("theme_config_json") or "{}")
    except Exception:
        d["theme_config"] = {}
    try:
        d["sample_payload"] = json.loads(d.get("sample_payload_json") or "{}")
    except Exception:
        d["sample_payload"] = {}
    return d


def upsert_broadcast_template(
    template_code: str,
    name: str,
    text_template: str,
    html_template: str = "",
    category: str = "empresarial",
    render_mode: str = "both",
    theme_config: Optional[Dict[str, Any]] = None,
    sample_payload: Optional[Dict[str, Any]] = None
) -> Dict[str, Any]:
    clean_code = template_code.strip().lower().replace(" ", "_")
    now_str = now_santiago_iso()
    theme_json = json.dumps(theme_config or {}, ensure_ascii=False)
    sample_json = json.dumps(sample_payload or {}, ensure_ascii=False)

    conn = get_db()
    cursor = conn.cursor()
    cursor.execute("SELECT id FROM broadcast_templates WHERE template_code = ?", (clean_code,))
    exists = cursor.fetchone()
    if exists:
        cursor.execute("""
            UPDATE broadcast_templates
            SET name = ?, category = ?, render_mode = ?, text_template = ?, html_template = ?,
                theme_config_json = ?, sample_payload_json = ?, updated_at = ?
            WHERE template_code = ?
        """, (name, category, render_mode, text_template, html_template, theme_json, sample_json, now_str, clean_code))
    else:
        cursor.execute("""
            INSERT INTO broadcast_templates (
                template_code, name, category, render_mode, text_template, html_template,
                theme_config_json, sample_payload_json, created_at, updated_at
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
        """, (clean_code, name, category, render_mode, text_template, html_template, theme_json, sample_json, now_str, now_str))
    conn.commit()
    conn.close()
    return get_broadcast_template(clean_code) or {}


def _format_broadcast_group_row(row: Any) -> Dict[str, Any]:
    d = dict(row)
    try:
        d["invited_emails"] = json.loads(d.get("invited_emails_json") or "[]")
    except Exception:
        d["invited_emails"] = []
    d["announce_only"] = bool(d.get("announce_only", 1))
    d["default_send_mode"] = (d.get("default_send_mode") or "both").strip().lower()
    return d


def list_broadcast_groups(client_code: Optional[str] = None) -> List[Dict[str, Any]]:
    conn = get_db()
    cursor = conn.cursor()
    if client_code and client_code.strip():
        cursor.execute(
            "SELECT * FROM broadcast_groups WHERE client_code = ? ORDER BY id DESC LIMIT 200",
            (client_code.strip(),)
        )
    else:
        cursor.execute("SELECT * FROM broadcast_groups ORDER BY id DESC LIMIT 200")
    rows = cursor.fetchall()
    conn.close()
    return [_format_broadcast_group_row(r) for r in rows]


def get_broadcast_group(code_or_jid: str) -> Optional[Dict[str, Any]]:
    if not code_or_jid:
        return None
    clean = code_or_jid.strip()
    conn = get_db()
    cursor = conn.cursor()
    cursor.execute(
        "SELECT * FROM broadcast_groups WHERE group_code = ? OR group_jid = ?",
        (clean, clean)
    )
    row = cursor.fetchone()
    conn.close()
    return _format_broadcast_group_row(row) if row else None


def create_broadcast_group_record(
    group_code: str,
    group_jid: str,
    instance_name: str,
    subject: str,
    description: str = "",
    client_code: str = "global",
    invite_code: str = "",
    invite_url: str = "",
    announce_only: bool = True,
    default_template_code: str = "asistencia_sedes",
    invited_emails: Optional[List[str]] = None
) -> Dict[str, Any]:
    clean_code = group_code.strip().lower().replace(" ", "_")
    now_str = now_santiago_iso()
    emails_json = json.dumps(invited_emails or [], ensure_ascii=False)

    conn = get_db()
    cursor = conn.cursor()
    cursor.execute("SELECT id FROM broadcast_groups WHERE group_code = ?", (clean_code,))
    if cursor.fetchone():
        cursor.execute("""
            UPDATE broadcast_groups
            SET group_jid = ?, instance_name = ?, subject = ?, description = ?,
                client_code = ?, invite_code = ?, invite_url = ?, announce_only = ?,
                default_template_code = ?, invited_emails_json = ?, status = 'active', updated_at = ?
            WHERE group_code = ?
        """, (
            group_jid, instance_name, subject, description,
            client_code, invite_code, invite_url, 1 if announce_only else 0,
            default_template_code, emails_json, now_str, clean_code
        ))
    else:
        cursor.execute("""
            INSERT INTO broadcast_groups (
                group_code, group_jid, client_code, instance_name, subject, description,
                invite_code, invite_url, announce_only, default_template_code,
                invited_emails_json, status, created_at, updated_at
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, 'active', ?, ?)
        """, (
            clean_code, group_jid, client_code, instance_name, subject, description,
            invite_code, invite_url, 1 if announce_only else 0, default_template_code,
            emails_json, now_str, now_str
        ))
    conn.commit()
    conn.close()
    return get_broadcast_group(clean_code) or {}


def update_broadcast_group_record(
    group_code: str,
    client_code: Optional[str] = None,
    subject: Optional[str] = None,
    description: Optional[str] = None,
    instance_name: Optional[str] = None,
    invite_code: Optional[str] = None,
    invite_url: Optional[str] = None,
    announce_only: Optional[bool] = None,
    invited_emails: Optional[List[str]] = None,
    default_template_code: Optional[str] = None,
    default_send_mode: Optional[str] = None,
    status: Optional[str] = None,
    **kwargs
) -> Optional[Dict[str, Any]]:
    grp = get_broadcast_group(group_code)
    if not grp:
        return None
    now_str = now_santiago_iso()
    new_client_code = client_code if client_code is not None else grp.get("client_code", "global")
    new_subject = subject if subject is not None else grp.get("subject", "")
    new_description = description if description is not None else grp.get("description", "")
    new_instance = instance_name if instance_name is not None else grp.get("instance_name", "")
    new_invite_code = invite_code if invite_code is not None else grp.get("invite_code", "")
    new_invite_url = invite_url if invite_url is not None else grp.get("invite_url", "")
    new_announce = (1 if announce_only else 0) if announce_only is not None else (1 if grp.get("announce_only") else 0)
    new_tpl = default_template_code if default_template_code is not None else grp.get("default_template_code", "asistencia_sedes")
    raw_send_mode = (default_send_mode if default_send_mode is not None else grp.get("default_send_mode", "both")) or "both"
    new_send_mode = raw_send_mode.strip().lower() if raw_send_mode.strip().lower() in ("both", "text", "image") else "both"
    new_status = status if status is not None else grp.get("status", "active")

    current_emails = grp.get("invited_emails") or []
    if invited_emails is not None:
        merged = list(dict.fromkeys(current_emails + [e.strip() for e in invited_emails if e and e.strip()]))
        emails_json = json.dumps(merged, ensure_ascii=False)
    else:
        emails_json = json.dumps(current_emails, ensure_ascii=False)

    conn = get_db()
    cursor = conn.cursor()
    cursor.execute("""
        UPDATE broadcast_groups
        SET client_code = ?, subject = ?, description = ?, instance_name = ?, invite_code = ?, invite_url = ?, announce_only = ?,
            default_template_code = ?, default_send_mode = ?, invited_emails_json = ?, status = ?, updated_at = ?
        WHERE group_code = ?
    """, (new_client_code, new_subject, new_description, new_instance, new_invite_code, new_invite_url, new_announce, new_tpl, new_send_mode, emails_json, new_status, now_str, grp["group_code"]))
    conn.commit()
    conn.close()
    return get_broadcast_group(grp["group_code"])


def delete_broadcast_group_record(group_code: str) -> bool:
    conn = get_db()
    cursor = conn.cursor()
    cursor.execute("DELETE FROM broadcast_groups WHERE group_code = ? OR group_jid = ?", (group_code.strip(), group_code.strip()))
    deleted = (cursor.rowcount or 0) > 0
    conn.commit()
    conn.close()
    return deleted


def record_broadcast_dispatch(
    dispatch_id: str,
    group_code: str,
    group_jid: str,
    instance_name: str,
    send_mode: str,
    payload_data: Any,
    rendered_text: str,
    render_time_ms: int,
    status: str,
    template_code: str = "asistencia_sedes",
    provider_message_id: str = "",
    error_detail: str = "",
    idempotency_key: Optional[str] = None
) -> Dict[str, Any]:
    now_str = now_santiago_iso()
    payload_str = json.dumps(payload_data, ensure_ascii=False) if not isinstance(payload_data, str) else payload_data
    conn = get_db()
    cursor = conn.cursor()
    cursor.execute("""
        INSERT INTO broadcast_dispatches (
            dispatch_id, group_code, group_jid, instance_name, template_code,
            send_mode, payload_json, rendered_text, render_time_ms, status,
            provider_message_id, error_detail, idempotency_key, created_at
        ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
    """, (
        dispatch_id, group_code, group_jid, instance_name, template_code,
        send_mode, payload_str, rendered_text, int(render_time_ms), status,
        provider_message_id, error_detail, idempotency_key, now_str
    ))
    conn.commit()
    conn.close()
    return {
        "dispatch_id": dispatch_id,
        "group_code": group_code,
        "group_jid": group_jid,
        "instance_name": instance_name,
        "template_code": template_code,
        "send_mode": send_mode,
        "rendered_text": rendered_text,
        "render_time_ms": render_time_ms,
        "status": status,
        "provider_message_id": provider_message_id,
        "error_detail": error_detail,
        "idempotency_key": idempotency_key,
        "created_at": now_str
    }


def get_broadcast_dispatch_by_idempotency(idempotency_key: str) -> Optional[Dict[str, Any]]:
    if not idempotency_key or not idempotency_key.strip():
        return None
    conn = get_db()
    cursor = conn.cursor()
    cursor.execute("SELECT * FROM broadcast_dispatches WHERE idempotency_key = ? ORDER BY id DESC LIMIT 1", (idempotency_key.strip(),))
    row = cursor.fetchone()
    conn.close()
    if not row:
        return None
    d = dict(row)
    if d.get("payload_json"):
        try:
            d["payload_data"] = json.loads(d["payload_json"])
        except Exception:
            d["payload_data"] = {}
    return d


def get_broadcast_dispatch_by_provider_id(provider_message_id: str) -> Optional[Dict[str, Any]]:
    if not provider_message_id or not provider_message_id.strip():
        return None
    conn = get_db()
    cursor = conn.cursor()
    cursor.execute("SELECT * FROM broadcast_dispatches WHERE provider_message_id = ? ORDER BY id DESC LIMIT 1", (provider_message_id.strip(),))
    row = cursor.fetchone()
    conn.close()
    if not row:
        return None
    d = dict(row)
    if d.get("payload_json"):
        try:
            d["payload_data"] = json.loads(d["payload_json"])
        except Exception:
            d["payload_data"] = {}
    return d


def update_broadcast_dispatch_status(dispatch_id: str, status: str) -> Optional[Dict[str, Any]]:
    if not dispatch_id:
        return None
    conn = get_db()
    cursor = conn.cursor()
    cursor.execute("UPDATE broadcast_dispatches SET status = ? WHERE dispatch_id = ?", (status, dispatch_id))
    conn.commit()
    cursor.execute("SELECT * FROM broadcast_dispatches WHERE dispatch_id = ?", (dispatch_id,))
    row = cursor.fetchone()
    conn.close()
    return dict(row) if row else None


def list_broadcast_dispatches(group_code: Optional[str] = None, limit: int = 50) -> List[Dict[str, Any]]:
    safe_limit = max(1, min(int(limit or 50), 200))
    conn = get_db()
    cursor = conn.cursor()
    if group_code and group_code.strip():
        cursor.execute(
            f"SELECT * FROM broadcast_dispatches WHERE group_code = ? ORDER BY id DESC LIMIT {safe_limit}",
            (group_code.strip(),)
        )
    else:
        cursor.execute(f"SELECT * FROM broadcast_dispatches ORDER BY id DESC LIMIT {safe_limit}")
    rows = cursor.fetchall()
    conn.close()
    result = []
    for r in rows:
        d = dict(r)
        try:
            d["payload"] = json.loads(d.get("payload_json") or "{}")
        except Exception:
            d["payload"] = {}
        result.append(d)
    return result


def _format_broadcast_pull_task(row: Any) -> Dict[str, Any]:
    if not row:
        return {}
    d = dict(row)
    try:
        d["headers"] = json.loads(d.get("headers_json") or "{}")
    except Exception:
        d["headers"] = {}
    try:
        d["payload"] = json.loads(d.get("payload_json") or "{}")
    except Exception:
        d["payload"] = {}
    d["is_active"] = bool(d.get("is_active", 1))
    return d


def list_broadcast_pull_tasks(group_code: Optional[str] = None, only_active: bool = False) -> List[Dict[str, Any]]:
    conn = get_db()
    cursor = conn.cursor()
    query = "SELECT * FROM broadcast_pull_tasks"
    params = []
    clauses = []
    if group_code and group_code.strip():
        clauses.append("group_code = ?")
        params.append(group_code.strip())
    if only_active:
        clauses.append("is_active = 1")
    if clauses:
        query += " WHERE " + " AND ".join(clauses)
    query += " ORDER BY id DESC LIMIT 200"

    cursor.execute(query, tuple(params))
    rows = cursor.fetchall()
    conn.close()
    return [_format_broadcast_pull_task(r) for r in rows]


def get_broadcast_pull_task(task_code: str) -> Optional[Dict[str, Any]]:
    if not task_code:
        return None
    conn = get_db()
    cursor = conn.cursor()
    cursor.execute("SELECT * FROM broadcast_pull_tasks WHERE task_code = ?", (task_code.strip(),))
    row = cursor.fetchone()
    conn.close()
    return _format_broadcast_pull_task(row) if row else None


def create_broadcast_pull_task(
    group_code: str,
    name: str,
    endpoint_url: str,
    http_method: str = "GET",
    headers: Optional[Dict] = None,
    payload: Optional[Dict] = None,
    schedule_time: str = "08:00",
    schedule_days: str = "1,2,3,4,5,6,7",
    timezone: str = "America/Santiago",
    template_code: str = "asistencia_sedes",
    send_mode: str = "both",
    is_active: bool = True,
    task_code: Optional[str] = None
) -> Dict[str, Any]:
    import secrets
    t_code = task_code.strip() if task_code and task_code.strip() else f"pull_{secrets.token_hex(6)}"
    headers_str = json.dumps(headers or {}, ensure_ascii=False)
    payload_str = json.dumps(payload or {}, ensure_ascii=False)
    now_str = now_santiago_iso()
    active_int = 1 if is_active else 0

    conn = get_db()
    cursor = conn.cursor()
    cursor.execute("""
        INSERT INTO broadcast_pull_tasks (
            task_code, group_code, name, endpoint_url, http_method,
            headers_json, payload_json, schedule_time, schedule_days, timezone,
            template_code, send_mode, is_active, created_at, updated_at
        ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
    """, (
        t_code, group_code.strip(), name.strip(), endpoint_url.strip(),
        (http_method or "GET").strip().upper(),
        headers_str, payload_str, (schedule_time or "08:00").strip(),
        (schedule_days or "1,2,3,4,5,6,7").strip(),
        (timezone or "America/Santiago").strip(),
        (template_code or "asistencia_sedes").strip(),
        (send_mode or "both").strip(),
        active_int, now_str, now_str
    ))
    conn.commit()
    conn.close()
    return get_broadcast_pull_task(t_code) or {}


def update_broadcast_pull_task(
    task_code: str,
    name: Optional[str] = None,
    endpoint_url: Optional[str] = None,
    http_method: Optional[str] = None,
    headers: Optional[Dict] = None,
    payload: Optional[Dict] = None,
    schedule_time: Optional[str] = None,
    schedule_days: Optional[str] = None,
    timezone: Optional[str] = None,
    template_code: Optional[str] = None,
    send_mode: Optional[str] = None,
    is_active: Optional[bool] = None
) -> Optional[Dict[str, Any]]:
    curr = get_broadcast_pull_task(task_code)
    if not curr:
        return None

    now_str = now_santiago_iso()
    new_name = name.strip() if name is not None else curr["name"]
    new_url = endpoint_url.strip() if endpoint_url is not None else curr["endpoint_url"]
    new_method = http_method.strip().upper() if http_method is not None else curr["http_method"]
    new_headers = json.dumps(headers if headers is not None else curr["headers"], ensure_ascii=False)
    new_payload = json.dumps(payload if payload is not None else curr["payload"], ensure_ascii=False)
    new_time = schedule_time.strip() if schedule_time is not None else curr["schedule_time"]
    new_days = schedule_days.strip() if schedule_days is not None else curr["schedule_days"]
    new_tz = timezone.strip() if timezone is not None else curr["timezone"]
    new_tmpl = template_code.strip() if template_code is not None else curr["template_code"]
    new_mode = send_mode.strip() if send_mode is not None else curr["send_mode"]
    new_act = (1 if is_active else 0) if is_active is not None else (1 if curr["is_active"] else 0)

    conn = get_db()
    cursor = conn.cursor()
    cursor.execute("""
        UPDATE broadcast_pull_tasks
        SET name = ?, endpoint_url = ?, http_method = ?, headers_json = ?, payload_json = ?,
            schedule_time = ?, schedule_days = ?, timezone = ?, template_code = ?,
            send_mode = ?, is_active = ?, updated_at = ?
        WHERE task_code = ?
    """, (
        new_name, new_url, new_method, new_headers, new_payload,
        new_time, new_days, new_tz, new_tmpl, new_mode, new_act, now_str,
        task_code.strip()
    ))
    conn.commit()
    conn.close()
    return get_broadcast_pull_task(task_code)


def delete_broadcast_pull_task(task_code: str) -> bool:
    if not task_code:
        return False
    conn = get_db()
    cursor = conn.cursor()
    cursor.execute("DELETE FROM broadcast_pull_tasks WHERE task_code = ?", (task_code.strip(),))
    deleted = cursor.rowcount > 0
    conn.commit()
    conn.close()
    return deleted


def record_pull_task_execution(task_code: str, status: str, result_summary: str = "") -> bool:
    now_str = now_santiago_iso()
    conn = get_db()
    cursor = conn.cursor()
    cursor.execute("""
        UPDATE broadcast_pull_tasks
        SET last_run_at = ?, last_run_status = ?, last_run_result = ?, updated_at = ?
        WHERE task_code = ?
    """, (now_str, status[:32], result_summary[:2000], now_str, task_code.strip()))
    updated = cursor.rowcount > 0
    conn.commit()
    conn.close()
    return updated









