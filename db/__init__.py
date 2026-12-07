"""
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
    is_courtesy_or_acknowledgment,
    mark_v1_order_completed, is_v1_order_completed, delete_completed_order,
    has_order_sent_previous_notifications, format_account_output
)

from db.v1_gateway import (
    _generate_prefixed_id, upsert_account, patch_account, get_account,
    get_account_by_external_ref, get_account_by_channel_name, get_account_by_name,
    list_accounts,
    get_account_stats, hash_phone_for_suppression, set_account_opt_out,
    is_contact_opted_out_for_account, _enrich_v1_message, supersede_deferred_messages,
    create_v1_message, get_v1_message_by_idempotency, get_v1_message,
    update_v1_message_status, get_v1_message_by_provider_id,
    get_last_v1_context_for_phone, resolve_inbound_routing,
    should_send_inbound_auto_reply, record_inbound_auto_reply,
    has_customer_interacted_in_last_24h, get_accounts_messaging_phone_in_days,
    create_v1_event, update_v1_event_status, list_v1_events, get_v1_event,
    delete_account_data, delete_contact_data, prune_old_technical_logs,
    generate_db_backup_sql, is_internal_system_phone, reset_sandbox_test_context,
    count_deferred_messages_by_account, release_deferred_messages
)

from db.admin import (
    list_api_clients, get_api_client_by_code, get_api_client_by_api_key, get_api_client_by_admin_key,
    create_api_client, update_api_client_status, regenerate_api_client_keys,
    update_api_client, delete_api_client,
    get_whitelist_numbers, add_whitelist_number, remove_whitelist_number, toggle_whitelist_number,
    is_phone_whitelisted, update_account_channel, toggle_account_environment,
    hash_password, verify_password, get_dashboard_user_by_username, update_dashboard_user_password, authenticate_dashboard_user
)

from db.broadcast import (
    list_broadcast_templates, get_broadcast_template, upsert_broadcast_template,
    _format_broadcast_group_row, list_broadcast_groups, get_broadcast_group,
    create_broadcast_group_record, update_broadcast_group_record, delete_broadcast_group_record,
    record_broadcast_dispatch, list_broadcast_dispatches, get_broadcast_dispatch_by_idempotency,
    get_broadcast_dispatch_by_provider_id, update_broadcast_dispatch_status,
    _format_broadcast_pull_task, list_broadcast_pull_tasks, get_broadcast_pull_task,
    create_broadcast_pull_task, update_broadcast_pull_task, delete_broadcast_pull_task,
    record_pull_task_execution
)

from db.ai_providers import (
    list_ai_providers, get_ai_provider, get_default_ai_provider,
    upsert_ai_provider, set_default_ai_provider, delete_ai_provider
)
