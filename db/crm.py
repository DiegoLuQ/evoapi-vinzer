"""
CRM Operacional: Contactos, Chats, Alertas de Sistema, Categorías Dinámicas y Etapas.
"""
import os
import json
import re
from datetime import datetime
from typing import List, Dict, Any, Optional

from db.connection import get_db, now_santiago_iso, sanitize_phone, SANTIAGO_TZ

# --- Funciones de Negocio & Reputación ---

def sanitize_phone(phone: str) -> str:
    cleaned = "".join(c for c in phone if c.isdigit())
    return cleaned

def get_or_create_contact(phone: str, name: str = "") -> dict:
    conn = get_db()
    cursor = conn.cursor()
    cursor.execute("SELECT * FROM contacts WHERE phone = ?", (phone,))
    row = cursor.fetchone()
    now_str = datetime.now().strftime("%Y-%m-%d %H:%M:%S")

    if not row:
        cursor.execute("""
            INSERT INTO contacts (phone, name, has_whatsapp, is_bidirectional, created_at)
            VALUES (?, ?, 1, 0, ?)
        """, (phone, name, now_str))
        conn.commit()
        cursor.execute("SELECT * FROM contacts WHERE phone = ?", (phone,))
        row = cursor.fetchone()

    contact = dict(row)
    conn.close()
    return contact

def mark_contact_bidirectional(phone: str):
    conn = get_db()
    cursor = conn.cursor()
    now_str = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    clean = sanitize_phone(phone)
    cursor.execute("""
        INSERT INTO contacts (phone, name, has_whatsapp, is_bidirectional, first_interaction_at, created_at)
        VALUES (?, '', 1, 1, ?, ?)
        ON CONFLICT(phone) DO UPDATE SET
            is_bidirectional = 1,
            first_interaction_at = COALESCE(contacts.first_interaction_at, excluded.first_interaction_at)
    """, (clean, now_str, now_str))
    conn.commit()
    conn.close()

def save_chat_message(phone: str, direction: str, content_text: str, media_type: str = "text", reaction_emoji: Optional[str] = None):
    """Guarda un mensaje en el hilo del chat (solo texto o resumen de medio, nunca binarios pesados)."""
    conn = get_db()
    cursor = conn.cursor()
    now_str = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    clean_phone = sanitize_phone(phone)

    cursor.execute("""
        INSERT INTO chat_messages (phone, direction, content_text, media_type, reaction_emoji, created_at)
        VALUES (?, ?, ?, ?, ?, ?)
    """, (clean_phone, direction, content_text, media_type, reaction_emoji, now_str))
    conn.commit()
    conn.close()

def get_chat_history(phone: str, limit: int = 300) -> List[Dict[str, Any]]:
    """Devuelve el historial ordenado cronológicamente para ese teléfono (máximo `limit` mensajes más recientes)."""
    conn = get_db()
    cursor = conn.cursor()
    clean_phone = sanitize_phone(phone)
    cursor.execute("""
        SELECT * FROM (
            SELECT * FROM chat_messages 
            WHERE phone = ? 
            ORDER BY id DESC
            LIMIT ?
        ) sub
        ORDER BY id ASC
    """, (clean_phone, limit))
    rows = cursor.fetchall()
    conn.close()
    return [dict(r) for r in rows]

# --- Gestión de Alertas del Sistema (Escenarios 1 y 2) ---

def create_system_alert(
    instance: str,
    alert_type: str,
    severity: str,
    title: str,
    message: str,
    email_sent: int = 0,
    recipient_email: str = ""
) -> int:
    """Registra una alerta crítica no resuelta en el sistema."""
    conn = get_db()
    cursor = conn.cursor()
    now_str = datetime.now().strftime("%Y-%m-%d %H:%M:%S")

    cursor.execute("""
        SELECT id FROM system_alerts 
        WHERE instance = ? AND alert_type = ? AND is_resolved = 0
    """, (instance, alert_type))
    existing = cursor.fetchone()
    if existing:
        conn.close()
        return existing["id"]

    cursor.execute("""
        INSERT INTO system_alerts (
            instance, alert_type, severity, title, message,
            is_resolved, email_sent, recipient_email, created_at
        ) VALUES (?, ?, ?, ?, ?, 0, ?, ?, ?)
    """, (instance, alert_type, severity, title, message, email_sent, recipient_email, now_str))
    conn.commit()
    alert_id = cursor.lastrowid
    conn.close()
    return alert_id

def get_active_alerts() -> List[Dict[str, Any]]:
    """Retorna todas las alertas activas (no resueltas) ordenadas por severidad y fecha."""
    conn = get_db()
    cursor = conn.cursor()
    cursor.execute("""
        SELECT * FROM system_alerts 
        WHERE is_resolved = 0 
        ORDER BY id DESC
    """)
    rows = cursor.fetchall()
    conn.close()
    return [dict(r) for r in rows]

def resolve_alerts_for_instance(instance: str, alert_type: Optional[str] = None):
    """Marca como resueltas las alertas de una instancia."""
    conn = get_db()
    cursor = conn.cursor()
    now_str = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    if alert_type:
        cursor.execute("""
            UPDATE system_alerts 
            SET is_resolved = 1, resolved_at = ? 
            WHERE instance = ? AND alert_type = ? AND is_resolved = 0
        """, (now_str, instance, alert_type))
    else:
        cursor.execute("""
            UPDATE system_alerts 
            SET is_resolved = 1, resolved_at = ? 
            WHERE instance = ? AND is_resolved = 0
        """, (now_str, instance))
    conn.commit()
    conn.close()

def resolve_alert_by_id(alert_id: int):
    """Marca como resuelta una alerta específica por su ID."""
    conn = get_db()
    cursor = conn.cursor()
    now_str = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    cursor.execute("""
        UPDATE system_alerts 
        SET is_resolved = 1, resolved_at = ? 
        WHERE id = ?
    """, (now_str, alert_id))
    conn.commit()
    conn.close()

# --- Gestión de Categorías, Etapas Dinámicas por Crematorio y Opt-Out Dinámico (STOPNOT) ---



def get_all_tenants(category_key: Optional[str] = None) -> List[Dict[str, Any]]:
    conn = get_db()
    cursor = conn.cursor()
    if category_key:
        cursor.execute("SELECT * FROM tenants WHERE category_key = ? ORDER BY tenant_code ASC", (category_key,))
    else:
        cursor.execute("SELECT * FROM tenants ORDER BY tenant_code ASC")
    rows = cursor.fetchall()
    conn.close()
    tenants = [dict(r) for r in rows]
    for t in tenants:
        t["stages"] = get_workflow_stages(t["category_key"], t["tenant_code"])
    return tenants

def get_tenant(tenant_code: str = "san_roque") -> Dict[str, Any]:
    conn = get_db()
    cursor = conn.cursor()
    cursor.execute("SELECT * FROM tenants WHERE tenant_code = ?", (tenant_code,))
    row = cursor.fetchone()
    if not row:
        cursor.execute("SELECT * FROM tenants ORDER BY tenant_code ASC LIMIT 1")
        row = cursor.fetchone()
    conn.close()
    if row:
        t = dict(row)
        t["stages"] = get_workflow_stages(t["category_key"], t["tenant_code"])
        return t
    return {
        "tenant_code": "san_roque",
        "tenant_name": "Crematorio San Roque",
        "category_key": "crematorio",
        "instance_name": "sandbox_wsp",
        "vinzer_endpoint_url": "http://localhost:8001/v1/vinzer-endpoints/crematorios/san_roque/workflow",
        "opt_out_keyword": "STOPNOT",
        "opt_out_footer_template": "_Si no quieres recibir más notificaciones escribe solamente '{opt_out_keyword}'_",
        "enable_opt_out_footer": 1,
        "stages": []
    }

def sync_tenant_from_vinzer_json(
    tenant_code: str,
    payload: Dict[str, Any],
    endpoint_url: Optional[str] = None
) -> Dict[str, Any]:
    """
    Analiza el JSON del endpoint entregado por Vinzer para un crematorio específico:
    Actualiza el nombre del crematorio, su número/instancia compartida, su código STOPNOT
    y reemplaza/actualiza todas las fases dinámicas y mensajes predeterminados de ese crematorio.
    """
    conn = get_db()
    cursor = conn.cursor()
    now_str = datetime.now().strftime("%Y-%m-%d %H:%M:%S")

    clean_code = "".join(c if c.isalnum() or c in ["_", "-"] else "_" for c in (payload.get("tenant_code") or tenant_code).strip().lower())
    tenant_name = (payload.get("tenant_name") or payload.get("company_name") or payload.get("nombre_empresa") or clean_code).strip()
    category_key = (payload.get("category") or payload.get("category_key") or "crematorio").strip().lower()
    instance_name = (payload.get("instance_name") or payload.get("whatsapp_instance") or "sandbox_wsp").strip()
    opt_out_keyword = (payload.get("opt_out_keyword") or "STOPNOT").strip().upper()
    opt_out_footer = (
        payload.get("opt_out_footer_template")
        or "_Si no quieres recibir más notificaciones escribe solamente '{opt_out_keyword}'_"
    ).strip()
    enable_footer = 1 if payload.get("enable_opt_out_footer", True) else 0
    src_url = (endpoint_url or payload.get("vinzer_endpoint_url") or f"http://localhost:8001/v1/vinzer-endpoints/crematorios/{clean_code}/workflow").strip()

    cursor.execute("SELECT tenant_code FROM tenants WHERE tenant_code = ?", (clean_code,))
    exists = cursor.fetchone()
    if exists:
        cursor.execute("""
            UPDATE tenants
            SET tenant_name = ?,
                category_key = ?,
                instance_name = ?,
                vinzer_endpoint_url = ?,
                opt_out_keyword = ?,
                opt_out_footer_template = ?,
                enable_opt_out_footer = ?,
                last_synced_at = ?,
                updated_at = ?
            WHERE tenant_code = ?
        """, (
            tenant_name, category_key, instance_name, src_url,
            opt_out_keyword, opt_out_footer, enable_footer,
            now_str, now_str, clean_code
        ))
    else:
        cursor.execute("""
            INSERT INTO tenants (
                tenant_code, tenant_name, category_key, instance_name,
                vinzer_endpoint_url, opt_out_keyword, opt_out_footer_template,
                enable_opt_out_footer, last_synced_at, created_at, updated_at
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
        """, (
            clean_code, tenant_name, category_key, instance_name,
            src_url, opt_out_keyword, opt_out_footer, enable_footer,
            now_str, now_str, now_str
        ))

    stages_in = payload.get("stages") or payload.get("fases") or payload.get("etapas") or []
    if stages_in:
        cursor.execute("DELETE FROM workflow_stages WHERE tenant_code = ?", (clean_code,))
        total_st = len(stages_in)
        for idx, st in enumerate(stages_in, start=1):
            st_order = int(st.get("stage_order") or st.get("orden") or idx)
            st_name = (st.get("stage_name") or st.get("nombre") or st.get("fase") or f"Fase {st_order}").strip()
            slug = "".join(c if c.isalnum() else "_" for c in st_name.lower()).strip("_")
            st_code = (st.get("stage_code") or st.get("codigo") or f"fase_{slug[:20]}_{st_order}").strip()
            st_desc = (st.get("stage_description") or st.get("descripcion") or "").strip()
            st_tpl = (
                st.get("message_template")
                or st.get("mensaje")
                or f"Hola {{cliente}}, le comunico que [nombre mascota] se encuentra en la [fase]. Somos [nombre de empresa], siendo las [hora y fecha actual]."
            ).strip()
            is_final = 1 if st.get("is_final") or (idx == total_st and "is_final" not in st) else 0

            cursor.execute("""
                INSERT INTO workflow_stages (
                    category_key, tenant_code, stage_order, stage_code,
                    stage_name, stage_description, message_template, is_final, created_at
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
            """, (
                category_key, clean_code, st_order, st_code,
                st_name, st_desc, st_tpl, is_final, now_str
            ))

    conn.commit()
    conn.close()
    return get_tenant(clean_code)

def get_all_categories() -> List[Dict[str, Any]]:
    conn = get_db()
    cursor = conn.cursor()
    cursor.execute("SELECT * FROM category_configs ORDER BY CASE WHEN category_key = 'crematorio' THEN 0 ELSE 1 END, category_key ASC")
    rows = cursor.fetchall()
    conn.close()
    return [dict(r) for r in rows]

def get_category_config(category_key: str = "crematorio") -> Dict[str, Any]:
    conn = get_db()
    cursor = conn.cursor()
    cursor.execute("SELECT * FROM category_configs WHERE category_key = ?", (category_key,))
    row = cursor.fetchone()
    if not row:
        cursor.execute("SELECT * FROM category_configs WHERE category_key = 'crematorio'")
        row = cursor.fetchone()
    conn.close()
    if row:
        return dict(row)
    return {
        "category_key": "crematorio",
        "display_name": "Crematorio de Mascotas (Vinzer)",
        "tenant_name": "Crematorio Vinzer Pet",
        "opt_out_keyword": "STOPNOT",
        "opt_out_footer_template": "_Si no quieres recibir más notificaciones escribe solamente '{opt_out_keyword}'_",
        "opt_out_confirmation_text": "Hemos detenido las notificaciones automáticas para este servicio.",
        "enable_opt_out_footer": 1,
        "enable_auto_reactions": 0,
        "enable_spintax": 0,
        "quiet_hours_start": "08:30",
        "quiet_hours_end": "21:30"
    }

def update_category_config(category_key: str, data: Dict[str, Any]) -> Dict[str, Any]:
    conn = get_db()
    cursor = conn.cursor()
    now_str = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    current = get_category_config(category_key)

    display_name = data.get("display_name", current["display_name"]).strip()
    tenant_name = data.get("tenant_name", current["tenant_name"]).strip()
    opt_out_keyword = data.get("opt_out_keyword", current["opt_out_keyword"]).strip().upper() or "STOPNOT"
    opt_out_footer_template = data.get("opt_out_footer_template", current["opt_out_footer_template"]).strip()
    opt_out_confirmation_text = data.get("opt_out_confirmation_text", current["opt_out_confirmation_text"]).strip()
    enable_opt_out_footer = 1 if data.get("enable_opt_out_footer", current["enable_opt_out_footer"]) else 0
    enable_auto_reactions = 1 if data.get("enable_auto_reactions", current["enable_auto_reactions"]) else 0
    enable_spintax = 1 if data.get("enable_spintax", current["enable_spintax"]) else 0
    quiet_hours_start = data.get("quiet_hours_start", current["quiet_hours_start"]).strip()
    quiet_hours_end = data.get("quiet_hours_end", current["quiet_hours_end"]).strip()

    cursor.execute("""
        UPDATE category_configs
        SET display_name = ?,
            tenant_name = ?,
            opt_out_keyword = ?,
            opt_out_footer_template = ?,
            opt_out_confirmation_text = ?,
            enable_opt_out_footer = ?,
            enable_auto_reactions = ?,
            enable_spintax = ?,
            quiet_hours_start = ?,
            quiet_hours_end = ?,
            updated_at = ?
        WHERE category_key = ?
    """, (
        display_name, tenant_name, opt_out_keyword,
        opt_out_footer_template, opt_out_confirmation_text,
        enable_opt_out_footer, enable_auto_reactions, enable_spintax,
        quiet_hours_start, quiet_hours_end, now_str, category_key
    ))
    conn.commit()
    conn.close()
    return get_category_config(category_key)

def get_workflow_stages(category_key: str = "crematorio", tenant_code: Optional[str] = None) -> List[Dict[str, Any]]:
    conn = get_db()
    cursor = conn.cursor()
    if tenant_code:
        cursor.execute("""
            SELECT * FROM workflow_stages
            WHERE tenant_code = ?
            ORDER BY stage_order ASC, id ASC
        """, (tenant_code,))
        rows = cursor.fetchall()
        if rows:
            conn.close()
            return [dict(r) for r in rows]

    cursor.execute("""
        SELECT * FROM workflow_stages
        WHERE category_key = ? AND (tenant_code = 'san_roque' OR tenant_code = 'default' OR tenant_code IS NULL)
        ORDER BY stage_order ASC, id ASC
    """, (category_key,))
    rows = cursor.fetchall()
    conn.close()
    return [dict(r) for r in rows]

def get_workflow_stage_by_id(stage_id: int) -> Optional[Dict[str, Any]]:
    conn = get_db()
    cursor = conn.cursor()
    cursor.execute("SELECT * FROM workflow_stages WHERE id = ?", (stage_id,))
    row = cursor.fetchone()
    conn.close()
    return dict(row) if row else None

def save_account_workflow_stages(
    account_code: str,
    stages: List[Dict[str, Any]],
    opt_out_footer: Optional[str] = None,
    opt_out_keyword: Optional[str] = None,
    category_key: str = "crematorio"
) -> bool:
    """
    Guarda o actualiza en tiempo real el catálogo de etapas operativas y regla STOPNOT
    para un crematorio/cuenta específica (account_code).
    """
    conn = get_db()
    cursor = conn.cursor()
    now_str = now_santiago_iso()

    # 1. Actualizar footer y keyword STOPNOT si se especifican
    if opt_out_footer or opt_out_keyword:
        cursor.execute("SELECT tenant_code FROM tenants WHERE tenant_code = ?", (account_code,))
        if cursor.fetchone():
            cursor.execute("""
                UPDATE tenants
                SET opt_out_footer_template = COALESCE(?, opt_out_footer_template),
                    opt_out_keyword = COALESCE(?, opt_out_keyword),
                    updated_at = ?
                WHERE tenant_code = ?
            """, (opt_out_footer, opt_out_keyword, now_str, account_code))
        else:
            cursor.execute("""
                INSERT INTO tenants (
                    tenant_code, tenant_name, category_key, instance_name,
                    opt_out_keyword, opt_out_footer_template, enable_opt_out_footer,
                    created_at, updated_at
                ) VALUES (?, ?, ?, 'sandbox_wsp', ?, ?, 1, ?, ?)
            """, (
                account_code, account_code, category_key,
                opt_out_keyword or "STOPNOT",
                opt_out_footer or "_Si no quieres recibir más notificaciones escribe solamente '{opt_out_keyword}'_",
                now_str, now_str
            ))

    # 2. Reemplazar etapas para este account_code
    cursor.execute("DELETE FROM workflow_stages WHERE tenant_code = ?", (account_code,))
    total_st = len(stages)
    for idx, st in enumerate(stages, start=1):
        st_order = int(st.get("stage_order") or st.get("order") or idx)
        st_name = (st.get("stage_name") or st.get("name") or f"Fase {st_order}").strip()
        slug = "".join(c if c.isalnum() else "_" for c in st_name.lower()).strip("_")
        st_code = (st.get("stage_code") or st.get("code") or f"fase_{slug[:20]}_{st_order}").strip().lower()
        st_desc = (st.get("stage_description") or st.get("description") or f"Etapa {st_name}").strip()
        st_tpl = (st.get("message_template") or st.get("template") or "").strip()
        if not st_tpl:
            st_tpl = f"Hola {{cliente}}, le comunicamos que [nombre mascota] se encuentra en la etapa de [fase]. Somos [nombre de empresa], siendo las [hora y fecha actual]."
        is_fin = 1 if (st.get("is_final") or idx == total_st) else 0

        cursor.execute("""
            INSERT INTO workflow_stages (
                category_key, tenant_code, stage_order, stage_code,
                stage_name, stage_description, message_template, is_final, created_at
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
        """, (category_key, account_code, st_order, st_code, st_name, st_desc, st_tpl, is_fin, now_str))

    conn.commit()
    conn.close()
    return True

def get_account_workflow(account_code: str) -> Dict[str, Any]:
    """
    Obtiene el flujo de etapas y pie STOPNOT de un crematorio (account_code).
    Si el crematorio no tiene etapas personalizadas, hereda la plantilla base de Vinzer.
    """
    conn = get_db()
    cursor = conn.cursor()

    account = None
    if account_code not in ("vinzer_base", "default"):
        cursor.execute("SELECT * FROM accounts WHERE account_code = ? OR external_ref = ?", (account_code, account_code))
        row = cursor.fetchone()
        if row:
            account = dict(row)

    code_to_search = account["account_code"] if account else ("default" if account_code in ("vinzer_base", "default") else account_code)
    if code_to_search == "default":
        cursor.execute("""
            SELECT * FROM workflow_stages
            WHERE tenant_code = 'default' AND category_key = 'crematorio'
            ORDER BY stage_order ASC, id ASC
        """)
    else:
        cursor.execute("""
            SELECT * FROM workflow_stages
            WHERE tenant_code = ?
            ORDER BY stage_order ASC, id ASC
        """, (code_to_search,))
    stages = [dict(r) for r in cursor.fetchall()]

    is_custom = True
    if not stages:
        is_custom = False
        cursor.execute("""
            SELECT * FROM workflow_stages
            WHERE tenant_code = 'default' AND category_key = 'crematorio'
            ORDER BY stage_order ASC, id ASC
        """)
        stages = [dict(r) for r in cursor.fetchall()]

    cursor.execute("SELECT opt_out_keyword, opt_out_footer_template FROM tenants WHERE tenant_code = ?", (code_to_search,))
    t_row = cursor.fetchone()
    opt_keyword = t_row["opt_out_keyword"] if t_row else "STOPNOT"
    opt_footer = t_row["opt_out_footer_template"] if t_row else "_Si no quieres recibir más notificaciones escribe solamente '{opt_out_keyword}'_"

    conn.close()

    sys_info = get_account_system_messages(code_to_search, account)

    return {
        "account": account,
        "is_custom": is_custom,
        "opt_out_keyword": opt_keyword,
        "opt_out_footer_template": opt_footer,
        "stages": stages,
        "system_messages": sys_info["messages"],
        "has_custom_system_messages": sys_info["is_custom"],
        "is_ultra": sys_info["is_ultra"]
    }

DEFAULT_PRO_SYSTEM_MESSAGES = {
    "welcome": (
        "Hola [nombre de cliente], recibimos a [nombre mascota] con mucho amor y cuidado en [nombre de empresa] 🤍.\n\n"
        "Te acompañaremos contándote cada paso de su despedida con total solemnidad y respeto.\n"
        "Para hablar directamente con nosotros, escríbenos al [telefono crematorio].\n\n"
        "_Si prefieres no recibir avisos por aquí, responde BAJA._"
    ),
    "unknown_reply": "",
    "opt_out_confirm": (
        "Entendido con mucho respeto y cariño. No te enviaremos más avisos sobre el proceso de [nombre mascota]. "
        "Te enviamos un abrazo y mucha paz de parte de todo el equipo de [nombre de empresa] en este momento tan delicado. 🕊️\n\n"
        "(Si en algún momento necesitas reactivarlos, solo responde ALTA)."
    ),
    "reactivation_confirm": (
        "Gracias. Hemos registrado tu mensaje y reactivado los avisos de acompañamiento para [nombre de empresa] 🤍."
    )
}

DEFAULT_ULTRA_SYSTEM_MESSAGES = {
    "welcome": (
        "Hola [nombre de cliente], recibimos a [nombre mascota] con mucho amor y cuidado en [nombre de empresa] 🤍.\n\n"
        "Te acompañaremos contándote cada paso de su despedida con total solemnidad y respeto.\n"
        "Para hablar directamente con nuestro equipo, comunícate al [telefono crematorio].\n\n"
        "_Si prefieres no recibir avisos por aquí, responde BAJA._"
    ),
    "unknown_reply": (
        "Hola. Este es el canal de avisos de [nombre de empresa]. "
        "Para hablar directamente con nuestro equipo humano, por favor escríbenos o llámanos al [telefono crematorio]."
    ),
    "opt_out_confirm": (
        "Entendido con mucho respeto y cariño. No te enviaremos más avisos sobre el proceso de [nombre mascota]. "
        "Te enviamos un abrazo y mucha paz de parte de todo el equipo de [nombre de empresa] en este momento tan delicado. 🕊️\n\n"
        "(Si en algún momento necesitas reactivarlos, solo responde ALTA)."
    ),
    "reactivation_confirm": (
        "Gracias. Hemos registrado tu mensaje y reactivado los avisos de acompañamiento para [nombre de empresa] 🤍."
    )
}

def get_account_system_messages(account_code: str, account: Optional[Dict[str, Any]] = None) -> Dict[str, Any]:
    """Obtiene los 4 mensajes automáticos del sistema (Bienvenida, Desconocidos, STOPNOT, ALTA)."""
    is_ultra = False
    raw_json = None
    if account:
        is_ultra = account.get("channel_mode") == "dedicated_ultra"
        raw_json = account.get("system_messages_json")
    elif account_code not in ("vinzer_base", "default"):
        from db.v1_gateway import get_account
        acc = get_account(account_code)
        if acc:
            is_ultra = acc.get("channel_mode") == "dedicated_ultra"
            raw_json = acc.get("system_messages_json")
    else:
        conn = get_db()
        cur = conn.cursor()
        cur.execute("SELECT system_messages_json FROM category_configs WHERE category_key = 'crematorio'")
        row = cur.fetchone()
        conn.close()
        raw_json = row["system_messages_json"] if row else None

    base_defaults = dict(DEFAULT_ULTRA_SYSTEM_MESSAGES if is_ultra else DEFAULT_PRO_SYSTEM_MESSAGES)
    has_custom = False
    if raw_json:
        try:
            custom_msgs = json.loads(raw_json) if isinstance(raw_json, str) else raw_json
            if isinstance(custom_msgs, dict):
                base_defaults.update(custom_msgs)
                has_custom = True
        except Exception:
            pass

    return {
        "messages": base_defaults,
        "is_custom": has_custom,
        "is_ultra": is_ultra
    }

def save_account_system_messages(account_code: str, messages: Dict[str, str]) -> bool:
    """Guarda la personalización de mensajes del sistema para una cuenta o base global."""
    json_str = json.dumps(messages)
    conn = get_db()
    cursor = conn.cursor()
    if account_code in ("vinzer_base", "default"):
        cursor.execute("""
            UPDATE category_configs
            SET system_messages_json = ?
            WHERE category_key = 'crematorio'
        """, (json_str,))
    else:
        cursor.execute("""
            UPDATE accounts
            SET system_messages_json = ?
            WHERE account_code = ? OR external_ref = ?
        """, (json_str, account_code, account_code))
    conn.commit()
    conn.close()
    return True

def create_workflow_stage(
    category_key: str,
    stage_name: str,
    stage_description: str,
    message_template: str,
    stage_code: Optional[str] = None,
    stage_order: Optional[int] = None,
    is_final: int = 0,
    tenant_code: str = "san_roque"
) -> Dict[str, Any]:
    conn = get_db()
    cursor = conn.cursor()
    now_str = datetime.now().strftime("%Y-%m-%d %H:%M:%S")

    if stage_order is None:
        cursor.execute("SELECT COALESCE(MAX(stage_order), 0) as max_ord FROM workflow_stages WHERE tenant_code = ?", (tenant_code,))
        r = cursor.fetchone()
        stage_order = (r["max_ord"] if r else 0) + 1

    if not stage_code:
        slug = "".join(c if c.isalnum() else "_" for c in stage_name.lower()).strip("_")
        stage_code = f"step_{slug[:24]}_{stage_order}"

    cursor.execute("""
        INSERT INTO workflow_stages (
            category_key, tenant_code, stage_order, stage_code, stage_name,
            stage_description, message_template, is_final, created_at
        ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
    """, (
        category_key, tenant_code, stage_order, stage_code, stage_name,
        stage_description, message_template, 1 if is_final else 0, now_str
    ))
    stage_id = cursor.lastrowid
    conn.commit()
    conn.close()
    return get_workflow_stage_by_id(stage_id)

def update_workflow_stage(stage_id: int, data: Dict[str, Any]) -> Optional[Dict[str, Any]]:
    existing = get_workflow_stage_by_id(stage_id)
    if not existing:
        return None
    conn = get_db()
    cursor = conn.cursor()
    stage_name = data.get("stage_name", existing["stage_name"]).strip()
    stage_description = data.get("stage_description", existing["stage_description"] or "").strip()
    message_template = data.get("message_template", existing["message_template"]).strip()
    stage_order = int(data.get("stage_order", existing["stage_order"]))
    stage_code = data.get("stage_code", existing["stage_code"]).strip()
    is_final = 1 if data.get("is_final", existing["is_final"]) else 0

    cursor.execute("""
        UPDATE workflow_stages
        SET stage_name = ?,
            stage_description = ?,
            message_template = ?,
            stage_order = ?,
            stage_code = ?,
            is_final = ?
        WHERE id = ?
    """, (stage_name, stage_description, message_template, stage_order, stage_code, is_final, stage_id))
    conn.commit()
    conn.close()
    return get_workflow_stage_by_id(stage_id)

def delete_workflow_stage(stage_id: int) -> bool:
    conn = get_db()
    cursor = conn.cursor()
    cursor.execute("DELETE FROM workflow_stages WHERE id = ?", (stage_id,))
    conn.commit()
    conn.close()
    return True

def set_contact_opt_out(phone: str, opted_out: bool, keyword_used: str = "") -> Dict[str, Any]:
    clean = sanitize_phone(phone)
    get_or_create_contact(clean)
    conn = get_db()
    cursor = conn.cursor()
    now_str = datetime.now().strftime("%Y-%m-%d %H:%M:%S") if opted_out else None
    val = 1 if opted_out else 0
    kw = keyword_used.strip().upper() if opted_out else None

    cursor.execute("""
        UPDATE contacts
        SET opted_out = ?,
            opted_out_at = ?,
            opt_out_keyword_used = ?
        WHERE phone = ?
    """, (val, now_str, kw, clean))
    conn.commit()
    cursor.execute("SELECT * FROM contacts WHERE phone = ?", (clean,))
    row = cursor.fetchone()
    conn.close()
    return dict(row) if row else {}

def get_contact_status(phone: str) -> Dict[str, Any]:
    clean = sanitize_phone(phone)
    return get_or_create_contact(clean)

def append_dynamic_opt_out_footer(message: str, category_cfg: Dict[str, Any]) -> str:
    """Inyecta dinámicamente el pie de mensaje con el código configurado (ej: STOPNOT) si está habilitado."""
    if not category_cfg.get("enable_opt_out_footer", 1):
        return message.strip()

    keyword = (category_cfg.get("opt_out_keyword") or "STOPNOT").strip().upper()
    footer_tpl = category_cfg.get("opt_out_footer_template") or "_Si no quieres recibir más notificaciones escribe solamente '{opt_out_keyword}'_"
    rendered_footer = footer_tpl.replace("{opt_out_keyword}", keyword).replace("[opt_out_keyword]", keyword).strip()

    # Evitar duplicar si el mensaje ya incluye el código de baja
    if keyword.lower() in message.lower() or rendered_footer.lower() in message.lower():
        return message.strip()

    return f"{message.strip()}\n\n{rendered_footer}"

OPT_IN_REACTIVATION_PHRASE = "Hola, Confirmo y acepto recibir notificaciones"

NATURAL_OPT_OUT_KEYWORDS = {"BAJA", "STOP", "DETENER", "STOPNOT"}

def mask_phone(phone: str) -> str:
    """Enmascara el número telefónico para privacidad en bitácoras accesibles (ej: 569XXXXX1234)."""
    clean = sanitize_phone(phone)
    if len(clean) >= 7:
        return f"{clean[:3]}{'X' * (len(clean) - 7)}{clean[-4:]}"
    return clean

def check_inbound_opt_out_match(inbound_text: str) -> Optional[Dict[str, Any]]:
    """
    Verifica si el mensaje recibido es EXCLUSIVAMENTE una palabra de baja aceptada
    ('BAJA', 'STOP', 'DETENER', 'STOPNOT' o código configurado).
    Al exigir coincidencia exacta del mensaje completo se evitan falsos positivos en frases de duelo.
    """
    if not inbound_text:
        return None
    cleaned_input = inbound_text.strip().strip("'\"").strip(".!¡¿?").strip().upper()
    cleaned_input = " ".join(cleaned_input.split())
    if not cleaned_input:
        return None

    if cleaned_input in NATURAL_OPT_OUT_KEYWORDS:
        return {"category_key": "crematorio", "opt_out_keyword": cleaned_input}

    categories = get_all_categories()
    for cat in categories:
        kw = (cat.get("opt_out_keyword") or "BAJA").strip().upper()
        if kw and cleaned_input == kw:
            return cat
    return None

def check_inbound_opt_in_reactivation(inbound_text: str) -> bool:
    """
    Verifica si el cliente solicitó reactivación / consentimiento:
    - Frase larga: 'Hola, Confirmo y acepto recibir notificaciones'
    - Palabra corta: 'ALTA', 'QUIERO NOTIFICACIONES', 'REANUDAR'
    """
    if not inbound_text:
        return False
    normalized = " ".join(inbound_text.strip().lower().split())
    if "confirmo y acepto recibir notificaciones" in normalized:
        return True
    if normalized in ["alta", "reactivar", "reanudar", "quiero notificaciones"]:
        return True
    return False

def check_inbound_initial_tracking_opt_in(inbound_text: str) -> Optional[Dict[str, Any]]:
    """
    Detecta si el mensaje entrante es la solicitud inicial de seguimiento enviada
    por la familia a través del botón wa.me de Vinzer:
    Ej: "Hola, soy Chapo. Registré a Logito con Vinzer Pet. Código VZ-8KW8T"
    O: "Hola Moon, deseo activar el seguimiento de Pelusa [ORD-101]"
    O: "Hola, quiero recibir notificaciones de seguimiento. Código: ORD-101"
    """
    if not inbound_text:
        return None
    import re
    normalized = " ".join(inbound_text.lower().split())
    has_opt_in = (
        "quiero recibir notificaciones" in normalized
        or "deseo recibir notificaciones" in normalized
        or "solicito notificaciones" in normalized
        or "recibir notificaciones de seguimiento" in normalized
        or "activar seguimiento" in normalized
        or "activar el seguimiento" in normalized
        or "activar notificaciones" in normalized
        or "hola moon" in normalized
        or "registré a" in normalized
        or "registre a" in normalized
        or ("código" in normalized and ("vz-" in normalized or "ord-" in normalized))
        or ("codigo" in normalized and ("vz-" in normalized or "ord-" in normalized))
    )
    if not has_opt_in:
        return None

    # Extraer tutor (ej: "Hola, soy Chapo.")
    tutor_name = ""
    m_tutor = re.search(r"soy\s+([A-Za-zÁÉÍÓÚáéíóúñÑ]{2,25})", inbound_text, re.IGNORECASE)
    if m_tutor:
        tutor_name = m_tutor.group(1).strip()

    # Extraer mascota (ej: "Registré a Logito con...", "seguimiento de Pelusa")
    pet_name = ""
    m_pet_vinzer = re.search(r"registr[eé]\s+a\s+([A-Za-zÁÉÍÓÚáéíóúñÑ0-9\s]+?)\s+con", inbound_text, re.IGNORECASE)
    if m_pet_vinzer:
        pet_name = m_pet_vinzer.group(1).strip()
    else:
        m_pet = re.search(r"(?:de|mascota)\s+([A-Za-zÁÉÍÓÚáéíóúñÑ]{2,20})", inbound_text, re.IGNORECASE)
        if m_pet and m_pet.group(1).lower() not in ("seguimiento", "notificaciones", "vinzer", "moon", "servicio", "orden"):
            pet_name = m_pet.group(1).strip()

    # Extraer crematorio / negocio (ej: "...con Vinzer Pet. Código...")
    tenant_name = ""
    m_tenant = re.search(r"con\s+([A-Za-zÁÉÍÓÚáéíóúñÑ0-9\s]+?)\.\s*c[oó]digo", inbound_text, re.IGNORECASE)
    if not m_tenant:
        m_tenant = re.search(r"con\s+([A-Za-zÁÉÍÓÚáéíóúñÑ0-9\s]+?)(?:\.|$)", inbound_text, re.IGNORECASE)
    if m_tenant:
        tenant_name = m_tenant.group(1).strip()

    # Extraer código de suscripción / orden (ej: VZ-8KW8T, [ORD-101], Código: VZ-8KW8T, Código VZ-8KW8T)
    subscription_code = ""
    m_vz = re.search(r"\b(VZ-[A-Za-z0-9]{4,10})\b", inbound_text, re.IGNORECASE)
    if m_vz:
        subscription_code = m_vz.group(1).strip().upper()
    else:
        m_bracket = re.search(r"\[([A-Za-z0-9_-]+)\]", inbound_text)
        if m_bracket:
            subscription_code = m_bracket.group(1).strip()
        else:
            m_code = re.search(r"\b(?:c[oó]digo|ref|orden|servicio|ord)[:\s_-]+([A-Za-z0-9_-]+)", inbound_text, re.IGNORECASE)
            if m_code:
                subscription_code = m_code.group(1).strip()

    return {
        "is_initial_opt_in": True,
        "subscription_code": subscription_code,
        "pet_name": pet_name,
        "tutor_name": tutor_name,
        "tenant_name": tenant_name,
        "raw_text": inbound_text.strip()
    }


_COURTESY_EXACT_PHRASES = {
    # Agradecimientos
    "gracias", "gracia", "grax", "grcs", "tnks", "thanks", "thank you",
    "muchas gracias", "muchisimas gracias", "mil gracias", "un millon de gracias",
    "te agradezco", "les agradezco", "se agradece", "agradecido", "agradecida",
    "muy agradecido", "muy agradecida", "gracias a ustedes", "gracias a ti",
    "gracias por avisar", "muchas gracias por avisar", "mil gracias por avisar",
    "gracias por el aviso", "muchas gracias por el aviso", "gracias por informar",
    "muchas gracias por informar", "gracias por la informacion", "gracias por la info",
    "gracias por todo", "muchas gracias por todo", "mil gracias por todo",
    "gracias por cuidarlo", "gracias por cuidarla", "gracias por el carino",
    "gracias por el respeto", "gracias moon", "muchas gracias moon",
    "dios los bendiga", "dios te bendiga", "bendiciones", "muchas bendiciones",
    # Confirmaciones / Acuses de recibo
    "ok", "oki", "okis", "oka", "okas", "okey", "okay", "k", "kk",
    "dale", "listo", "perfecto", "entendido", "comprendido", "comprendo",
    "recibido", "anotado", "enterado", "enterada", "claro", "si", "sip", "sipo",
    "ya", "yap", "yapo", "vale", "bueno", "esta bien", "todo bien", "muy bien",
    "bien", "super", "super bien", "genial", "excelente", "maravilloso",
    "bacan", "bkn", "de acuerdo", "sin problema", "por supuesto",
    "que bueno", "que bien", "estupendo", "estare atento", "estare atenta",
    "quedamos atentos", "quedo atento", "quedo atenta", "atento", "atenta",
    # Saludos y despedidas simples
    "hola", "holaa", "holaaa", "holi", "holis", "alo", "buenas",
    "buen dia", "buenos dias", "buenas tardes", "buenas noches",
    "chao", "chau", "adios", "hasta luego", "nos vemos", "cuidense",
    "amen", "que en paz descanse", "descansa en paz", "qepd", "rip",
}

_COURTESY_TOKENS = {
    "gracias", "gracia", "grax", "muchas", "muchisimas", "mil", "ok", "okay",
    "okey", "oki", "okis", "oka", "dale", "listo", "perfecto", "entendido",
    "recibido", "si", "ya", "vale", "bueno", "bien", "muy", "super", "genial",
    "excelente", "claro", "hola", "buenas", "buen", "buenos", "dia", "dias",
    "tardes", "noches", "chao", "adios", "bendiciones", "amen", "moon",
    "por", "avisar", "informar", "todo", "el", "aviso", "a", "ustedes",
    "atento", "atenta", "quedo", "quedamos", "esta", "estare", "estaremos",
    "comprendido", "enterado", "enterada", "atentos", "atentas",
}

_INQUIRY_KEYWORDS = {
    "cuando", "donde", "hora", "horas", "cuanto", "precio", "valor", "pagar",
    "pago", "transferencia", "direccion", "retiro", "entrega", "consulta",
    "pregunta", "duda", "ayuda", "necesito", "quiero", "puedo", "pueden",
    "puede", "llamar", "telefono", "hablar", "numero", "error", "problema",
    "equivocado", "cambiar", "modificar", "cancelar", "falta", "demora",
    "llega", "llegan", "vienen", "buscar", "cenizas", "urna", "foto", "video",
    "codigo", "factura", "boleta", "horario", "quien", "como", "cual", "porque",
}


def is_courtesy_or_acknowledgment(inbound_text: str) -> bool:
    """
    Detecta mensajes breves de cortesía, agradecimiento, acuse de recibo, saludos simples
    o solo emojis (ej: 'Gracias', 'Muchas gracias 🙏', 'Ok', 'Hola', '👍') para evitar
    responder con el aviso automático seco en momentos sensibles para la familia.
    Retorna False si el mensaje parece una pregunta, duda o solicitud real.
    """
    if not inbound_text or not inbound_text.strip():
        return True

    raw = inbound_text.strip()
    # Si contiene signos de interrogación o un código VZ-, nunca silenciar
    if "?" in raw or "¿" in raw or re.search(r"\bvz-[a-z0-9]{4,10}\b", raw, re.IGNORECASE):
        return False

    import unicodedata
    normalized = unicodedata.normalize("NFKD", raw).encode("ascii", "ignore").decode("ascii").lower()
    # Dejar solo letras, números y espacios (elimina emojis y puntuación)
    cleaned = re.sub(r"[^a-z0-9\s]", " ", normalized)
    cleaned = re.sub(r"\s+", " ", cleaned).strip()

    # Solo emojis o puntuación (ej: "🙏❤️", "👍", "...")
    if not cleaned:
        return True

    # Mensajes largos probablemente contienen una consulta o relato real
    if len(cleaned) > 55:
        return False

    # Normalizar letras repetidas al final (ej: "holaaaa" -> "hola", "graciasss" -> "gracias", "okkkk" -> "ok")
    words = [re.sub(r"(.)\1{2,}$", r"\1", w) for w in cleaned.split()]
    cleaned_norm = " ".join(words)

    # Si contiene cualquier palabra de consulta/solicitud, no silenciar
    if any(w in _INQUIRY_KEYWORDS for w in words):
        return False

    # Coincidencia exacta con frase de cortesía/acuse/saludo
    if cleaned in _COURTESY_EXACT_PHRASES or cleaned_norm in _COURTESY_EXACT_PHRASES:
        return True

    # Combinaciones cortas de cortesías (ej: "hola muchas gracias", "ok perfecto gracias", "buen dia gracias")
    if len(words) <= 5 and all(w in _COURTESY_TOKENS for w in words):
        return True

    return False

def mark_v1_order_completed(account_code: str, order_id: str, phone: Optional[str] = None):
    """Marca una orden como finalizada/entregada por (account_code, order_id) para silenciar notificaciones futuras."""
    if not order_id or not account_code:
        return
    conn = get_db()
    cursor = conn.cursor()
    now_str = now_santiago_iso()
    clean_acc = account_code.strip()
    clean_ord = order_id.strip()
    cursor.execute("""
        INSERT INTO completed_orders (order_id, account_code, phone, completed_at)
        VALUES (?, ?, ?, ?)
        ON CONFLICT(account_code, order_id) DO UPDATE SET
            completed_at = excluded.completed_at
    """, (clean_ord, clean_acc, phone, now_str))
    conn.commit()
    conn.close()

def is_v1_order_completed(account_code: str, order_id: str) -> bool:
    """Verifica si una orden de cremación ya fue completada/entregada para esa cuenta."""
    if not order_id or not account_code:
        return False
    conn = get_db()
    cursor = conn.cursor()
    cursor.execute(
        "SELECT id FROM completed_orders WHERE account_code = ? AND order_id = ?",
        (account_code.strip(), order_id.strip())
    )
    row = cursor.fetchone()
    conn.close()
    return bool(row)

def delete_completed_order(account_code: str, order_id: str) -> bool:
    """Elimina una orden de completed_orders por (account_code, order_id) para permitir reabrirla."""
    if not order_id or not account_code:
        return False
    conn = get_db()
    cursor = conn.cursor()
    clean_acc = account_code.strip()
    clean_ord = order_id.strip()
    cursor.execute("SELECT id FROM completed_orders WHERE account_code = ? AND order_id = ?", (clean_acc, clean_ord))
    had_row = cursor.fetchone() is not None
    cursor.execute("DELETE FROM completed_orders WHERE account_code = ? AND order_id = ?", (clean_acc, clean_ord))
    conn.commit()
    conn.close()
    return had_row

def has_order_sent_previous_notifications(account_code: str, order_id: str) -> bool:
    """Retorna True si esta orden ya despachó al menos una notificación previa."""
    if not account_code or not order_id:
        return False
    conn = get_db()
    cursor = conn.cursor()
    cursor.execute("""
        SELECT COUNT(*) as cnt FROM v1_messages
        WHERE account_code = ? AND order_id = ? AND status IN ('sent', 'delivered', 'read')
    """, (account_code.strip(), order_id.strip()))
    row = cursor.fetchone()
    conn.close()
    return bool(row and row["cnt"] > 0)

from db.v1_gateway import format_account_output



