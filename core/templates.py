"""
Motor de Renderizado de Plantillas V2.10 y Catálogos de Mensajes.
Gestiona el reemplazo de variables, comodines amigables, formateo de fechas y números de orden.
"""
import re
from datetime import datetime
from typing import Dict, Any, Optional
from zoneinfo import ZoneInfo

SANTIAGO_TZ = ZoneInfo("America/Santiago")

_SPANISH_MONTHS_SHORT = {
    1: "ene", 2: "feb", 3: "mar", 4: "abr", 5: "may", 6: "jun",
    7: "jul", 8: "ago", 9: "sep", 10: "oct", 11: "nov", 12: "dic"
}

V1_TEMPLATE_SETS: Dict[str, Dict[str, str]] = {
    "clasico_v1": {
        "welcome": (
            "{tenant_name}: Le damos la bienvenida al seguimiento del servicio de {pet_name}.\n\n"
            "{summary_lines}\n"
            "{total_line}\n\n"
            "Le iremos informando cada etapa con respeto y cuidado. "
            "Puede consultar el avance en tiempo real aquí: {tracking_url}"
        ),
        "step_update": (
            "{tenant_name}: Le informamos que {pet_name} ha pasado a la etapa «{step_name}» ({event_time}). "
            "Puede realizar el seguimiento de su servicio en tiempo real aquí: {tracking_url}"
        ),
        "finish": (
            "{tenant_name}: Le informamos que el servicio de {pet_name} ha concluido. "
            "El equipo de {tenant_name} se comunicará con usted para coordinar la entrega. "
            "Agradecemos su confianza."
        ),
        "code_invalid": (
            "{tenant_name}: El código de activación ingresado no es válido o ha expirado. "
            "Por favor revise el enlace de seguimiento o comuníquese con el crematorio al {support_phone}."
        ),
        "auto_reply": (
            "{tenant_name}: Este es un canal de notificaciones automáticas de servicio. "
            "Para comunicarse con una persona de nuestro equipo, por favor escriba o llame al {support_phone}."
        ),
        "opt_out_confirm": "_Si no desea recibir más notificaciones de este servicio, responda únicamente con la palabra BAJA._",
        "welcome_notice": (
            "{tenant_name}: Le damos la bienvenida al seguimiento del servicio de {pet_name}.\n\n"
            "{summary_lines}\n"
            "{total_line}\n\n"
            "Le iremos informando cada etapa con respeto y cuidado. "
            "Puede consultar el avance en tiempo real aquí: {tracking_url}"
        ),
        "order_created": (
            "{tenant_name}: Hemos registrado el servicio para {pet_name}. "
            "Puede seguir cada etapa en tiempo real aquí: {tracking_url}"
        )
    },
    "angelito_v1": {
        "welcome": (
            "🕊️ Hola {family_name}, soy {assistant_name}, el angelito que acompañará a {pet_name} en su despedida. "
            "Trabajo para {tenant_name} y soy un asistente automático.\n\n"
            "Esto es lo que registraste:\n"
            "{summary_lines}\n"
            "{total_line}\n\n"
            "Te avisaré por aquí cada etapa del servicio. Puedes seguirlo en todo momento aquí: {tracking_url}\n\n"
            "Si necesitas hablar con el equipo de {tenant_name}, escribe al {support_phone}."
        ),
        "step_update": (
            "🕊️ {family_name}, te cuento que {pet_name} pasó a la etapa «{step_name}» ({event_time}). "
            "Estoy pendiente y te avisaré del siguiente paso.\n\n"
            "Sigue el servicio aquí: {tracking_url}\n"
            "— {assistant_name}, de {tenant_name}\n\n"
            "Orden N° {order_number} · Código de seguimiento: {tracking_code}"
        ),
        "finish": (
            "🕊️ {family_name}, el servicio de {pet_name} llegó a su fase final. "
            "El equipo de {tenant_name} está preparando la entrega y se comunicará contigo.\n\n"
            "Gracias por confiarnos su despedida.\n"
            "— {assistant_name}\n\n"
            "Orden N° {order_number} · Código de seguimiento: {tracking_code}"
        ),
        "code_invalid": (
            "🕊️ Hola, soy {assistant_name}, asistente automático. "
            "No pude encontrar ese código o ya fue usado. "
            "Revisa el código que aparece al final del formulario o escribe al equipo del crematorio."
        ),
        "auto_reply": (
            "🕊️ Soy {assistant_name}, el asistente automático de {tenant_name}, y solo envío avisos del servicio. "
            "Para hablar con una persona del equipo escribe al {support_phone}."
        ),
        "opt_out_confirm": (
            "_Si no deseas recibir más avisos de este servicio, responde únicamente BAJA._"
        )
    }
}

V1_GENERIC_TEMPLATES: Dict[str, str] = V1_TEMPLATE_SETS["clasico_v1"]
V1_OPT_OUT_FOOTER_DEFAULT = "_Si no desea recibir más notificaciones de este servicio, responda únicamente con la palabra BAJA._"


def _resolve_tz(tz_name: Optional[str]):
    if not tz_name:
        return SANTIAGO_TZ
    try:
        return ZoneInfo(tz_name.strip())
    except Exception:
        return SANTIAGO_TZ


def format_santiago_event_time(
    event_at_str: Optional[str],
    tz_name: Optional[str] = "America/Santiago",
    reference_dt: Optional[datetime] = None
) -> str:
    """
    Extrae la hora del evento en la zona horaria indicada (`timezone`):
    - Si ocurre el mismo día que el despacho (`reference_dt`): 'HH:MM hrs' (ej. '16:30 hrs').
    - Si ocurre otro día: 'DD-mmm HH:MM hrs' (ej. '24-nov 23:15 hrs').
    """
    tz = _resolve_tz(tz_name)
    ref = (reference_dt.astimezone(tz) if reference_dt and reference_dt.tzinfo else (reference_dt.replace(tzinfo=tz) if reference_dt else datetime.now(tz)))
    if not event_at_str:
        return ref.strftime("%H:%M hrs")
    try:
        dt = datetime.fromisoformat(event_at_str.strip().replace("Z", "+00:00"))
        dt = dt.replace(tzinfo=tz) if dt.tzinfo is None else dt.astimezone(tz)
        if dt.date() != ref.date():
            m_abbr = _SPANISH_MONTHS_SHORT.get(dt.month, dt.strftime("%m"))
            return f"{dt.day:02d}-{m_abbr} {dt.strftime('%H:%M')} hrs"
        return dt.strftime("%H:%M hrs")
    except Exception:
        return str(event_at_str).strip()


def render_template_v210(template_text: str, variables: Dict[str, Any], account: Optional[Dict[str, Any]] = None) -> str:
    """Renderiza plantillas con soporte para V2.10 (El Angelito, summary_lines, total, assistant_name, identificadores de orden)."""
    vars_copy = dict(variables or {})

    # 1. summary_lines
    sl = vars_copy.get("summary_lines")
    if isinstance(sl, list):
        items = [f"• {str(item).strip()}" for item in sl if str(item).strip()]
        vars_copy["summary_lines"] = "\n".join(items) if items else ""
    elif sl is None:
        vars_copy["summary_lines"] = ""
    else:
        vars_copy["summary_lines"] = str(sl).strip()

    # 2. total / total_line
    tot = vars_copy.get("total") or vars_copy.get("total_line")
    if tot and str(tot).strip():
        val = str(tot).strip()
        formatted_val = val if val.lower().startswith("total:") else f"Total: {val}"
        vars_copy["total_line"] = formatted_val
        vars_copy["total"] = formatted_val
    else:
        vars_copy["total_line"] = ""
        vars_copy["total"] = ""

    # 3. assistant_name & family_name / cliente
    if not vars_copy.get("assistant_name") or not str(vars_copy["assistant_name"]).strip():
        vars_copy["assistant_name"] = "Moon"
    if "first_name" in vars_copy and "family_name" not in vars_copy:
        vars_copy["family_name"] = vars_copy["first_name"]
    vars_copy.setdefault("family_name", vars_copy.get("client_name") or vars_copy.get("cliente") or "familia")
    vars_copy.setdefault("cliente", vars_copy["family_name"])

    # 4. support_phone & tenant_name / tenant
    sup_phone = vars_copy.get("support_phone") or (account.get("tenant_phone") if account else None) or "+56 9 8239 5940"
    vars_copy["support_phone"] = sup_phone
    if account and account.get("tenant_name"):
        vars_copy.setdefault("tenant_name", account["tenant_name"])
    else:
        vars_copy.setdefault("tenant_name", "Vinzer Pet")
    vars_copy.setdefault("tenant", vars_copy["tenant_name"])

    # 5. mascota / pet_name
    if "mascota" in vars_copy and "pet_name" not in vars_copy:
        vars_copy["pet_name"] = vars_copy["mascota"]
    elif "pet_name" in vars_copy and "mascota" not in vars_copy:
        vars_copy["mascota"] = vars_copy["pet_name"]

    # 5.B Enlace de seguimiento / tracking_url
    trk_url = str(vars_copy.get("tracking_url") or vars_copy.get("url_tracking") or vars_copy.get("link") or vars_copy.get("enlace") or "").strip()
    if trk_url:
        vars_copy["tracking_url"] = trk_url
        vars_copy["url_tracking"] = trk_url
        vars_copy["enlace"] = trk_url
        vars_copy["link"] = trk_url

    # 6. Identificadores de orden: order_number / numero_oc y tracking_code / codigo
    order_num = str(vars_copy.get("order_number") or vars_copy.get("numero_oc") or "").strip()
    track_code = str(vars_copy.get("tracking_code") or vars_copy.get("codigo") or "").strip()

    parts = []
    if order_num:
        parts.append(f"Orden N° {order_num}")
    if track_code:
        parts.append(f"Código de seguimiento: {track_code}")
    order_tracking_line = " · ".join(parts)

    res = template_text

    # Reemplazo de comodines amigables tipo corchete
    if account and account.get("tenant_name"):
        res = res.replace("[nombre de empresa]", str(account["tenant_name"]))
    elif vars_copy.get("tenant_name"):
        res = res.replace("[nombre de empresa]", str(vars_copy["tenant_name"]))
    if account and account.get("tenant_phone"):
        res = res.replace("[telefono crematorio]", str(account["tenant_phone"]))
    elif vars_copy.get("support_phone"):
        res = res.replace("[telefono crematorio]", str(vars_copy["support_phone"]))

    # Reemplazo preferente de la línea combinada
    res = res.replace("Orden N° {order_number} · Código de seguimiento: {tracking_code}", order_tracking_line)
    res = res.replace("Orden N° {numero_oc} · Código de seguimiento: {codigo}", order_tracking_line)

    # Reemplazo o supresión limpia si viene uno solo o ninguno
    if order_num:
        vars_copy["order_number"] = order_num
        vars_copy["numero_oc"] = order_num
    else:
        res = re.sub(r"Orden\s+N[°o]\s*\{order_number\}", "", res)
        res = re.sub(r"Orden\s+N[°o]\s*\{numero_oc\}", "", res)
        vars_copy["order_number"] = ""
        vars_copy["numero_oc"] = ""

    if track_code:
        vars_copy["tracking_code"] = track_code
        vars_copy["codigo"] = track_code
    else:
        res = re.sub(r"C[óo]digo\s+de\s+seguimiento:\s*\{tracking_code\}", "", res)
        res = re.sub(r"C[óo]digo\s+de\s+seguimiento:\s*\{codigo\}", "", res)
        vars_copy["tracking_code"] = ""
        vars_copy["codigo"] = ""

    # Si summary_lines está vacío, limpiar la línea introductoria "Esto es lo que registraste:" en angelito
    if not vars_copy["summary_lines"]:
        res = res.replace("Esto es lo que registraste:\n\n", "").replace("Esto es lo que registraste:\n", "")

    for k, v in vars_copy.items():
        if isinstance(v, (str, int, float)):
            res = res.replace(f"{{{{{k}}}}}", str(v))
            res = res.replace(f"{{{k}}}", str(v))

    cleaned_lines = []
    for line in res.split("\n"):
        stripped = line.strip()
        if not stripped:
            cleaned_lines.append("")
            continue
        if stripped in ("{total_line}", "{summary_lines}", "{total}"):
            continue
        if stripped.lower() in ("total:", "total"):
            continue
        cleaned = re.sub(r"\{[a-z0-9_]+\}", "", line).strip()
        cleaned = re.sub(r"^\s*·\s*", "", cleaned)
        cleaned = re.sub(r"\s*·\s*$", "", cleaned)
        cleaned = re.sub(r"\s*·\s*·\s*", " · ", cleaned)
        if not cleaned:
            continue
        cleaned_lines.append(cleaned)

    res_str = "\n".join(cleaned_lines)
    while "\n\n\n" in res_str:
        res_str = res_str.replace("\n\n\n", "\n\n")

    return res_str.strip()
