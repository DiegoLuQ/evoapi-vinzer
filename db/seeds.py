"""
Datos iniciales, catálogos estáticos y funciones de siembra (seeds) de la base de datos.
"""
import os
import json
from datetime import datetime
from typing import List, Dict, Any, Optional

from env_required import require_env
from db.connection import get_db, now_santiago_iso, sanitize_phone

def seed_default_categories_and_stages():
    """Semilla inicial para la categoría Crematorio (y Colegio de respaldo) con sus etapas dinámicas y código STOPNOT."""
    conn = get_db()
    cursor = conn.cursor()
    now_str = datetime.now().strftime("%Y-%m-%d %H:%M:%S")

    # 1. Categoría Principal: Crematorio de Mascotas
    cursor.execute("SELECT category_key FROM category_configs WHERE category_key = ?", ("crematorio",))
    if not cursor.fetchone():
        cursor.execute("""
            INSERT INTO category_configs (
                category_key, display_name, tenant_name, opt_out_keyword,
                opt_out_footer_template, opt_out_confirmation_text,
                enable_opt_out_footer, enable_auto_reactions, enable_spintax,
                quiet_hours_start, quiet_hours_end, updated_at
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
        """, (
            "crematorio",
            "Crematorio de Mascotas (Vinzer)",
            "Crematorio Vinzer Pet",
            "STOPNOT",
            "_Si no quieres recibir más notificaciones escribe solamente '{opt_out_keyword}'_",
            "Hemos detenido las notificaciones automáticas para este servicio. Si necesitas comunicarte con nosotros, puedes escribirnos o llamarnos directamente. Le enviamos un saludo respetuoso.",
            1, 0, 0,
            "08:30", "21:30", now_str
        ))

    # 2. Categoría Secundaria: Colegio / Institución
    cursor.execute("SELECT category_key FROM category_configs WHERE category_key = ?", ("colegio",))
    if not cursor.fetchone():
        cursor.execute("""
            INSERT INTO category_configs (
                category_key, display_name, tenant_name, opt_out_keyword,
                opt_out_footer_template, opt_out_confirmation_text,
                enable_opt_out_footer, enable_auto_reactions, enable_spintax,
                quiet_hours_start, quiet_hours_end, updated_at
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
        """, (
            "colegio",
            "Colegio / Institución Educativa",
            "Colegio San Agustín",
            "STOPCOL",
            "_Para dar de baja los avisos escolares automáticos escribe solamente '{opt_out_keyword}'_",
            "Has dado de baja las notificaciones automáticas escolares. Para reactivarlas contacta a inspectoría o secretaría.",
            1, 0, 0,
            "08:00", "19:00", now_str
        ))

    # 3. Etapas dinámicas iniciales para Crematorio (totalmente editables, agregables o eliminables)
    cursor.execute("SELECT COUNT(*) as total FROM workflow_stages WHERE category_key = ?", ("crematorio",))
    count_row = cursor.fetchone()
    total_crematorio = count_row["total"] if count_row else 0

    if total_crematorio == 0:
        default_crematorio_stages = [
            (
                "crematorio", 1, "step_reception",
                "Recepción e Ingreso",
                "Ingreso oficial de la mascota a nuestras instalaciones",
                "Estimado/a {cliente}, le informamos con respeto que {mascota} ha ingresado a las instalaciones de {tenant_name}. Durante todo el proceso estará bajo nuestro cuidado y acompañamiento.\nCódigo de seguimiento: {codigo}",
                0
            ),
            (
                "crematorio", 2, "step_preparation",
                "Preparación y Protocolo",
                "Acondicionamiento y preparación respetuosa en sala",
                "Estimado/a {cliente}, le comunicamos que hemos iniciado la etapa de preparación de {mascota} en {tenant_name}, cuidando cada detalle con el debido respeto.",
                0
            ),
            (
                "crematorio", 3, "step_cremation",
                "Proceso de Cremación",
                "Ingreso a cámara de cremación individual",
                "Estimado/a {cliente}, le informamos que {mascota} ha ingresado a su proceso de cremación en {tenant_name}, realizándose con total solemnidad y cuidado.",
                0
            ),
            (
                "crematorio", 4, "step_ash_urn",
                "Preparación de Ánfora",
                "Enfriamiento y depósito cuidadoso de cenizas en su ánfora",
                "Estimado/a {cliente}, el proceso de cremación de {mascota} ha finalizado en {tenant_name}. Actualmente estamos preparando cuidadosamente su ánfora y certificado.",
                0
            ),
            (
                "crematorio", 5, "order_finished",
                "Listo para Entrega / Retiro",
                "Servicio finalizado y disponible para entrega a la familia",
                "Estimado/a {cliente}, le informamos que {mascota} ya se encuentra en su ánfora y está disponible para entrega o retiro en {tenant_name}. Agradecemos profundamente su confianza.",
                1
            )
        ]
        for st in default_crematorio_stages:
            cursor.execute("""
                INSERT INTO workflow_stages (
                    category_key, stage_order, stage_code, stage_name,
                    stage_description, message_template, is_final, created_at
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?)
            """, (*st, now_str))

    # 4. Etapas dinámicas de ejemplo para Colegio
    cursor.execute("SELECT COUNT(*) as total FROM workflow_stages WHERE category_key = ?", ("colegio",))
    count_col = cursor.fetchone()
    if (count_col["total"] if count_col else 0) == 0:
        default_colegio_stages = [
            (
                "colegio", 1, "asistencia_alerta",
                "Alerta de Inasistencia",
                "Aviso inmediato de ausencia en primera hora",
                "Estimado/a apoderado/a {cliente}, le informamos desde {tenant_name} que el estudiante {mascota} no registra ingreso a clases el día de hoy ({fecha}).",
                0
            ),
            (
                "colegio", 2, "citacion_apoderado",
                "Citación de Apoderado",
                "Solicitud de reunión o entrevista con profesor jefe",
                "Estimado/a {cliente}, le invitamos a coordinar su asistencia a entrevista de apoderados respecto a {mascota} en {tenant_name}.",
                0
            ),
            (
                "colegio", 3, "retiro_autorizado",
                "Confirmación de Salida / Retiro",
                "Constancia de retiro del establecimiento",
                "Estimado/a {cliente}, confirmamos que {mascota} se ha retirado de {tenant_name} a las {hora}.",
                1
            )
        ]
        for st in default_colegio_stages:
            cursor.execute("""
                INSERT INTO workflow_stages (
                    category_key, stage_order, stage_code, stage_name,
                    stage_description, message_template, is_final, created_at
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?)
            """, (*st, now_str))

    conn.commit()
    conn.close()
    seed_default_tenants()

def get_default_vinzer_tenants_catalog() -> Dict[str, Dict[str, Any]]:
    """
    Catálogo de 3 Crematorios (Tenants) que comparten el mismo número de WhatsApp ('sandbox_wsp'),
    pero cada uno tiene su propio endpoint entregado por Vinzer, su propio nombre de empresa,
    su propio flujo operativo de fases y sus propios mensajes predeterminados.
    """
    return {
        "san_roque": {
            "tenant_code": "san_roque",
            "tenant_name": "Crematorio San Roque",
            "category_key": "crematorio",
            "instance_name": "sandbox_wsp",
            "vinzer_endpoint_url": "http://localhost:8001/v1/vinzer-endpoints/crematorios/san_roque/workflow",
            "opt_out_keyword": "STOPNOT",
            "opt_out_footer_template": "_Si no quieres recibir más notificaciones escribe solamente '{opt_out_keyword}'_",
            "enable_opt_out_footer": 1,
            "stages": [
                {
                    "stage_order": 1,
                    "stage_code": "fase_retiro",
                    "stage_name": "Fase de Retiro",
                    "stage_description": "Unidad móvil en traslado y retiro de la mascota",
                    "message_template": "Hola {cliente}, le comunico que [nombre mascota] se encuentra en la [fase]. Somos [nombre de empresa], siendo las [hora y fecha actual]. Código: {codigo}",
                    "is_final": 0
                },
                {
                    "stage_order": 2,
                    "stage_code": "fase_recepcion",
                    "stage_name": "Recepción en Instalaciones",
                    "stage_description": "Ingreso y registro oficial en planta San Roque",
                    "message_template": "Hola {cliente}, le informamos que [nombre mascota] ha sido recibido con total respeto en las instalaciones de [nombre de empresa], siendo las [hora y fecha actual].",
                    "is_final": 0
                },
                {
                    "stage_order": 3,
                    "stage_code": "fase_cremacion",
                    "stage_name": "Proceso de Cremación Individual",
                    "stage_description": "Ingreso a cámara de cremación individual",
                    "message_template": "Estimado/a {cliente}, le comunicamos que [nombre mascota] se encuentra en la etapa de [fase] en [nombre de empresa], siendo las [hora y fecha actual].",
                    "is_final": 0
                },
                {
                    "stage_order": 4,
                    "stage_code": "fase_entrega",
                    "stage_name": "Cenizas Listas para Entrega",
                    "stage_description": "Ánfora preparada y disponible para retiro o entrega",
                    "message_template": "Estimado/a {cliente}, le informamos que el proceso de [nombre mascota] ha concluido en [nombre de empresa] ([hora y fecha actual]). Sus cenizas ya están listas en su ánfora.",
                    "is_final": 1
                }
            ]
        },
        "huellas_eternas": {
            "tenant_code": "huellas_eternas",
            "tenant_name": "Huellas Eternas Pet",
            "category_key": "crematorio",
            "instance_name": "sandbox_wsp",
            "vinzer_endpoint_url": "http://localhost:8001/v1/vinzer-endpoints/crematorios/huellas_eternas/workflow",
            "opt_out_keyword": "STOPNOT",
            "opt_out_footer_template": "_Si no quieres recibir más notificaciones escribe solamente '{opt_out_keyword}'_",
            "enable_opt_out_footer": 1,
            "stages": [
                {
                    "stage_order": 1,
                    "stage_code": "retiro_clinica",
                    "stage_name": "Retiro en Clínica / Domicilio",
                    "stage_description": "Recepción por equipo de acompañamiento Huellas Eternas",
                    "message_template": "Hola {cliente}, le comunico que [nombre mascota] ya se encuentra con nuestro equipo en la [fase]. Somos [nombre de empresa], siendo las [hora y fecha actual].",
                    "is_final": 0
                },
                {
                    "stage_order": 2,
                    "stage_code": "sala_velatorio",
                    "stage_name": "Sala de Despedida / Velatorio",
                    "stage_description": "Preparación estética y sala de despedida familiar",
                    "message_template": "Estimada familia de [nombre mascota], les informamos desde [nombre de empresa] que hemos preparado la [fase], siendo las [hora y fecha actual].",
                    "is_final": 0
                },
                {
                    "stage_order": 3,
                    "stage_code": "ingreso_horno",
                    "stage_name": "Ingreso a Cámara de Cremación",
                    "stage_description": "Inicio de cremación biopet individual",
                    "message_template": "Hola {cliente}, le comunicamos con respeto que [nombre mascota] ha iniciado su [fase] en [nombre de empresa], siendo las [hora y fecha actual].",
                    "is_final": 0
                },
                {
                    "stage_order": 4,
                    "stage_code": "anfora_artesanal",
                    "stage_name": "Preparación de Ánfora & Relicario",
                    "stage_description": "Sellado de ánfora artesanal y certificado conmemorativo",
                    "message_template": "Hola {cliente}, [nombre mascota] se encuentra en la etapa de [fase] en [nombre de empresa], siendo las [hora y fecha actual].",
                    "is_final": 0
                },
                {
                    "stage_order": 5,
                    "stage_code": "despacho_ruta",
                    "stage_name": "En Ruta de Entrega a Domicilio",
                    "stage_description": "Envío personalizado hacia el domicilio del tutor",
                    "message_template": "Hola {cliente}, le informamos que las cenizas de [nombre mascota] van en [fase] por parte de [nombre de empresa], siendo las [hora y fecha actual].",
                    "is_final": 0
                },
                {
                    "stage_order": 6,
                    "stage_code": "entregado_familia",
                    "stage_name": "Homenaje Concluido y Entregado",
                    "stage_description": "Entrega completada a conformidad de la familia",
                    "message_template": "Estimado/a {cliente}, en [nombre de empresa] agradecemos habernos permitido acompañar a [nombre mascota] ([hora y fecha actual]).",
                    "is_final": 1
                }
            ]
        },
        "descanso_fiel": {
            "tenant_code": "descanso_fiel",
            "tenant_name": "Crematorio Descanso Fiel",
            "category_key": "crematorio",
            "instance_name": "sandbox_wsp",
            "vinzer_endpoint_url": "http://localhost:8001/v1/vinzer-endpoints/crematorios/descanso_fiel/workflow",
            "opt_out_keyword": "STOPNOT",
            "opt_out_footer_template": "_Si no quieres recibir más notificaciones escribe solamente '{opt_out_keyword}'_",
            "enable_opt_out_footer": 1,
            "stages": [
                {
                    "stage_order": 1,
                    "stage_code": "ingreso_planta",
                    "stage_name": "Ingreso a Crematorio",
                    "stage_description": "Recepción directa en Crematorio Descanso Fiel",
                    "message_template": "Hola {cliente}, le comunico que [nombre mascota] se encuentra en la etapa de [fase]. Somos [nombre de empresa], siendo las [hora y fecha actual].",
                    "is_final": 0
                },
                {
                    "stage_order": 2,
                    "stage_code": "en_proceso",
                    "stage_name": "Cremación en Curso",
                    "stage_description": "Proceso de cremación en desarrollo",
                    "message_template": "Hola {cliente}, le comunico que [nombre mascota] está en [fase] en [nombre de empresa], siendo las [hora y fecha actual].",
                    "is_final": 0
                },
                {
                    "stage_order": 3,
                    "stage_code": "listo_retiro",
                    "stage_name": "Listo para Retiro en Sucursal",
                    "stage_description": "Disponible en recepción para retiro por tutor",
                    "message_template": "Hola {cliente}, le comunico que [nombre mascota] ya se encuentra [fase] en [nombre de empresa], siendo las [hora y fecha actual].",
                    "is_final": 1
                }
            ]
        }
    }

def seed_default_tenants():
    """Inicializa los 3 crematorios (tenants) que comparten el mismo número pero tienen distinto flujo operativo."""
    catalog = get_default_vinzer_tenants_catalog()
    conn = get_db()
    cursor = conn.cursor()
    now_str = datetime.now().strftime("%Y-%m-%d %H:%M:%S")

    for t_code, t_data in catalog.items():
        cursor.execute("SELECT tenant_code FROM tenants WHERE tenant_code = ?", (t_code,))
        if not cursor.fetchone():
            cursor.execute("""
                INSERT INTO tenants (
                    tenant_code, tenant_name, category_key, instance_name,
                    vinzer_endpoint_url, opt_out_keyword, opt_out_footer_template,
                    enable_opt_out_footer, last_synced_at, created_at, updated_at
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """, (
                t_data["tenant_code"], t_data["tenant_name"], t_data["category_key"],
                t_data["instance_name"], t_data["vinzer_endpoint_url"],
                t_data["opt_out_keyword"], t_data["opt_out_footer_template"],
                t_data["enable_opt_out_footer"], now_str, now_str, now_str
            ))

        cursor.execute("SELECT COUNT(*) as total FROM workflow_stages WHERE tenant_code = ?", (t_code,))
        r = cursor.fetchone()
        if (r["total"] if r else 0) == 0:
            for st in t_data["stages"]:
                cursor.execute("""
                    INSERT INTO workflow_stages (
                        category_key, tenant_code, stage_order, stage_code,
                        stage_name, stage_description, message_template, is_final, created_at
                    ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
                """, (
                    t_data["category_key"], t_code, st["stage_order"], st["stage_code"],
                    st["stage_name"], st["stage_description"], st["message_template"],
                    st["is_final"], now_str
                ))

    conn.commit()
    conn.close()



# --- Gestión Multi-Plataforma B2B & API Keys Dinámicas en BD ---

def seed_default_api_clients():
    """Siembra la plataforma Vinzer SaaS por defecto desde el .env si no existe en BD y si no está deshabilitado."""
    if os.getenv("DISABLE_AUTO_SEED_CLIENTS", "false").lower() == "true":
        return
    import secrets
    conn = get_db()
    cursor = conn.cursor()
    now_str = now_santiago_iso()

    cursor.execute("SELECT client_code FROM api_clients WHERE client_code = ?", ("cli_vinzer",))
    row = cursor.fetchone()
    if not row:
        default_api_key = os.getenv("VINZER_API_KEY", "").strip()
        default_admin_key = os.getenv("VINZER_ADMIN_KEY", "").strip()
        default_webhook_url = os.getenv("VINZER_GLOBAL_WEBHOOK_URL", os.getenv("VINZER_WEBHOOK_URL", "http://localhost:8000/api/public/webhooks/evoapi")).strip()
        default_webhook_secret = os.getenv("VINZER_GLOBAL_WEBHOOK_SECRET", os.getenv("VINZER_WEBHOOK_SECRET", "")).strip()
        default_fallback = os.getenv("VINZER_GLOBAL_WEBHOOK_SECRET_FALLBACK", "").strip()
        default_channel = os.getenv("EVOLUTION_INSTANCE", "vinzer_pro_shared").strip()
        default_phone = os.getenv("BOT_PHONE", "").strip()

        if not (default_api_key and default_admin_key and default_webhook_secret):
            print("[DATABASE] Plataforma Vinzer no sembrada: faltan VINZER_API_KEY, VINZER_ADMIN_KEY o VINZER_WEBHOOK_SECRET.")
            conn.close()
            return

        cursor.execute("""
            INSERT INTO api_clients (
                client_code, name, category, api_key, admin_key,
                webhook_url, webhook_secret, webhook_secret_fallback,
                assigned_channel, assigned_number, status, created_at, updated_at
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, 'active', ?, ?)
        """, (
            "cli_vinzer",
            "Vinzer SaaS",
            "crematorios",
            default_api_key,
            default_admin_key,
            default_webhook_url,
            default_webhook_secret,
            default_fallback,
            default_channel,
            default_phone,
            now_str,
            now_str
        ))
        conn.commit()
    conn.close()



def seed_default_whitelist():
    """Siembra los números iniciales desde .env a la base de datos si la tabla está vacía."""
    conn = get_db()
    cursor = conn.cursor()
    try:
        cursor.execute("SELECT COUNT(*) as count FROM test_whitelist")
        row = cursor.fetchone()
        count = row["count"] if row else 0
        if count == 0:
            env_raw = os.getenv("TEST_RECIPIENT_WHITELIST", "").strip()
            now_str = now_santiago_iso()
            defaults = []
            if env_raw:
                for num in [p.strip() for p in env_raw.replace(",", " ").split() if p.strip()]:
                    clean = sanitize_phone(num)
                    if clean and clean not in [d[0] for d in defaults]:
                        defaults.append((clean, "Número Autorizado"))
            for p, lbl in defaults:
                try:
                    cursor.execute("""
                        INSERT INTO test_whitelist (phone, label, is_active, created_at)
                        VALUES (?, ?, 1, ?)
                    """, (p, lbl, now_str))
                except Exception:
                    pass
            conn.commit()
    except Exception as e:
        print("[WHITELIST SEED ERROR]", e)
    finally:
        conn.close()



def seed_default_admin_user():
    """Crea el usuario admin solo si no existe, con la contraseña inicial ADMIN_INITIAL_PASSWORD del .env.

    Nunca modifica un admin existente: la contraseña cambiada desde el panel se conserva.
    """
    conn = get_db()
    try:
        cursor = conn.cursor()
        cursor.execute("SELECT id FROM dashboard_users WHERE username = ?", ("admin",))
        if cursor.fetchone():
            return
        from db.admin import hash_password
        now_str = now_santiago_iso()
        cursor.execute("""
            INSERT INTO dashboard_users (username, password_hash, role, created_at, updated_at)
            VALUES (?, ?, 'admin', ?, ?)
        """, ("admin", hash_password(require_env("ADMIN_INITIAL_PASSWORD")), now_str, now_str))
        conn.commit()
        print("[DATABASE] Usuario admin creado con la contraseña inicial del .env.")
    finally:
        conn.close()


# --- Módulo Empresarial: Grupos de Difusión (Broadcast B2B) & Plantillas HTML/JSON ---

def seed_default_broadcast_templates():
    """Siembra plantillas predeterminadas de reportería empresarial (Asistencia, KPIs, Alertas)."""
    conn = get_db()
    cursor = conn.cursor()
    now_str = now_santiago_iso()

    defaults = [
        {
            "template_code": "asistencia_sedes",
            "name": "Reporte Diario de Asistencia por Sede",
            "category": "educacion_rrhh",
            "render_mode": "both",
            "text_template": (
                "📊 *{{ title | default('Reporte Diario de Asistencia') }}*\n"
                "📅 *Fecha:* {{ Fecha | default(fecha | default('Hoy')) }}\n\n"
                "{% for item in metrics %}"
                "{{ item.icon }} *{{ item.label }}:* {{ item.value }}\n"
                "{% endfor %}\n"
                "_Canal Oficial Automatizado • Solo Lectura_"
            ),
            "html_template": (
                "<div class='report-card'>"
                "<h1>{{ title | default('Reporte Diario de Asistencia') }}</h1>"
                "<p class='date'>Fecha: {{ Fecha | default(fecha) }}</p>"
                "<ul>{% for item in metrics %}<li><strong>{{ item.label }}:</strong> {{ item.value }}</li>{% endfor %}</ul>"
                "</div>"
            ),
            "theme_config_json": json.dumps({
                "accent_color": "#10b981",
                "badge_label": "CONTROL DE ASISTENCIA",
                "threshold_ok": 90.0,
                "threshold_warn": 80.0
            }),
            "sample_payload_json": json.dumps({
                "title": "Reporte de Asistencia Diaria",
                "subtitle": "Consolidado General de Sedes",
                "Fecha": "28/11/2026",
                "Asistencia Macaya": "92%",
                "Asistencia Diego Portales": "91.5%",
                "Asistencia Sede Central": "87.4%",
                "Promedio General": "90.3%"
            }, ensure_ascii=False)
        },
        {
            "template_code": "kpi_ejecutivo",
            "name": "Tablero Ejecutivo de KPIs & Operaciones",
            "category": "empresarial",
            "render_mode": "both",
            "text_template": (
                "📈 *{{ title | default('Resumen Ejecutivo de Operaciones') }}*\n"
                "📅 *Corte:* {{ Fecha | default(fecha | default('Actual')) }}\n\n"
                "{% for item in metrics %}"
                "{{ item.icon }} *{{ item.label }}:* {{ item.value }}\n"
                "{% endfor %}\n"
                "_Reporte emitido por EvoAPI Broadcast Engine_"
            ),
            "html_template": (
                "<div class='report-card'>"
                "<h1>{{ title | default('Resumen Ejecutivo de Operaciones') }}</h1>"
                "<ul>{% for item in metrics %}<li><strong>{{ item.label }}:</strong> {{ item.value }}</li>{% endfor %}</ul>"
                "</div>"
            ),
            "theme_config_json": json.dumps({
                "accent_color": "#0ea5e9",
                "badge_label": "KPI OPERACIONAL",
                "threshold_ok": 90.0,
                "threshold_warn": 75.0
            }),
            "sample_payload_json": json.dumps({
                "title": "Cierre Operacional del Día",
                "subtitle": "Indicadores de Cumplimiento SLA",
                "Fecha": "28/11/2026",
                "Cumplimiento Entregas": "96.2%",
                "Disponibilidad Flota": "94.0%",
                "Órdenes Procesadas": "1.240",
                "Tiempo Promedio Respuesta": "14 min"
            }, ensure_ascii=False)
        },
        {
            "template_code": "monitoreo_isp_fibra",
            "name": "Monitoreo de Red, Fibra & Caídas (ISP)",
            "category": "telecom_isp",
            "render_mode": "both",
            "text_template": (
                "⚡ *{{ title | default('Monitoreo de Red & Fibra ISP') }}*\n"
                "📅 *Fecha:* {{ Fecha | default(fecha | default('Ahora')) }}\n\n"
                "{% for item in metrics %}"
                "{{ item.icon }} *{{ item.label }}:* {{ item.value }}\n"
                "{% endfor %}\n"
                "📡 _Telemetría automática PULL • Estado Operativo_"
            ),
            "html_template": (
                "<div style='font-family:sans-serif; background:#0f172a; color:#f8fafc; padding:24px; border-radius:18px; border:1px solid #334155;'>"
                "<div style='display:flex; justify-content:space-between; align-items:center; margin-bottom:16px;'>"
                "<span style='background:#064e3b; color:#34d399; font-size:12px; font-weight:bold; padding:4px 10px; border-radius:6px; border:1px solid #059669;'>TELEMETRÍA ISP FIBRA</span>"
                "<span style='color:#94a3b8; font-size:13px;'>{{ Fecha | default('Ahora') }}</span>"
                "</div>"
                "<h2 style='margin:0 0 16px 0; font-size:22px; color:#ffffff;'>{{ title | default('Monitoreo Operativo de Nodos') }}</h2>"
                "<div style='display:grid; grid-template-columns:1fr 1fr; gap:12px; margin-bottom:18px;'>"
                "{% for item in metrics %}"
                "<div style='background:#1e293b; padding:12px 16px; border-radius:12px; border:1px solid #334155; display:flex; justify-content:space-between; align-items:center;'>"
                "<span style='font-weight:600; font-size:14px; color:#e2e8f0;'>{{ item.icon }} {{ item.label }}</span>"
                "<span style='font-weight:bold; font-size:16px; color:#38bdf8;'>{{ item.value }}</span>"
                "</div>"
                "{% endfor %}"
                "</div>"
                "<div style='text-align:center; color:#64748b; font-size:12px; border-top:1px solid #1e293b; padding-top:10px;'>Emitido por EvoAPI Engine • Monitoreo Continuo</div>"
                "</div>"
            ),
            "theme_config_json": json.dumps({
                "accent_color": "#10b981",
                "badge_label": "ESTADO DE RED FIBRA",
                "threshold_ok": 98.0,
                "threshold_warn": 95.0
            }),
            "sample_payload_json": json.dumps({
                "title": "Telemetría Red Fibra Óptica",
                "subtitle": "Estado en Tiempo Real de Nodos y OLTs",
                "Fecha": "28/11/2026 14:00",
                "columns": ["Nodo", "Disponibilidad", "Latencia"],
                "rows": [
                    ["Nodo Central OLT-01", "99.9%", "8ms"],
                    ["Nodo Norte Fibra", "99.5%", "12ms"],
                    ["Troncal Macaya", "98.2%", "15ms"],
                    ["Anillo Poniente", "94.8%", "34ms"]
                ]
            }, ensure_ascii=False)
        }
    ]

    for tpl in defaults:
        cursor.execute("SELECT id FROM broadcast_templates WHERE template_code = ?", (tpl["template_code"],))
        if not cursor.fetchone():
            cursor.execute("""
                INSERT INTO broadcast_templates (
                    template_code, name, category, render_mode,
                    text_template, html_template, theme_config_json, sample_payload_json,
                    created_at, updated_at
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """, (
                tpl["template_code"], tpl["name"], tpl["category"], tpl["render_mode"],
                tpl["text_template"], tpl["html_template"], tpl["theme_config_json"],
                tpl["sample_payload_json"], now_str, now_str
            ))
    conn.commit()
    conn.close()


