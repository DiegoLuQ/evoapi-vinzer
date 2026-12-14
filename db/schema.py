"""
Definición de esquemas, migraciones automáticas DDL e inicialización de la base de datos.
"""
import os
import sqlite3
try:
    import psycopg2
except ImportError:
    psycopg2 = None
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

def init_db():
    """Inicializa esquemas y tablas en PostgreSQL (o SQLite si no hay conexión a PG)."""
    ensure_postgres_databases_exist()
    db_url = os.getenv("DATABASE_URL", DATABASE_URL)
    use_pg = False

    if HAS_PSYCOPG2 and db_url and db_url.startswith("postgres"):
        try:
            raw_conn = psycopg2.connect(db_url)
            use_pg = True
        except Exception as e:
            print("[INIT_DB] Falló conexión a PostgreSQL, usando SQLite:", e)
            use_pg = False

    if use_pg:
        cur = raw_conn.cursor()
        cur.execute("""
        CREATE TABLE IF NOT EXISTS contacts (
            phone VARCHAR(32) PRIMARY KEY,
            name VARCHAR(255),
            has_whatsapp INTEGER DEFAULT 1,
            is_bidirectional INTEGER DEFAULT 0,
            first_interaction_at VARCHAR(64),
            created_at VARCHAR(64) NOT NULL
        );

        CREATE TABLE IF NOT EXISTS clients_orders (
            id SERIAL PRIMARY KEY,
            tracking_code VARCHAR(64) UNIQUE NOT NULL,
            client_name VARCHAR(255) NOT NULL,
            client_phone VARCHAR(32) NOT NULL REFERENCES contacts(phone),
            pet_name VARCHAR(255) NOT NULL,
            current_phase INTEGER NOT NULL DEFAULT 1,
            is_completed INTEGER NOT NULL DEFAULT 0,
            phase1_at VARCHAR(64),
            phase2_at VARCHAR(64),
            phase3_at VARCHAR(64),
            phase4_at VARCHAR(64),
            phase5_at VARCHAR(64),
            created_at VARCHAR(64) NOT NULL,
            updated_at VARCHAR(64) NOT NULL
        );

        CREATE TABLE IF NOT EXISTS message_logs (
            id SERIAL PRIMARY KEY,
            order_id INTEGER REFERENCES clients_orders(id),
            recipient VARCHAR(64) NOT NULL,
            message_type VARCHAR(64) NOT NULL,
            spintax_variation TEXT,
            delay_applied_ms INTEGER DEFAULT 0,
            status VARCHAR(64) NOT NULL,
            error_detail TEXT,
            click_token VARCHAR(64),
            clicked_at VARCHAR(64),
            created_at VARCHAR(64) NOT NULL
        );

        CREATE TABLE IF NOT EXISTS managed_groups (
            id SERIAL PRIMARY KEY,
            group_jid VARCHAR(128) UNIQUE NOT NULL,
            subject VARCHAR(255) NOT NULL,
            description TEXT,
            invite_url TEXT,
            is_internal INTEGER DEFAULT 1,
            created_at VARCHAR(64) NOT NULL
        );

        CREATE TABLE IF NOT EXISTS chat_messages (
            id SERIAL PRIMARY KEY,
            phone VARCHAR(32) NOT NULL,
            direction VARCHAR(16) NOT NULL,
            content_text TEXT NOT NULL,
            media_type VARCHAR(32) NOT NULL DEFAULT 'text',
            reaction_emoji VARCHAR(16),
            created_at VARCHAR(64) NOT NULL
        );

        CREATE TABLE IF NOT EXISTS system_alerts (
            id SERIAL PRIMARY KEY,
            instance VARCHAR(64) NOT NULL,
            alert_type VARCHAR(64) NOT NULL,
            severity VARCHAR(32) NOT NULL DEFAULT 'warning',
            title VARCHAR(255) NOT NULL,
            message TEXT NOT NULL,
            is_resolved INTEGER DEFAULT 0,
            email_sent INTEGER DEFAULT 0,
            recipient_email VARCHAR(255),
            created_at VARCHAR(64) NOT NULL,
            resolved_at VARCHAR(64)
        );

        CREATE TABLE IF NOT EXISTS category_configs (
            category_key VARCHAR(64) PRIMARY KEY,
            display_name VARCHAR(255) NOT NULL,
            tenant_name VARCHAR(255) NOT NULL DEFAULT 'Crematorio Vinzer Pet',
            opt_out_keyword VARCHAR(64) NOT NULL DEFAULT 'STOPNOT',
            opt_out_footer_template TEXT NOT NULL,
            opt_out_confirmation_text TEXT NOT NULL,
            enable_opt_out_footer INTEGER NOT NULL DEFAULT 1,
            enable_auto_reactions INTEGER NOT NULL DEFAULT 0,
            enable_spintax INTEGER NOT NULL DEFAULT 0,
            quiet_hours_start VARCHAR(16) NOT NULL DEFAULT '08:30',
            quiet_hours_end VARCHAR(16) NOT NULL DEFAULT '21:30',
            updated_at VARCHAR(64) NOT NULL
        );

        CREATE TABLE IF NOT EXISTS workflow_stages (
            id SERIAL PRIMARY KEY,
            category_key VARCHAR(64) NOT NULL,
            tenant_code VARCHAR(64) DEFAULT 'default',
            stage_order INTEGER NOT NULL DEFAULT 1,
            stage_code VARCHAR(64) NOT NULL,
            stage_name VARCHAR(255) NOT NULL,
            stage_description TEXT,
            message_template TEXT NOT NULL,
            is_final INTEGER NOT NULL DEFAULT 0,
            created_at VARCHAR(64) NOT NULL
        );

        CREATE TABLE IF NOT EXISTS tenants (
            tenant_code VARCHAR(64) PRIMARY KEY,
            tenant_name VARCHAR(255) NOT NULL,
            category_key VARCHAR(64) NOT NULL DEFAULT 'crematorio',
            instance_name VARCHAR(64) NOT NULL DEFAULT 'sandbox_wsp',
            vinzer_endpoint_url TEXT,
            opt_out_keyword VARCHAR(64) NOT NULL DEFAULT 'STOPNOT',
            opt_out_footer_template TEXT NOT NULL,
            enable_opt_out_footer INTEGER NOT NULL DEFAULT 1,
            last_synced_at VARCHAR(64),
            created_at VARCHAR(64) NOT NULL,
            updated_at VARCHAR(64) NOT NULL
        );

        CREATE TABLE IF NOT EXISTS accounts (
            account_code VARCHAR(64) PRIMARY KEY,
            external_ref VARCHAR(128) UNIQUE NOT NULL,
            tenant_name VARCHAR(255) NOT NULL,
            channel_mode VARCHAR(32) NOT NULL DEFAULT 'shared_pro',
            channel_name VARCHAR(64) NOT NULL DEFAULT 'vinzer_pro_shared',
            status VARCHAR(32) NOT NULL DEFAULT 'active',
            tenant_phone VARCHAR(32),
            fallback_to_shared INTEGER NOT NULL DEFAULT 0,
            quiet_hours_json TEXT,
            webhook_url TEXT,
            webhook_secret VARCHAR(128),
            created_at VARCHAR(64) NOT NULL,
            updated_at VARCHAR(64) NOT NULL
        );

        CREATE TABLE IF NOT EXISTS account_opt_outs (
            id SERIAL PRIMARY KEY,
            account_code VARCHAR(64) NOT NULL,
            phone VARCHAR(32) NOT NULL,
            opted_out INTEGER NOT NULL DEFAULT 1,
            keyword_used VARCHAR(64),
            opted_out_at VARCHAR(64),
            opted_in_at VARCHAR(64),
            UNIQUE(account_code, phone)
        );

        CREATE TABLE IF NOT EXISTS v1_messages (
            message_id VARCHAR(64) PRIMARY KEY,
            idempotency_key VARCHAR(128) UNIQUE,
            account_code VARCHAR(64) NOT NULL,
            external_ref VARCHAR(128),
            order_id VARCHAR(128),
            channel_name VARCHAR(64) NOT NULL,
            channel_used VARCHAR(32) DEFAULT 'shared_pro',
            to_phone VARCHAR(32) NOT NULL,
            template_name VARCHAR(64),
            rendered_text TEXT NOT NULL,
            event_at VARCHAR(64),
            status VARCHAR(32) NOT NULL DEFAULT 'queued',
            provider_message_id VARCHAR(128),
            quoted_message_id VARCHAR(128),
            error_detail TEXT,
            attempts INTEGER DEFAULT 0,
            created_at VARCHAR(64) NOT NULL,
            sent_at VARCHAR(64),
            delivered_at VARCHAR(64),
            read_at VARCHAR(64),
            updated_at VARCHAR(64) NOT NULL
        );

        CREATE TABLE IF NOT EXISTS inbound_auto_replies (
            id SERIAL PRIMARY KEY,
            phone VARCHAR(32) NOT NULL,
            channel_name VARCHAR(64) NOT NULL,
            account_code VARCHAR(64),
            replied_at VARCHAR(64) NOT NULL
        );

        CREATE TABLE IF NOT EXISTS completed_orders (
            id SERIAL PRIMARY KEY,
            order_id VARCHAR(64) NOT NULL,
            account_code VARCHAR(64) NOT NULL DEFAULT '',
            phone VARCHAR(32),
            completed_at VARCHAR(64) NOT NULL
        );

        CREATE TABLE IF NOT EXISTS v1_events (
            event_id VARCHAR(64) PRIMARY KEY,
            event_type VARCHAR(64) NOT NULL,
            account_code VARCHAR(64),
            payload_json TEXT NOT NULL,
            status VARCHAR(32) NOT NULL DEFAULT 'pending',
            attempts INTEGER DEFAULT 0,
            last_error TEXT,
            created_at VARCHAR(64) NOT NULL,
            delivered_at VARCHAR(64)
        );

        CREATE TABLE IF NOT EXISTS opt_out_suppression (
            id SERIAL PRIMARY KEY,
            phone_hash VARCHAR(64) NOT NULL,
            account_code VARCHAR(64),
            opted_out_at VARCHAR(64) NOT NULL,
            UNIQUE(phone_hash, account_code)
        );

        CREATE TABLE IF NOT EXISTS test_whitelist (
            phone VARCHAR(32) PRIMARY KEY,
            label VARCHAR(128) NOT NULL,
            is_active INTEGER NOT NULL DEFAULT 1,
            created_at VARCHAR(64) NOT NULL
        );

        CREATE TABLE IF NOT EXISTS api_clients (
            id SERIAL PRIMARY KEY,
            client_code VARCHAR(64) UNIQUE NOT NULL,
            name VARCHAR(255) NOT NULL,
            category VARCHAR(64) NOT NULL DEFAULT 'crematorios',
            api_key VARCHAR(128) UNIQUE NOT NULL,
            admin_key VARCHAR(128) UNIQUE NOT NULL,
            webhook_url TEXT,
            webhook_secret VARCHAR(128),
            webhook_secret_fallback VARCHAR(128),
            assigned_channel VARCHAR(64) DEFAULT 'vinzer_pro_shared',
            assigned_number VARCHAR(32) DEFAULT '',
            status VARCHAR(32) NOT NULL DEFAULT 'active',
            created_at VARCHAR(64) NOT NULL,
            updated_at VARCHAR(64) NOT NULL
        );
        CREATE INDEX IF NOT EXISTS idx_api_clients_key ON api_clients(api_key);
        CREATE INDEX IF NOT EXISTS idx_api_clients_admin ON api_clients(admin_key);

        CREATE TABLE IF NOT EXISTS dashboard_users (
            id SERIAL PRIMARY KEY,
            username VARCHAR(64) UNIQUE NOT NULL,
            password_hash VARCHAR(255) NOT NULL,
            role VARCHAR(32) DEFAULT 'admin' NOT NULL,
            created_at VARCHAR(64) NOT NULL,
            updated_at VARCHAR(64) NOT NULL
        );
        CREATE INDEX IF NOT EXISTS idx_dashboard_users_uname ON dashboard_users(username);

        CREATE TABLE IF NOT EXISTS broadcast_groups (
            id SERIAL PRIMARY KEY,
            group_code VARCHAR(64) UNIQUE NOT NULL,
            group_jid VARCHAR(128) NOT NULL,
            client_code VARCHAR(64) DEFAULT 'global',
            instance_name VARCHAR(64) NOT NULL,
            subject VARCHAR(255) NOT NULL,
            description TEXT,
            invite_code VARCHAR(128),
            invite_url TEXT,
            announce_only INTEGER DEFAULT 1 NOT NULL,
            default_template_code VARCHAR(64) DEFAULT 'asistencia_sedes',
            invited_emails_json TEXT DEFAULT '[]',
            status VARCHAR(32) DEFAULT 'active' NOT NULL,
            created_at VARCHAR(64) NOT NULL,
            updated_at VARCHAR(64) NOT NULL
        );
        CREATE INDEX IF NOT EXISTS idx_broadcast_groups_code ON broadcast_groups(group_code);
        CREATE INDEX IF NOT EXISTS idx_broadcast_groups_jid ON broadcast_groups(group_jid);
        CREATE INDEX IF NOT EXISTS idx_broadcast_groups_client ON broadcast_groups(client_code, status);

        CREATE TABLE IF NOT EXISTS broadcast_templates (
            id SERIAL PRIMARY KEY,
            template_code VARCHAR(64) UNIQUE NOT NULL,
            name VARCHAR(255) NOT NULL,
            category VARCHAR(64) DEFAULT 'empresarial' NOT NULL,
            render_mode VARCHAR(32) DEFAULT 'both' NOT NULL,
            text_template TEXT NOT NULL,
            html_template TEXT NOT NULL,
            theme_config_json TEXT DEFAULT '{}',
            sample_payload_json TEXT DEFAULT '{}',
            created_at VARCHAR(64) NOT NULL,
            updated_at VARCHAR(64) NOT NULL
        );
        CREATE INDEX IF NOT EXISTS idx_broadcast_templates_code ON broadcast_templates(template_code);

        CREATE TABLE IF NOT EXISTS broadcast_dispatches (
            id SERIAL PRIMARY KEY,
            dispatch_id VARCHAR(64) UNIQUE NOT NULL,
            group_code VARCHAR(64) NOT NULL,
            group_jid VARCHAR(128) NOT NULL,
            instance_name VARCHAR(64) NOT NULL,
            template_code VARCHAR(64),
            send_mode VARCHAR(32) NOT NULL,
            payload_json TEXT,
            rendered_text TEXT,
            render_time_ms INTEGER DEFAULT 0,
            status VARCHAR(32) NOT NULL,
            provider_message_id VARCHAR(128),
            error_detail TEXT,
            created_at VARCHAR(64) NOT NULL
        );
        CREATE INDEX IF NOT EXISTS idx_broadcast_dispatches_group ON broadcast_dispatches(group_code, created_at DESC);
        CREATE INDEX IF NOT EXISTS idx_broadcast_dispatches_created ON broadcast_dispatches(created_at DESC);

        CREATE TABLE IF NOT EXISTS broadcast_pull_tasks (
            id SERIAL PRIMARY KEY,
            task_code VARCHAR(64) UNIQUE NOT NULL,
            group_code VARCHAR(64) NOT NULL,
            name VARCHAR(255) NOT NULL,
            endpoint_url TEXT NOT NULL,
            http_method VARCHAR(16) DEFAULT 'GET' NOT NULL,
            headers_json TEXT DEFAULT '{}',
            payload_json TEXT DEFAULT '{}',
            schedule_time VARCHAR(255) DEFAULT '08:00' NOT NULL,
            schedule_days VARCHAR(64) DEFAULT '1,2,3,4,5,6,7' NOT NULL,
            timezone VARCHAR(64) DEFAULT 'America/Santiago' NOT NULL,
            template_code VARCHAR(64) DEFAULT 'asistencia_sedes' NOT NULL,
            send_mode VARCHAR(32) DEFAULT 'both' NOT NULL,
            is_active INTEGER DEFAULT 1 NOT NULL,
            last_run_at VARCHAR(64),
            last_run_status VARCHAR(32),
            last_run_result TEXT,
            created_at VARCHAR(64) NOT NULL,
            updated_at VARCHAR(64) NOT NULL
        );
        CREATE INDEX IF NOT EXISTS idx_broadcast_pull_tasks_group ON broadcast_pull_tasks(group_code);
        CREATE INDEX IF NOT EXISTS idx_broadcast_pull_tasks_active ON broadcast_pull_tasks(is_active);

        CREATE TABLE IF NOT EXISTS ai_providers (
            id SERIAL PRIMARY KEY,
            provider_code VARCHAR(64) UNIQUE NOT NULL,
            provider_type VARCHAR(32) NOT NULL,
            name VARCHAR(128) NOT NULL,
            api_key TEXT NOT NULL,
            base_url TEXT DEFAULT '',
            model_name VARCHAR(128) NOT NULL,
            temperature DOUBLE PRECISION DEFAULT 0.2 NOT NULL,
            max_tokens INTEGER DEFAULT 1500 NOT NULL,
            extra_config_json TEXT DEFAULT '{}',
            is_active INTEGER DEFAULT 1 NOT NULL,
            is_default INTEGER DEFAULT 0 NOT NULL,
            created_at VARCHAR(64) NOT NULL,
            updated_at VARCHAR(64) NOT NULL
        );
        CREATE INDEX IF NOT EXISTS idx_ai_providers_code ON ai_providers(provider_code);
        CREATE INDEX IF NOT EXISTS idx_ai_providers_type ON ai_providers(provider_type);

        ALTER TABLE api_clients ADD COLUMN IF NOT EXISTS proxy_enabled INTEGER DEFAULT 0;
        ALTER TABLE api_clients ADD COLUMN IF NOT EXISTS proxy_host VARCHAR(128) DEFAULT '';
        ALTER TABLE api_clients ADD COLUMN IF NOT EXISTS proxy_port VARCHAR(16) DEFAULT '';
        ALTER TABLE api_clients ADD COLUMN IF NOT EXISTS proxy_protocol VARCHAR(16) DEFAULT 'http';
        ALTER TABLE api_clients ADD COLUMN IF NOT EXISTS proxy_username VARCHAR(128) DEFAULT '';
        ALTER TABLE api_clients ADD COLUMN IF NOT EXISTS proxy_password VARCHAR(128) DEFAULT '';

        ALTER TABLE broadcast_dispatches ADD COLUMN IF NOT EXISTS idempotency_key VARCHAR(128);
        CREATE INDEX IF NOT EXISTS idx_broadcast_dispatches_idemp ON broadcast_dispatches(idempotency_key);
        ALTER TABLE broadcast_groups ADD COLUMN IF NOT EXISTS default_send_mode VARCHAR(32) DEFAULT 'both';
        ALTER TABLE broadcast_pull_tasks ALTER COLUMN schedule_time TYPE VARCHAR(255);

        ALTER TABLE workflow_stages ADD COLUMN IF NOT EXISTS tenant_code VARCHAR(64) DEFAULT 'default';

        ALTER TABLE contacts ADD COLUMN IF NOT EXISTS opted_out INTEGER DEFAULT 0;
        ALTER TABLE contacts ADD COLUMN IF NOT EXISTS opted_out_at VARCHAR(64);
        ALTER TABLE contacts ADD COLUMN IF NOT EXISTS opt_out_keyword_used VARCHAR(64);

        ALTER TABLE accounts ADD COLUMN IF NOT EXISTS status VARCHAR(32) DEFAULT 'active';
        ALTER TABLE accounts ADD COLUMN IF NOT EXISTS tenant_phone VARCHAR(32);
        ALTER TABLE accounts ADD COLUMN IF NOT EXISTS fallback_to_shared INTEGER DEFAULT 0;
        ALTER TABLE accounts ADD COLUMN IF NOT EXISTS quiet_hours_json TEXT;
        ALTER TABLE accounts ADD COLUMN IF NOT EXISTS webhook_secret_fallback VARCHAR(128);
        ALTER TABLE accounts ADD COLUMN IF NOT EXISTS template_set VARCHAR(64) DEFAULT 'clasico_v1';
        ALTER TABLE accounts ADD COLUMN IF NOT EXISTS system_messages_json TEXT;
        ALTER TABLE accounts ADD COLUMN IF NOT EXISTS bot_name VARCHAR(128) DEFAULT 'Moon';
        ALTER TABLE accounts ADD COLUMN IF NOT EXISTS environment VARCHAR(32) DEFAULT 'sandbox';
        ALTER TABLE tenants ADD COLUMN IF NOT EXISTS system_messages_json TEXT;
        ALTER TABLE category_configs ADD COLUMN IF NOT EXISTS system_messages_json TEXT;

        ALTER TABLE v1_messages ADD COLUMN IF NOT EXISTS channel_used VARCHAR(32) DEFAULT 'shared_pro';
        ALTER TABLE v1_messages ADD COLUMN IF NOT EXISTS quoted_message_id VARCHAR(128);
        ALTER TABLE v1_messages ADD COLUMN IF NOT EXISTS scheduled_for VARCHAR(64);
        ALTER TABLE v1_messages ADD COLUMN IF NOT EXISTS metadata_json TEXT;
        ALTER TABLE v1_messages ADD COLUMN IF NOT EXISTS fallback_applied INTEGER DEFAULT 0;
        ALTER TABLE v1_messages ADD COLUMN IF NOT EXISTS payload_hash VARCHAR(64);

        ALTER TABLE completed_orders DROP CONSTRAINT IF EXISTS completed_orders_order_id_key;
        CREATE UNIQUE INDEX IF NOT EXISTS idx_completed_orders_acc_ord ON completed_orders(account_code, order_id);

        ALTER TABLE clients_orders ADD COLUMN IF NOT EXISTS category_key VARCHAR(64) DEFAULT 'crematorio';
        ALTER TABLE clients_orders ADD COLUMN IF NOT EXISTS tenant_code VARCHAR(64) DEFAULT 'san_roque';
        ALTER TABLE clients_orders ADD COLUMN IF NOT EXISTS tenant_name VARCHAR(255) DEFAULT 'Crematorio San Roque';
        ALTER TABLE clients_orders ADD COLUMN IF NOT EXISTS current_stage_code VARCHAR(64) DEFAULT 'step_reception';
        ALTER TABLE clients_orders ADD COLUMN IF NOT EXISTS current_stage_name VARCHAR(255) DEFAULT 'Recepción e Ingreso';
        ALTER TABLE clients_orders ADD COLUMN IF NOT EXISTS stages_history_json TEXT DEFAULT '{}';

        CREATE INDEX IF NOT EXISTS idx_chat_messages_phone ON chat_messages(phone);
        CREATE INDEX IF NOT EXISTS idx_message_logs_recipient ON message_logs(recipient);
        CREATE INDEX IF NOT EXISTS idx_clients_orders_code ON clients_orders(tracking_code);
        CREATE INDEX IF NOT EXISTS idx_system_alerts_active ON system_alerts(is_resolved);
        CREATE INDEX IF NOT EXISTS idx_workflow_stages_cat ON workflow_stages(category_key, stage_order);
        CREATE INDEX IF NOT EXISTS idx_workflow_stages_tenant ON workflow_stages(tenant_code, stage_order);
        CREATE INDEX IF NOT EXISTS idx_v1_messages_phone ON v1_messages(to_phone, created_at DESC);
        CREATE INDEX IF NOT EXISTS idx_v1_messages_provider ON v1_messages(provider_message_id);
        CREATE INDEX IF NOT EXISTS idx_account_opt_outs_lookup ON account_opt_outs(account_code, phone);
        CREATE INDEX IF NOT EXISTS idx_inbound_auto_replies ON inbound_auto_replies(phone, channel_name);
        CREATE INDEX IF NOT EXISTS idx_completed_orders_id ON completed_orders(order_id);
        CREATE INDEX IF NOT EXISTS idx_v1_messages_acc_order_status ON v1_messages(account_code, order_id, status);
        CREATE INDEX IF NOT EXISTS idx_v1_messages_sched ON v1_messages(status, scheduled_for);
        CREATE INDEX IF NOT EXISTS idx_v1_events_status ON v1_events(status, created_at);
        """)
        raw_conn.commit()
        raw_conn.close()
        print("[DATABASE] PostgreSQL (saas_crm) inicializado y tablas verificadas con éxito.")
    else:
        # Fallback a SQLite
        conn = sqlite3.connect(DB_PATH)
        cursor = conn.cursor()
        cursor.execute("""
        CREATE TABLE IF NOT EXISTS contacts (
            phone TEXT PRIMARY KEY,
            name TEXT,
            has_whatsapp INTEGER DEFAULT 1,
            is_bidirectional INTEGER DEFAULT 0,
            first_interaction_at TEXT,
            opted_out INTEGER DEFAULT 0,
            opted_out_at TEXT,
            opt_out_keyword_used TEXT,
            created_at TEXT NOT NULL
        )
        """)
        cursor.execute("""
        CREATE TABLE IF NOT EXISTS clients_orders (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            tracking_code TEXT UNIQUE NOT NULL,
            client_name TEXT NOT NULL,
            client_phone TEXT NOT NULL,
            pet_name TEXT NOT NULL,
            current_phase INTEGER NOT NULL DEFAULT 1,
            is_completed INTEGER NOT NULL DEFAULT 0,
            phase1_at TEXT,
            phase2_at TEXT,
            phase3_at TEXT,
            phase4_at TEXT,
            phase5_at TEXT,
            category_key TEXT DEFAULT 'crematorio',
            tenant_name TEXT DEFAULT 'Crematorio Vinzer Pet',
            current_stage_code TEXT DEFAULT 'step_reception',
            current_stage_name TEXT DEFAULT 'Recepción e Ingreso',
            stages_history_json TEXT DEFAULT '{}',
            created_at TEXT NOT NULL,
            updated_at TEXT NOT NULL,
            FOREIGN KEY (client_phone) REFERENCES contacts(phone)
        )
        """)
        cursor.execute("""
        CREATE TABLE IF NOT EXISTS message_logs (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            order_id INTEGER,
            recipient TEXT NOT NULL,
            message_type TEXT NOT NULL,
            spintax_variation TEXT,
            delay_applied_ms INTEGER DEFAULT 0,
            status TEXT NOT NULL,
            error_detail TEXT,
            click_token TEXT,
            clicked_at TEXT,
            created_at TEXT NOT NULL,
            FOREIGN KEY (order_id) REFERENCES clients_orders(id)
        )
        """)
        cursor.execute("""
        CREATE TABLE IF NOT EXISTS managed_groups (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            group_jid TEXT UNIQUE NOT NULL,
            subject TEXT NOT NULL,
            description TEXT,
            invite_url TEXT,
            is_internal INTEGER DEFAULT 1,
            created_at TEXT NOT NULL
        )
        """)
        cursor.execute("""
        CREATE TABLE IF NOT EXISTS chat_messages (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            phone TEXT NOT NULL,
            direction TEXT NOT NULL,
            content_text TEXT NOT NULL,
            media_type TEXT NOT NULL DEFAULT 'text',
            reaction_emoji TEXT,
            created_at TEXT NOT NULL
        )
        """)
        cursor.execute("""
        CREATE TABLE IF NOT EXISTS system_alerts (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            instance TEXT NOT NULL,
            alert_type TEXT NOT NULL,
            severity TEXT NOT NULL DEFAULT 'warning',
            title TEXT NOT NULL,
            message TEXT NOT NULL,
            is_resolved INTEGER DEFAULT 0,
            email_sent INTEGER DEFAULT 0,
            recipient_email TEXT,
            created_at TEXT NOT NULL,
            resolved_at TEXT
        )
        """)
        cursor.execute("""
        CREATE TABLE IF NOT EXISTS category_configs (
            category_key TEXT PRIMARY KEY,
            display_name TEXT NOT NULL,
            tenant_name TEXT NOT NULL DEFAULT 'Crematorio Vinzer Pet',
            opt_out_keyword TEXT NOT NULL DEFAULT 'STOPNOT',
            opt_out_footer_template TEXT NOT NULL,
            opt_out_confirmation_text TEXT NOT NULL,
            enable_opt_out_footer INTEGER NOT NULL DEFAULT 1,
            enable_auto_reactions INTEGER NOT NULL DEFAULT 0,
            enable_spintax INTEGER NOT NULL DEFAULT 0,
            quiet_hours_start TEXT NOT NULL DEFAULT '08:30',
            quiet_hours_end TEXT NOT NULL DEFAULT '21:30',
            updated_at TEXT NOT NULL
        )
        """)
        cursor.execute("""
        CREATE TABLE IF NOT EXISTS workflow_stages (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            category_key TEXT NOT NULL,
            tenant_code TEXT DEFAULT 'default',
            stage_order INTEGER NOT NULL DEFAULT 1,
            stage_code TEXT NOT NULL,
            stage_name TEXT NOT NULL,
            stage_description TEXT,
            message_template TEXT NOT NULL,
            is_final INTEGER NOT NULL DEFAULT 0,
            created_at TEXT NOT NULL
        )
        """)
        cursor.execute("""
        CREATE TABLE IF NOT EXISTS tenants (
            tenant_code TEXT PRIMARY KEY,
            tenant_name TEXT NOT NULL,
            category_key TEXT NOT NULL DEFAULT 'crematorio',
            instance_name TEXT NOT NULL DEFAULT 'sandbox_wsp',
            vinzer_endpoint_url TEXT,
            opt_out_keyword TEXT NOT NULL DEFAULT 'STOPNOT',
            opt_out_footer_template TEXT NOT NULL,
            enable_opt_out_footer INTEGER NOT NULL DEFAULT 1,
            last_synced_at TEXT,
            created_at TEXT NOT NULL,
            updated_at TEXT NOT NULL
        )
        """)
        cursor.execute("""
        CREATE TABLE IF NOT EXISTS accounts (
            account_code TEXT PRIMARY KEY,
            external_ref TEXT UNIQUE NOT NULL,
            tenant_name TEXT NOT NULL,
            channel_mode TEXT NOT NULL DEFAULT 'shared_pro',
            channel_name TEXT NOT NULL DEFAULT 'vinzer_pro_shared',
            status TEXT NOT NULL DEFAULT 'active',
            tenant_phone TEXT,
            fallback_to_shared INTEGER NOT NULL DEFAULT 0,
            quiet_hours_json TEXT,
            webhook_url TEXT,
            webhook_secret TEXT,
            created_at TEXT NOT NULL,
            updated_at TEXT NOT NULL
        )
        """)
        cursor.execute("""
        CREATE TABLE IF NOT EXISTS account_opt_outs (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            account_code TEXT NOT NULL,
            phone TEXT NOT NULL,
            opted_out INTEGER NOT NULL DEFAULT 1,
            keyword_used TEXT,
            opted_out_at TEXT,
            opted_in_at TEXT,
            UNIQUE(account_code, phone)
        )
        """)
        cursor.execute("""
        CREATE TABLE IF NOT EXISTS v1_messages (
            message_id TEXT PRIMARY KEY,
            idempotency_key TEXT UNIQUE,
            account_code TEXT NOT NULL,
            external_ref TEXT,
            order_id TEXT,
            channel_name TEXT NOT NULL,
            channel_used TEXT DEFAULT 'shared_pro',
            to_phone TEXT NOT NULL,
            template_name TEXT,
            rendered_text TEXT NOT NULL,
            event_at TEXT,
            status TEXT NOT NULL DEFAULT 'queued',
            provider_message_id TEXT,
            quoted_message_id TEXT,
            error_detail TEXT,
            attempts INTEGER DEFAULT 0,
            created_at TEXT NOT NULL,
            sent_at TEXT,
            delivered_at TEXT,
            read_at TEXT,
            updated_at TEXT NOT NULL
        )
        """)
        cursor.execute("""
        CREATE TABLE IF NOT EXISTS inbound_auto_replies (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            phone TEXT NOT NULL,
            channel_name TEXT NOT NULL,
            account_code TEXT,
            replied_at TEXT NOT NULL
        )
        """)
        cursor.execute("""
        CREATE TABLE IF NOT EXISTS completed_orders (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            order_id TEXT NOT NULL,
            account_code TEXT NOT NULL DEFAULT '',
            phone TEXT,
            completed_at TEXT NOT NULL,
            UNIQUE(account_code, order_id)
        )
        """)
        cursor.execute("""
        CREATE TABLE IF NOT EXISTS v1_events (
            event_id TEXT PRIMARY KEY,
            event_type TEXT NOT NULL,
            account_code TEXT,
            payload_json TEXT NOT NULL,
            status TEXT NOT NULL DEFAULT 'pending',
            attempts INTEGER DEFAULT 0,
            last_error TEXT,
            created_at TEXT NOT NULL,
            delivered_at TEXT
        )
        """)
        cursor.execute("""
        CREATE TABLE IF NOT EXISTS opt_out_suppression (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            phone_hash TEXT NOT NULL,
            account_code TEXT,
            opted_out_at TEXT NOT NULL,
            UNIQUE(phone_hash, account_code)
        )
        """)
        cursor.execute("""
        CREATE TABLE IF NOT EXISTS test_whitelist (
            phone TEXT PRIMARY KEY,
            label TEXT NOT NULL,
            is_active INTEGER NOT NULL DEFAULT 1,
            created_at TEXT NOT NULL
        )
        """)
        cursor.execute("""
        CREATE TABLE IF NOT EXISTS api_clients (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            client_code TEXT UNIQUE NOT NULL,
            name TEXT NOT NULL,
            category TEXT NOT NULL DEFAULT 'crematorios',
            api_key TEXT UNIQUE NOT NULL,
            admin_key TEXT UNIQUE NOT NULL,
            webhook_url TEXT,
            webhook_secret TEXT,
            webhook_secret_fallback TEXT,
            assigned_channel TEXT DEFAULT 'vinzer_pro_shared',
            assigned_number TEXT DEFAULT '',
            status TEXT NOT NULL DEFAULT 'active',
            created_at TEXT NOT NULL,
            updated_at TEXT NOT NULL
        )
        """)
        cursor.execute("""
        CREATE TABLE IF NOT EXISTS dashboard_users (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            username TEXT UNIQUE NOT NULL,
            password_hash TEXT NOT NULL,
            role TEXT DEFAULT 'admin' NOT NULL,
            created_at TEXT NOT NULL,
            updated_at TEXT NOT NULL
        )
        """)
        cursor.execute("CREATE INDEX IF NOT EXISTS idx_dashboard_users_uname ON dashboard_users(username)")
        cursor.execute("""
        CREATE TABLE IF NOT EXISTS broadcast_groups (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            group_code TEXT UNIQUE NOT NULL,
            group_jid TEXT NOT NULL,
            client_code TEXT DEFAULT 'global',
            instance_name TEXT NOT NULL,
            subject TEXT NOT NULL,
            description TEXT,
            invite_code TEXT,
            invite_url TEXT,
            announce_only INTEGER DEFAULT 1 NOT NULL,
            default_template_code TEXT DEFAULT 'asistencia_sedes',
            invited_emails_json TEXT DEFAULT '[]',
            status TEXT DEFAULT 'active' NOT NULL,
            created_at TEXT NOT NULL,
            updated_at TEXT NOT NULL
        )
        """)
        cursor.execute("CREATE INDEX IF NOT EXISTS idx_broadcast_groups_code ON broadcast_groups(group_code)")
        cursor.execute("CREATE INDEX IF NOT EXISTS idx_broadcast_groups_jid ON broadcast_groups(group_jid)")
        cursor.execute("CREATE INDEX IF NOT EXISTS idx_broadcast_groups_client ON broadcast_groups(client_code, status)")
        cursor.execute("""
        CREATE TABLE IF NOT EXISTS broadcast_templates (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            template_code TEXT UNIQUE NOT NULL,
            name TEXT NOT NULL,
            category TEXT DEFAULT 'empresarial' NOT NULL,
            render_mode TEXT DEFAULT 'both' NOT NULL,
            text_template TEXT NOT NULL,
            html_template TEXT NOT NULL,
            theme_config_json TEXT DEFAULT '{}',
            sample_payload_json TEXT DEFAULT '{}',
            created_at TEXT NOT NULL,
            updated_at TEXT NOT NULL
        )
        """)
        cursor.execute("CREATE INDEX IF NOT EXISTS idx_broadcast_templates_code ON broadcast_templates(template_code)")
        cursor.execute("""
        CREATE TABLE IF NOT EXISTS broadcast_dispatches (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            dispatch_id TEXT UNIQUE NOT NULL,
            group_code TEXT NOT NULL,
            group_jid TEXT NOT NULL,
            instance_name TEXT NOT NULL,
            template_code TEXT,
            send_mode TEXT NOT NULL,
            payload_json TEXT,
            rendered_text TEXT,
            render_time_ms INTEGER DEFAULT 0,
            status TEXT NOT NULL,
            provider_message_id TEXT,
            error_detail TEXT,
            created_at TEXT NOT NULL
        )
        """)
        cursor.execute("CREATE INDEX IF NOT EXISTS idx_broadcast_dispatches_group ON broadcast_dispatches(group_code, created_at DESC)")
        cursor.execute("CREATE INDEX IF NOT EXISTS idx_broadcast_dispatches_created ON broadcast_dispatches(created_at DESC)")
        cursor.execute("""
        CREATE TABLE IF NOT EXISTS broadcast_pull_tasks (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            task_code TEXT UNIQUE NOT NULL,
            group_code TEXT NOT NULL,
            name TEXT NOT NULL,
            endpoint_url TEXT NOT NULL,
            http_method TEXT DEFAULT 'GET' NOT NULL,
            headers_json TEXT DEFAULT '{}',
            payload_json TEXT DEFAULT '{}',
            schedule_time TEXT DEFAULT '08:00' NOT NULL,
            schedule_days TEXT DEFAULT '1,2,3,4,5,6,7' NOT NULL,
            timezone TEXT DEFAULT 'America/Santiago' NOT NULL,
            template_code TEXT DEFAULT 'asistencia_sedes' NOT NULL,
            send_mode TEXT DEFAULT 'both' NOT NULL,
            is_active INTEGER DEFAULT 1 NOT NULL,
            last_run_at TEXT,
            last_run_status TEXT,
            last_run_result TEXT,
            created_at TEXT NOT NULL,
            updated_at TEXT NOT NULL
        )
        """)
        cursor.execute("CREATE INDEX IF NOT EXISTS idx_broadcast_pull_tasks_group ON broadcast_pull_tasks(group_code)")
        cursor.execute("CREATE INDEX IF NOT EXISTS idx_broadcast_pull_tasks_active ON broadcast_pull_tasks(is_active)")
        cursor.execute("""
        CREATE TABLE IF NOT EXISTS ai_providers (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            provider_code TEXT UNIQUE NOT NULL,
            provider_type TEXT NOT NULL,
            name TEXT NOT NULL,
            api_key TEXT NOT NULL,
            base_url TEXT DEFAULT '',
            model_name TEXT NOT NULL,
            temperature REAL DEFAULT 0.2 NOT NULL,
            max_tokens INTEGER DEFAULT 1500 NOT NULL,
            extra_config_json TEXT DEFAULT '{}',
            is_active INTEGER DEFAULT 1 NOT NULL,
            is_default INTEGER DEFAULT 0 NOT NULL,
            created_at TEXT NOT NULL,
            updated_at TEXT NOT NULL
        )
        """)
        cursor.execute("CREATE INDEX IF NOT EXISTS idx_ai_providers_code ON ai_providers(provider_code)")
        cursor.execute("CREATE INDEX IF NOT EXISTS idx_ai_providers_type ON ai_providers(provider_type)")
        for alter_sql in [
            "ALTER TABLE broadcast_groups ADD COLUMN default_send_mode TEXT DEFAULT 'both'",
            "ALTER TABLE workflow_stages ADD COLUMN tenant_code TEXT DEFAULT 'default'",
            "ALTER TABLE contacts ADD COLUMN opted_out INTEGER DEFAULT 0",
            "ALTER TABLE contacts ADD COLUMN opted_out_at TEXT",
            "ALTER TABLE contacts ADD COLUMN opt_out_keyword_used TEXT",
            "ALTER TABLE accounts ADD COLUMN status TEXT DEFAULT 'active'",
            "ALTER TABLE accounts ADD COLUMN tenant_phone TEXT",
            "ALTER TABLE accounts ADD COLUMN fallback_to_shared INTEGER DEFAULT 0",
            "ALTER TABLE accounts ADD COLUMN quiet_hours_json TEXT",
            "ALTER TABLE accounts ADD COLUMN webhook_secret_fallback TEXT",
            "ALTER TABLE accounts ADD COLUMN template_set TEXT DEFAULT 'clasico_v1'",
            "ALTER TABLE accounts ADD COLUMN system_messages_json TEXT",
            "ALTER TABLE accounts ADD COLUMN bot_name TEXT DEFAULT 'Moon'",
            "ALTER TABLE accounts ADD COLUMN environment TEXT DEFAULT 'sandbox'",
            "ALTER TABLE tenants ADD COLUMN system_messages_json TEXT",
            "ALTER TABLE v1_messages ADD COLUMN channel_used TEXT DEFAULT 'shared_pro'",
            "ALTER TABLE v1_messages ADD COLUMN quoted_message_id TEXT",
            "ALTER TABLE v1_messages ADD COLUMN scheduled_for TEXT",
            "ALTER TABLE v1_messages ADD COLUMN metadata_json TEXT",
            "ALTER TABLE v1_messages ADD COLUMN fallback_applied INTEGER DEFAULT 0",
            "ALTER TABLE v1_messages ADD COLUMN payload_hash TEXT",
            "ALTER TABLE clients_orders ADD COLUMN category_key TEXT DEFAULT 'crematorio'",
            "ALTER TABLE clients_orders ADD COLUMN tenant_code TEXT DEFAULT 'san_roque'",
            "ALTER TABLE clients_orders ADD COLUMN tenant_name TEXT DEFAULT 'Crematorio San Roque'",
            "ALTER TABLE clients_orders ADD COLUMN current_stage_code TEXT DEFAULT 'step_reception'",
            "ALTER TABLE clients_orders ADD COLUMN current_stage_name TEXT DEFAULT 'Recepción e Ingreso'",
            "ALTER TABLE clients_orders ADD COLUMN stages_history_json TEXT DEFAULT '{}'",
            "ALTER TABLE api_clients ADD COLUMN proxy_enabled INTEGER DEFAULT 0",
            "ALTER TABLE api_clients ADD COLUMN proxy_host TEXT DEFAULT ''",
            "ALTER TABLE api_clients ADD COLUMN proxy_port TEXT DEFAULT ''",
            "ALTER TABLE api_clients ADD COLUMN proxy_protocol TEXT DEFAULT 'http'",
            "ALTER TABLE api_clients ADD COLUMN proxy_username TEXT DEFAULT ''",
            "ALTER TABLE api_clients ADD COLUMN proxy_password TEXT DEFAULT ''",
            "ALTER TABLE broadcast_dispatches ADD COLUMN idempotency_key TEXT",
            "CREATE INDEX IF NOT EXISTS idx_broadcast_dispatches_idemp ON broadcast_dispatches(idempotency_key)",
            "CREATE INDEX IF NOT EXISTS idx_v1_messages_acc_order_status ON v1_messages(account_code, order_id, status)",
            "CREATE INDEX IF NOT EXISTS idx_v1_messages_sched ON v1_messages(status, scheduled_for)",
            "CREATE INDEX IF NOT EXISTS idx_v1_events_status ON v1_events(status, created_at)"
        ]:
            try:
                cursor.execute(alter_sql)
            except Exception:
                pass
        conn.commit()
        conn.close()
        print("[DATABASE] SQLite (sandbox.db) inicializado.")

    seed_default_categories_and_stages()
    seed_default_api_clients()
    seed_default_whitelist()
    seed_default_admin_user()
    seed_default_broadcast_templates()

