"""
Esquemas Pydantic y DTOs unificados para EvoAPI Gateway.
Centraliza todos los modelos de request y response utilizados por la API pública, B2B y Dashboard.
"""
from typing import Optional, List, Dict, Any
from pydantic import BaseModel, Field


# ==============================================================================
# 1. Autenticación y Dashboard
# ==============================================================================

class LoginRequest(BaseModel):
    username: str
    password: str


class ChangePasswordRequest(BaseModel):
    current_password: str
    new_password: str


# ==============================================================================
# 2. Contrato B2B /v1/ Vinzer SaaS
# ==============================================================================

class V1CreateAccountRequest(BaseModel):
    external_ref: str
    tenant_name: str
    channel_mode: Optional[str] = "shared_pro"
    channel_name: Optional[str] = None
    status: Optional[str] = "active"
    tenant_phone: Optional[str] = None
    fallback_to_shared: Optional[bool] = False
    quiet_hours_json: Optional[str] = None
    webhook_url: Optional[str] = None
    webhook_secret: Optional[str] = None
    webhook_secret_fallback: Optional[str] = None
    template_set: Optional[str] = "clasico_v1"
    bot_name: Optional[str] = "Moon"
    environment: Optional[str] = "sandbox"
    stages: Optional[List[Dict[str, Any]]] = None
    opt_out_keyword: Optional[str] = "STOPNOT"
    opt_out_footer_template: Optional[str] = None


class V1AccountWorkflowSyncRequest(BaseModel):
    opt_out_keyword: Optional[str] = "STOPNOT"
    opt_out_footer_template: Optional[str] = None
    stages: List[Dict[str, Any]]


class V1PatchAccountRequest(BaseModel):
    tenant_name: Optional[str] = None
    channel_mode: Optional[str] = None
    channel_name: Optional[str] = None
    status: Optional[str] = None
    tenant_phone: Optional[str] = None
    fallback_to_shared: Optional[bool] = None
    quiet_hours_json: Optional[str] = None
    webhook_url: Optional[str] = None
    webhook_secret: Optional[str] = None
    webhook_secret_fallback: Optional[str] = None
    template_set: Optional[str] = None
    bot_name: Optional[str] = None
    environment: Optional[str] = None


class V1SandboxInboundRequest(BaseModel):
    phone: Optional[str] = None
    from_phone: Optional[str] = Field(default=None, alias="from")
    text: str
    instance: Optional[str] = None
    channel: Optional[str] = None
    account_code: Optional[str] = None
    push_name: Optional[str] = "Familia"
    quoted_message_id: Optional[str] = None


class V1SimulateInboundRequest(BaseModel):
    phone: Optional[str] = None
    from_phone: Optional[str] = Field(default=None, alias="from")
    text: str
    push_name: Optional[str] = "Familia"
    channel: Optional[str] = "sandbox_wsp"
    account_code: Optional[str] = None


class V1SharedSwitchRequest(BaseModel):
    target_instance: str


class V1MessageMetadata(BaseModel):
    order_id: Optional[str] = None
    event_at: Optional[str] = None
    step_code: Optional[str] = None
    is_final: Optional[bool] = False
    send_now: Optional[bool] = False
    urgent: Optional[bool] = False


class V1TemplatePreviewRequest(BaseModel):
    template: str
    variables: Dict[str, Any]
    include_opt_out_footer: Optional[bool] = False
    tenant_name: Optional[str] = None
    account_code: Optional[str] = None
    event_at: Optional[str] = None
    timezone: Optional[str] = "America/Santiago"
    template_set: Optional[str] = None


class V1SendMessageRequest(BaseModel):
    account_code: Optional[str] = None
    external_ref: Optional[str] = None
    to: str
    template: Optional[str] = None
    template_set: Optional[str] = None
    reply_to: Optional[str] = None
    message: Optional[str] = None
    variables: Optional[Dict[str, Any]] = None
    include_opt_out_footer: Optional[bool] = False
    send_now: Optional[bool] = None
    is_final: Optional[bool] = None
    timezone: Optional[str] = "America/Santiago"
    metadata: Optional[Dict[str, Any]] = None


class V1OptOutRequest(BaseModel):
    keyword: Optional[str] = "BAJA"
    reason: Optional[str] = "manual_api"


class V1OptInRequest(BaseModel):
    account_code: Optional[str] = None
    reason: Optional[str] = "family_activation"
    inbound_message_id: Optional[str] = None


# ==============================================================================
# 3. Plataformas API Externas / Socios B2B
# ==============================================================================

class CreateApiClientRequest(BaseModel):
    name: str = Field(..., description="Nombre de la plataforma o socio")
    category: Optional[str] = Field(default="crematorios", description="Categoría de negocio")
    webhook_url: Optional[str] = Field(default=None, description="URL pública donde recibe webhooks")
    assigned_channel: Optional[str] = Field(default="vinzer_pro_shared", description="Instancia WhatsApp asignada")
    assigned_number: Optional[str] = Field(default="", description="Número de WhatsApp asignado")
    proxy_enabled: Optional[bool] = Field(default=False, description="Activa o desactiva proxy dedicado")
    proxy_host: Optional[str] = Field(default="", description="Host del proxy ISP")
    proxy_port: Optional[str] = Field(default="", description="Puerto del proxy")
    proxy_protocol: Optional[str] = Field(default="http", description="Protocolo (http, socks5)")
    proxy_username: Optional[str] = Field(default="", description="Usuario del proxy")
    proxy_password: Optional[str] = Field(default="", description="Contraseña del proxy")


class UpdateApiClientRequest(BaseModel):
    name: Optional[str] = None
    category: Optional[str] = None
    assigned_channel: Optional[str] = None
    assigned_number: Optional[str] = None
    webhook_url: Optional[str] = None
    proxy_enabled: Optional[bool] = None
    proxy_host: Optional[str] = None
    proxy_port: Optional[str] = None
    proxy_protocol: Optional[str] = None
    proxy_username: Optional[str] = None
    proxy_password: Optional[str] = None


class UpdateApiClientStatusRequest(BaseModel):
    status: str = Field(..., description="Nuevo estado: active, suspended o revoked")


class RegenerateApiClientKeysRequest(BaseModel):
    regenerate_api: Optional[bool] = True
    regenerate_admin: Optional[bool] = False
    regenerate_webhook: Optional[bool] = False


# ==============================================================================
# 4. Gestión de Instancias y Canales WhatsApp
# ==============================================================================

class CreateInstanceRequest(BaseModel):
    instance_name: str
    proxy_enabled: bool = False
    proxy_host: Optional[str] = ""
    proxy_port: Optional[str] = ""
    proxy_protocol: Optional[str] = "http"
    proxy_username: Optional[str] = ""
    proxy_password: Optional[str] = ""
    reject_call: bool = False
    msg_call: Optional[str] = ""


class UpdateInstanceConfigRequest(BaseModel):
    proxy_enabled: bool = False
    proxy_host: Optional[str] = ""
    proxy_port: Optional[str] = ""
    proxy_protocol: Optional[str] = "http"
    proxy_username: Optional[str] = ""
    proxy_password: Optional[str] = ""
    reject_call: bool = False
    msg_call: Optional[str] = ""
    groups_ignore: bool = True
    always_online: bool = False
    read_messages: bool = False
    read_status: bool = False
    sync_full_history: bool = False


class SimulateDisconnectRequest(BaseModel):
    instance_name: Optional[str] = None
    reason: Optional[str] = "Simulación de caducidad de sesión (Escenario 2: 14 días o actualización)"


# ==============================================================================
# 5. Grupos de WhatsApp Básicos y Alertas
# ==============================================================================

class CreateGroupRequest(BaseModel):
    subject: str
    participants: List[str]
    description: Optional[str] = ""
    from_instance: Optional[str] = None


class SendGroupAlertRequest(BaseModel):
    group_jid: str
    message: str
    mention_all: Optional[bool] = False
    from_instance: Optional[str] = None


# ==============================================================================
# 6. Endpoints UI Dashboard
# ==============================================================================

class AddWhitelistNumberRequest(BaseModel):
    phone: str
    label: Optional[str] = "Número de Prueba"


class AssignAccountChannelRequest(BaseModel):
    channel_mode: str  # 'shared_pro' | 'dedicated_ultra'
    channel_name: Optional[str] = None
    fallback_to_shared: Optional[bool] = False
    tenant_phone: Optional[str] = None
    schedule_mode: Optional[str] = "diurnal"  # 'diurnal' | '24_7'
    environment: Optional[str] = None  # 'sandbox' | 'production'


class AccountEnvironmentRequest(BaseModel):
    environment: Optional[str] = None


class SaveWorkflowStagesUIRequest(BaseModel):
    account_code: str
    opt_out_keyword: Optional[str] = "STOPNOT"
    opt_out_footer_template: Optional[str] = None
    stages: List[Dict[str, Any]]


class SaveSystemMessagesUIRequest(BaseModel):
    account_code: str
    messages: Dict[str, str]


class ToggleBlockRequest(BaseModel):
    block: Optional[bool] = None


class SendMediaRequest(BaseModel):
    phone: str
    from_instance: Optional[str] = None
    caption: Optional[str] = ""


class SendDirectChatRequest(BaseModel):
    message: str
    from_instance: Optional[str] = None
    account_code: Optional[str] = None


# ==============================================================================
# 7. Módulo de Difusión Masiva (Broadcast) PUSH y PULL
# ==============================================================================

class CreateBroadcastGroupPayload(BaseModel):
    subject: str
    description: Optional[str] = "Canal Oficial Automatizado de Reportes (Solo Lectura)"
    group_code: Optional[str] = None
    group_jid: Optional[str] = None
    instance_name: Optional[str] = None
    client_code: Optional[str] = "global"
    participants: Optional[List[str]] = Field(default_factory=list)
    announce_only: Optional[bool] = True
    default_template_code: Optional[str] = "asistencia_sedes"
    invite_emails: Optional[List[str]] = Field(default_factory=list)


class BroadcastInviteEmailPayload(BaseModel):
    emails: List[str]


class BroadcastTemplatePayload(BaseModel):
    template_code: str
    name: str
    category: Optional[str] = "empresarial"
    render_mode: Optional[str] = "both"
    text_template: str
    html_template: Optional[str] = ""
    theme_config: Optional[Dict[str, Any]] = None
    sample_payload: Optional[Dict[str, Any]] = None


class BroadcastPublishPayload(BaseModel):
    group_code: Optional[str] = None
    group_jid: Optional[str] = None
    account_code: Optional[str] = None
    instance_name: Optional[str] = None
    template_code: Optional[str] = "asistencia_sedes"
    mode: Optional[str] = "both"  # 'image', 'text', 'both'
    send_mode: Optional[str] = None
    title: Optional[str] = None
    subtitle: Optional[str] = None
    data: Optional[Dict[str, Any]] = Field(default_factory=dict)
    json_payload: Optional[Dict[str, Any]] = None
    custom_html: Optional[str] = None
    custom_text: Optional[str] = None
    idempotency_key: Optional[str] = None
    metadata: Optional[Dict[str, Any]] = None


class BroadcastPullTaskCreatePayload(BaseModel):
    group_code: str
    name: str
    endpoint_url: str
    http_method: Optional[str] = "GET"
    headers: Optional[Dict[str, Any]] = None
    payload: Optional[Dict[str, Any]] = None
    schedule_time: Optional[str] = "08:00"
    schedule_days: Optional[str] = "1,2,3,4,5,6,7"
    timezone: Optional[str] = "America/Santiago"
    template_code: Optional[str] = "asistencia_sedes"
    send_mode: Optional[str] = "both"
    is_active: Optional[bool] = True


class BroadcastPullTaskUpdatePayload(BaseModel):
    name: Optional[str] = None
    endpoint_url: Optional[str] = None
    http_method: Optional[str] = None
    headers: Optional[Dict[str, Any]] = None
    payload: Optional[Dict[str, Any]] = None
    schedule_time: Optional[str] = None
    schedule_days: Optional[str] = None
    timezone: Optional[str] = None
    template_code: Optional[str] = None
    send_mode: Optional[str] = None
    is_active: Optional[bool] = None


class PullEndpointTestPayload(BaseModel):
    endpoint_url: str
    http_method: Optional[str] = "GET"
    headers: Optional[Dict[str, Any]] = None
    payload: Optional[Dict[str, Any]] = None
    group_code: Optional[str] = None
    template_code: Optional[str] = "asistencia_sedes"
    send_mode: Optional[str] = "both"


# ==============================================================================
# 8. Modelos de Prototipo / Sandbox Local
# ==============================================================================

class CreateClientRequest(BaseModel):
    client_name: str
    client_phone: str
    pet_name: str
    category_key: Optional[str] = "crematorio"
    tenant_code: Optional[str] = "san_roque"
    tenant_name: Optional[str] = None


class SyncVinzerEndpointRequest(BaseModel):
    vinzer_endpoint_url: Optional[str] = None
    workflow_json: Optional[Dict[str, Any]] = None


class CreateStageRequest(BaseModel):
    stage_name: str
    stage_description: Optional[str] = ""
    message_template: str
    stage_code: Optional[str] = None
    stage_order: Optional[int] = None
    is_final: Optional[bool] = False
    tenant_code: Optional[str] = "san_roque"


class UpdateStageRequest(BaseModel):
    stage_name: Optional[str] = None
    stage_description: Optional[str] = None
    message_template: Optional[str] = None
    stage_code: Optional[str] = None
    stage_order: Optional[int] = None
    is_final: Optional[bool] = None


class PhaseTriggerRequest(BaseModel):
    custom_message: Optional[str] = None
    from_instance: Optional[str] = None
    stage_id: Optional[int] = None
    stage_name: Optional[str] = None
    tenant_name: Optional[str] = None


class UpdateCategoryConfigRequest(BaseModel):
    display_name: Optional[str] = None
    tenant_name: Optional[str] = None
    opt_out_keyword: Optional[str] = None
    opt_out_footer_template: Optional[str] = None
    opt_out_confirmation_text: Optional[str] = None
    enable_opt_out_footer: Optional[bool] = True
    enable_auto_reactions: Optional[bool] = False
    enable_spintax: Optional[bool] = False
    quiet_hours_start: Optional[str] = "08:30"
    quiet_hours_end: Optional[str] = "21:30"
