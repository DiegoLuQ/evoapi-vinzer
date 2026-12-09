import { useState, useEffect } from 'react';
import { Key, Plus, Copy, Check, RotateCw, Pause, Play, Shield, Building2, Globe, Database, Pencil, Network, Trash2, ArrowRight, Smartphone, QrCode, Send, Download, X } from 'lucide-react';
import { api } from '../services/api';
import type { ApiClient, UpdateApiClientPayload } from '../types';

interface PlatformClientsTabProps {
  onSelectPlatform?: (client: ApiClient) => void;
  onGoToSessions?: () => void;
}

export const PlatformClientsTab: React.FC<PlatformClientsTabProps> = ({ onSelectPlatform, onGoToSessions }) => {
  const [clients, setClients] = useState<ApiClient[]>([]);
  const [instances, setInstances] = useState<any[]>([]);
  const [loading, setLoading] = useState(true);
  const [copiedId, setCopiedId] = useState<string | null>(null);
  
  // Modal de Creación
  const [modalOpen, setModalOpen] = useState(false);
  const [formData, setFormData] = useState({
    name: '',
    category: 'crematorios',
    assigned_channel: '',
    assigned_number: '',
    webhook_url: '',
    proxy_enabled: false,
    proxy_protocol: 'http',
    proxy_host: '',
    proxy_port: '',
    proxy_username: '',
    proxy_password: '',
  });

  const [testingClientCode, setTestingClientCode] = useState<string | null>(null);
  const [testFeedback, setTestFeedback] = useState<{ type: 'success' | 'error'; message: string } | null>(null);
  const [downloadingBackup, setDownloadingBackup] = useState(false);
  const [credsModalClient, setCredsModalClient] = useState<ApiClient | null>(null);

  const handleDownloadBackup = async () => {
    try {
      setDownloadingBackup(true);
      await api.downloadDatabaseBackup();
      setTestFeedback({ type: 'success', message: 'Copia de seguridad SQL descargada exitosamente.' });
    } catch (err: any) {
      setTestFeedback({ type: 'error', message: err?.message || 'Error al descargar la copia de seguridad de BD' });
    } finally {
      setDownloadingBackup(false);
    }
  };

  const handleTestSend = async (client: ApiClient) => {
    try {
      setTestingClientCode(client.client_code);
      setTestFeedback(null);
      const res = await api.testSendClient(client.client_code);
      setTestFeedback({
        type: 'success',
        message: `✅ Prueba exitosa para ${client.name}: mensaje enviado por WhatsApp a +${res.target_phone} (${res.target_label}).`
      });
      setTimeout(() => setTestFeedback(null), 8000);
    } catch (err: any) {
      setTestFeedback({
        type: 'error',
        message: `❌ Error en prueba de ${client.name}: ${err.message}`
      });
    } finally {
      setTestingClientCode(null);
    }
  };

  // Modal de Edición
  const [editModalOpen, setEditModalOpen] = useState(false);
  const [editingClient, setEditingClient] = useState<ApiClient | null>(null);
  const [editFormData, setEditFormData] = useState<UpdateApiClientPayload>({
    name: '',
    category: 'crematorios',
    assigned_channel: '',
    assigned_number: '',
    webhook_url: '',
    proxy_enabled: false,
    proxy_protocol: 'http',
    proxy_host: '',
    proxy_port: '',
    proxy_username: '',
    proxy_password: '',
  });

  const loadClients = async () => {
    try {
      setLoading(true);
      const [clientsData, instancesData] = await Promise.all([
        api.getClients(),
        api.getInstances(),
      ]);
      setClients(Array.isArray(clientsData) ? clientsData : []);
      setInstances(instancesData?.instances || []);
    } catch (err) {
      console.error(err);
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    loadClients();
  }, []);

  const copyText = (text: string, id: string) => {
    navigator.clipboard.writeText(text);
    setCopiedId(id);
    setTimeout(() => setCopiedId(null), 1800);
  };

  const copyFullCard = (client: ApiClient) => {
    const isProxy = Boolean(client.proxy_enabled);
    const networkSummary = isProxy
      ? `Proxy ISP Dedicado:   ${client.proxy_protocol || 'http'}://${client.proxy_host}:${client.proxy_port}`
      : `IP Servidor / Red:    201.236.24.178 (Telefónica Empresas Chile - Fibra ISP Estática Local)`;

    const gatewayUrl = typeof window !== 'undefined' ? window.location.origin : 'https://gateway-evoapi.vinzer.cl';

    const summary = `FICHA DE INTEGRACIÓN EVOAPI
=======================================================
Plataforma:            ${client.name} (${client.category.toUpperCase()})
Código Identificador:  ${client.client_code}
URL Base EvoAPI:       ${gatewayUrl}
Red / Salida ISP:      ${networkSummary}
API Key (Uso Diario):   ${client.api_key}
Admin Key (SuperAdmin):${client.admin_key}
Webhook Secret (HMAC): ${client.webhook_secret || 'No configurado'}
Webhook URL Registrada:${client.webhook_url || 'http://localhost:8000/api/public/webhooks/evoapi'}
Número Asignado:       ${client.assigned_number}
Canal WhatsApp:        ${client.assigned_channel}
=======================================================`;
    copyText(summary, `card-${client.client_code}`);
    alert(`¡Ficha de integración para ${client.name} copiada al portapapeles!\nLista para entregar al equipo técnico.`);
  };

  const toggleStatus = async (client: ApiClient) => {
    const nextStatus = client.status === 'active' ? 'suspended' : 'active';
    if (!confirm(`¿Deseas cambiar el estado de ${client.name} a ${nextStatus.toUpperCase()}?`)) return;
    await api.updateClientStatus(client.client_code, nextStatus);
    loadClients();
  };

  const regenerateKeys = async (clientCode: string) => {
    if (!confirm(`ADVERTENCIA: ¿Regenerar API Key para ${clientCode}? La clave actual dejará de funcionar inmediatamente.`)) return;
    await api.regenerateClientKeys(clientCode);
    loadClients();
  };

  const handleDeleteClient = async (client: ApiClient) => {
    if (
      !confirm(
        `¿Eliminar definitivamente la plataforma '${client.name}' (${client.client_code}) y todas sus credenciales?\n\nEsta acción dejará el panel limpio y no se puede deshacer.`
      )
    ) {
      return;
    }
    try {
      setLoading(true);
      const ok = await api.deleteClient(client.client_code);
      if (ok) {
        setClients(clients.filter((c) => c.client_code !== client.client_code));
      } else {
        alert('Error al eliminar la plataforma.');
      }
    } catch (err: any) {
      alert('Error al eliminar: ' + err.message);
    } finally {
      setLoading(false);
    }
  };

  const openEditModal = (client: ApiClient) => {
    setEditingClient(client);
    setEditFormData({
      name: client.name || '',
      category: client.category || 'crematorios',
      assigned_channel: client.assigned_channel || '',
      assigned_number: client.assigned_number || '',
      webhook_url: client.webhook_url || '',
      proxy_enabled: Boolean(client.proxy_enabled),
      proxy_protocol: client.proxy_protocol || 'http',
      proxy_host: client.proxy_host || '',
      proxy_port: client.proxy_port || '',
      proxy_username: client.proxy_username || '',
      proxy_password: client.proxy_password || '',
    });
    setEditModalOpen(true);
  };

  const handleEditSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!editingClient) return;
    try {
      await api.updateClient(editingClient.client_code, editFormData);
      setEditModalOpen(false);
      setEditingClient(null);
      await loadClients();
    } catch (err: unknown) {
      const msg = err instanceof Error ? err.message : String(err);
      alert('Error al modificar plataforma: ' + msg);
    }
  };

  const activeInstances = instances.filter((i: any) => i.state === 'open' || i.connectionStatus === 'open');

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!formData.name.trim()) return;
    if (activeInstances.length === 0) {
      alert('Error: No puedes registrar una plataforma sin un número de WhatsApp activo. Conecta primero una línea en Sesiones WhatsApp.');
      return;
    }
    if (!formData.assigned_channel.trim()) {
      alert('Por favor selecciona una línea de WhatsApp activa para esta plataforma.');
      return;
    }
    await api.createClient(formData);
    setModalOpen(false);
    setFormData({
      name: '',
      category: 'crematorios',
      assigned_channel: '',
      assigned_number: '',
      webhook_url: '',
      proxy_enabled: false,
      proxy_protocol: 'http',
      proxy_host: '',
      proxy_port: '',
      proxy_username: '',
      proxy_password: '',
    });
    loadClients();
  };

  const activeCount = clients.filter((c) => c.status === 'active').length;
  const categoriesCount = new Set(clients.map((c) => c.category)).size;

  return (
    <div className="space-y-6">
      {/* Header bar */}
      <div className="bg-[#111827] rounded-2xl border border-slate-800 p-5 sm:p-6 shadow-xl flex flex-col md:flex-row md:items-center justify-between gap-4">
        <div>
          <h2 className="text-lg font-bold text-white flex items-center gap-2">
            <Key className="w-5 h-5 text-emerald-400" />
            Plataformas, Categorías & API Keys B2B
          </h2>
          <p className="text-xs text-slate-400 mt-1 max-w-2xl">
            Gestión de credenciales almacenadas de forma segura en Base de Datos. Cada plataforma tiene su categoría (*Crematorios, Veterinarias*), canal WhatsApp, configuración de Red/ISP y llaves criptográficas sin editar archivos <code className="text-sky-300">.env</code>.
          </p>
        </div>
        <div className="flex items-center gap-2.5 flex-wrap">
          <button
            onClick={loadClients}
            className="evo-btn-secondary text-xs px-3.5 py-2.5 flex items-center gap-2 cursor-pointer"
          >
            <RotateCw className={`w-3.5 h-3.5 ${loading ? 'animate-spin' : ''}`} />
            Refrescar
          </button>
          <button
            onClick={() => setModalOpen(true)}
            className="evo-btn-primary text-xs px-4 py-2.5 flex items-center gap-2 cursor-pointer"
          >
            <Plus className="w-4 h-4" />
            Nueva Plataforma B2B
          </button>
        </div>
      </div>

      {/* Metrics Cards */}
      <div className="grid grid-cols-2 lg:grid-cols-4 gap-3 sm:gap-4">
        <div className="bg-[#111827] rounded-2xl border border-slate-800 p-4">
          <p className="text-[11px] font-medium text-slate-400">Total Plataformas</p>
          <p className="text-2xl font-bold text-white mt-1">{clients.length}</p>
        </div>
        <div className="bg-[#111827] rounded-2xl border border-slate-800 p-4">
          <p className="text-[11px] font-medium text-slate-400">Plataformas Activas</p>
          <p className="text-2xl font-bold text-emerald-400 mt-1">{activeCount}</p>
        </div>
        <div className="bg-[#111827] rounded-2xl border border-slate-800 p-4">
          <p className="text-[11px] font-medium text-slate-400">Categorías de Negocio</p>
          <p className="text-2xl font-bold text-sky-400 mt-1">{categoriesCount}</p>
        </div>
        <div className="bg-[#111827] rounded-2xl border border-slate-800 p-4 flex flex-col justify-between">
          <div>
            <p className="text-[11px] font-medium text-slate-400">Almacenamiento Criptográfico</p>
            <p className="text-xs font-semibold text-slate-200 mt-1 flex items-center gap-1.5">
              <Database className="w-3.5 h-3.5 text-sky-400" /> PostgreSQL / SQLite (BD)
            </p>
          </div>
          <button
            onClick={handleDownloadBackup}
            disabled={downloadingBackup}
            className="mt-2.5 evo-btn-secondary inline-flex items-center justify-center gap-1.5 px-2.5 py-1.5 text-[11px] cursor-pointer disabled:opacity-50"
            title="Descargar volcado SQL completo de la base de datos"
          >
            <Download className={`w-3 h-3 text-sky-400 ${downloadingBackup ? 'animate-bounce' : ''}`} />
            <span>{downloadingBackup ? 'Descargando Backup...' : 'Descargar Backup SQL'}</span>
          </button>
        </div>
      </div>

      {/* Test Feedback Banner */}
      {testFeedback && (
        <div
          className={`p-3.5 rounded-2xl border text-xs font-medium flex items-center justify-between shadow-lg transition ${
            testFeedback.type === 'success'
              ? 'bg-emerald-500/10 border-emerald-500/30 text-emerald-300'
              : 'bg-rose-500/10 border-rose-500/30 text-rose-300'
          }`}
        >
          <span>{testFeedback.message}</span>
          <button
            onClick={() => setTestFeedback(null)}
            className="text-slate-400 hover:text-white ml-3 text-xs cursor-pointer"
          >
            ✕
          </button>
        </div>
      )}

      {/* Clients List */}
      <div className="space-y-4">
        {clients.length === 0 && !loading && (
          <div className="bg-[#111827] rounded-2xl border border-slate-800 p-12 text-center text-xs text-slate-500">
            No hay plataformas registradas aún. Haz clic en "Nueva Plataforma B2B".
          </div>
        )}

        {clients.map((client) => {
          const isActive = client.status === 'active';
          const isProxy = Boolean(client.proxy_enabled);
          const hasChannel = Boolean(client.assigned_channel && client.assigned_channel.trim() !== '');

          return (
            <div
              key={client.client_code}
              className="bg-[#111827] rounded-2xl border border-slate-800 p-5 shadow-lg space-y-4 hover:border-slate-700 transition"
            >
              <div className="flex flex-col lg:flex-row lg:items-center justify-between gap-3 border-b border-slate-800 pb-4">
                <div className="flex items-start sm:items-center gap-3">
                  <div className="w-10 h-10 rounded-xl bg-emerald-500/10 border border-emerald-500/25 flex items-center justify-center text-emerald-400 shrink-0">
                    <Building2 className="w-5 h-5" />
                  </div>
                  <div className="min-w-0">
                    <div className="flex items-center gap-2 flex-wrap">
                      <h3 className="text-base font-bold text-white">{client.name}</h3>
                      <span className="text-[11px] bg-[#0b1120] border border-slate-800 text-sky-300 px-2 py-0.5 rounded-md font-mono">
                        {client.client_code}
                      </span>
                      {isActive ? (
                        <span className="bg-emerald-500/10 text-emerald-400 border border-emerald-500/20 px-2 py-0.5 rounded-md text-[10px] font-semibold flex items-center gap-1">
                          <span className="w-1.5 h-1.5 rounded-full bg-emerald-400" /> ACTIVO
                        </span>
                      ) : (
                        <span className="bg-rose-500/10 text-rose-400 border border-rose-500/20 px-2 py-0.5 rounded-md text-[10px] font-semibold flex items-center gap-1">
                          <span className="w-1.5 h-1.5 rounded-full bg-rose-400" /> {client.status.toUpperCase()}
                        </span>
                      )}
                    </div>
                    <p className="text-xs text-slate-400 mt-1">
                      Categoría: <span className="text-sky-300 font-medium capitalize">{client.category}</span>
                      {' • '}
                      Canal WhatsApp:{' '}
                      {client.assigned_channel && client.assigned_number ? (
                        <>
                          <span className="font-mono text-slate-200">{client.assigned_channel}</span>{' '}
                          <span className="text-slate-400">({client.assigned_number})</span>
                        </>
                      ) : (
                        <span className="text-amber-400 font-semibold italic">Sin canal asignado (Pendiente de vincular)</span>
                      )}
                    </p>
                  </div>
                </div>

                <div className="flex items-center gap-2 flex-wrap shrink-0">
                  {onSelectPlatform && (
                    hasChannel ? (
                      <button
                        onClick={() => onSelectPlatform(client)}
                        className="evo-btn-primary text-xs px-3.5 py-1.5 flex items-center gap-1.5 cursor-pointer"
                        title={`Ingresar al espacio de trabajo de ${client.name}`}
                      >
                        <span>Ingresar a {client.name}</span>
                        <ArrowRight className="w-3.5 h-3.5" />
                      </button>
                    ) : (
                      <button
                        disabled
                        className="bg-[#0b1120] text-slate-500 border border-slate-800 text-xs px-3.5 py-1.5 rounded-xl flex items-center gap-1.5 cursor-not-allowed"
                        title="Debes vincular una línea WhatsApp activa antes de ingresar"
                      >
                        <Smartphone className="w-3.5 h-3.5 text-amber-400/60" />
                        <span>Vincular WhatsApp primero</span>
                      </button>
                    )
                  )}

                  <button
                    onClick={() => setCredsModalClient(client)}
                    className="evo-btn-secondary text-xs px-3 py-1.5 flex items-center gap-1.5 cursor-pointer"
                    title="Ver y copiar API Key, Admin Key y Webhook Secret"
                  >
                    <Key className="w-3.5 h-3.5 text-sky-400" />
                    Credenciales
                  </button>

                  <button
                    onClick={() => handleTestSend(client)}
                    disabled={!hasChannel || testingClientCode === client.client_code}
                    className={`text-xs px-3 py-1.5 rounded-xl transition flex items-center gap-1.5 font-medium ${
                      hasChannel
                        ? 'evo-btn-secondary cursor-pointer'
                        : 'bg-[#0b1120] text-slate-600 border border-slate-800 cursor-not-allowed'
                    }`}
                    title={hasChannel ? `Enviar mensaje de prueba a la Whitelist desde ${client.assigned_channel}` : 'Asigna una línea WhatsApp activa primero'}
                  >
                    <Send className="w-3.5 h-3.5 text-emerald-400" />
                    {testingClientCode === client.client_code ? 'Enviando...' : 'Probar'}
                  </button>

                  <button
                    onClick={() => openEditModal(client)}
                    className="evo-btn-secondary text-xs px-3 py-1.5 flex items-center gap-1.5 cursor-pointer"
                  >
                    <Pencil className="w-3.5 h-3.5 text-slate-300" />
                    Editar
                  </button>

                  <button
                    onClick={() => toggleStatus(client)}
                    className={`text-xs px-2.5 py-1.5 rounded-xl border transition flex items-center gap-1.5 cursor-pointer ${
                      isActive
                        ? 'bg-[#0b1120] hover:bg-amber-500/10 text-slate-300 hover:text-amber-300 border-slate-800 hover:border-amber-500/30'
                        : 'bg-emerald-500/10 hover:bg-emerald-500/20 text-emerald-300 border-emerald-500/30'
                    }`}
                    title={isActive ? 'Suspender plataforma' : 'Reactivar plataforma'}
                  >
                    {isActive ? (
                      <>
                        <Pause className="w-3.5 h-3.5" />
                        <span className="hidden sm:inline">Suspender</span>
                      </>
                    ) : (
                      <>
                        <Play className="w-3.5 h-3.5" />
                        <span className="hidden sm:inline">Reactivar</span>
                      </>
                    )}
                  </button>

                  <button
                    onClick={() => handleDeleteClient(client)}
                    className="text-slate-400 hover:text-rose-400 hover:bg-rose-500/10 p-1.5 rounded-xl border border-transparent hover:border-rose-500/25 transition cursor-pointer"
                    title="Eliminar plataforma y sus credenciales"
                  >
                    <Trash2 className="w-3.5 h-3.5" />
                  </button>
                </div>
              </div>

              {/* Network / ISP Salida Indicator */}
              <div className="bg-[#0b1120] rounded-xl p-3 border border-slate-800 flex flex-col sm:flex-row sm:items-center justify-between gap-2 text-[11px]">
                <div className="flex items-center gap-2 flex-wrap">
                  <Network className="w-4 h-4 text-sky-400 shrink-0" />
                  <span className="text-slate-400 font-medium">Red & Conexión ISP:</span>
                  {isProxy ? (
                    <span className="text-sky-300 font-mono bg-sky-500/10 border border-sky-500/20 px-2 py-0.5 rounded-md">
                      Proxy ISP Dedicado: {client.proxy_protocol || 'http'}://{client.proxy_host}:{client.proxy_port}
                    </span>
                  ) : (
                    <span className="text-emerald-300 font-mono bg-emerald-500/10 border border-emerald-500/20 px-2 py-0.5 rounded-md">
                      Telefónica Empresas Chile: 201.236.24.178 (Fibra ISP Estática Local)
                    </span>
                  )}
                </div>
                <div className="text-[10px] text-slate-500 shrink-0">
                  {isProxy ? 'Enrutado por Túnel Privado' : 'Sin Proxies Intermedios • IP Limpia'}
                </div>
              </div>

              {/* Footer info */}
              <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-2 text-[11px] text-slate-400 pt-0.5">
                <div className="truncate">
                  Webhook Target:{' '}
                  <code className="text-sky-300 font-mono">
                    {client.webhook_url || 'Usa webhook global de plataforma'}
                  </code>
                </div>
                <div className="flex items-center gap-3 shrink-0">
                  <button
                    onClick={() => copyFullCard(client)}
                    className="text-slate-300 hover:text-white flex items-center gap-1 cursor-pointer transition"
                  >
                    {copiedId === `card-${client.client_code}` ? (
                      <Check className="w-3 h-3 text-emerald-400" />
                    ) : (
                      <Copy className="w-3 h-3 text-sky-400" />
                    )}
                    Copiar Ficha
                  </button>
                  <button
                    onClick={() => regenerateKeys(client.client_code)}
                    className="text-amber-400 hover:text-amber-300 underline flex items-center gap-1 cursor-pointer"
                  >
                    <RotateCw className="w-3 h-3" /> Regenerar Llaves
                  </button>
                  <span className="text-slate-600">|</span>
                  <span>Alta: {client.created_at ? client.created_at.substring(0, 16) : '-'}</span>
                </div>
              </div>
            </div>
          );
        })}
      </div>

      {/* Modal Nueva Plataforma */}
      {modalOpen && (
        <div className="fixed inset-0 bg-slate-950/80 backdrop-blur-sm z-50 flex items-center justify-center p-4">
          <div className="bg-slate-800 border border-slate-700 rounded-2xl max-w-lg w-full p-6 shadow-2xl space-y-5 max-h-[90vh] overflow-y-auto">
            <div className="flex items-center justify-between border-b border-slate-700 pb-3">
              <h3 className="text-sm font-bold text-white flex items-center gap-2">
                <Plus className="w-4 h-4 text-amber-400" /> Registrar Plataforma / Socio B2B
              </h3>
              <button onClick={() => setModalOpen(false)} className="text-slate-400 hover:text-white text-lg">
                ✕
              </button>
            </div>

            {activeInstances.length === 0 ? (
              <div className="bg-amber-500/10 border border-amber-500/30 rounded-2xl p-6 text-center space-y-4">
                <div className="w-12 h-12 rounded-2xl bg-amber-500/20 text-amber-400 flex items-center justify-center mx-auto">
                  <Smartphone className="w-6 h-6" />
                </div>
                <div className="space-y-1.5">
                  <h4 className="text-sm font-bold text-white">Se requiere un número de WhatsApp activo</h4>
                  <p className="text-xs text-amber-200/90 max-w-sm mx-auto leading-relaxed">
                    No se puede registrar una Plataforma B2B sin un número de WhatsApp conectado. Primero debes vincular una línea física escaneando el código QR en la pestaña <strong>«1️⃣ Sesiones WhatsApp & Red»</strong>.
                  </p>
                </div>
                <div className="pt-2">
                  <button
                    type="button"
                    onClick={() => {
                      setModalOpen(false);
                      onGoToSessions?.();
                    }}
                    className="bg-emerald-500 hover:bg-emerald-400 text-slate-950 font-bold text-xs px-5 py-2.5 rounded-xl inline-flex items-center gap-2 transition cursor-pointer shadow-lg shadow-emerald-500/20"
                  >
                    <QrCode className="w-4 h-4" />
                    Ir a Sesiones & Conectar WhatsApp
                  </button>
                </div>
              </div>
            ) : (
              <form onSubmit={handleSubmit} className="space-y-4 text-xs">
                <div>
                  <label className="block text-slate-300 font-medium mb-1">Nombre de la Plataforma / Socio:</label>
                  <input
                    type="text"
                    required
                    placeholder="Ej: Vinzer SaaS Enterprise, Clínica Veterinaria Los Andes"
                    value={formData.name}
                    onChange={(e) => setFormData({ ...formData, name: e.target.value })}
                    className="w-full bg-slate-900 border border-slate-700 rounded-xl px-3 py-2 text-white placeholder-slate-500 focus:outline-none focus:border-amber-400"
                  />
                </div>

                <div className="grid grid-cols-2 gap-3">
                  <div>
                    <label className="block text-slate-300 font-medium mb-1">Categoría de Negocio:</label>
                    <select
                      value={formData.category}
                      onChange={(e) => setFormData({ ...formData, category: e.target.value })}
                      className="w-full bg-slate-900 border border-slate-700 rounded-xl px-3 py-2 text-white focus:outline-none focus:border-amber-400"
                    >
                      <option value="crematorios">Crematorios de Mascotas</option>
                      <option value="veterinarias">Clínicas Veterinarias</option>
                      <option value="colegios">Colegios / Instituciones</option>
                      <option value="ecommerce">E-Commerce / Delivery</option>
                      <option value="general">General / Corporativo</option>
                    </select>
                  </div>
                  <div>
                    <label className="block text-slate-300 font-medium mb-1">
                      Canal WhatsApp Activo <span className="text-amber-400">*</span>:
                    </label>
                    <select
                      required
                      value={formData.assigned_channel}
                      onChange={(e) => {
                        const ch = e.target.value;
                        const inst = activeInstances.find((x: any) => x.name === ch);
                        setFormData({
                          ...formData,
                          assigned_channel: ch,
                          assigned_number: inst?.phone_number ? `+${inst.phone_number}` : (inst?.name || ''),
                        });
                      }}
                      className="w-full bg-slate-900 border border-slate-700 rounded-xl px-3 py-2 text-white focus:outline-none focus:border-amber-400"
                    >
                      <option value="">-- Selecciona línea activa --</option>
                      {activeInstances.map((i: any) => (
                        <option key={i.name} value={i.name}>
                          {i.name} {i.phone_number ? `(+${i.phone_number})` : '(Conectado)'}
                        </option>
                      ))}
                    </select>
                  </div>
                </div>

                <div className="grid grid-cols-2 gap-3">
                  <div>
                    <label className="block text-slate-300 font-medium mb-1">Número Detectado:</label>
                    <input
                      type="text"
                      readOnly
                      placeholder="Se detecta automáticamente"
                      value={formData.assigned_number}
                      className="w-full bg-slate-950 border border-slate-700/60 rounded-xl px-3 py-2 text-emerald-400 font-mono focus:outline-none"
                    />
                  </div>
                  <div>
                    <label className="block text-slate-300 font-medium mb-1">Webhook URL de Destino:</label>
                    <input
                      type="url"
                      placeholder="http://localhost:8000/api/public/webhooks/evoapi"
                      value={formData.webhook_url}
                      onChange={(e) => setFormData({ ...formData, webhook_url: e.target.value })}
                      className="w-full bg-slate-900 border border-slate-700 rounded-xl px-3 py-2 text-white focus:outline-none focus:border-amber-400"
                    />
                  </div>
                </div>

              {/* ISP & Proxy Config */}
              <div className="bg-slate-900/60 p-3 rounded-xl border border-slate-700/60 space-y-3">
                <div className="flex items-center justify-between">
                  <div>
                    <span className="font-semibold text-slate-200 flex items-center gap-1.5">
                      <Network className="w-3.5 h-3.5 text-sky-400" /> Conexión & Enrutamiento ISP
                    </span>
                    <p className="text-[10px] text-slate-400">
                      Por defecto se usa la IP Fibra Telefónica Empresas Chile (201.236.24.178).
                    </p>
                  </div>
                  <label className="relative inline-flex items-center cursor-pointer">
                    <input
                      type="checkbox"
                      checked={formData.proxy_enabled}
                      onChange={(e) => setFormData({ ...formData, proxy_enabled: e.target.checked })}
                      className="sr-only peer"
                    />
                    <div className="w-9 h-5 bg-slate-700 peer-focus:outline-none rounded-full peer peer-checked:after:translate-x-full peer-checked:after:border-white after:content-[''] after:absolute after:top-[2px] after:left-[2px] after:bg-white after:border-slate-300 after:border after:rounded-full after:h-4 after:w-4 after:transition-all peer-checked:bg-purple-600"></div>
                  </label>
                </div>

                {formData.proxy_enabled && (
                  <div className="space-y-2 pt-2 border-t border-slate-700/60">
                    <div className="grid grid-cols-3 gap-2">
                      <div>
                        <label className="block text-[10px] text-slate-400 mb-0.5">Protocolo:</label>
                        <select
                          value={formData.proxy_protocol}
                          onChange={(e) => setFormData({ ...formData, proxy_protocol: e.target.value })}
                          className="w-full bg-slate-950 border border-slate-700 rounded-lg px-2 py-1.5 text-white focus:outline-none"
                        >
                          <option value="http">HTTP</option>
                          <option value="https">HTTPS</option>
                          <option value="socks5">SOCKS5</option>
                        </select>
                      </div>
                      <div className="col-span-2">
                        <label className="block text-[10px] text-slate-400 mb-0.5">Host / IP Proxy:</label>
                        <input
                          type="text"
                          placeholder="proxy.isp.cl"
                          value={formData.proxy_host}
                          onChange={(e) => setFormData({ ...formData, proxy_host: e.target.value })}
                          className="w-full bg-slate-950 border border-slate-700 rounded-lg px-2 py-1.5 text-white focus:outline-none"
                        />
                      </div>
                    </div>

                    <div className="grid grid-cols-3 gap-2">
                      <div>
                        <label className="block text-[10px] text-slate-400 mb-0.5">Puerto:</label>
                        <input
                          type="text"
                          placeholder="8080"
                          value={formData.proxy_port}
                          onChange={(e) => setFormData({ ...formData, proxy_port: e.target.value })}
                          className="w-full bg-slate-950 border border-slate-700 rounded-lg px-2 py-1.5 text-white focus:outline-none"
                        />
                      </div>
                      <div>
                        <label className="block text-[10px] text-slate-400 mb-0.5">Usuario (Opcional):</label>
                        <input
                          type="text"
                          value={formData.proxy_username}
                          onChange={(e) => setFormData({ ...formData, proxy_username: e.target.value })}
                          className="w-full bg-slate-950 border border-slate-700 rounded-lg px-2 py-1.5 text-white focus:outline-none"
                        />
                      </div>
                      <div>
                        <label className="block text-[10px] text-slate-400 mb-0.5">Clave (Opcional):</label>
                        <input
                          type="password"
                          value={formData.proxy_password}
                          onChange={(e) => setFormData({ ...formData, proxy_password: e.target.value })}
                          className="w-full bg-slate-950 border border-slate-700 rounded-lg px-2 py-1.5 text-white focus:outline-none"
                        />
                      </div>
                    </div>
                  </div>
                )}
              </div>

              <div className="bg-slate-900/60 p-3 rounded-xl border border-slate-700/60 text-[11px] text-slate-400 space-y-1">
                <p className="flex items-center gap-1.5 font-semibold text-amber-300">
                  <Shield className="w-3.5 h-3.5" /> Generación Criptográfica Automática en Base de Datos
                </p>
                <p>
                  EvoAPI generará su <code className="text-amber-200">api_key</code>, <code className="text-emerald-200">admin_key</code> y <code className="text-purple-200">webhook_secret</code> y las guardará de inmediato en Base de Datos.
                </p>
              </div>

              <div className="flex justify-end gap-2 pt-2">
                <button
                  type="button"
                  onClick={() => setModalOpen(false)}
                  className="bg-slate-700 hover:bg-slate-600 text-slate-300 px-4 py-2 rounded-xl transition"
                >
                  Cancelar
                </button>
                <button
                  type="submit"
                  className="bg-amber-400 hover:bg-amber-300 text-slate-950 font-bold px-4 py-2 rounded-xl shadow-lg transition cursor-pointer"
                >
                  Guardar y Generar Llaves
                </button>
              </div>
            </form>
          )}
          </div>
        </div>
      )}

      {/* Modal Modificar / Editar Plataforma */}
      {editModalOpen && editingClient && (
        <div className="fixed inset-0 bg-slate-950/80 backdrop-blur-sm z-50 flex items-center justify-center p-4">
          <div className="bg-slate-800 border border-slate-700 rounded-2xl max-w-lg w-full p-6 shadow-2xl space-y-5 max-h-[90vh] overflow-y-auto">
            <div className="flex items-center justify-between border-b border-slate-700 pb-3">
              <h3 className="text-sm font-bold text-white flex items-center gap-2">
                <Pencil className="w-4 h-4 text-sky-400" /> Modificar Plataforma B2B ({editingClient.client_code})
              </h3>
              <button onClick={() => setEditModalOpen(false)} className="text-slate-400 hover:text-white text-lg">
                ✕
              </button>
            </div>

            <form onSubmit={handleEditSubmit} className="space-y-4 text-xs">
              <div>
                <label className="block text-slate-300 font-medium mb-1">Nombre de la Plataforma / Socio:</label>
                <input
                  type="text"
                  required
                  value={editFormData.name || ''}
                  onChange={(e) => setEditFormData({ ...editFormData, name: e.target.value })}
                  className="w-full bg-slate-900 border border-slate-700 rounded-xl px-3 py-2 text-white placeholder-slate-500 focus:outline-none focus:border-sky-400"
                />
              </div>

              <div className="grid grid-cols-2 gap-3">
                <div>
                  <label className="block text-slate-300 font-medium mb-1">Categoría de Negocio:</label>
                  <select
                    value={editFormData.category || 'crematorios'}
                    onChange={(e) => setEditFormData({ ...editFormData, category: e.target.value })}
                    className="w-full bg-slate-900 border border-slate-700 rounded-xl px-3 py-2 text-white focus:outline-none focus:border-sky-400"
                  >
                    <option value="crematorios">Crematorios de Mascotas</option>
                    <option value="veterinarias">Clínicas Veterinarias</option>
                    <option value="colegios">Colegios / Instituciones</option>
                    <option value="ecommerce">E-Commerce / Delivery</option>
                    <option value="general">General / Corporativo</option>
                  </select>
                </div>
                <div>
                  <label className="block text-slate-300 font-medium mb-1">Webhook URL de Destino:</label>
                  <input
                    type="url"
                    placeholder="https://tudominio.com/api/webhooks/evoapi"
                    value={editFormData.webhook_url || ''}
                    onChange={(e) => setEditFormData({ ...editFormData, webhook_url: e.target.value })}
                    className="w-full bg-slate-900 border border-slate-700 rounded-xl px-3 py-2 text-white placeholder-slate-500 focus:outline-none focus:border-sky-400"
                  />
                </div>
              </div>

              <div>
                <label className="block text-slate-300 font-medium mb-1">
                  Canal WhatsApp Asignado (Líneas Activas en Sesiones):
                </label>
                {activeInstances.length === 0 ? (
                  <div className="bg-amber-500/10 border border-amber-500/30 rounded-xl p-2.5 text-amber-300 text-xs flex items-center justify-between">
                    <span>⚠️ No hay sesiones activas en "Sesiones WhatsApp".</span>
                    <button
                      type="button"
                      onClick={() => {
                        setEditModalOpen(false);
                        onGoToSessions?.();
                      }}
                      className="text-amber-400 underline font-semibold hover:text-amber-300 cursor-pointer ml-2"
                    >
                      Ir a conectar QR ➔
                    </button>
                  </div>
                ) : (
                  <select
                    value={editFormData.assigned_channel || ''}
                    onChange={(e) => {
                      const ch = e.target.value;
                      const inst = activeInstances.find((x: any) => x.name === ch);
                      setEditFormData({
                        ...editFormData,
                        assigned_channel: ch,
                        assigned_number: inst?.phone_number ? `+${inst.phone_number}` : (inst?.name || ''),
                      });
                    }}
                    className="w-full bg-slate-900 border border-slate-700 rounded-xl px-3 py-2 text-white font-mono focus:outline-none focus:border-sky-400"
                  >
                    <option value="">-- Sin canal asignado (Pendiente de vincular) --</option>
                    {activeInstances.map((i: any) => (
                      <option key={i.name} value={i.name}>
                        {i.name} {i.phone_number ? `(+${i.phone_number})` : '(Conectado)'}
                      </option>
                    ))}
                  </select>
                )}
                {editFormData.assigned_channel && (
                  <p className="text-[11px] text-emerald-400 mt-1.5 font-mono flex items-center gap-1.5">
                    <Check className="w-3.5 h-3.5 text-emerald-400" />
                    Línea física detectada: <strong>{editFormData.assigned_number || 'Conectado'}</strong>
                  </p>
                )}
              </div>

              {/* ISP & Proxy Config */}
              <div className="bg-slate-900/60 p-3 rounded-xl border border-slate-700/60 space-y-3">
                <div className="flex items-center justify-between">
                  <div>
                    <span className="font-semibold text-slate-200 flex items-center gap-1.5">
                      <Network className="w-3.5 h-3.5 text-sky-400" /> Conexión & Enrutamiento ISP
                    </span>
                    <p className="text-[10px] text-slate-400">
                      Desactivado = Usa IP Fibra Telefónica Empresas Chile (201.236.24.178).
                    </p>
                  </div>
                  <label className="relative inline-flex items-center cursor-pointer">
                    <input
                      type="checkbox"
                      checked={Boolean(editFormData.proxy_enabled)}
                      onChange={(e) => setEditFormData({ ...editFormData, proxy_enabled: e.target.checked })}
                      className="sr-only peer"
                    />
                    <div className="w-9 h-5 bg-slate-700 peer-focus:outline-none rounded-full peer peer-checked:after:translate-x-full peer-checked:after:border-white after:content-[''] after:absolute after:top-[2px] after:left-[2px] after:bg-white after:border-slate-300 after:border after:rounded-full after:h-4 after:w-4 after:transition-all peer-checked:bg-purple-600"></div>
                  </label>
                </div>

                {Boolean(editFormData.proxy_enabled) && (
                  <div className="space-y-2 pt-2 border-t border-slate-700/60">
                    <div className="grid grid-cols-3 gap-2">
                      <div>
                        <label className="block text-[10px] text-slate-400 mb-0.5">Protocolo:</label>
                        <select
                          value={editFormData.proxy_protocol || 'http'}
                          onChange={(e) => setEditFormData({ ...editFormData, proxy_protocol: e.target.value })}
                          className="w-full bg-slate-950 border border-slate-700 rounded-lg px-2 py-1.5 text-white focus:outline-none"
                        >
                          <option value="http">HTTP</option>
                          <option value="https">HTTPS</option>
                          <option value="socks5">SOCKS5</option>
                        </select>
                      </div>
                      <div className="col-span-2">
                        <label className="block text-[10px] text-slate-400 mb-0.5">Host / IP Proxy:</label>
                        <input
                          type="text"
                          placeholder="proxy.isp.cl"
                          value={editFormData.proxy_host || ''}
                          onChange={(e) => setEditFormData({ ...editFormData, proxy_host: e.target.value })}
                          className="w-full bg-slate-950 border border-slate-700 rounded-lg px-2 py-1.5 text-white focus:outline-none"
                        />
                      </div>
                    </div>

                    <div className="grid grid-cols-3 gap-2">
                      <div>
                        <label className="block text-[10px] text-slate-400 mb-0.5">Puerto:</label>
                        <input
                          type="text"
                          placeholder="8080"
                          value={editFormData.proxy_port || ''}
                          onChange={(e) => setEditFormData({ ...editFormData, proxy_port: e.target.value })}
                          className="w-full bg-slate-950 border border-slate-700 rounded-lg px-2 py-1.5 text-white focus:outline-none"
                        />
                      </div>
                      <div>
                        <label className="block text-[10px] text-slate-400 mb-0.5">Usuario (Opcional):</label>
                        <input
                          type="text"
                          value={editFormData.proxy_username || ''}
                          onChange={(e) => setEditFormData({ ...editFormData, proxy_username: e.target.value })}
                          className="w-full bg-slate-950 border border-slate-700 rounded-lg px-2 py-1.5 text-white focus:outline-none"
                        />
                      </div>
                      <div>
                        <label className="block text-[10px] text-slate-400 mb-0.5">Clave (Opcional):</label>
                        <input
                          type="password"
                          value={editFormData.proxy_password || ''}
                          onChange={(e) => setEditFormData({ ...editFormData, proxy_password: e.target.value })}
                          className="w-full bg-slate-950 border border-slate-700 rounded-lg px-2 py-1.5 text-white focus:outline-none"
                        />
                      </div>
                    </div>
                  </div>
                )}
              </div>

              <div className="flex justify-end gap-2 pt-2">
                <button
                  type="button"
                  onClick={() => setEditModalOpen(false)}
                  className="evo-btn-secondary px-4 py-2 cursor-pointer"
                >
                  Cancelar
                </button>
                <button
                  type="submit"
                  className="evo-btn-primary px-4 py-2 cursor-pointer"
                >
                  Guardar Cambios
                </button>
              </div>
            </form>
          </div>
        </div>
      )}

      {/* Modal de Credenciales Criptográficas */}
      {credsModalClient && (
        <div
          className="fixed inset-0 z-50 bg-black/75 backdrop-blur-sm flex items-center justify-center p-4"
          onClick={() => setCredsModalClient(null)}
        >
          <div
            className="bg-[#111827] border border-slate-800 rounded-2xl max-w-lg w-full p-6 shadow-2xl space-y-4"
            onClick={(e) => e.stopPropagation()}
          >
            <div className="flex items-center justify-between border-b border-slate-800 pb-3">
              <div>
                <h3 className="text-base font-bold text-white flex items-center gap-2">
                  <Key className="w-4 h-4 text-emerald-400" />
                  Credenciales API — {credsModalClient.name}
                </h3>
                <p className="text-[11px] text-slate-400 font-mono mt-0.5">{credsModalClient.client_code}</p>
              </div>
              <button
                onClick={() => setCredsModalClient(null)}
                className="text-slate-400 hover:text-white p-1 rounded-lg hover:bg-slate-800 transition cursor-pointer"
              >
                <X className="w-4 h-4" />
              </button>
            </div>

            <div className="space-y-3 text-xs">
              {/* API Key */}
              <div className="bg-[#0b1120] rounded-xl p-3.5 border border-slate-800 space-y-1.5">
                <div className="flex items-center justify-between text-[11px] text-slate-400">
                  <span className="flex items-center gap-1.5 font-medium">
                    <Key className="w-3.5 h-3.5 text-sky-400" /> API Key (Uso Diario)
                  </span>
                  <button
                    onClick={() => copyText(credsModalClient.api_key, `api-${credsModalClient.client_code}`)}
                    className="text-slate-400 hover:text-white flex items-center gap-1 cursor-pointer"
                  >
                    {copiedId === `api-${credsModalClient.client_code}` ? (
                      <>
                        <Check className="w-3.5 h-3.5 text-emerald-400" />
                        <span className="text-emerald-400">Copiado</span>
                      </>
                    ) : (
                      <>
                        <Copy className="w-3.5 h-3.5" />
                        <span>Copiar</span>
                      </>
                    )}
                  </button>
                </div>
                <div className="font-mono text-[11px] text-sky-300 break-all select-all">
                  {credsModalClient.api_key}
                </div>
              </div>

              {/* Admin Key */}
              <div className="bg-[#0b1120] rounded-xl p-3.5 border border-slate-800 space-y-1.5">
                <div className="flex items-center justify-between text-[11px] text-slate-400">
                  <span className="flex items-center gap-1.5 font-medium">
                    <Shield className="w-3.5 h-3.5 text-emerald-400" /> Admin Key (SuperAdmin)
                  </span>
                  <button
                    onClick={() => copyText(credsModalClient.admin_key, `adm-${credsModalClient.client_code}`)}
                    className="text-slate-400 hover:text-white flex items-center gap-1 cursor-pointer"
                  >
                    {copiedId === `adm-${credsModalClient.client_code}` ? (
                      <>
                        <Check className="w-3.5 h-3.5 text-emerald-400" />
                        <span className="text-emerald-400">Copiado</span>
                      </>
                    ) : (
                      <>
                        <Copy className="w-3.5 h-3.5" />
                        <span>Copiar</span>
                      </>
                    )}
                  </button>
                </div>
                <div className="font-mono text-[11px] text-emerald-300 break-all select-all">
                  {credsModalClient.admin_key}
                </div>
              </div>

              {/* Webhook Secret */}
              <div className="bg-[#0b1120] rounded-xl p-3.5 border border-slate-800 space-y-1.5">
                <div className="flex items-center justify-between text-[11px] text-slate-400">
                  <span className="flex items-center gap-1.5 font-medium">
                    <Globe className="w-3.5 h-3.5 text-amber-400" /> Webhook Secret (HMAC)
                  </span>
                  <button
                    onClick={() => copyText(credsModalClient.webhook_secret || '', `wh-${credsModalClient.client_code}`)}
                    className="text-slate-400 hover:text-white flex items-center gap-1 cursor-pointer"
                  >
                    {copiedId === `wh-${credsModalClient.client_code}` ? (
                      <>
                        <Check className="w-3.5 h-3.5 text-emerald-400" />
                        <span className="text-emerald-400">Copiado</span>
                      </>
                    ) : (
                      <>
                        <Copy className="w-3.5 h-3.5" />
                        <span>Copiar</span>
                      </>
                    )}
                  </button>
                </div>
                <div className="font-mono text-[11px] text-slate-200 break-all select-all">
                  {credsModalClient.webhook_secret || 'No configurado'}
                </div>
              </div>
            </div>

            <div className="flex items-center justify-between gap-2 pt-2 border-t border-slate-800">
              <button
                onClick={() => {
                  const code = credsModalClient.client_code;
                  setCredsModalClient(null);
                  regenerateKeys(code);
                }}
                className="text-xs text-amber-400 hover:text-amber-300 flex items-center gap-1.5 cursor-pointer"
              >
                <RotateCw className="w-3.5 h-3.5" /> Regenerar Llaves
              </button>
              <div className="flex items-center gap-2">
                <button
                  onClick={() => copyFullCard(credsModalClient)}
                  className="evo-btn-secondary text-xs px-3.5 py-2 flex items-center gap-1.5 cursor-pointer"
                >
                  {copiedId === `card-${credsModalClient.client_code}` ? (
                    <Check className="w-3.5 h-3.5 text-emerald-400" />
                  ) : (
                    <Copy className="w-3.5 h-3.5 text-sky-400" />
                  )}
                  Copiar Ficha Completa
                </button>
                <button
                  onClick={() => setCredsModalClient(null)}
                  className="evo-btn-primary text-xs px-4 py-2 cursor-pointer"
                >
                  Cerrar
                </button>
              </div>
            </div>
          </div>
        </div>
      )}
    </div>
  );
};
