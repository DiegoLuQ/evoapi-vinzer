import React, { useState, useEffect, useMemo } from 'react';
import { Clock, ArrowDownToLine, RefreshCw, Zap, Terminal, Check, Bot, Download, Key } from 'lucide-react';
import type { BroadcastGroup, BroadcastPullTask, BroadcastTemplate, ApiClient } from '../../types';
import { api } from '../../services/api';

interface PullTaskModalProps {
  selectedPullGroup: BroadcastGroup | null;
  editingPullTask: BroadcastPullTask | null;
  templates: BroadcastTemplate[];
  pullForm: {
    name: string;
    endpoint_url: string;
    http_method: 'GET' | 'POST';
    headers_text: string;
    payload_text: string;
    schedule_time: string;
    schedule_days: string[];
    template_code: string;
    send_mode: 'both' | 'image' | 'text';
    is_active: boolean;
  };
  setPullForm: React.Dispatch<React.SetStateAction<any>>;
  pullTestLoading: boolean;
  pullTestResult: any | null;
  savingPullTask: boolean;
  onClose: () => void;
  onTestEndpoint: () => void;
  onSave: (e: React.FormEvent) => void;
}

export const PullTaskModal: React.FC<PullTaskModalProps> = ({
  selectedPullGroup,
  editingPullTask,
  templates,
  pullForm,
  setPullForm,
  pullTestLoading,
  pullTestResult,
  savingPullTask,
  onClose,
  onTestEndpoint,
  onSave,
}) => {
  const [clients, setClients] = useState<ApiClient[]>([]);
  const [includeRealKeys, setIncludeRealKeys] = useState(true);
  const [copiedMd, setCopiedMd] = useState(false);

  useEffect(() => {
    if (!selectedPullGroup) return;
    api.getClients()
      .then((list) => setClients(Array.isArray(list) ? list : []))
      .catch(() => setClients([]));
  }, [selectedPullGroup]);

  const linkedClient = useMemo(() => {
    if (!selectedPullGroup?.client_code || selectedPullGroup.client_code === 'global') return null;
    return (
      clients.find(
        (c) =>
          c.client_code === selectedPullGroup.client_code ||
          c.name === selectedPullGroup.client_code
      ) || null
    );
  }, [clients, selectedPullGroup]);

  const gatewayOrigin =
    typeof window !== 'undefined' ? window.location.origin : 'https://gateway-evoapi.vinzer.cl';

  const pullMarkdown = useMemo(() => {
    if (!selectedPullGroup) return '';
    const apiKeyVal =
      includeRealKeys && linkedClient?.api_key ? linkedClient.api_key : '<TU_API_KEY_DE_CLIENTE>';
    const webhookSecretVal =
      includeRealKeys && linkedClient?.webhook_secret
        ? linkedClient.webhook_secret
        : '<TU_WEBHOOK_SECRET>';
    const targetUrl =
      (pullForm.endpoint_url || '').trim() || 'https://tu-plataforma.cl/api/evoapi/reporte';
    const sched = (pullForm.schedule_time || '09:00, 14:00, 21:00').trim();

    return `# Especificación de Integración PULL — EvoAPI → ${linkedClient?.name || selectedPullGroup.subject}

Configura en tu plataforma (colegio, clínica, ISP, ERP o Vinzer) el endpoint que **EvoAPI** consultará automáticamente en los horarios programados para publicar en WhatsApp.

## 1. Credenciales de Referencia (\`.env\`)
\`\`\`env
EVOAPI_URL=${gatewayOrigin}
EVOAPI_GROUP_CODE=${selectedPullGroup.group_code}
EVOAPI_API_KEY=${apiKeyVal}
EVOAPI_WEBHOOK_SECRET=${webhookSecretVal}
\`\`\`

## 2. Cómo consultará EvoAPI a tu servidor
- **Método:** \`${pullForm.http_method}\`
- **URL configurada:** \`${targetUrl}\`
- **Horarios (America/Santiago):** \`${sched}\`
- **Timeout / Reintento:** \`15s\` (con \`1\` reintento automático)
- **Grupo WhatsApp destino:** ${selectedPullGroup.subject} (\`${selectedPullGroup.group_code}\`)

### Autenticación que envía EvoAPI en cada consulta
1. **Headers configurados en la tarea:**
\`\`\`json
${pullForm.headers_text || '{}'}
\`\`\`
2. **Firma HMAC-SHA256 saliente (si tu endpoint la valida):**
   - \`X-Evo-Timestamp\`: epoch en segundos (±300 s)
   - \`X-Evo-Signature\`: \`sha256=HMAC_SHA256(EVOAPI_WEBHOOK_SECRET, "{timestamp}.${pullForm.http_method}.{path_de_la_url}")\`

## 3. Respuesta JSON que debe devolver tu endpoint (\`200 OK\`)

### Opción A — Tarjeta gráfica PNG + Texto (Métricas / KPIs / Gráficos)
\`\`\`json
{
  "title": "Reporte Operacional Diario",
  "subtitle": "${selectedPullGroup.subject}",
  "kpis": [
    { "label": "Indicador 1", "value": "94.5%", "color": "emerald" },
    { "label": "Indicador 2", "value": "128", "color": "blue" }
  ],
  "bar": {
    "title": "Detalle por Área",
    "items": [
      { "label": "Área A", "value": 95 },
      { "label": "Área B", "value": 89 }
    ]
  },
  "rows": [
    { "label": "Estado", "value": "Operativo" },
    { "label": "Responsable", "value": "Turno Mañana" }
  ]
}
\`\`\`

### Opción B — Resumen en texto directo (ideal para listas largas, ej. órdenes abiertas)
\`\`\`json
{
  "enabled": true,
  "total": 4,
  "summary_text": "📋 Resumen (4)\\n• Item 1\\n• Item 2",
  "dedupe_key": "digest_2026-12-13T09"
}
\`\`\`

## 4. Reglas importantes
- Si devuelves \`"enabled": false\` o \`"total": 0\`, **EvoAPI omite el envío** y no publica nada en WhatsApp.
- Nunca incluyas datos sensibles innecesarios si el grupo es compartido.
`;
  }, [selectedPullGroup, linkedClient, includeRealKeys, gatewayOrigin, pullForm]);

  const handleCopyMarkdown = () => {
    navigator.clipboard.writeText(pullMarkdown);
    setCopiedMd(true);
    setTimeout(() => setCopiedMd(false), 2000);
  };

  const handleDownloadMarkdown = () => {
    if (!selectedPullGroup) return;
    const blob = new Blob([pullMarkdown], { type: 'text/markdown;charset=utf-8' });
    const url = URL.createObjectURL(blob);
    const a = document.createElement('a');
    a.href = url;
    a.download = `integracion-pull-${selectedPullGroup.group_code}.md`;
    document.body.appendChild(a);
    a.click();
    document.body.removeChild(a);
    URL.revokeObjectURL(url);
  };

  if (!selectedPullGroup) return null;

  return (
    <div className="fixed inset-0 z-50 bg-slate-950/85 backdrop-blur-md flex items-center justify-center p-2 sm:p-4">
      <div className="bg-slate-900 border border-slate-800 rounded-3xl max-w-5xl w-full h-[94vh] flex flex-col shadow-2xl overflow-hidden animate-in fade-in zoom-in-95 duration-150">
        {/* Header del Modal */}
        <div className="px-6 py-4 border-b border-slate-800 bg-slate-950/70 flex items-center justify-between shrink-0">
          <div className="flex items-center gap-3">
            <div className="w-10 h-10 rounded-2xl bg-amber-500/15 border border-amber-500/30 flex items-center justify-center text-amber-400 shrink-0">
              <Clock className="w-5 h-5" />
            </div>
            <div>
              <h3 className="text-base font-bold text-white flex items-center gap-2">
                {editingPullTask ? 'Editar Tarea PULL de Consulta' : 'Nueva Tarea PULL (Consulta Programada a Endpoint)'}
              </h3>
              <p className="text-xs text-slate-400 mt-0.5">
                EvoAPI consultará este endpoint en el horario configurado, extraerá el JSON y publicará la infografía en WhatsApp.
              </p>
            </div>
          </div>
          <button
            onClick={onClose}
            className="w-8 h-8 rounded-xl bg-slate-800 hover:bg-slate-700 text-slate-400 hover:text-white flex items-center justify-center text-sm cursor-pointer transition"
          >
            ✕
          </button>
        </div>

        {/* Contexto del Grupo */}
        <div className="px-6 py-2.5 bg-slate-950/90 border-b border-slate-800/80 flex flex-wrap items-center justify-between gap-2 shrink-0 text-xs">
          <div className="flex flex-wrap items-center gap-2 font-mono text-[11px]">
            <span className="bg-amber-500/15 text-amber-300 border border-amber-500/30 px-2.5 py-1 rounded-lg font-bold flex items-center gap-1.5">
              <ArrowDownToLine className="w-3.5 h-3.5 text-amber-400" /> Tarea de Consulta PULL
            </span>
            <span className="bg-slate-900 text-slate-300 border border-slate-800 px-2.5 py-1 rounded-lg">
              Grupo Destino: <strong className="text-white">{selectedPullGroup.subject}</strong>
            </span>
            <span className="bg-sky-500/10 text-sky-300 border border-sky-500/20 px-2.5 py-1 rounded-lg">
              group_code: <strong className="text-sky-200">{selectedPullGroup.group_code}</strong>
            </span>
          </div>

          <div className="flex items-center gap-2 flex-wrap">
            {linkedClient && (
              <label
                className="flex items-center gap-1.5 text-[11px] text-slate-300 bg-slate-900 border border-slate-800 px-2.5 py-1.5 rounded-xl cursor-pointer select-none"
                title="Inyecta la API Key y Webhook Secret reales de la plataforma desde la BD"
              >
                <input
                  type="checkbox"
                  checked={includeRealKeys}
                  onChange={(e) => setIncludeRealKeys(e.target.checked)}
                  className="accent-emerald-500 rounded cursor-pointer"
                />
                <Key className="w-3 h-3 text-emerald-400" />
                <span>Incluir API Keys de BD</span>
              </label>
            )}
            <button
              type="button"
              onClick={handleCopyMarkdown}
              className="px-3 py-1.5 rounded-xl bg-emerald-500/15 hover:bg-emerald-500/25 text-emerald-300 border border-emerald-500/40 text-[11px] font-semibold flex items-center gap-1.5 cursor-pointer transition"
              title="Copia el Markdown con el contrato PULL y credenciales para enviarlo al agente externo"
            >
              {copiedMd ? (
                <>
                  <Check className="w-3.5 h-3.5 text-emerald-400" />
                  <span>¡Markdown Copiado!</span>
                </>
              ) : (
                <>
                  <Bot className="w-3.5 h-3.5 text-emerald-400" />
                  <span>Copiar Markdown PULL</span>
                </>
              )}
            </button>
            <button
              type="button"
              onClick={handleDownloadMarkdown}
              className="px-2.5 py-1.5 rounded-xl bg-slate-900 hover:bg-slate-800 text-sky-300 border border-slate-700 text-[11px] font-semibold flex items-center gap-1 cursor-pointer transition"
              title="Descargar archivo .md de integración PULL"
            >
              <Download className="w-3.5 h-3.5" />
              <span>.md</span>
            </button>
          </div>
        </div>

        {/* Formulario y Pruebas en Vivo */}
        <form onSubmit={onSave} className="flex-1 overflow-y-auto p-6 space-y-6 scrollbar-thin text-left">
          <div className="grid grid-cols-1 lg:grid-cols-2 gap-6">
            {/* Columna Izquierda: Parámetros del Endpoint y Horario */}
            <div className="space-y-4">
              <div>
                <label className="block text-xs font-semibold text-slate-300 mb-1">
                  Nombre Descriptivo de la Tarea *
                </label>
                <input
                  type="text"
                  required
                  value={pullForm.name}
                  onChange={(e) => setPullForm({ ...pullForm, name: e.target.value })}
                  placeholder="Ej: Reporte Diario de Fibra y Caídas"
                  className="w-full bg-slate-950 border border-slate-800 rounded-xl px-3 py-2 text-sm text-white placeholder-slate-500 focus:outline-none focus:border-amber-500"
                />
              </div>

              <div className="grid grid-cols-3 gap-2">
                <div className="col-span-1">
                  <label className="block text-xs font-semibold text-slate-300 mb-1">
                    Método HTTP
                  </label>
                  <select
                    value={pullForm.http_method}
                    onChange={(e) => setPullForm({ ...pullForm, http_method: e.target.value as 'GET' | 'POST' })}
                    className="w-full bg-slate-950 border border-slate-800 rounded-xl px-3 py-2 text-sm text-white focus:outline-none focus:border-amber-500"
                  >
                    <option value="GET">GET</option>
                    <option value="POST">POST</option>
                  </select>
                </div>
                <div className="col-span-2">
                  <label className="block text-xs font-semibold text-slate-300 mb-1">
                    Endpoint URL de la Plataforma Externa *
                  </label>
                  <input
                    type="url"
                    required
                    value={pullForm.endpoint_url}
                    onChange={(e) => setPullForm({ ...pullForm, endpoint_url: e.target.value })}
                    placeholder="https://api.tu-plataforma.com/v1/metricas"
                    className="w-full bg-slate-950 border border-slate-800 rounded-xl px-3 py-2 text-sm text-white font-mono placeholder-slate-500 focus:outline-none focus:border-amber-500"
                  />
                </div>
              </div>

              <div>
                <div className="flex items-center justify-between mb-1">
                  <label className="text-xs font-semibold text-slate-300">
                    Headers de Autenticación / Token <span className="text-slate-500 font-normal">(Opcional)</span>
                  </label>
                  <div className="flex items-center gap-1">
                    <button
                      type="button"
                      onClick={() => setPullForm({ ...pullForm, headers_text: '{}' })}
                      className="text-[10px] bg-slate-800 hover:bg-slate-700 text-slate-300 px-1.5 py-0.5 rounded border border-slate-700 cursor-pointer"
                    >
                      Sin Token {}
                    </button>
                    <button
                      type="button"
                      onClick={() => setPullForm({ ...pullForm, headers_text: '{\n  "Authorization": "Bearer TU_TOKEN_DE_TU_PLATAFORMA"\n}' })}
                      className="text-[10px] bg-amber-500/10 hover:bg-amber-500/20 text-amber-300 px-1.5 py-0.5 rounded border border-amber-500/30 cursor-pointer"
                    >
                      + Bearer Token
                    </button>
                    <button
                      type="button"
                      onClick={() => setPullForm({ ...pullForm, headers_text: '{\n  "X-Api-Key": "TU_API_KEY_DE_TU_PLATAFORMA"\n}' })}
                      className="text-[10px] bg-purple-500/10 hover:bg-purple-500/20 text-purple-300 px-1.5 py-0.5 rounded border border-purple-500/30 cursor-pointer"
                    >
                      + X-Api-Key
                    </button>
                  </div>
                </div>
                <p className="text-[11px] text-slate-400 mb-1.5">
                  💡 <strong>¿De dónde sale?</strong> Es el token que <strong>tu propio servidor o API externa</strong> exige para responderte. Si tu endpoint es público o interno, <strong>déjalo en <code className="text-amber-400 font-mono">{"{}"}</code> (vacío)</strong>.
                </p>
                <textarea
                  rows={2}
                  value={pullForm.headers_text}
                  onChange={(e) => setPullForm({ ...pullForm, headers_text: e.target.value })}
                  placeholder="{}"
                  className="w-full bg-slate-950 border border-slate-800 rounded-xl p-2.5 text-xs text-amber-300 font-mono focus:outline-none focus:border-amber-500"
                />
              </div>

              {pullForm.http_method === 'POST' && (
                <div>
                  <label className="block text-xs font-semibold text-slate-300 mb-1">
                    Payload Body (JSON para POST)
                  </label>
                  <textarea
                    rows={3}
                    value={pullForm.payload_text}
                    onChange={(e) => setPullForm({ ...pullForm, payload_text: e.target.value })}
                    className="w-full bg-slate-950 border border-slate-800 rounded-xl p-2.5 text-xs text-slate-300 font-mono focus:outline-none focus:border-amber-500"
                  />
                </div>
              )}

              <div className="grid grid-cols-1 sm:grid-cols-2 gap-3 pt-2 border-t border-slate-800">
                <div>
                  <label className="block text-xs font-semibold text-slate-300 mb-1">
                    ⏰ Horarios de Consulta (Santiago, CL)
                  </label>
                  <input
                    type="text"
                    required
                    value={pullForm.schedule_time}
                    onChange={(e) => setPullForm({ ...pullForm, schedule_time: e.target.value })}
                    placeholder="09:00, 14:00, 21:00"
                    className="w-full bg-slate-950 border border-slate-800 rounded-xl px-3 py-2 text-xs text-white font-mono focus:outline-none focus:border-amber-500"
                  />
                  <div className="flex flex-wrap gap-1 mt-1.5">
                    {[
                      { label: '09:00 y 21:00', val: '09:00, 21:00' },
                      { label: '09:00, 14:00, 21:00', val: '09:00, 14:00, 21:00' },
                      { label: 'Cada 3h (09-21)', val: '09:00, 12:00, 15:00, 18:00, 21:00' },
                    ].map((preset) => (
                      <button
                        key={preset.val}
                        type="button"
                        onClick={() => setPullForm({ ...pullForm, schedule_time: preset.val })}
                        className="text-[10px] bg-slate-900 hover:bg-slate-800 text-sky-300 border border-slate-700 px-1.5 py-0.5 rounded cursor-pointer"
                      >
                        {preset.label}
                      </button>
                    ))}
                  </div>
                </div>
                <div>
                  <label className="block text-xs font-semibold text-slate-300 mb-1">
                    Modo de Envío
                  </label>
                  <select
                    value={pullForm.send_mode}
                    onChange={(e) => setPullForm({ ...pullForm, send_mode: e.target.value as 'both' | 'image' | 'text' })}
                    className="w-full bg-slate-950 border border-slate-800 rounded-xl px-3 py-2 text-sm text-white focus:outline-none focus:border-amber-500"
                  >
                    <option value="both">Imagen PNG + Texto WhatsApp</option>
                    <option value="image">Solo Imagen Infográfica</option>
                    <option value="text">Solo Texto con Emojis</option>
                  </select>
                </div>
              </div>

              <div>
                <label className="block text-xs font-semibold text-slate-300 mb-1">
                  Plantilla Visual Asignada
                </label>
                <select
                  value={pullForm.template_code}
                  onChange={(e) => setPullForm({ ...pullForm, template_code: e.target.value })}
                  className="w-full bg-slate-950 border border-slate-800 rounded-xl px-3 py-2 text-sm text-white focus:outline-none focus:border-amber-500"
                >
                  {templates.map((tpl) => (
                    <option key={tpl.template_code} value={tpl.template_code}>
                      {tpl.name} ({tpl.template_code})
                    </option>
                  ))}
                </select>
              </div>

              <div>
                <label className="block text-xs font-semibold text-slate-300 mb-1.5">
                  Días de Ejecución
                </label>
                <div className="flex flex-wrap gap-1.5">
                  {[
                    { id: '1', label: 'Lun' },
                    { id: '2', label: 'Mar' },
                    { id: '3', label: 'Mié' },
                    { id: '4', label: 'Jue' },
                    { id: '5', label: 'Vie' },
                    { id: '6', label: 'Sáb' },
                    { id: '7', label: 'Dom' },
                  ].map((day) => {
                    const checked = pullForm.schedule_days.includes(day.id);
                    return (
                      <button
                        type="button"
                        key={day.id}
                        onClick={() => {
                          if (checked) {
                            if (pullForm.schedule_days.length > 1) {
                              setPullForm({
                                ...pullForm,
                                schedule_days: pullForm.schedule_days.filter((d) => d !== day.id),
                              });
                            }
                          } else {
                            setPullForm({
                              ...pullForm,
                              schedule_days: [...pullForm.schedule_days, day.id].sort(),
                            });
                          }
                        }}
                        className={`px-3 py-1.5 text-xs font-bold rounded-lg border transition cursor-pointer ${
                          checked
                            ? 'bg-amber-500/20 text-amber-300 border-amber-500/50'
                            : 'bg-slate-950 text-slate-500 border-slate-800 hover:text-slate-300'
                        }`}
                      >
                        {day.label}
                      </button>
                    );
                  })}
                </div>
              </div>

              <div className="flex items-center gap-2 pt-2">
                <input
                  type="checkbox"
                  id="pullIsActive"
                  checked={pullForm.is_active}
                  onChange={(e) => setPullForm({ ...pullForm, is_active: e.target.checked })}
                  className="rounded border-slate-700 bg-slate-950 text-amber-500 focus:ring-amber-500 w-4 h-4 cursor-pointer"
                />
                <label htmlFor="pullIsActive" className="text-xs text-slate-300 font-semibold cursor-pointer">
                  Tarea Activa (se ejecutará automáticamente en el scheduler de segundo plano)
                </label>
              </div>

              <div className="pt-2">
                <button
                  type="button"
                  onClick={onTestEndpoint}
                  disabled={pullTestLoading || !pullForm.endpoint_url.trim()}
                  className="w-full py-2.5 px-4 rounded-xl bg-slate-800 hover:bg-slate-700 border border-slate-700 text-amber-300 font-bold text-xs flex items-center justify-center gap-2 transition cursor-pointer disabled:opacity-50"
                >
                  {pullTestLoading ? (
                    <>
                      <RefreshCw className="w-4 h-4 animate-spin text-amber-400" />
                      Consultando Endpoint Externo en Vivo...
                    </>
                  ) : (
                    <>
                      <Zap className="w-4 h-4 text-amber-400" />
                      Probar Consulta a Endpoint Ahora
                    </>
                  )}
                </button>
              </div>
            </div>

            {/* Columna Derecha: Inspector de JSON Recibido & Vista Previa */}
            <div className="space-y-4 flex flex-col">
              <div className="flex-1 bg-slate-950 border border-slate-800 rounded-2xl p-4 flex flex-col justify-between">
                <div>
                  <h4 className="text-xs font-bold text-white uppercase tracking-wider mb-2 flex items-center gap-2">
                    <Terminal className="w-4 h-4 text-amber-400" />
                    Respuesta del Endpoint & Vista Previa
                  </h4>

                  {pullTestResult ? (
                    <div className="space-y-3">
                      <div className="flex items-center justify-between text-xs font-mono bg-slate-900 p-2 rounded-lg border border-slate-800">
                        <span className={pullTestResult.success ? 'text-emerald-400 font-bold' : 'text-rose-400 font-bold'}>
                          HTTP {pullTestResult.status_code || (pullTestResult.success ? '200' : 'Error')}
                        </span>
                        <span className="text-slate-400">
                          Latencia: {pullTestResult.elapsed_ms || 0}ms
                        </span>
                      </div>

                      {pullTestResult.error && (
                        <div className="bg-rose-500/10 border border-rose-500/30 rounded-lg p-3 text-xs font-mono text-rose-300 break-words">
                          {pullTestResult.error}
                        </div>
                      )}

                      {(pullTestResult.raw_json || pullTestResult.raw_data) && (
                        <div>
                          <span className="text-[11px] font-semibold text-slate-400 block mb-1">
                            Datos JSON Recibidos (Estructura de Columnas/Valores):
                          </span>
                          <pre className="bg-slate-900 border border-slate-800 rounded-lg p-3 text-[11px] font-mono text-emerald-300 overflow-x-auto max-h-48 scrollbar-thin">
                            {JSON.stringify(pullTestResult.raw_json || pullTestResult.raw_data, null, 2)}
                          </pre>
                        </div>
                      )}

                      {pullTestResult.preview?.image_base64 && (
                        <div>
                          <span className="text-[11px] font-semibold text-slate-400 block mb-1">
                            Tarjeta Infográfica PNG que se enviará:
                          </span>
                          <img
                            src={pullTestResult.preview.image_base64}
                            alt="Previsualización"
                            className="w-full rounded-xl border border-slate-700 shadow-md max-h-56 object-contain bg-slate-900"
                          />
                        </div>
                      )}

                      {pullTestResult.preview?.rendered_text && (
                        <div>
                          <span className="text-[11px] font-semibold text-slate-400 block mb-1">
                            Texto / Caption para WhatsApp:
                          </span>
                          <div className="bg-slate-900 border border-slate-800 rounded-lg p-2.5 text-xs text-slate-200 whitespace-pre-wrap font-sans">
                            {pullTestResult.preview.rendered_text}
                          </div>
                        </div>
                      )}
                    </div>
                  ) : (
                    <div className="py-16 text-center space-y-2 text-slate-500 text-xs">
                      <Clock className="w-8 h-8 text-slate-600 mx-auto" />
                      <p>Presiona <strong>"Probar Consulta a Endpoint Ahora"</strong> para verificar los datos de la plataforma externa.</p>
                      <p className="text-[11px] text-slate-600">
                        La respuesta JSON se parseará dinámicamente y se renderizará el gráfico en tiempo real.
                      </p>
                    </div>
                  )}
                </div>
              </div>
            </div>
          </div>

          {/* Footer Fijo de Guardar */}
          <div className="pt-4 border-t border-slate-800 flex items-center justify-between">
            <button
              type="button"
              onClick={onClose}
              className="px-4 py-2 bg-slate-800 hover:bg-slate-700 text-slate-300 rounded-xl text-xs font-semibold cursor-pointer transition"
            >
              Cancelar
            </button>
            <button
              type="submit"
              disabled={savingPullTask}
              className="px-6 py-2.5 bg-gradient-to-r from-amber-500 to-orange-500 hover:from-amber-600 hover:to-orange-600 text-slate-950 font-bold rounded-xl text-xs flex items-center gap-2 cursor-pointer transition shadow-lg shadow-amber-500/20 disabled:opacity-50"
            >
              {savingPullTask ? (
                <>
                  <RefreshCw className="w-4 h-4 animate-spin text-slate-950" />
                  Guardando Tarea...
                </>
              ) : (
                <>
                  <Check className="w-4 h-4 text-slate-950" />
                  {editingPullTask ? 'Actualizar Tarea PULL' : 'Guardar Tarea Programada PULL'}
                </>
              )}
            </button>
          </div>
        </form>
      </div>
    </div>
  );
};
