"""
Script para modularizar database.py en el paquete db/.
Separa limpiamente:
  - db/connection.py (wrappers, pool, helpers, timezone)
  - db/seeds.py      (datos semilla y catálogos estáticos)
  - db/schema.py     (init_db y DDL)
  - db/crm.py        (contactos, chat, alertas, categorías, etapas, tenants, opt-out)
  - db/v1_gateway.py (cuentas, mensajes v1, eventos, ruteo, backup, prune)
  - db/admin.py      (api clients, whitelist, dashboard users, bcrypt)
  - db/broadcast.py  (grupos de difusión, plantillas, despachos, tareas pull)
  - db/__init__.py   (re-exportación centralizada)
  - database.py      (fachada hacia db para compatibilidad 100%)
"""
import os

with open('database.py', 'r', encoding='utf-8') as f:
    lines = f.readlines()

print(f"Total lines in database.py: {len(lines)}")

# =====================================================================
# 1. db/connection.py
# Lines 0 to 222 + sanitize_phone
# =====================================================================
conn_code = '''"""
Gestión de conexiones, pool PostgreSQL / SQLite y adaptadores de compatibilidad.
"""
import os
import sqlite3
from datetime import datetime
from zoneinfo import ZoneInfo
from typing import List, Dict, Any, Optional
from contextlib import contextmanager
from dotenv import load_dotenv

load_dotenv(override=True)

SANTIAGO_TZ = ZoneInfo("America/Santiago")

def now_santiago_iso() -> str:
    """Retorna la fecha y hora actual en zona horaria America/Santiago en formato ISO-8601 estricto."""
    return datetime.now(SANTIAGO_TZ).replace(microsecond=0).isoformat()

def sanitize_phone(phone: str) -> str:
    """Sanitiza y normaliza un número telefónico eliminando caracteres no numéricos."""
    return "".join(c for c in phone if c.isdigit())

try:
    import psycopg2
    from psycopg2.extras import RealDictCursor
    from psycopg2 import pool
    HAS_PSYCOPG2 = True
except ImportError:
    HAS_PSYCOPG2 = False

DB_PATH = os.path.join(os.path.dirname(os.path.dirname(__file__)), "sandbox.db")
DATABASE_URL = os.getenv("DATABASE_URL", "")

'''

# Extract from line 29 to 222
conn_body = ''.join(lines[28:222])

conn_extra = '''

@contextmanager
def get_db_session():
    """
    Context manager seguro para transacciones en base de datos.
    Garantiza commit automático al finalizar y rollback + cierre en caso de excepción.
    """
    conn = get_db()
    try:
        yield conn
        conn.commit()
    except Exception:
        conn.rollback()
        raise
    finally:
        conn.close()
'''

with open('db/connection.py', 'w', encoding='utf-8') as f:
    f.write(conn_code + conn_body + conn_extra)
print("Created db/connection.py")

# =====================================================================
# 2. db/seeds.py
# Extract seed functions:
# - seed_default_categories_and_stages (1180 to 1317)
# - get_default_vinzer_tenants_catalog (1318 to 1466)
# - seed_default_tenants (1467 to 1507)
# - seed_default_api_clients (3227 to 3271)
# - seed_default_whitelist (3518 to 3553)
# - seed_default_admin_user (3659 to 3684)
# - seed_default_broadcast_templates (3685 to 3834)
# =====================================================================
seeds_code = '''"""
Datos iniciales, catálogos estáticos y funciones de siembra (seeds) de la base de datos.
"""
import os
import json
from datetime import datetime
from typing import List, Dict, Any, Optional

from db.connection import get_db, now_santiago_iso

'''

seeds_body = (
    ''.join(lines[1179:1507]) + '\n\n' +
    ''.join(lines[3226:3271]) + '\n\n' +
    ''.join(lines[3517:3553]) + '\n\n' +
    # Note: seed_default_admin_user uses hash_password, so we import it from db.admin inside or at top
    ''.join(lines[3658:3834])
)

# Put import of hash_password in seed_default_admin_user safely
seeds_body = seeds_body.replace(
    'new_hash = hash_password(default_pass)',
    'from db.admin import hash_password\n        new_hash = hash_password(default_pass)'
)

with open('db/seeds.py', 'w', encoding='utf-8') as f:
    f.write(seeds_code + seeds_body)
print("Created db/seeds.py")

# =====================================================================
# 3. db/schema.py
# Lines 223 to 1022 (init_db)
# =====================================================================
schema_code = '''"""
Definición de esquemas, migraciones automáticas DDL e inicialización de la base de datos.
"""
import os
from db.connection import (
    get_db, ensure_postgres_databases_exist, DATABASE_URL,
    HAS_PSYCOPG2, DB_PATH
)
from db.seeds import (
    seed_default_categories_and_stages,
    seed_default_api_clients,
    seed_default_whitelist,
    seed_default_admin_user,
    seed_default_broadcast_templates
)

'''
schema_body = ''.join(lines[222:1022])

with open('db/schema.py', 'w', encoding='utf-8') as f:
    f.write(schema_code + schema_body)
print("Created db/schema.py")

# =====================================================================
# 4. db/admin.py
# - API Clients (3272 to 3517)
# - Whitelist (3446 to 3517)
# - User Auth (3622 to 3658)
# - update_account_channel & toggle_account_environment (3554 to 3621)
# =====================================================================
admin_code = '''"""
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

'''

admin_body_1 = ''.join(lines[3271:3517])
admin_body_2 = ''.join(lines[3553:3621])
admin_body_3 = ''.join(lines[3635:3658])

# in update_account_channel it calls get_account -> import from v1_gateway
admin_body_2 = admin_body_2.replace(
    'return get_account(clean_code)',
    'from db.v1_gateway import get_account\n    return get_account(clean_code)'
)

with open('db/admin.py', 'w', encoding='utf-8') as f:
    f.write(admin_code + admin_body_1 + '\n\n' + admin_body_2 + '\n\n' + admin_body_3)
print("Created db/admin.py")

# =====================================================================
# 5. db/broadcast.py
# Lines 3835 to 4300
# =====================================================================
broadcast_code = '''"""
Módulo Empresarial B2B: Grupos de Difusión, Plantillas Visuales, Despachos y Tareas PULL.
"""
import os
import json
import re
from datetime import datetime
from typing import List, Dict, Any, Optional

from db.connection import get_db, now_santiago_iso, SANTIAGO_TZ

'''
broadcast_body = ''.join(lines[3834:4300])

with open('db/broadcast.py', 'w', encoding='utf-8') as f:
    f.write(broadcast_code + broadcast_body)
print("Created db/broadcast.py")

# =====================================================================
# 6. db/v1_gateway.py
# Lines 2269 to 3226
# =====================================================================
v1_code = '''"""
Gestión de Cuentas B2B Vinzer SaaS, Mensajería V1, Deduplicación, Eventos y Backup de BD.
"""
import os
import json
import uuid
import hashlib
from datetime import datetime, timedelta
from typing import List, Dict, Any, Optional

from db.connection import get_db, now_santiago_iso, sanitize_phone, SANTIAGO_TZ, is_using_postgres, DB_PATH

'''
v1_body = ''.join(lines[2268:3226])

with open('db/v1_gateway.py', 'w', encoding='utf-8') as f:
    f.write(v1_code + v1_body)
print("Created db/v1_gateway.py")

# =====================================================================
# 7. db/crm.py
# Lines 1023 to 1179 + Lines 1508 to 2268
# =====================================================================
crm_code = '''"""
CRM Operacional: Contactos, Chats, Alertas de Sistema, Categorías Dinámicas y Etapas.
"""
import os
import json
import re
from datetime import datetime
from typing import List, Dict, Any, Optional

from db.connection import get_db, now_santiago_iso, sanitize_phone, SANTIAGO_TZ

'''
crm_body_1 = ''.join(lines[1022:1179])
crm_body_2 = ''.join(lines[1507:2268])

# In get_account_system_messages: uses get_account
crm_body_2 = crm_body_2.replace(
    'acc = get_account(account_code)',
    'from db.v1_gateway import get_account\n        acc = get_account(account_code)'
)

with open('db/crm.py', 'w', encoding='utf-8') as f:
    f.write(crm_code + crm_body_1 + '\n\n' + crm_body_2)
print("Created db/crm.py")

# =====================================================================
# 8. db/__init__.py
# Re-exports everything cleanly
# =====================================================================
init_py = '''"""
Paquete modular de Base de Datos (PostgreSQL / SQLite).
Exporta unificadamente todas las funciones para compatibilidad completa.
"""
from db.connection import (
    SANTIAGO_TZ, now_santiago_iso, sanitize_phone,
    RowDict, PostgresCursorWrapper, PostgresConnectionWrapper,
    get_pg_pool, get_db, get_db_session, is_using_postgres,
    ensure_postgres_databases_exist, DB_PATH, DATABASE_URL
)

from db.seeds import (
    seed_default_categories_and_stages,
    get_default_vinzer_tenants_catalog,
    seed_default_tenants,
    seed_default_api_clients,
    seed_default_whitelist,
    seed_default_admin_user,
    seed_default_broadcast_templates
)

from db.schema import init_db

from db.crm import (
    get_or_create_contact, mark_contact_bidirectional, save_chat_message, get_chat_history,
    create_system_alert, get_active_alerts, resolve_alerts_for_instance, resolve_alert_by_id,
    get_all_tenants, get_tenant, sync_tenant_from_vinzer_json,
    get_all_categories, get_category_config, update_category_config,
    get_workflow_stages, get_workflow_stage_by_id, save_account_workflow_stages, get_account_workflow,
    DEFAULT_PRO_SYSTEM_MESSAGES, DEFAULT_ULTRA_SYSTEM_MESSAGES,
    get_account_system_messages, save_account_system_messages,
    create_workflow_stage, update_workflow_stage, delete_workflow_stage,
    set_contact_opt_out, get_contact_status, append_dynamic_opt_out_footer, mask_phone,
    OPT_IN_REACTIVATION_PHRASE, NATURAL_OPT_OUT_KEYWORDS,
    check_inbound_opt_out_match, check_inbound_opt_in_reactivation, check_inbound_initial_tracking_opt_in,
    mark_v1_order_completed, is_v1_order_completed, delete_completed_order,
    has_order_sent_previous_notifications, format_account_output
)

from db.v1_gateway import (
    _generate_prefixed_id, upsert_account, patch_account, get_account,
    get_account_by_external_ref, get_account_by_channel_name, get_account_by_name,
    list_accounts, sync_account_from_vinzer, sync_all_accounts_from_vinzer,
    get_account_stats, hash_phone_for_suppression, set_account_opt_out,
    is_contact_opted_out_for_account, _enrich_v1_message, supersede_deferred_messages,
    create_v1_message, get_v1_message_by_idempotency, get_v1_message,
    update_v1_message_status, get_v1_message_by_provider_id,
    get_last_v1_context_for_phone, resolve_inbound_routing,
    should_send_inbound_auto_reply, record_inbound_auto_reply,
    has_customer_interacted_in_last_24h, get_accounts_messaging_phone_in_days,
    create_v1_event, update_v1_event_status, list_v1_events, get_v1_event,
    delete_account_data, delete_contact_data, prune_old_technical_logs,
    generate_db_backup_sql
)

from db.admin import (
    list_api_clients, get_api_client_by_code, get_api_client_by_api_key, get_api_client_by_admin_key,
    create_api_client, update_api_client_status, regenerate_api_client_keys,
    update_api_client, delete_api_client,
    get_whitelist_numbers, add_whitelist_number, remove_whitelist_number, toggle_whitelist_number,
    is_phone_whitelisted, update_account_channel, toggle_account_environment,
    hash_password, verify_password, get_dashboard_user_by_username, authenticate_dashboard_user
)

from db.broadcast import (
    list_broadcast_templates, get_broadcast_template, upsert_broadcast_template,
    _format_broadcast_group_row, list_broadcast_groups, get_broadcast_group,
    create_broadcast_group_record, update_broadcast_group_record, delete_broadcast_group_record,
    record_broadcast_dispatch, list_broadcast_dispatches,
    _format_broadcast_pull_task, list_broadcast_pull_tasks, get_broadcast_pull_task,
    create_broadcast_pull_task, update_broadcast_pull_task, delete_broadcast_pull_task,
    record_pull_task_execution
)
'''

with open('db/__init__.py', 'w', encoding='utf-8') as f:
    f.write(init_py)
print("Created db/__init__.py")

# =====================================================================
# 9. database.py (facade)
# =====================================================================
database_facade = '''"""
Módulo de Base de Datos (Fachada de Compatibilidad).
Re-exporta todas las funciones, clases y constantes del paquete modular db/.
"""
from db import *
'''

with open('database.py', 'w', encoding='utf-8') as f:
    f.write(database_facade)
print(f"Updated database.py as facade ({len(database_facade.splitlines())} lines)")
