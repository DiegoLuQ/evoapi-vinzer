import io
import os
import re
import time
import base64
import smtplib
from html.parser import HTMLParser
from email.mime.text import MIMEText
from email.mime.image import MIMEImage
from email.mime.multipart import MIMEMultipart
from datetime import datetime
from typing import Dict, Any, List, Optional, Tuple

import qrcode
from PIL import Image, ImageDraw, ImageFont
from jinja2 import Template


# --- 1. Generador de Código QR para Invitación a Grupo de WhatsApp ---

def generate_group_qr_bytes(invite_url: str, box_size: int = 10, border: int = 3) -> bytes:
    """Genera una imagen PNG de código QR para el enlace de invitación del grupo de WhatsApp."""
    qr = qrcode.QRCode(
        version=1,
        error_correction=qrcode.constants.ERROR_CORRECT_M,
        box_size=box_size,
        border=border,
    )
    qr.add_data(invite_url)
    qr.make(fit=True)
    img = qr.make_image(fill_color="#0f172a", back_color="#ffffff").convert("RGB")
    buf = io.BytesIO()
    img.save(buf, format="PNG", optimize=True)
    return buf.getvalue()


def generate_group_qr_base64(invite_url: str) -> str:
    """Retorna el código QR en formato data URI Base64 listo para <img> o descarga."""
    if not invite_url:
        return ""
    png_bytes = generate_group_qr_bytes(invite_url)
    b64 = base64.b64encode(png_bytes).decode("utf-8")
    return f"data:image/png;base64,{b64}"


# --- 2. Extractor Inteligente de Estructura desde JSON o HTML ---

class _SimpleHTMLReportParser(HTMLParser):
    """Extrae título, fecha y filas clave-valor desde cualquier bloque HTML enviado al endpoint."""
    def __init__(self):
        super().__init__()
        self.tag_stack: List[str] = []
        self.current_text: List[str] = []
        self.title: str = ""
        self.subtitle: str = ""
        self.lines: List[str] = []
        self._in_td_row: List[str] = []

    def handle_starttag(self, tag: str, attrs):
        t = tag.lower()
        self.tag_stack.append(t)
        if t == "tr":
            self._in_td_row = []
        elif t == "br":
            self.current_text.append("\n")

    def handle_endtag(self, tag: str):
        t = tag.lower()
        text = "".join(self.current_text).strip()
        self.current_text = []

        if t == "h1" and text and not self.title:
            self.title = text
        elif t in ("h2", "h3") and text and not self.subtitle:
            self.subtitle = text
        elif t in ("td", "th"):
            if text:
                self._in_td_row.append(text)
        elif t == "tr":
            if len(self._in_td_row) >= 2:
                self.lines.append(f"{self._in_td_row[0]}: {' | '.join(self._in_td_row[1:])}")
            elif len(self._in_td_row) == 1:
                self.lines.append(self._in_td_row[0])
            self._in_td_row = []
        elif t in ("p", "li", "div") and text:
            for subline in text.splitlines():
                clean_sub = subline.strip()
                if clean_sub and clean_sub not in self.lines:
                    self.lines.append(clean_sub)

        if self.tag_stack and self.tag_stack[-1] == t:
            self.tag_stack.pop()

    def handle_data(self, data: str):
        self.current_text.append(data)


def _parse_percentage(val_str: str) -> Optional[float]:
    """Detecta si un valor string contiene un porcentaje (ej: '92%', '91,5 %') y retorna el float."""
    if not isinstance(val_str, str):
        return None
    m = re.search(r"(-?\d+(?:[.,]\d+)?)\s*%", val_str.strip())
    if m:
        try:
            return float(m.group(1).replace(",", "."))
        except ValueError:
            return None
    return None


def _clean_pil_text(text: str) -> str:
    """
    Elimina emojis y símbolos no soportados por fuentes TTF estándar (evita los cuadros rotos '▯')
    manteniendo letras acentuadas en español, números y puntuación legible.
    """
    if not text:
        return ""
    cleaned_chars: List[str] = []
    for ch in str(text):
        cp = ord(ch)
        # Excluir planos astrales (emojis), variation selectors, ZWJ y rangos de símbolos/dingbats
        if cp > 0xFFFF or cp in (0xFE0E, 0xFE0F, 0x200D) or (0x2600 <= cp <= 0x27BF):
            continue
        cleaned_chars.append(ch)
    res = "".join(cleaned_chars)
    res = re.sub(r"\s{2,}", " ", res).strip()
    return res


def _wrap_pil_text(draw: ImageDraw.ImageDraw, text: str, font: Any, max_width: float, max_lines: int = 2) -> List[str]:
    """Envuelve texto en múltiples líneas sin desbordar max_width."""
    clean = _clean_pil_text(text)
    if not clean:
        return [""]
    words = clean.split(" ")
    lines: List[str] = []
    current = ""
    for w in words:
        candidate = f"{current} {w}".strip() if current else w
        if draw.textlength(candidate, font=font) <= max_width:
            current = candidate
        else:
            if current:
                lines.append(current)
                current = w
            else:
                # Palabra individual más larga que max_width: truncar limpiamente con …
                cut = w
                while len(cut) > 3 and draw.textlength(cut + "…", font=font) > max_width:
                    cut = cut[:-1]
                lines.append(cut + "…")
                current = ""
            if len(lines) >= max_lines:
                break
    if current and len(lines) < max_lines:
        lines.append(current)
    elif current and len(lines) == max_lines:
        # Agregar elipsis a la última línea si sobró texto
        last = lines[-1]
        while len(last) > 3 and draw.textlength(last + "…", font=font) > max_width:
            last = last[:-1]
        if not last.endswith("…"):
            lines[-1] = last.rstrip(" .,;:-") + "…"
    return lines or [""]


def _is_url_value(val: str) -> bool:
    v = (val or "").strip().lower()
    return v.startswith("http://") or v.startswith("https://") or v.startswith("www.")


def _to_float_safe(val: Any) -> Optional[float]:
    if isinstance(val, (int, float)) and not isinstance(val, bool):
        return float(val)
    if isinstance(val, str):
        s = val.strip().replace("%", "").replace("$", "").replace(" ", "")
        if not s:
            return None
        # Manejar formato miles con punto y decimal con coma (ej: 1.450.000 o 91,5)
        if "," in s and "." in s:
            s = s.replace(".", "").replace(",", ".")
        elif "," in s:
            s = s.replace(",", ".")
        elif s.count(".") > 1:
            s = s.replace(".", "")
        try:
            return float(s)
        except ValueError:
            return None
    return None


def _extract_path(obj: Any, path: str) -> Any:
    """Extrae un campo anidado usando notación de punto (ej: 'resumen.total_ventas')."""
    if not path or obj is None:
        return None
    curr = obj
    for part in str(path).split("."):
        if isinstance(curr, dict) and part in curr:
            curr = curr[part]
        elif isinstance(curr, list):
            try:
                curr = curr[int(part)]
            except (ValueError, IndexError):
                return None
        else:
            return None
    return curr


def _apply_template_mapping(payload: Dict[str, Any], theme_config: Dict[str, Any]) -> Dict[str, Any]:
    """
    Si la plantilla define `mapping` en `theme_config`, transforma cualquier JSON externo
    arbitrario (ej: respuestas de APIs PULL) al formato universal de bloques (kpis, chart, comparison, rows).
    """
    mapping = theme_config.get("mapping")
    if not isinstance(mapping, dict) or not mapping:
        return payload

    out = dict(payload)

    if isinstance(mapping.get("title"), str):
        v = _extract_path(payload, mapping["title"])
        if v is not None:
            out["title"] = str(v)
            if "." not in mapping["title"]:
                out.pop(mapping["title"], None)
    if isinstance(mapping.get("subtitle"), str):
        v = _extract_path(payload, mapping["subtitle"])
        if v is not None:
            out["subtitle"] = str(v)
            if "." not in mapping["subtitle"]:
                out.pop(mapping["subtitle"], None)

    # Mapeo de KPIs
    if isinstance(mapping.get("kpis"), list) and "kpis" not in out:
        kpis_out = []
        for km in mapping["kpis"]:
            if not isinstance(km, dict):
                continue
            raw_v = _extract_path(payload, km.get("path", ""))
            if raw_v is None:
                continue
            prefix = km.get("prefix", "")
            suffix = km.get("suffix", "")
            kpis_out.append({
                "label": km.get("label") or km.get("path"),
                "value": f"{prefix}{raw_v}{suffix}",
                "delta": _extract_path(payload, km["delta_path"]) if km.get("delta_path") else km.get("delta"),
                "status": km.get("status", "info"),
            })
        if kpis_out:
            out["kpis"] = kpis_out

    # Mapeo de Comparativa (ej: mes actual vs mes anterior)
    if isinstance(mapping.get("comparison"), dict) and "comparison" not in out:
        cm = mapping["comparison"]
        cur_val = _extract_path(payload, cm.get("current_path", ""))
        prev_val = _extract_path(payload, cm.get("previous_path", ""))
        if cur_val is not None and prev_val is not None:
            out["comparison"] = {
                "title": cm.get("title", "Comparativa de Periodo"),
                "current": {"label": cm.get("current_label", "Actual"), "value": cur_val},
                "previous": {"label": cm.get("previous_label", "Anterior"), "value": prev_val},
            }

    # Mapeo de Gráfico (bar / donut)
    if isinstance(mapping.get("chart"), dict) and "chart" not in out:
        chm = mapping["chart"]
        src_list = _extract_path(payload, chm.get("source", ""))
        if isinstance(src_list, list):
            lbl_k = chm.get("label_key", "label")
            val_k = chm.get("value_key", "value")
            disp_k = chm.get("display_key")
            items_out = []
            for entry in src_list:
                if isinstance(entry, dict) and lbl_k in entry and val_k in entry:
                    item_obj = {"label": str(entry[lbl_k]), "value": entry[val_k]}
                    if disp_k and disp_k in entry:
                        item_obj["display"] = str(entry[disp_k])
                    items_out.append(item_obj)
            if items_out:
                out["chart"] = {
                    "type": chm.get("type", "bar"),
                    "title": chm.get("title", ""),
                    "items": items_out,
                }

    return out


def extract_report_structure(
    data: Optional[Dict[str, Any]] = None,
    custom_html: Optional[str] = None,
    default_title: str = "Reporte Corporativo",
    theme_config: Optional[Dict[str, Any]] = None,
    company_name: Optional[str] = None,
    is_test: bool = False,
) -> Dict[str, Any]:
    """
    Normaliza cualquier payload JSON (plano o anidado) o bloque HTML en una estructura
    uniforme lista para renderizarse tanto en Imagen PNG como en Texto de WhatsApp.
    Soporta bloques universales: kpis, comparison, chart (bar/donut/pie) y metrics/rows.
    """
    raw_payload = data if isinstance(data, dict) else {}
    theme = theme_config or {}
    payload = _apply_template_mapping(raw_payload, theme)
    thresh_ok = float(theme.get("threshold_ok", 90.0))
    thresh_warn = float(theme.get("threshold_warn", 80.0))

    title = str(
        payload.get("title")
        or payload.get("titulo")
        or payload.get("Title")
        or default_title
    ).strip()
    subtitle = str(
        payload.get("subtitle")
        or payload.get("subtitulo")
        or payload.get("Subtitle")
        or company_name
        or "Notificación Operativa"
    ).strip()
    date_val = str(
        payload.get("Fecha")
        or payload.get("fecha")
        or payload.get("date")
        or payload.get("Date")
        or datetime.now().strftime("%d/%m/%Y %H:%M")
    ).strip()

    raw_items: List[Tuple[str, str]] = []

    # 1. Si viene HTML personalizado, primero renderizamos Jinja2 con payload y extraemos filas
    if custom_html and custom_html.strip():
        try:
            rendered_html = Template(custom_html).render(**payload)
        except Exception:
            rendered_html = custom_html
        parser = _SimpleHTMLReportParser()
        parser.feed(rendered_html)
        if parser.title:
            title = parser.title
        if parser.subtitle:
            subtitle = parser.subtitle
        for line in parser.lines:
            if ":" in line:
                k, v = line.split(":", 1)
                k_clean, v_clean = k.strip(), v.strip()
                if k_clean.lower() in ("fecha", "date", "corte"):
                    date_val = v_clean
                else:
                    raw_items.append((k_clean, v_clean))
            else:
                raw_items.append(("Detalle", line.strip()))

    # 2. Si vienen columns y rows como tabla estructurada
    if isinstance(payload.get("columns"), list) and isinstance(payload.get("rows"), list):
        cols = [str(c) for c in payload["columns"]]
        for r in payload["rows"]:
            if isinstance(r, list) and len(r) >= 2:
                lbl = str(r[0])
                val = str(r[1])
                if len(r) > 2 and len(cols) > 2:
                    val += f" ({cols[2]}: {r[2]})"
                raw_items.append((lbl, val))
            elif isinstance(r, dict):
                lbl = str(r.get(cols[0]) if cols else list(r.values())[0])
                val = str(r.get(cols[1]) if len(cols) > 1 else (list(r.values())[1] if len(r) > 1 else ""))
                raw_items.append((lbl, val))

    # 3. Si vienen items/metrics como lista en el JSON
    list_candidates = payload.get("metrics") or payload.get("items") or payload.get("rows") or payload.get("datos") or payload.get("data")
    if isinstance(list_candidates, list):
        for entry in list_candidates:
            if isinstance(entry, dict):
                lbl = str(entry.get("label") or entry.get("name") or entry.get("nodo") or entry.get("sede") or entry.get("item") or entry.get("key") or (list(entry.values())[0] if entry else "Indicador"))
                val = str(entry.get("value") or entry.get("valor") or entry.get("porcentaje") or entry.get("estado") or (list(entry.values())[1] if len(entry) > 1 else ""))
                raw_items.append((lbl, val))

    # 4. Extraer llaves planas del JSON (ej: "Cliente": "Julio Montes")
    reserved_keys = {
        "title", "titulo", "subtitle", "subtitulo", "fecha", "date",
        "metrics", "items", "rows", "columns", "datos", "data", "footer", "badge",
        "kpis", "chart", "charts", "comparison", "comparativa"
    }
    for k, v in payload.items():
        if k.lower() in reserved_keys:
            continue
        if isinstance(v, (str, int, float, bool)):
            raw_items.append((str(k).strip(), str(v).strip()))

    # 5. Extraer bloques visuales universales (kpis, comparison, chart)
    kpis_block: List[Dict[str, Any]] = []
    if isinstance(payload.get("kpis"), list):
        for k_item in payload["kpis"][:4]:
            if isinstance(k_item, dict):
                k_lbl = str(k_item.get("label") or k_item.get("title") or "KPI").strip()
                k_val = str(k_item.get("value") if k_item.get("value") is not None else "").strip()
                k_delta = str(k_item.get("delta")).strip() if k_item.get("delta") is not None else ""
                k_status = str(k_item.get("status") or "info").strip().lower()
                kpis_block.append({
                    "label": k_lbl,
                    "value": k_val,
                    "delta": k_delta,
                    "status": k_status,
                })

    comparison_block: Optional[Dict[str, Any]] = None
    raw_comp = payload.get("comparison") or payload.get("comparativa")
    if isinstance(raw_comp, dict):
        cur_obj = raw_comp.get("current") if isinstance(raw_comp.get("current"), dict) else {}
        prev_obj = raw_comp.get("previous") if isinstance(raw_comp.get("previous"), dict) else {}
        cur_num = _to_float_safe(cur_obj.get("value"))
        prev_num = _to_float_safe(prev_obj.get("value"))
        if cur_num is not None and prev_num is not None:
            pct_diff = ((cur_num - prev_num) / prev_num * 100.0) if prev_num != 0 else (100.0 if cur_num > 0 else 0.0)
            comparison_block = {
                "title": str(raw_comp.get("title") or "Comparativa de Periodo").strip(),
                "current": {
                    "label": str(cur_obj.get("label") or "Periodo Actual").strip(),
                    "num": cur_num,
                    "display": str(cur_obj.get("display") or cur_obj.get("value")).strip(),
                },
                "previous": {
                    "label": str(prev_obj.get("label") or "Periodo Anterior").strip(),
                    "num": prev_num,
                    "display": str(prev_obj.get("display") or prev_obj.get("value")).strip(),
                },
                "pct_diff": pct_diff,
            }

    chart_block: Optional[Dict[str, Any]] = None
    raw_chart = payload.get("chart")
    if not raw_chart and isinstance(payload.get("charts"), list) and payload["charts"]:
        raw_chart = payload["charts"][0]
    if isinstance(raw_chart, dict) and isinstance(raw_chart.get("items"), list):
        c_type = str(raw_chart.get("type") or "bar").strip().lower()
        if c_type == "pie":
            c_type = "donut"
        if c_type not in ("bar", "donut"):
            c_type = "bar"
        c_items: List[Dict[str, Any]] = []
        for ci in raw_chart["items"][:8]:
            if isinstance(ci, dict):
                ci_lbl = str(ci.get("label") or ci.get("name") or "Ítem").strip()
                ci_num = _to_float_safe(ci.get("value"))
                if ci_num is not None:
                    c_items.append({
                        "label": ci_lbl,
                        "num": max(0.0, ci_num),
                        "display": str(ci.get("display") or ci.get("value")).strip(),
                    })
        if c_items:
            chart_block = {
                "type": c_type,
                "title": str(raw_chart.get("title") or "").strip(),
                "items": c_items,
            }

    # Clasificar cada métrica con su semáforo e ícono (deduplicando etiquetas repetidas entre rows y raíz)
    metrics: List[Dict[str, Any]] = []
    seen_metric_labels = {"fecha", "date"}
    for label, val in raw_items:
        norm_lbl = str(label or "").strip().lower()
        if not norm_lbl or norm_lbl in seen_metric_labels:
            continue
        seen_metric_labels.add(norm_lbl)
        pct = _parse_percentage(val)
        status = "info"
        icon = "🔹"
        if pct is not None:
            if pct >= thresh_ok:
                status = "ok"
                icon = "🟢"
            elif pct >= thresh_warn:
                status = "warn"
                icon = "🟡"
            else:
                status = "alert"
                icon = "🔴"
        metrics.append({
            "label": label,
            "value": val,
            "percentage": pct,
            "status": status,
            "icon": icon
        })

    # Resolver nombre de empresa y badge sin caer jamás en "CONTROL DE ASISTENCIA" para un crematorio
    resolved_company = (company_name or "").strip()
    if not resolved_company and subtitle and subtitle.lower() not in (
        "canal oficial de difusión automatizada", "notificación operativa", "consolidado general por sede"
    ):
        resolved_company = subtitle

    has_percentages = any(m.get("percentage") is not None for m in metrics)
    explicit_badge = str(payload.get("badge") or "").strip()
    if explicit_badge:
        badge_label = explicit_badge
    elif resolved_company:
        badge_label = f"{resolved_company.upper()}  •  {'PRUEBA' if is_test else 'ALERTA OPERATIVA'}"
    elif has_percentages and theme.get("badge_label"):
        badge_label = str(theme.get("badge_label"))
    else:
        badge_label = "ALERTA OPERATIVA"

    explicit_footer = str(payload.get("footer") or "").strip()
    if explicit_footer:
        footer_label = explicit_footer
    elif resolved_company:
        footer_label = f"{resolved_company} • Aviso automático para el equipo"
    else:
        footer_label = "Aviso automático • Uso interno del equipo"

    return {
        "title": title,
        "subtitle": subtitle,
        "company_name": resolved_company,
        "date": date_val,
        "badge_label": badge_label,
        "footer": footer_label,
        "is_test": bool(is_test),
        "kpis": kpis_block,
        "comparison": comparison_block,
        "chart": chart_block,
        "metrics": metrics
    }


# --- 3. Renderizador de Texto / Caption para WhatsApp ---

def render_report_text(
    structure: Dict[str, Any],
    data: Optional[Dict[str, Any]] = None,
    text_template: Optional[str] = None,
    custom_text: Optional[str] = None
) -> str:
    """Genera el texto formateado con negritas y emojis para WhatsApp."""
    context = {**(data or {}), **structure, "Fecha": structure["date"], "fecha": structure["date"]}

    if custom_text and custom_text.strip():
        try:
            return Template(custom_text).render(**context).strip()
        except Exception:
            return custom_text.strip()

    if text_template and text_template.strip():
        try:
            return Template(text_template).render(**context).strip()
        except Exception:
            pass

    # Formato ejecutivo predeterminado
    lines = [
        f"📊 *{structure['title']}*",
        f"📅 *Fecha:* {structure['date']}",
        ""
    ]
    for kpi in structure.get("kpis", []):
        delta_txt = f" ({kpi['delta']})" if kpi.get("delta") else ""
        lines.append(f"▪️ *{kpi['label']}:* {kpi['value']}{delta_txt}")
    if structure.get("kpis"):
        lines.append("")

    comp = structure.get("comparison")
    if comp:
        sign = "+" if comp["pct_diff"] >= 0 else ""
        lines.append(f"📈 *{comp['title']}:* {comp['current']['label']} ({comp['current']['display']}) vs {comp['previous']['label']} ({comp['previous']['display']}) [{sign}{comp['pct_diff']:.1f}%]")
        lines.append("")

    chart = structure.get("chart")
    if chart:
        if chart.get("title"):
            lines.append(f"📉 *{chart['title']}*")
        for ci in chart.get("items", []):
            lines.append(f"• *{ci['label']}:* {ci['display']}")
        lines.append("")

    seen_text_labels = {
        str(k.get("label") or "").strip().lower()
        for k in structure.get("kpis", [])
    } | {"fecha", "date"}
    for m in structure.get("metrics", []):
        m_lbl = str(m.get("label") or "").strip().lower()
        if m_lbl and m_lbl in seen_text_labels:
            continue
        if m_lbl:
            seen_text_labels.add(m_lbl)
        lines.append(f"{m['icon']} *{m['label']}:* {m['value']}")
    lines.append("")
    lines.append(f"_{structure['footer']}_")
    return "\n".join(lines)


# --- 4. Motor Gráfico de Alta Definición (HTML/JSON ➔ PNG en < 25ms) ---

def _load_font(size: int, bold: bool = False) -> ImageFont.FreeTypeFont | ImageFont.ImageFont:
    """Carga tipografía nítida del sistema (Windows / Linux Debian Docker) con fallback seguro."""
    candidates = (
        [
            "C:/Windows/Fonts/segoeuib.ttf",
            "C:/Windows/Fonts/arialbd.ttf",
            "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf",
            "/usr/share/fonts/truetype/liberation/LiberationSans-Bold.ttf",
        ]
        if bold
        else [
            "C:/Windows/Fonts/segoeui.ttf",
            "C:/Windows/Fonts/arial.ttf",
            "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf",
            "/usr/share/fonts/truetype/liberation/LiberationSans-Regular.ttf",
        ]
    )
    for path in candidates:
        if os.path.exists(path):
            try:
                return ImageFont.truetype(path, size=size)
            except Exception:
                continue
    try:
        return ImageFont.load_default(size=size)
    except TypeError:
        return ImageFont.load_default()


def render_report_image_png(structure: Dict[str, Any]) -> Tuple[bytes, int]:
    """
    Genera una tarjeta infográfica corporativa en formato PNG de alta resolución (900px de ancho)
    optimizada para lectura directa en grupos de WhatsApp móvil y escritorio:
    - Sin emojis rotos (tofu boxes), usando acentos vectoriales limpios.
    - Badge y píldora de fecha auto-ajustables (sin cortes).
    - Omite URLs no clickeables dentro de la imagen y muestra una nota sutil apuntando al texto adjunto.
    - Diseño limpio en 2 columnas sin texto truncado ni etiquetas repetitivas.
    Retorna (png_bytes, render_time_ms).
    """
    t0 = time.perf_counter()

    all_metrics = structure.get("metrics") or []
    url_labels: List[str] = []
    visible_metrics: List[Dict[str, Any]] = []
    for item in all_metrics:
        val_str = str(item.get("value", "")).strip()
        lbl_str = str(item.get("label", "")).strip()
        if _is_url_value(val_str):
            if lbl_str:
                url_labels.append(_clean_pil_text(lbl_str))
        else:
            visible_metrics.append(item)

    width = 900
    padding_x = 46
    card_inner_w = width - (padding_x * 2)

    font_badge = _load_font(13, bold=True)
    font_title = _load_font(29, bold=True)
    font_sub = _load_font(17, bold=False)
    font_date = _load_font(15, bold=True)
    font_label = _load_font(17, bold=False)
    font_kpi_label = _load_font(19, bold=True)
    font_value = _load_font(20, bold=True)
    font_kpi_value = _load_font(22, bold=True)
    font_note = _load_font(14, bold=False)
    font_footer = _load_font(14, bold=False)

    # Medir dinámicamente título y filas con un lienzo temporal
    tmp_img = Image.new("RGB", (width, 100), (9, 14, 26))
    tmp_draw = ImageDraw.Draw(tmp_img)

    title_clean = _clean_pil_text(structure.get("title", "Notificación Operativa"))
    sub_clean = _clean_pil_text(structure.get("subtitle", ""))
    company_clean = _clean_pil_text(structure.get("company_name", ""))
    badge_clean = _clean_pil_text(structure.get("badge_label", "ALERTA OPERATIVA")).upper()
    date_clean = _clean_pil_text(structure.get("date", datetime.now().strftime("%d/%m/%Y %H:%M")))
    footer_clean = _clean_pil_text(structure.get("footer", "Aviso automático para el equipo"))

    # Evitar duplicar subtítulo si ya está claramente en el badge y es idéntico a company_name
    show_sub = bool(sub_clean) and (sub_clean.lower() != title_clean.lower())

    title_lines = _wrap_pil_text(tmp_draw, title_clean, font_title, card_inner_w, max_lines=2)
    title_block_h = len(title_lines) * 38
    sub_block_h = 28 if show_sub else 0
    header_h = 104 + title_block_h + sub_block_h + 18

    # Preparar layout de cada fila (KPI con % vs Dato clave-valor limpio)
    row_gap = 12
    prepared_rows: List[Dict[str, Any]] = []
    label_col_w = 225
    value_col_w = card_inner_w - label_col_w - 64

    for idx, item in enumerate(visible_metrics):
        lbl = _clean_pil_text(str(item.get("label", "Dato")))
        val = _clean_pil_text(str(item.get("value", "")))
        pct = item.get("percentage")
        status = item.get("status", "info")

        if pct is not None:
            prepared_rows.append({
                "kind": "kpi",
                "label": lbl,
                "value": val,
                "percentage": pct,
                "status": status,
                "height": 88,
            })
        else:
            val_lines = _wrap_pil_text(tmp_draw, val, font_value, value_col_w, max_lines=2)
            row_h = 62 if len(val_lines) == 1 else 86
            prepared_rows.append({
                "kind": "kv",
                "label": lbl,
                "value_lines": val_lines,
                "status": status,
                "accent_primary": idx < 2,
                "height": row_h,
            })

    if not prepared_rows and not structure.get("kpis") and not structure.get("comparison") and not structure.get("chart"):
        prepared_rows.append({
            "kind": "kv",
            "label": "Estado",
            "value_lines": ["Notificación registrada"],
            "status": "ok",
            "accent_primary": True,
            "height": 62,
        })

    # Alturas dinámicas de bloques gráficos universales (kpis, comparison, chart)
    kpis_list = structure.get("kpis") or []
    comp_block = structure.get("comparison")
    chart_block = structure.get("chart")

    block_gap = 16
    kpis_h = 104 if kpis_list else 0
    comp_h = 168 if comp_block else 0
    chart_h = 0
    if chart_block:
        c_items = chart_block.get("items") or []
        if chart_block.get("type") == "donut":
            chart_h = max(250, 74 + len(c_items) * 34 + 24)
        else:
            chart_h = 70 + len(c_items) * 50 + 18

    extra_blocks_h = 0
    if kpis_h:
        extra_blocks_h += kpis_h + block_gap
    if comp_h:
        extra_blocks_h += comp_h + block_gap
    if chart_h:
        extra_blocks_h += chart_h + block_gap

    links_banner_h = 52 if url_labels else 0
    rows_total_h = (sum(r["height"] for r in prepared_rows) + max(0, len(prepared_rows) - 1) * row_gap) if prepared_rows else 0
    body_pad_top = 18
    body_pad_bottom = 22
    footer_h = 74
    height = (
        header_h
        + body_pad_top
        + extra_blocks_h
        + rows_total_h
        + (16 + links_banner_h if links_banner_h else 0)
        + body_pad_bottom
        + footer_h
    )

    # Paleta Moderna Dark Slate & Emerald/Sky
    bg_dark = (8, 13, 24)
    card_bg = (15, 23, 42)
    card_border = (39, 55, 84)
    row_bg = (22, 32, 54)
    row_border = (43, 60, 92)
    text_white = (248, 250, 252)
    text_soft = (203, 213, 225)
    text_muted = (148, 163, 184)
    accent_emerald = (16, 185, 129)
    accent_sky = (56, 189, 248)
    accent_amber = (245, 158, 11)
    accent_rose = (244, 63, 94)
    top_accent = accent_amber if structure.get("is_test") else accent_emerald

    img = Image.new("RGB", (width, height), bg_dark)
    draw = ImageDraw.Draw(img)

    # Marco exterior de tarjeta
    draw.rounded_rectangle(
        [16, 16, width - 16, height - 16],
        radius=26,
        fill=card_bg,
        outline=card_border,
        width=2
    )

    # Franja superior de acento limpia
    draw.rounded_rectangle(
        [18, 18, width - 18, 27],
        radius=6,
        fill=top_accent
    )

    # Píldora de Fecha a la derecha (ancho dinámico -> jamás se corta)
    date_label = date_clean
    date_text_w = draw.textlength(date_label, font=font_date)
    date_box_w = int(date_text_w) + 34
    date_x1 = width - padding_x - date_box_w
    draw.rounded_rectangle(
        [date_x1, 46, width - padding_x, 80],
        radius=10,
        fill=(24, 37, 63),
        outline=(56, 78, 114),
        width=1
    )
    draw.text((date_x1 + 17, 54), date_label, fill=text_soft, font=font_date)

    # Badge superior izquierdo con punto indicador vectorial (ancho dinámico sin chocar con fecha)
    max_badge_w = max(180, date_x1 - padding_x - 20)
    badge_lines = _wrap_pil_text(draw, badge_clean, font_badge, max_badge_w - 42, max_lines=1)
    badge_disp = badge_lines[0]
    badge_w = min(max_badge_w, int(draw.textlength(badge_disp, font=font_badge)) + 42)
    badge_fill = (54, 38, 14) if structure.get("is_test") else (12, 46, 42)
    draw.rounded_rectangle(
        [padding_x, 47, padding_x + badge_w, 79],
        radius=10,
        fill=badge_fill,
        outline=top_accent,
        width=1
    )
    draw.ellipse([padding_x + 13, 59, padding_x + 21, 67], fill=top_accent)
    draw.text((padding_x + 29, 55), badge_disp, fill=top_accent, font=font_badge)

    # Título (1 o 2 líneas) y subtítulo
    ty = 98
    for tline in title_lines:
        draw.text((padding_x, ty), tline, fill=text_white, font=font_title)
        ty += 38
    if show_sub:
        sub_disp = _wrap_pil_text(draw, sub_clean, font_sub, card_inner_w, max_lines=1)[0]
        draw.text((padding_x, ty + 2), sub_disp, fill=text_muted, font=font_sub)

    # Línea divisoria del header
    draw.line([(padding_x, header_h - 4), (width - padding_x, header_h - 4)], fill=card_border, width=1)

    # Dibujar bloques universales y filas
    curr_y = header_h + body_pad_top

    chart_palette = [
        (16, 185, 129),   # Emerald
        (56, 189, 248),   # Sky
        (245, 158, 11),   # Amber
        (168, 85, 247),   # Purple
        (244, 63, 94),    # Rose
        (45, 212, 191),   # Teal
        (99, 102, 241),   # Indigo
        (251, 146, 60),   # Orange
    ]

    # A) Bloque KPIs (tarjetas resumen horizontales)
    if kpis_list:
        n_kpis = len(kpis_list)
        kpi_gap = 12
        kpi_w = (card_inner_w - kpi_gap * (n_kpis - 1)) / n_kpis
        font_kpi_card_lbl = _load_font(14, bold=False)
        font_kpi_card_val = _load_font(26 if n_kpis <= 3 else 22, bold=True)
        font_kpi_delta = _load_font(12, bold=True)

        for ki, kpi in enumerate(kpis_list):
            kx1 = int(padding_x + ki * (kpi_w + kpi_gap))
            kx2 = int(kx1 + kpi_w)
            k_status = kpi.get("status", "info")
            k_color = accent_emerald if k_status == "ok" else (accent_amber if k_status == "warn" else (accent_rose if k_status == "alert" else accent_sky))

            draw.rounded_rectangle([kx1, curr_y, kx2, curr_y + kpis_h], radius=14, fill=row_bg, outline=row_border, width=1)
            draw.rounded_rectangle([kx1 + 14, curr_y, kx2 - 14, curr_y + 4], radius=2, fill=k_color)

            klbl_disp = _wrap_pil_text(draw, kpi["label"], font_kpi_card_lbl, kpi_w - 28, max_lines=1)[0]
            kval_disp = _wrap_pil_text(draw, kpi["value"], font_kpi_card_val, kpi_w - 28, max_lines=1)[0]
            draw.text((kx1 + 16, curr_y + 18), klbl_disp, fill=text_muted, font=font_kpi_card_lbl)
            draw.text((kx1 + 16, curr_y + 44), kval_disp, fill=text_white, font=font_kpi_card_val)

            if kpi.get("delta"):
                d_txt = _clean_pil_text(kpi["delta"])
                d_w = int(draw.textlength(d_txt, font=font_kpi_delta)) + 16
                is_neg = d_txt.startswith("-")
                d_col = accent_rose if is_neg else accent_emerald
                d_bg = (68, 21, 36) if is_neg else (14, 52, 43)
                draw.rounded_rectangle([kx2 - 14 - d_w, curr_y + 14, kx2 - 14, curr_y + 34], radius=8, fill=d_bg, outline=d_col, width=1)
                draw.text((kx2 - 14 - d_w + 8, curr_y + 17), d_txt, fill=d_col, font=font_kpi_delta)

        curr_y += kpis_h + block_gap

    # B) Bloque Comparison (periodo actual vs anterior con variación automática)
    if comp_block:
        draw.rounded_rectangle([padding_x, curr_y, width - padding_x, curr_y + comp_h], radius=16, fill=row_bg, outline=row_border, width=1)
        ctitle = _wrap_pil_text(draw, comp_block["title"], font_kpi_label, card_inner_w - 180, max_lines=1)[0]
        draw.text((padding_x + 22, curr_y + 18), ctitle, fill=text_white, font=font_kpi_label)

        pct_diff = comp_block["pct_diff"]
        diff_sign = "+" if pct_diff >= 0 else ""
        diff_txt = f"{diff_sign}{pct_diff:.1f}%"
        diff_col = accent_emerald if pct_diff >= 0 else accent_rose
        diff_bg = (14, 52, 43) if pct_diff >= 0 else (68, 21, 36)
        diff_w = int(draw.textlength(diff_txt, font=font_date)) + 26
        draw.rounded_rectangle([width - padding_x - 22 - diff_w, curr_y + 15, width - padding_x - 22, curr_y + 45], radius=10, fill=diff_bg, outline=diff_col, width=1)
        draw.text((width - padding_x - 22 - diff_w + 13, curr_y + 21), diff_txt, fill=diff_col, font=font_date)

        max_c = max(comp_block["current"]["num"], comp_block["previous"]["num"], 1.0)
        bar_area_x1 = padding_x + 210
        bar_area_x2 = width - padding_x - 145
        for idx_c, (key_c, col_c) in enumerate([("current", accent_emerald), ("previous", accent_sky)]):
            cy = curr_y + 66 + idx_c * 46
            c_obj = comp_block[key_c]
            clbl = _wrap_pil_text(draw, c_obj["label"], font_label, 180, max_lines=1)[0]
            draw.text((padding_x + 22, cy + 4), clbl, fill=text_soft if idx_c == 0 else text_muted, font=font_label)
            draw.rounded_rectangle([bar_area_x1, cy + 6, bar_area_x2, cy + 24], radius=7, fill=(11, 18, 32))
            fw = int((bar_area_x2 - bar_area_x1) * max(0.0, min(1.0, c_obj["num"] / max_c)))
            if fw > 8:
                draw.rounded_rectangle([bar_area_x1, cy + 6, bar_area_x1 + fw, cy + 24], radius=7, fill=col_c)
            cval = _wrap_pil_text(draw, c_obj["display"], font_value, 125, max_lines=1)[0]
            vw = draw.textlength(cval, font=font_value)
            draw.text((width - padding_x - 22 - vw, cy + 2), cval, fill=text_white if idx_c == 0 else text_soft, font=font_value)

        curr_y += comp_h + block_gap

    # C) Bloque Chart (Bar Chart o Donut Chart con supersampling anti-aliased)
    if chart_block:
        draw.rounded_rectangle([padding_x, curr_y, width - padding_x, curr_y + chart_h], radius=16, fill=row_bg, outline=row_border, width=1)
        ch_title = _clean_pil_text(chart_block.get("title") or ("Distribución" if chart_block["type"] == "donut" else "Comparativa"))
        draw.text((padding_x + 22, curr_y + 18), ch_title, fill=text_white, font=font_kpi_label)
        c_items = chart_block["items"]

        if chart_block["type"] == "donut":
            total_val = sum(ci["num"] for ci in c_items) or 1.0
            # Renderizar donut a 3x resolución para bordes suaves anti-aliased
            d_size = 166
            ss = 3
            donut_img = Image.new("RGBA", (d_size * ss, d_size * ss), (0, 0, 0, 0))
            d_draw = ImageDraw.Draw(donut_img)
            bbox = [8 * ss, 8 * ss, (d_size - 8) * ss, (d_size - 8) * ss]
            start_deg = -90.0
            for idx_d, ci in enumerate(c_items):
                sweep = (ci["num"] / total_val) * 360.0
                if sweep <= 0.2:
                    continue
                col_d = chart_palette[idx_d % len(chart_palette)]
                d_draw.pieslice(bbox, start=start_deg, end=start_deg + sweep, fill=col_d + (255,), outline=row_bg + (255,), width=3 * ss)
                start_deg += sweep
            # Agujero central del donut
            hole_pad = 44 * ss
            d_draw.ellipse([hole_pad, hole_pad, d_size * ss - hole_pad, d_size * ss - hole_pad], fill=row_bg + (255,))
            donut_small = donut_img.resize((d_size, d_size), Image.Resampling.LANCZOS)
            donut_x = padding_x + 28
            donut_y = curr_y + 62
            img.paste(donut_small, (donut_x, donut_y), donut_small)

            # Leyenda a la derecha
            leg_x = donut_x + d_size + 32
            leg_y = curr_y + 62
            leg_w = width - padding_x - 24 - leg_x
            for idx_d, ci in enumerate(c_items):
                col_d = chart_palette[idx_d % len(chart_palette)]
                pct_share = (ci["num"] / total_val) * 100.0
                draw.rounded_rectangle([leg_x, leg_y + 5, leg_x + 14, leg_y + 19], radius=4, fill=col_d)
                lbl_d = _wrap_pil_text(draw, ci["label"], font_label, leg_w - 170, max_lines=1)[0]
                draw.text((leg_x + 24, leg_y + 2), lbl_d, fill=text_soft, font=font_label)
                right_txt = f"{ci['display']} ({pct_share:.0f}%)"
                rw = draw.textlength(right_txt, font=font_date)
                draw.text((width - padding_x - 24 - rw, leg_y + 3), right_txt, fill=text_white, font=font_date)
                leg_y += 34
        else:
            # Bar chart horizontal nítido
            max_b = max((ci["num"] for ci in c_items), default=1.0) or 1.0
            bar_x1 = padding_x + 215
            bar_x2 = width - padding_x - 165
            by = curr_y + 62
            for idx_b, ci in enumerate(c_items):
                col_b = chart_palette[idx_b % len(chart_palette)]
                lbl_b = _wrap_pil_text(draw, ci["label"], font_label, 185, max_lines=1)[0]
                draw.text((padding_x + 22, by + 4), lbl_b, fill=text_soft, font=font_label)
                draw.rounded_rectangle([bar_x1, by + 6, bar_x2, by + 26], radius=7, fill=(11, 18, 32))
                fw = int((bar_x2 - bar_x1) * max(0.0, min(1.0, ci["num"] / max_b)))
                if fw > 8:
                    draw.rounded_rectangle([bar_x1, by + 6, bar_x1 + fw, by + 26], radius=7, fill=col_b)
                disp_b = _wrap_pil_text(draw, ci["display"], font_date, 140, max_lines=1)[0]
                dw = draw.textlength(disp_b, font=font_date)
                draw.text((width - padding_x - 22 - dw, by + 5), disp_b, fill=text_white, font=font_date)
                by += 50

        curr_y += chart_h + block_gap

    for row in prepared_rows:
        rh = row["height"]
        status = row["status"]

        if status == "ok":
            status_color = accent_emerald
            pill_bg = (14, 52, 43)
        elif status == "warn":
            status_color = accent_amber
            pill_bg = (62, 43, 15)
        elif status == "alert":
            status_color = accent_rose
            pill_bg = (68, 21, 36)
        else:
            status_color = accent_emerald if row.get("accent_primary") else accent_sky
            pill_bg = (17, 45, 72)

        # Contenedor de fila
        draw.rounded_rectangle(
            [padding_x, curr_y, width - padding_x, curr_y + rh],
            radius=14,
            fill=row_bg,
            outline=row_border,
            width=1
        )

        # Barra de acento vertical izquierda
        draw.rounded_rectangle(
            [padding_x, curr_y + 12, padding_x + 6, curr_y + rh - 12],
            radius=3,
            fill=status_color
        )

        if row["kind"] == "kpi":
            lbl_disp = _wrap_pil_text(draw, row["label"], font_kpi_label, card_inner_w - 220, max_lines=1)[0]
            draw.text((padding_x + 24, curr_y + 16), lbl_disp, fill=text_white, font=font_kpi_label)

            # Barra de progreso
            val_disp = row["value"]
            val_w = max(110, int(draw.textlength(val_disp, font=font_kpi_value)) + 36)
            val_x1 = width - padding_x - val_w - 16
            bar_x1 = padding_x + 24
            bar_x2 = val_x1 - 22
            bar_y1 = curr_y + 54
            bar_y2 = curr_y + 66
            draw.rounded_rectangle([bar_x1, bar_y1, bar_x2, bar_y2], radius=6, fill=(11, 18, 32))
            clamped = max(0.0, min(100.0, float(row["percentage"])))
            fill_w = int((bar_x2 - bar_x1) * (clamped / 100.0))
            if fill_w > 8:
                draw.rounded_rectangle([bar_x1, bar_y1, bar_x1 + fill_w, bar_y2], radius=6, fill=status_color)

            # Píldora auto-ajustada del porcentaje
            draw.rounded_rectangle(
                [val_x1, curr_y + 18, width - padding_x - 16, curr_y + rh - 18],
                radius=12,
                fill=pill_bg,
                outline=status_color,
                width=1
            )
            tx = val_x1 + (val_w - draw.textlength(val_disp, font=font_kpi_value)) / 2
            draw.text((tx, curr_y + 30), val_disp, fill=status_color, font=font_kpi_value)
        else:
            # Fila limpia 2 columnas (Label a la izquierda, Valor completo alineado a la derecha)
            lbl_disp = _wrap_pil_text(draw, row["label"], font_label, label_col_w - 10, max_lines=1)[0]
            vlines = row["value_lines"]
            val_color = text_white if row.get("accent_primary") else (186, 230, 253)

            if len(vlines) == 1:
                draw.text((padding_x + 24, curr_y + 20), lbl_disp, fill=text_muted, font=font_label)
                vw = draw.textlength(vlines[0], font=font_value)
                draw.text((width - padding_x - 24 - vw, curr_y + 18), vlines[0], fill=val_color, font=font_value)
            else:
                draw.text((padding_x + 24, curr_y + 18), lbl_disp, fill=text_muted, font=font_label)
                vy = curr_y + 16
                for vl in vlines:
                    vw = draw.textlength(vl, font=font_value)
                    draw.text((width - padding_x - 24 - vw, vy), vl, fill=val_color, font=font_value)
                    vy += 28

        curr_y += rh + row_gap

    # Banner sutil indicando los enlaces clickeables en el mensaje de WhatsApp
    if url_labels:
        curr_y += 4
        links_joined = " y ".join(url_labels[:3])
        note_text = f"Enlaces directos ({links_joined}) disponibles en el mensaje adjunto"
        note_disp = _wrap_pil_text(draw, note_text, font_note, card_inner_w - 44, max_lines=1)[0]
        draw.rounded_rectangle(
            [padding_x, curr_y, width - padding_x, curr_y + links_banner_h],
            radius=12,
            fill=(15, 35, 58),
            outline=(37, 78, 118),
            width=1
        )
        draw.ellipse([padding_x + 16, curr_y + 21, padding_x + 26, curr_y + 31], fill=accent_sky)
        draw.text((padding_x + 36, curr_y + 17), note_disp, fill=(186, 230, 253), font=font_note)

    # Footer limpio con punto vectorial y hora alineada a la derecha sin cortarse
    footer_y = height - footer_h + 14
    draw.line([(padding_x, footer_y - 12), (width - padding_x, footer_y - 12)], fill=card_border, width=1)
    timestamp_str = datetime.now().strftime("%d/%m/%Y %H:%M")
    ts_label = f"Emitido: {timestamp_str}"
    ts_w = draw.textlength(ts_label, font=font_footer)
    max_footer_w = max(200, card_inner_w - ts_w - 36)
    footer_disp = _wrap_pil_text(draw, footer_clean, font_footer, max_footer_w, max_lines=1)[0]

    draw.ellipse([padding_x, footer_y + 11, padding_x + 8, footer_y + 19], fill=top_accent)
    draw.text((padding_x + 16, footer_y + 6), footer_disp, fill=text_muted, font=font_footer)
    draw.text((width - padding_x - ts_w, footer_y + 6), ts_label, fill=text_muted, font=font_footer)

    buf = io.BytesIO()
    img.save(buf, format="PNG", optimize=True)
    elapsed_ms = max(1, int((time.perf_counter() - t0) * 1000))
    return buf.getvalue(), elapsed_ms


# --- 5. Servicio de Envío de Invitación con QR por Correo (SMTP) ---

def send_group_invite_email(
    recipients: List[str],
    group_subject: str,
    group_description: str,
    invite_url: str,
    smtp_host: str = "",
    smtp_port: int = 587,
    smtp_user: str = "",
    smtp_pass: str = ""
) -> Dict[str, Any]:
    """
    Envía por correo electrónico el enlace oficial y el código QR incrustado (CID)
    para que los destinatarios se unan voluntariamente al grupo de difusión.
    """
    clean_emails = [e.strip() for e in (recipients or []) if e and "@" in e]
    if not clean_emails:
        return {"success": False, "error": "No se proporcionaron correos electrónicos válidos."}

    qr_bytes = generate_group_qr_bytes(invite_url or "https://chat.whatsapp.com/")
    qr_b64 = base64.b64encode(qr_bytes).decode("utf-8")

    html_body = f"""
    <!DOCTYPE html>
    <html>
    <body style="margin:0;padding:24px;background-color:#0f172a;font-family:'Segoe UI',Arial,sans-serif;color:#f8fafc;">
      <div style="max-width:560px;margin:0 auto;background-color:#1e293b;border:1px solid #334155;border-radius:16px;padding:32px;">
        <div style="display:inline-block;background-color:#064e3b;color:#34d399;padding:4px 12px;border-radius:999px;font-size:11px;font-weight:bold;letter-spacing:1px;">
          CANAL OFICIAL DE DIFUSIÓN CORPORATIVA
        </div>
        <h2 style="margin:16px 0 8px 0;color:#ffffff;font-size:22px;">{group_subject}</h2>
        <p style="margin:0 0 20px 0;color:#94a3b8;font-size:14px;line-height:1.5;">
          {group_description or 'Has sido invitado al canal automatizado de reportes y métricas en WhatsApp. Este grupo opera en modo silencioso (solo el bot oficial publica reportes).'}
        </p>

        <div style="background-color:#0f172a;border:1px solid #334155;border-radius:12px;padding:24px;text-align:center;margin-bottom:24px;">
          <p style="margin:0 0 12px 0;color:#cbd5e1;font-size:13px;font-weight:600;">
            Escanea el código QR con la cámara de tu celular:
          </p>
          <img src="cid:group_qr_code" alt="QR WhatsApp Group" style="width:200px;height:200px;border-radius:12px;border:4px solid #ffffff;background:#ffffff;" />
          <div style="margin-top:20px;">
            <a href="{invite_url}" target="_blank"
               style="display:inline-block;background-color:#10b981;color:#022c22;font-weight:bold;text-decoration:none;padding:12px 24px;border-radius:10px;font-size:14px;">
              Unirme al Grupo de WhatsApp
            </a>
          </div>
          <p style="margin:14px 0 0 0;color:#64748b;font-size:11px;word-break:break-all;">
            Enlace directo: {invite_url}
          </p>
        </div>

        <p style="margin:0;color:#64748b;font-size:11px;text-align:center;">
          🔒 Canal protegido en Modo Anuncio • Solo el Bot Administrador envía reportes.
        </p>
      </div>
    </body>
    </html>
    """

    if not smtp_host or not smtp_user or not smtp_pass:
        return {
            "success": True,
            "simulated": True,
            "recipients": clean_emails,
            "invite_url": invite_url,
            "qr_base64": f"data:image/png;base64,{qr_b64}",
            "message": "Modo Simulación (SMTP no configurado en .env). El QR y plantilla de correo fueron generados con éxito."
        }

    try:
        msg = MIMEMultipart("related")
        msg["Subject"] = f"Invitación a Canal de Reportes WhatsApp: {group_subject}"
        msg["From"] = smtp_user
        msg["To"] = ", ".join(clean_emails)

        alt = MIMEMultipart("alternative")
        msg.attach(alt)
        alt.attach(MIMEText(f"Únete al grupo de reportes '{group_subject}' en WhatsApp: {invite_url}", "plain", "utf-8"))
        alt.attach(MIMEText(html_body, "html", "utf-8"))

        img_part = MIMEImage(qr_bytes, _subtype="png")
        img_part.add_header("Content-ID", "<group_qr_code>")
        img_part.add_header("Content-Disposition", "inline", filename="invitacion_qr.png")
        msg.attach(img_part)

        with smtplib.SMTP(smtp_host, int(smtp_port or 587), timeout=15) as server:
            server.starttls()
            server.login(smtp_user, smtp_pass)
            server.sendmail(smtp_user, clean_emails, msg.as_string())

        return {
            "success": True,
            "simulated": False,
            "recipients": clean_emails,
            "invite_url": invite_url,
            "qr_base64": f"data:image/png;base64,{qr_b64}",
            "message": f"Invitación con código QR enviada por correo a {len(clean_emails)} destinatario(s)."
        }
    except Exception as e:
        return {
            "success": False,
            "error": f"Error SMTP al enviar invitación: {str(e)}",
            "qr_base64": f"data:image/png;base64,{qr_b64}",
            "invite_url": invite_url
        }
