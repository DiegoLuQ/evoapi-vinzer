export interface ApiClient {
  id: number;
  client_code: string;
  name: string;
  category: string;
  api_key: string;
  admin_key: string;
  webhook_url?: string;
  webhook_secret?: string;
  webhook_secret_fallback?: string;
  assigned_channel: string;
  assigned_number: string;
  proxy_enabled?: boolean | number;
  proxy_host?: string;
  proxy_port?: string;
  proxy_protocol?: string;
  proxy_username?: string;
  proxy_password?: string;
  status: 'active' | 'suspended' | 'revoked';
  created_at: string;
  updated_at: string;
}

export interface CreateApiClientPayload {
  name: string;
  category: string;
  assigned_channel: string;
  assigned_number: string;
  webhook_url?: string;
  proxy_enabled?: boolean;
  proxy_host?: string;
  proxy_port?: string;
  proxy_protocol?: string;
  proxy_username?: string;
  proxy_password?: string;
}

export interface UpdateApiClientPayload {
  name?: string;
  category?: string;
  assigned_channel?: string;
  assigned_number?: string;
  webhook_url?: string;
  proxy_enabled?: boolean;
  proxy_host?: string;
  proxy_port?: string;
  proxy_protocol?: string;
  proxy_username?: string;
  proxy_password?: string;
}

export interface Tenant {
  tenant_code: string;
  tenant_name: string;
  category_key: string;
  instance_name: string;
  vinzer_endpoint_url?: string;
  opt_out_keyword: string;
  opt_out_footer_template: string;
  enable_opt_out_footer: number;
}

export interface WorkflowStage {
  id: number;
  category_key: string;
  tenant_code: string;
  stage_order: number;
  stage_code: string;
  stage_name: string;
  stage_description?: string;
  message_template: string;
  is_final: number;
}

export interface SystemAlert {
  id: number;
  instance: string;
  alert_type: string;
  severity: 'info' | 'warning' | 'critical';
  title: string;
  message: string;
  is_resolved: number;
  created_at: string;
}

export interface ChatMessage {
  id: number;
  phone: string;
  direction: 'incoming' | 'outgoing';
  content_text: string;
  media_type: string;
  reaction_emoji?: string;
  created_at: string;
}

export interface AuditLog {
  id: number;
  recipient: string;
  action?: string;
  message_type?: string;
  content?: string;
  spintax_variation?: string;
  delay_ms?: number;
  delay_applied_ms?: number;
  status: string;
  created_at: string;
  contact_name?: string;
  pet_name?: string;
}

export interface ChannelSession {
  name: string;
  state: 'open' | 'connecting' | 'close' | 'disconnected';
  phone?: string;
  is_backup?: boolean;
}

export interface CrematorioAccount {
  account_code: string;
  external_ref: string;
  tenant_name: string;
  channel_mode: string;
  channel_name: string;
  status: string;
  environment?: 'sandbox' | 'production' | string;
  bot_name?: string;
  tenant_phone?: string;
  fallback_to_shared?: boolean | number;
  quiet_hours_json?: string | any;
  deferred_count?: number;
  created_at: string;
  updated_at: string;
}

export interface AccountChatConversation {
  phone: string;
  client_name?: string;
  pet_name?: string;
  order_id?: string;
  is_blocked: boolean;
  blocked_at?: string;
  last_message: string;
  last_message_at: string;
  last_direction: 'incoming' | 'outgoing' | string;
  total_messages: number;
}

export interface WhitelistItem {
  phone: string;
  label: string;
  is_active: number | boolean;
  created_at: string;
}

export interface BroadcastGroup {
  id: number;
  group_code: string;
  group_jid: string;
  client_code: string;
  instance_name: string;
  subject: string;
  description?: string;
  invite_code?: string;
  invite_url?: string;
  qr_base64?: string;
  announce_only: boolean;
  default_template_code: string;
  default_send_mode?: 'both' | 'text' | 'image' | string;
  invited_emails: string[];
  participants?: string[];
  status: string;
  created_at: string;
  updated_at: string;
}

export interface BroadcastTemplate {
  id: number;
  template_code: string;
  name: string;
  category: string;
  render_mode: 'image' | 'text' | 'both' | string;
  text_template: string;
  html_template: string;
  theme_config?: Record<string, any>;
  sample_payload?: Record<string, any>;
  created_at: string;
  updated_at: string;
}

export interface BroadcastDispatch {
  id?: number;
  dispatch_id: string;
  group_code: string;
  group_jid: string;
  instance_name: string;
  template_code: string;
  send_mode: string;
  payload?: Record<string, any>;
  rendered_text: string;
  render_time_ms: number;
  status: 'sent' | 'simulated' | 'failed' | string;
  provider_message_id?: string;
  error_detail?: string;
  created_at: string;
}

export interface BroadcastPullTask {
  id?: number;
  task_code: string;
  group_code: string;
  name: string;
  endpoint_url: string;
  http_method: string;
  headers?: Record<string, any>;
  payload?: Record<string, any>;
  schedule_time: string;
  schedule_days: string;
  timezone: string;
  template_code: string;
  send_mode: string;
  is_active: boolean;
  last_run_at?: string;
  last_run_status?: string;
  last_run_result?: string;
  created_at: string;
  updated_at: string;
}

export interface AiCatalogItem {
  type: string;
  label: string;
  protocol: string;
  default_base_url: string;
  models: string[];
  description: string;
}

export interface AiProvider {
  id?: number;
  provider_code: string;
  provider_type: string;
  name: string;
  api_key: string;
  api_key_masked?: string;
  has_api_key?: boolean;
  base_url: string;
  model_name: string;
  temperature: number;
  max_tokens: number;
  extra_config?: Record<string, any>;
  is_active: boolean;
  is_default: boolean;
  created_at: string;
  updated_at: string;
}

