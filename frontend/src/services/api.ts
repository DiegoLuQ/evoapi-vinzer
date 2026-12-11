import type { ApiClient, CreateApiClientPayload, UpdateApiClientPayload, Tenant, ChatMessage, AuditLog, SystemAlert, CrematorioAccount, WhitelistItem, AccountChatConversation, BroadcastGroup, BroadcastTemplate, BroadcastDispatch, BroadcastPullTask } from '../types';

// Interceptor global para inyectar token JWT Bearer en todas las llamadas al backend
const _nativeFetch = window.fetch;
window.fetch = async function (input: RequestInfo | URL, init?: RequestInit): Promise<Response> {
  const token = localStorage.getItem('evoapi_token');
  let newInit = init || {};
  if (token) {
    const headers = new Headers(newInit.headers || {});
    if (!headers.has('Authorization')) {
      headers.set('Authorization', `Bearer ${token}`);
    }
    newInit = { ...newInit, headers };
  }
  const res = await _nativeFetch(input, newInit);
  if (res.status === 401 && !String(input).includes('/api/auth/')) {
    localStorage.removeItem('evoapi_token');
    window.dispatchEvent(new Event('evoapi_unauthorized'));
  }
  return res;
};

export const api = {
  // --- Autenticación y Sesión de Administrador ---
  async login(username: string, password: string): Promise<{ success: boolean; token: string; user: { username: string; role: string } }> {
    const res = await fetch('/api/auth/login', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ username, password }),
    });
    if (!res.ok) {
      const err = await res.json().catch(() => ({}));
      throw new Error(err.detail || 'Usuario o contraseña incorrectos');
    }
    const data = await res.json();
    if (data.token) {
      localStorage.setItem('evoapi_token', data.token);
    }
    return data;
  },

  async logout(): Promise<void> {
    try {
      await fetch('/api/auth/logout', { method: 'POST' });
    } catch (_) {}
    localStorage.removeItem('evoapi_token');
  },

  async getMe(): Promise<{ username: string; role: string } | null> {
    const token = localStorage.getItem('evoapi_token');
    if (!token) return null;
    try {
      const res = await fetch('/api/auth/me');
      if (!res.ok) return null;
      const data = await res.json();
      return data.user || null;
    } catch (_) {
      return null;
    }
  },
  // --- B2B Platform Clients & API Keys (DB) ---
  async getClients(): Promise<ApiClient[]> {
    const res = await fetch('/api/ui/clients');
    if (!res.ok) throw new Error('Error al cargar clientes');
    return res.json();
  },

  async getAccounts(): Promise<CrematorioAccount[]> {
    const res = await fetch('/api/ui/accounts');
    if (!res.ok) return [];
    return res.json();
  },

  async clearAllAccounts(): Promise<boolean> {
    const res = await fetch('/api/ui/accounts', { method: 'DELETE' });
    return res.ok;
  },

  async deleteAccount(accountCode: string): Promise<boolean> {
    const res = await fetch(`/api/ui/accounts/${accountCode}`, { method: 'DELETE' });
    return res.ok;
  },

  async createClient(payload: CreateApiClientPayload): Promise<{ success: boolean; client: ApiClient }> {
    const res = await fetch('/api/ui/clients', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify(payload),
    });
    if (!res.ok) throw new Error('Error al crear plataforma');
    return res.json();
  },

  async updateClient(clientCode: string, payload: UpdateApiClientPayload): Promise<{ success: boolean; client: ApiClient }> {
    const res = await fetch(`/api/ui/clients/${clientCode}`, {
      method: 'PUT',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify(payload),
    });
    if (!res.ok) throw new Error('Error al actualizar plataforma');
    return res.json();
  },

  async updateClientStatus(clientCode: string, status: 'active' | 'suspended' | 'revoked'): Promise<boolean> {
    const res = await fetch(`/api/ui/clients/${clientCode}/status`, {
      method: 'PATCH',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ status }),
    });
    return res.ok;
  },

  async deleteClient(clientCode: string): Promise<boolean> {
    const res = await fetch(`/api/ui/clients/${clientCode}`, {
      method: 'DELETE',
    });
    return res.ok;
  },

  async regenerateClientKeys(clientCode: string): Promise<ApiClient> {
    const res = await fetch(`/api/ui/clients/${clientCode}/regenerate-keys`, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ regenerate_api: true, regenerate_admin: false, regenerate_webhook: false }),
    });
    const data = await res.json();
    return data.client;
  },

  async testSendClient(clientCode: string): Promise<any> {
    const res = await fetch(`/api/ui/clients/${clientCode}/test-send`, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
    });
    const data = await res.json();
    if (!res.ok) throw new Error(data.detail || 'Error al enviar mensaje de prueba');
    return data;
  },

  // --- Instances & WhatsApp Sessions ---
  async getInstances() {
    const res = await fetch('/api/instances');
    if (!res.ok) return { instances: [] };
    return res.json();
  },

  async createInstance(instanceName: string) {
    const res = await fetch('/api/instances', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({
        instance_name: instanceName,
        reject_call: true,
        msg_call: 'Este número solo recibe notificaciones automáticas.',
        proxy_enabled: false
      }),
    });
    return res.json();
  },

  async getQr(instanceName: string) {
    const res = await fetch(`/api/instances/${instanceName}/connect`);
    return res.json();
  },

  async logoutInstance(instanceName: string) {
    const res = await fetch(`/api/instances/${instanceName}/logout`, { method: 'POST' });
    return res.json();
  },

  async deleteInstance(instanceName: string) {
    const res = await fetch(`/api/instances/${instanceName}`, { method: 'DELETE' });
    return res.json();
  },

  // --- Engine Version & Updates ---
  async checkEngineVersion(force: boolean = false) {
    const res = await fetch(`/api/engine/version-check?force=${force}`);
    if (!res.ok) return null;
    return res.json();
  },

  async updateEngine() {
    const res = await fetch('/api/engine/update', { method: 'POST' });
    if (!res.ok) throw new Error('Error al ejecutar actualización del motor Evolution API');
    return res.json();
  },

  async changePassword(currentPassword: string, newPassword: string): Promise<void> {
    const res = await fetch('/api/auth/change-password', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ current_password: currentPassword, new_password: newPassword }),
    });
    const data = await res.json().catch(() => ({}));
    if (!res.ok) {
      throw new Error(typeof data.detail === 'string' ? data.detail : 'No se pudo cambiar la contraseña.');
    }
    localStorage.setItem('evoapi_token', data.token);
  },

  // --- Health, Sessions & Alerts ---
  async getHealth() {
    const res = await fetch('/v1/health');
    if (!res.ok) return null;
    return res.json();
  },

  async getAlerts(): Promise<SystemAlert[]> {
    const res = await fetch('/api/alerts/active');
    if (!res.ok) return [];
    return res.json();
  },

  async resolveAlert(id: number): Promise<boolean> {
    const res = await fetch(`/api/alerts/${id}/resolve`, { method: 'POST' });
    return res.ok;
  },

  // --- Tenants & Workflow Stages ---
  async getWorkflowAccounts(): Promise<any[]> {
    const res = await fetch('/api/ui/workflow-accounts');
    if (!res.ok) return [];
    const data = await res.json();
    return data.accounts || [];
  },

  async getTenants(): Promise<Tenant[]> {
    const res = await fetch('/api/tenants');
    if (!res.ok) return [];
    const data = await res.json();
    if (Array.isArray(data)) return data;
    if (data && Array.isArray(data.tenants)) return data.tenants;
    return [];
  },

  async getWorkflowStages(targetCode: string = 'vinzer_base'): Promise<any> {
    const res = await fetch(`/api/ui/workflow-stages?target_code=${targetCode}`);
    if (!res.ok) return { stages: [] };
    return res.json();
  },

  async saveWorkflowStages(payload: { account_code: string; opt_out_keyword?: string; opt_out_footer_template?: string; stages: any[] }): Promise<boolean> {
    const res = await fetch('/api/ui/workflow-stages', {
      method: 'PUT',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify(payload),
    });
    return res.ok;
  },

  // --- Chat & Forensic Logs ---
  async getChatHistory(phone: string): Promise<ChatMessage[]> {
    const res = await fetch(`/api/chat/${phone}`);
    if (!res.ok) return [];
    return res.json();
  },

  async sendChatMessage(phone: string, message: string, options: { account_code?: string; from_instance?: string } = {}) {
    const res = await fetch(`/api/chat/${phone}/send`, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ message, ...options }),
    });
    const data = await res.json().catch(() => ({}));
    if (!res.ok || !data.success) {
      throw new Error(typeof data.detail === 'string' ? data.detail : 'WhatsApp no aceptó el mensaje. Revisa que la línea esté conectada.');
    }
    return data;
  },

  async getAuditLogs(): Promise<AuditLog[]> {
    const res = await fetch('/api/logs');
    if (!res.ok) return [];
    return res.json();
  },

  // --- Whitelist de Pruebas en Vivo ---
  async getWhitelist(): Promise<WhitelistItem[]> {
    const res = await fetch('/api/ui/whitelist');
    if (!res.ok) return [];
    const data = await res.json();
    return data.whitelist || [];
  },

  async addWhitelistNumber(phone: string, label: string): Promise<any> {
    const res = await fetch('/api/ui/whitelist', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ phone, label }),
    });
    return res.json();
  },

  async removeWhitelistNumber(phone: string): Promise<boolean> {
    const res = await fetch(`/api/ui/whitelist/${phone}`, { method: 'DELETE' });
    return res.ok;
  },

  async toggleWhitelistNumber(phone: string): Promise<any> {
    const res = await fetch(`/api/ui/whitelist/${phone}/toggle`, { method: 'PATCH' });
    return res.json();
  },

  async resetSandboxContext(phone?: string): Promise<any> {
    const url = phone ? `/api/ui/reset-sandbox-context?phone=${encodeURIComponent(phone)}` : '/api/ui/reset-sandbox-context';
    const res = await fetch(url, { method: 'POST' });
    return res.json();
  },

  async flushDeferredMessages(accountCode: string): Promise<any> {
    const res = await fetch(`/api/ui/accounts/${accountCode}/flush-deferred`, { method: 'POST' });
    const data = await res.json();
    if (!res.ok) throw new Error(data.detail || data.message || 'Error liberando mensajes diferidos');
    return data;
  },

  // --- Asignación de Canal / Chip y Entorno a Crematorio ---
  async assignAccountChannel(accountCode: string, payload: { channel_mode: string; channel_name?: string; fallback_to_shared?: boolean; tenant_phone?: string; schedule_mode?: string; environment?: string }): Promise<any> {
    const res = await fetch(`/api/ui/accounts/${accountCode}/channel`, {
      method: 'PUT',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify(payload),
    });
    return res.json();
  },

  async toggleAccountEnvironment(accountCode: string, environment?: 'sandbox' | 'production'): Promise<any> {
    const res = await fetch(`/api/ui/accounts/${accountCode}/environment`, {
      method: 'PATCH',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify(environment ? { environment } : {}),
    });
    if (!res.ok) {
      const err = await res.json().catch(() => ({}));
      throw new Error(err.detail || 'Error al cambiar entorno de la cuenta');
    }
    return res.json();
  },

  async testSendAccount(accountCode: string): Promise<any> {
    const res = await fetch(`/api/ui/accounts/${accountCode}/test-send`, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' }
    });
    if (!res.ok) {
      const err = await res.json().catch(() => ({}));
      throw new Error(err.detail || 'Error al enviar mensaje de prueba');
    }
    return res.json();
  },

  async saveSystemMessages(accountCode: string, messages: Record<string, string>): Promise<any> {
    const res = await fetch('/api/ui/workflow-system-messages', {
      method: 'PUT',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ account_code: accountCode, messages }),
    });
    return res.json();
  },

  // --- Chats e Historial por Crematorio & Bloqueo ---
  async getAccountChats(accountCode: string): Promise<AccountChatConversation[]> {
    const res = await fetch(`/api/ui/accounts/${accountCode}/chats`);
    if (!res.ok) return [];
    return res.json();
  },

  async getAccountChatHistory(accountCode: string, phone: string): Promise<any> {
    const res = await fetch(`/api/ui/accounts/${accountCode}/chats/${phone}`);
    if (!res.ok) return { messages: [] };
    return res.json();
  },

  async toggleAccountContactBlock(accountCode: string, phone: string, block?: boolean): Promise<any> {
    const res = await fetch(`/api/ui/accounts/${accountCode}/contacts/${phone}/toggle-block`, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify(block !== undefined ? { block } : {}),
    });
    if (!res.ok) {
      const err = await res.json().catch(() => ({}));
      throw new Error(err.detail || 'Error al actualizar bloqueo');
    }
    return res.json();
  },

  async downloadDatabaseBackup(): Promise<void> {
    const res = await fetch('/api/ui/database/backup');
    if (!res.ok) {
      const err = await res.json().catch(() => ({}));
      throw new Error(err.detail || 'Error al generar la copia de seguridad de la base de datos');
    }
    const blob = await res.blob();
    const disposition = res.headers.get('Content-Disposition');
    let filename = `backup_db_${new Date().toISOString().replace(/[:.]/g, '-').slice(0, 19)}.sql`;
    if (disposition && disposition.includes('filename=')) {
      const match = disposition.match(/filename="?([^";]+)"?/);
      if (match && match[1]) filename = match[1];
    }
    const url = window.URL.createObjectURL(blob);
    const a = document.createElement('a');
    a.href = url;
    a.download = filename;
    document.body.appendChild(a);
    a.click();
    window.URL.revokeObjectURL(url);
    document.body.removeChild(a);
  },

  // --- Módulo 3: Grupos de Difusión Corporativos & Reportería PNG (Broadcast B2B) ---
  async getBroadcastGroups(): Promise<BroadcastGroup[]> {
    const res = await fetch('/api/ui/broadcast/groups');
    if (!res.ok) return [];
    return res.json();
  },

  async createBroadcastGroup(payload: {
    subject: string;
    description?: string;
    group_code?: string;
    group_jid?: string;
    instance_name?: string;
    client_code?: string;
    announce_only?: boolean;
    default_template_code?: string;
    invite_emails?: string[];
  }): Promise<any> {
    const res = await fetch('/api/ui/broadcast/groups', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify(payload),
    });
    if (!res.ok) {
      const err = await res.json().catch(() => ({}));
      throw new Error(err.detail || 'Error al crear grupo de difusión');
    }
    return res.json();
  },

  async deleteBroadcastGroup(groupCode: string): Promise<boolean> {
    const res = await fetch(`/api/ui/broadcast/groups/${groupCode}`, { method: 'DELETE' });
    return res.ok;
  },

  async updateBroadcastGroup(groupCode: string, payload: {
    subject?: string;
    description?: string;
    client_code?: string;
    announce_only?: boolean;
    instance_name?: string;
    default_template_code?: string;
    default_send_mode?: 'both' | 'text' | 'image';
  }): Promise<any> {
    const res = await fetch(`/api/ui/broadcast/groups/${groupCode}`, {
      method: 'PUT',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify(payload),
    });
    if (!res.ok) {
      const err = await res.json().catch(() => ({}));
      throw new Error(err.detail || 'Error al actualizar grupo de difusión');
    }
    return res.json();
  },

  async syncBroadcastGroup(groupCode: string): Promise<any> {
    const res = await fetch(`/api/ui/broadcast/groups/${groupCode}/sync`, { method: 'POST' });
    if (!res.ok) throw new Error('Error al sincronizar grupo con WhatsApp');
    return res.json();
  },

  async sendBroadcastGroupInviteEmail(groupCode: string, emails: string[]): Promise<any> {
    const res = await fetch(`/api/ui/broadcast/groups/${groupCode}/invite-email`, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ emails }),
    });
    if (!res.ok) {
      const err = await res.json().catch(() => ({}));
      throw new Error(err.detail || 'Error al enviar invitación por correo');
    }
    return res.json();
  },

  async getBroadcastTemplates(): Promise<BroadcastTemplate[]> {
    const res = await fetch('/api/ui/broadcast/templates');
    if (!res.ok) return [];
    return res.json();
  },

  async previewBroadcastReport(payload: {
    group_code?: string;
    template_code?: string;
    mode?: string;
    title?: string;
    subtitle?: string;
    data?: Record<string, any>;
    custom_html?: string;
    custom_text?: string;
  }): Promise<any> {
    const res = await fetch('/api/ui/broadcast/preview', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify(payload),
    });
    if (!res.ok) {
      const err = await res.json().catch(() => ({}));
      throw new Error(err.detail || 'Error al generar vista previa del reporte');
    }
    return res.json();
  },

  async publishBroadcastReport(payload: {
    group_code?: string;
    group_jid?: string;
    instance_name?: string;
    template_code?: string;
    mode?: string;
    title?: string;
    subtitle?: string;
    data?: Record<string, any>;
    custom_html?: string;
    custom_text?: string;
  }): Promise<any> {
    const res = await fetch('/api/ui/broadcast/publish', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify(payload),
    });
    if (!res.ok) {
      const err = await res.json().catch(() => ({}));
      throw new Error(err.detail || 'Error al publicar reporte en el grupo');
    }
    return res.json();
  },

  async getBroadcastDispatches(groupCode?: string): Promise<BroadcastDispatch[]> {
    const q = groupCode ? `?group_code=${encodeURIComponent(groupCode)}` : '';
    const res = await fetch(`/api/ui/broadcast/dispatches${q}`);
    if (!res.ok) return [];
    return res.json();
  },

  async getBroadcastPullTasks(groupCode?: string): Promise<BroadcastPullTask[]> {
    const q = groupCode ? `?group_code=${encodeURIComponent(groupCode)}` : '';
    const res = await fetch(`/api/ui/broadcast/pull-tasks${q}`);
    if (!res.ok) return [];
    return res.json();
  },

  async createBroadcastPullTask(payload: {
    group_code: string;
    name: string;
    endpoint_url: string;
    http_method?: string;
    headers?: Record<string, any>;
    payload?: Record<string, any>;
    schedule_time?: string;
    schedule_days?: string;
    timezone?: string;
    template_code?: string;
    send_mode?: string;
    is_active?: boolean;
  }): Promise<{ success: boolean; task: BroadcastPullTask }> {
    const res = await fetch('/api/ui/broadcast/pull-tasks', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify(payload),
    });
    if (!res.ok) {
      const err = await res.json().catch(() => ({}));
      throw new Error(err.detail || 'Error al crear la tarea de consulta PULL');
    }
    return res.json();
  },

  async updateBroadcastPullTask(taskCode: string, payload: Partial<BroadcastPullTask>): Promise<{ success: boolean; task: BroadcastPullTask }> {
    const res = await fetch(`/api/ui/broadcast/pull-tasks/${taskCode}`, {
      method: 'PUT',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify(payload),
    });
    if (!res.ok) {
      const err = await res.json().catch(() => ({}));
      throw new Error(err.detail || 'Error al actualizar la tarea PULL');
    }
    return res.json();
  },

  async deleteBroadcastPullTask(taskCode: string): Promise<boolean> {
    const res = await fetch(`/api/ui/broadcast/pull-tasks/${taskCode}`, { method: 'DELETE' });
    return res.ok;
  },

  async runBroadcastPullTask(taskCode: string): Promise<any> {
    const res = await fetch(`/api/ui/broadcast/pull-tasks/${taskCode}/run`, {
      method: 'POST',
    });
    if (!res.ok) {
      const err = await res.json().catch(() => ({}));
      throw new Error(err.detail || 'Error al ejecutar la tarea PULL');
    }
    return res.json();
  },

  async testPullEndpoint(payload: {
    endpoint_url: string;
    http_method?: string;
    headers?: Record<string, any>;
    payload?: Record<string, any>;
    group_code?: string;
    template_code?: string;
    send_mode?: string;
  }): Promise<any> {
    const res = await fetch('/api/ui/broadcast/pull-tasks/test-endpoint', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify(payload),
    });
    if (!res.ok) {
      const err = await res.json().catch(() => ({}));
      throw new Error(err.detail || 'Error al probar el endpoint externo');
    }
    return res.json();
  },

  async upsertBroadcastTemplate(payload: {
    template_code: string;
    name: string;
    text_template: string;
    html_template?: string;
    category?: string;
    render_mode?: string;
    theme_config?: Record<string, any>;
    sample_payload?: Record<string, any>;
  }): Promise<any> {
    const res = await fetch('/api/ui/broadcast/templates', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify(payload),
    });
    if (!res.ok) {
      const err = await res.json().catch(() => ({}));
      throw new Error(err.detail || 'Error al guardar la plantilla');
    }
    return res.json();
  },

  // --- Proveedores IA & Auto-Mapeo JSON ---
  async getAiCatalog(): Promise<any[]> {
    const res = await fetch('/api/ui/ai/catalog');
    if (!res.ok) return [];
    const data = await res.json();
    return data.catalog || [];
  },

  async getAiProviders(): Promise<any[]> {
    const res = await fetch('/api/ui/ai/providers');
    if (!res.ok) return [];
    const data = await res.json();
    return data.providers || [];
  },

  async saveAiProvider(payload: {
    provider_code?: string;
    provider_type: string;
    name: string;
    api_key: string;
    base_url: string;
    model_name: string;
    temperature: number;
    max_tokens: number;
    extra_config?: Record<string, any>;
    is_active: boolean;
    is_default: boolean;
  }): Promise<any> {
    const isUpdate = Boolean(payload.provider_code);
    const url = isUpdate ? `/api/ui/ai/providers/${payload.provider_code}` : '/api/ui/ai/providers';
    const res = await fetch(url, {
      method: isUpdate ? 'PUT' : 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify(payload),
    });
    const data = await res.json().catch(() => ({}));
    if (!res.ok) throw new Error(data.detail || 'Error al guardar proveedor IA');
    return data;
  },

  async setDefaultAiProvider(providerCode: string): Promise<any> {
    const res = await fetch(`/api/ui/ai/providers/${providerCode}/default`, { method: 'POST' });
    const data = await res.json().catch(() => ({}));
    if (!res.ok) throw new Error(data.detail || 'Error al fijar proveedor predeterminado');
    return data;
  },

  async testAiProvider(providerCode: string): Promise<any> {
    const res = await fetch(`/api/ui/ai/providers/${providerCode}/test`, { method: 'POST' });
    const data = await res.json().catch(() => ({}));
    if (!res.ok) throw new Error(data.detail || 'Fallo al probar conexión IA');
    return data;
  },

  async deleteAiProvider(providerCode: string): Promise<boolean> {
    const res = await fetch(`/api/ui/ai/providers/${providerCode}`, { method: 'DELETE' });
    return res.ok;
  },

  async autoMapBroadcastWithAi(payload: {
    sample_json: Record<string, any>;
    instruction?: string;
    provider_code?: string;
    company_name?: string;
  }): Promise<any> {
    const res = await fetch('/api/ui/ai/auto-map-broadcast', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify(payload),
    });
    const data = await res.json().catch(() => ({}));
    if (!res.ok) throw new Error(data.detail || 'Error al auto-mapear JSON con IA');
    return data;
  },

  async generatePushAgentSpec(payload: {
    requirement: string;
    group_code: string;
    group_subject?: string;
    publish_url?: string;
    api_key?: string;
    client_name?: string;
    provider_code?: string;
  }): Promise<any> {
    const res = await fetch('/api/ui/ai/generate-push-spec', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify(payload),
    });
    const data = await res.json().catch(() => ({}));
    if (!res.ok) throw new Error(data.detail || 'Error al generar instrucción con IA');
    return data;
  },

  async getBroadcastGroupParticipants(groupCode: string): Promise<any> {
    const res = await fetch(`/api/ui/broadcast/groups/${groupCode}/participants`);
    const data = await res.json().catch(() => ({}));
    if (!res.ok) throw new Error(data.detail || 'Error obteniendo miembros del grupo');
    return data;
  },

  async updateBroadcastGroupParticipant(
    groupCode: string,
    action: 'add' | 'remove' | 'promote' | 'demote',
    phone: string
  ): Promise<any> {
    const res = await fetch(`/api/ui/broadcast/groups/${groupCode}/participants`, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ action, phone }),
    });
    const data = await res.json().catch(() => ({}));
    if (!res.ok) throw new Error(data.detail || 'Error actualizando participante del grupo');
    return data;
  },

  async factoryResetSystem(payload: {
    confirm_text: string;
    wipe_clients: boolean;
    wipe_ai_providers: boolean;
    wipe_whitelist: boolean;
  }): Promise<any> {
    const res = await fetch('/api/ui/system/factory-reset', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify(payload),
    });
    const data = await res.json().catch(() => ({}));
    if (!res.ok) throw new Error(data.detail || 'Error al reiniciar el sistema');
    return data;
  },

  async getSystemDiagnostics(): Promise<any> {
    const res = await fetch('/api/ui/system/diagnostics');
    const data = await res.json().catch(() => ({}));
    if (!res.ok) throw new Error(data.detail || 'Error al diagnosticar el sistema');
    return data;
  },
};
