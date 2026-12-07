import React, { useState, useEffect } from 'react';
import {
  Sparkles, Plus, Trash2, CheckCircle2, Star, Play, Eye, EyeOff,
  RefreshCw, Edit2, Cpu, Key, Wand2, Copy, Check, AlertTriangle, X
} from 'lucide-react';
import { api } from '../services/api';
import type { AiCatalogItem, AiProvider } from '../types';

const SAMPLE_EXTERNAL_JSON = JSON.stringify(
  {
    empresa: 'Red Educacional Norte',
    fecha: '02/12/2026',
    total_alumnos: 840,
    promedio_asistencia: '90.5%',
    sedes: [
      { colegio: 'Colegio Macaya', porcentaje: 92.4, resumen: '92.4% (462)' },
      { colegio: 'Colegio Diego Portales', porcentaje: 88.6, resumen: '88.6% (378)' },
    ],
  },
  null,
  2
);

export const AiProvidersTab: React.FC = () => {
  const [catalog, setCatalog] = useState<AiCatalogItem[]>([]);
  const [providers, setProviders] = useState<AiProvider[]>([]);
  const [loading, setLoading] = useState(true);
  const [activeSubTab, setActiveSubTab] = useState<'providers' | 'automap'>('providers');

  // Modal Crear / Editar Proveedor IA
  const [modalOpen, setModalOpen] = useState(false);
  const [editingCode, setEditingCode] = useState<string | null>(null);
  const [providerType, setProviderType] = useState('gemini');
  const [name, setName] = useState('');
  const [apiKey, setApiKey] = useState('');
  const [showKey, setShowKey] = useState(false);
  const [baseUrl, setBaseUrl] = useState('');
  const [modelName, setModelName] = useState('');
  const [customModel, setCustomModel] = useState(false);
  const [temperature, setTemperature] = useState(0.2);
  const [maxTokens, setMaxTokens] = useState(1500);
  const [isActive, setIsActive] = useState(true);
  const [isDefault, setIsDefault] = useState(false);
  const [saving, setSaving] = useState(false);
  const [formError, setFormError] = useState('');

  // Pruebas de conexión
  const [testingCode, setTestingCode] = useState<string | null>(null);
  const [testResult, setTestResult] = useState<{ code: string; ok: boolean; msg: string } | null>(null);

  // Laboratorio Auto-Mapeo JSON con IA
  const [sampleJsonText, setSampleJsonText] = useState(SAMPLE_EXTERNAL_JSON);
  const [instruction, setInstruction] = useState('Muestra total de alumnos y promedio arriba, y compara los colegios en gráfico de barras.');
  const [selectedProviderCode, setSelectedProviderCode] = useState('');
  const [companyName, setCompanyName] = useState('Red Educacional Norte');
  const [mappingLoading, setMappingLoading] = useState(false);
  const [mappingError, setMappingError] = useState('');
  const [mappingResult, setMappingResult] = useState<any | null>(null);
  const [copiedMapping, setCopiedMapping] = useState(false);

  const loadAll = async () => {
    setLoading(true);
    try {
      const [cat, provs] = await Promise.all([api.getAiCatalog(), api.getAiProviders()]);
      setCatalog(cat);
      setProviders(provs);
      if (provs.length > 0 && !selectedProviderCode) {
        const def = provs.find((p: AiProvider) => p.is_default) || provs[0];
        setSelectedProviderCode(def.provider_code);
      }
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    loadAll();
  }, []);

  const currentCatalogItem = catalog.find((c) => c.type === providerType) || catalog[0];

  const handleOpenCreate = () => {
    const first = catalog[0];
    setEditingCode(null);
    setProviderType(first?.type || 'gemini');
    setName(first ? `${first.label} Principal` : 'Gemini Principal');
    setApiKey('');
    setShowKey(false);
    setBaseUrl(first?.default_base_url || '');
    setModelName(first?.models?.[0] || 'gemini-2.5-flash');
    setCustomModel(false);
    setTemperature(0.2);
    setMaxTokens(1500);
    setIsActive(true);
    setIsDefault(providers.length === 0);
    setFormError('');
    setModalOpen(true);
  };

  const handleOpenEdit = (p: AiProvider) => {
    const cat = catalog.find((c) => c.type === p.provider_type);
    const inCatalogModels = cat?.models?.includes(p.model_name) || false;
    setEditingCode(p.provider_code);
    setProviderType(p.provider_type);
    setName(p.name);
    setApiKey('');
    setShowKey(false);
    setBaseUrl(p.base_url || cat?.default_base_url || '');
    setModelName(p.model_name);
    setCustomModel(!inCatalogModels);
    setTemperature(p.temperature ?? 0.2);
    setMaxTokens(p.max_tokens ?? 1500);
    setIsActive(Boolean(p.is_active));
    setIsDefault(Boolean(p.is_default));
    setFormError('');
    setModalOpen(true);
  };

  const handlePlatformChange = (newType: string) => {
    setProviderType(newType);
    const cat = catalog.find((c) => c.type === newType);
    if (cat) {
      setBaseUrl(cat.default_base_url);
      setModelName(cat.models?.[0] || '');
      setCustomModel(false);
      if (!editingCode) {
        setName(`${cat.label} Principal`);
      }
    }
  };

  const handleSaveProvider = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!name.trim() || !modelName.trim()) {
      setFormError('Nombre y modelo son obligatorios.');
      return;
    }
    if (!editingCode && !apiKey.trim() && providerType !== 'custom') {
      setFormError('Ingresa la API Key de la plataforma seleccionada.');
      return;
    }
    try {
      setSaving(true);
      setFormError('');
      await api.saveAiProvider({
        provider_code: editingCode || undefined,
        provider_type: providerType,
        name: name.trim(),
        api_key: apiKey.trim(),
        base_url: baseUrl.trim(),
        model_name: modelName.trim(),
        temperature: Number(temperature),
        max_tokens: Number(maxTokens),
        is_active: isActive,
        is_default: isDefault,
      });
      setModalOpen(false);
      await loadAll();
    } catch (err: any) {
      setFormError(err?.message || 'Error al guardar proveedor');
    } finally {
      setSaving(false);
    }
  };

  const handleTest = async (p: AiProvider) => {
    try {
      setTestingCode(p.provider_code);
      setTestResult(null);
      const res = await api.testAiProvider(p.provider_code);
      setTestResult({
        code: p.provider_code,
        ok: true,
        msg: `Conectado (${res.latency_ms} ms) · Respuesta: "${res.reply}"`,
      });
    } catch (err: any) {
      setTestResult({
        code: p.provider_code,
        ok: false,
        msg: err?.message || 'Error de conexión',
      });
    } finally {
      setTestingCode(null);
    }
  };

  const handleSetDefault = async (p: AiProvider) => {
    await api.setDefaultAiProvider(p.provider_code);
    await loadAll();
  };

  const handleDelete = async (p: AiProvider) => {
    if (!confirm(`¿Eliminar el proveedor '${p.name}' (${p.model_name})?`)) return;
    await api.deleteAiProvider(p.provider_code);
    await loadAll();
  };

  const handleRunAutoMap = async () => {
    setMappingError('');
    setMappingResult(null);
    let parsedJson: any;
    try {
      parsedJson = JSON.parse(sampleJsonText);
    } catch {
      setMappingError('El JSON de ejemplo no es válido. Revisa comas y comillas.');
      return;
    }
    try {
      setMappingLoading(true);
      const res = await api.autoMapBroadcastWithAi({
        sample_json: parsedJson,
        instruction,
        provider_code: selectedProviderCode || undefined,
        company_name: companyName.trim() || undefined,
      });
      setMappingResult(res);
    } catch (err: any) {
      setMappingError(err?.message || 'No se pudo generar el mapeo con IA.');
    } finally {
      setMappingLoading(false);
    }
  };

  const copyThemeConfig = () => {
    if (!mappingResult?.theme_config) return;
    navigator.clipboard.writeText(JSON.stringify(mappingResult.theme_config, null, 2));
    setCopiedMapping(true);
    setTimeout(() => setCopiedMapping(false), 2000);
  };

  return (
    <div className="space-y-6">
      {/* Header */}
      <div className="bg-[#111827] border border-slate-800 rounded-2xl p-5 flex flex-col sm:flex-row sm:items-center justify-between gap-4">
        <div className="flex items-start sm:items-center gap-3">
          <div className="w-10 h-10 rounded-xl bg-emerald-500/10 border border-emerald-500/30 text-emerald-400 flex items-center justify-center shrink-0">
            <Cpu className="w-5 h-5" />
          </div>
          <div>
            <h2 className="text-base font-bold text-white">
              Proveedores de Inteligencia Artificial
            </h2>
            <p className="text-xs text-slate-400 mt-0.5">
              Administra tus API Keys y modelos (Gemini, OpenAI, Claude, OpenRouter, DeepSeek, NVIDIA, Groq, Mistral) en PostgreSQL.
            </p>
          </div>
        </div>
        <div className="flex items-center gap-2 flex-wrap">
          <button
            onClick={loadAll}
            className="evo-btn-secondary text-xs px-3 py-2 rounded-xl flex items-center gap-1.5 cursor-pointer"
          >
            <RefreshCw className={`w-3.5 h-3.5 ${loading ? 'animate-spin' : ''}`} />
            Actualizar
          </button>
          <button
            onClick={handleOpenCreate}
            className="evo-btn-primary text-xs px-4 py-2 rounded-xl flex items-center gap-1.5 cursor-pointer"
          >
            <Plus className="w-4 h-4" />
            Agregar Plataforma IA
          </button>
        </div>
      </div>

      {/* Sub-Navegación Segmentada (2 vistas separadas) */}
      <div className="flex items-center gap-2 overflow-x-auto scrollbar-none pb-1 border-b border-slate-800/80">
        <button
          type="button"
          onClick={() => setActiveSubTab('providers')}
          className={`flex items-center gap-2 px-4 py-2 rounded-xl text-xs font-semibold border transition cursor-pointer whitespace-nowrap ${
            activeSubTab === 'providers'
              ? 'bg-emerald-500/12 border-emerald-500/40 text-white'
              : 'bg-[#111827] border-slate-800 text-slate-400 hover:text-white hover:border-slate-700'
          }`}
        >
          <Cpu className={`w-3.5 h-3.5 ${activeSubTab === 'providers' ? 'text-emerald-400' : 'text-slate-500'}`} />
          <span>Conexiones IA</span>
          <span className="font-mono text-[10px] px-1.5 py-0.5 rounded-md bg-[#0b1120] border border-slate-800 text-slate-300">
            {providers.length}
          </span>
        </button>

        <button
          type="button"
          onClick={() => setActiveSubTab('automap')}
          className={`flex items-center gap-2 px-4 py-2 rounded-xl text-xs font-semibold border transition cursor-pointer whitespace-nowrap ${
            activeSubTab === 'automap'
              ? 'bg-emerald-500/12 border-emerald-500/40 text-white'
              : 'bg-[#111827] border-slate-800 text-slate-400 hover:text-white hover:border-slate-700'
          }`}
        >
          <Wand2 className={`w-3.5 h-3.5 ${activeSubTab === 'automap' ? 'text-emerald-400' : 'text-slate-500'}`} />
          <span>Asistente Auto-Mapeo JSON</span>
        </button>
      </div>

      {/* Vista 1: Lista de Proveedores Configurados */}
      {activeSubTab === 'providers' && (
        providers.length === 0 && !loading ? (
        <div className="bg-[#111827] border border-dashed border-slate-700 rounded-2xl p-8 text-center space-y-3">
          <Sparkles className="w-8 h-8 text-emerald-400 mx-auto" />
          <h3 className="text-sm font-bold text-white">Aún no hay plataformas IA configuradas</h3>
          <p className="text-xs text-slate-400 max-w-md mx-auto">
            Agrega tu API Key de Gemini, OpenAI, Claude, OpenRouter, DeepSeek o NVIDIA para habilitar el asistente de auto-mapeo JSON.
          </p>
          <button
            onClick={handleOpenCreate}
            className="evo-btn-primary text-xs px-4 py-2 rounded-xl inline-flex items-center gap-1.5 cursor-pointer"
          >
            <Plus className="w-4 h-4" /> Conectar Primer Proveedor IA
          </button>
        </div>
      ) : (
        <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
          {providers.map((p) => {
            const cat = catalog.find((c) => c.type === p.provider_type);
            return (
              <div
                key={p.provider_code}
                className={`bg-[#111827] border rounded-2xl p-4 space-y-3 transition ${
                  p.is_default ? 'border-emerald-500/50' : 'border-slate-800 hover:border-slate-700'
                }`}
              >
                <div className="flex items-start justify-between gap-2">
                  <div>
                    <div className="flex items-center gap-2 flex-wrap">
                      <h3 className="text-sm font-bold text-white">{p.name}</h3>
                      <span className="text-[10px] font-bold uppercase px-2 py-0.5 rounded-md bg-sky-500/10 text-sky-400 border border-sky-500/25">
                        {cat?.label || p.provider_type}
                      </span>
                      {p.is_default && (
                        <span className="text-[10px] font-bold px-2 py-0.5 rounded-md bg-emerald-500/15 text-emerald-300 border border-emerald-500/30 flex items-center gap-1">
                          <Star className="w-2.5 h-2.5 fill-emerald-400" /> Predeterminado
                        </span>
                      )}
                      {!p.is_active && (
                        <span className="text-[10px] font-bold px-2 py-0.5 rounded-md bg-rose-500/15 text-rose-300 border border-rose-500/30">
                          Pausado
                        </span>
                      )}
                    </div>
                    <p className="text-xs text-slate-400 mt-1 font-mono">
                      Modelo: <span className="text-sky-300">{p.model_name}</span> · Temp: {p.temperature} · MaxTokens: {p.max_tokens}
                    </p>
                  </div>
                </div>

                <div className="bg-[#0b1120] border border-slate-800 rounded-xl px-3 py-2 flex items-center justify-between text-[11px] gap-2">
                  <span className="text-slate-300 flex items-center gap-1.5 font-mono truncate">
                    <Key className="w-3 h-3 text-emerald-400 shrink-0" />
                    {p.has_api_key ? p.api_key_masked : 'Sin API Key'}
                  </span>
                  <span className="text-slate-500 truncate max-w-[180px]" title={p.base_url}>
                    {p.base_url}
                  </span>
                </div>

                {testResult && testResult.code === p.provider_code && (
                  <div
                    className={`p-2.5 rounded-xl text-[11px] flex items-center gap-2 ${
                      testResult.ok
                        ? 'bg-emerald-500/15 border border-emerald-500/30 text-emerald-300'
                        : 'bg-rose-500/15 border border-rose-500/30 text-rose-300'
                    }`}
                  >
                    {testResult.ok ? <CheckCircle2 className="w-3.5 h-3.5 shrink-0" /> : <AlertTriangle className="w-3.5 h-3.5 shrink-0" />}
                    <span>{testResult.msg}</span>
                  </div>
                )}

                <div className="flex items-center justify-end gap-2 pt-1 flex-wrap">
                  <button
                    onClick={() => handleTest(p)}
                    disabled={testingCode === p.provider_code}
                    className="evo-btn-secondary text-xs px-3 py-1.5 rounded-xl flex items-center gap-1.5 cursor-pointer disabled:opacity-50"
                  >
                    {testingCode === p.provider_code ? <RefreshCw className="w-3 h-3 animate-spin text-emerald-400" /> : <Play className="w-3 h-3 text-emerald-400" />}
                    Probar
                  </button>
                  {!p.is_default && (
                    <button
                      onClick={() => handleSetDefault(p)}
                      className="evo-btn-secondary text-xs px-3 py-1.5 rounded-xl flex items-center gap-1.5 cursor-pointer"
                    >
                      <Star className="w-3 h-3 text-slate-400" /> Predeterminado
                    </button>
                  )}
                  <button
                    onClick={() => handleOpenEdit(p)}
                    className="evo-btn-secondary text-xs px-3 py-1.5 rounded-xl flex items-center gap-1 cursor-pointer"
                  >
                    <Edit2 className="w-3 h-3" /> Editar
                  </button>
                  <button
                    onClick={() => handleDelete(p)}
                    className="bg-slate-900 hover:bg-rose-500/15 text-slate-400 hover:text-rose-400 border border-slate-800 hover:border-rose-500/40 text-xs px-2.5 py-1.5 rounded-xl cursor-pointer transition"
                    title="Eliminar proveedor"
                  >
                    <Trash2 className="w-3.5 h-3.5" />
                  </button>
                </div>
              </div>
            );
          })}
        </div>
      ))}

      {/* Vista 2: Laboratorio Asistente Auto-Mapeo JSON con IA */}
      {activeSubTab === 'automap' && (
      <div className="bg-[#111827] border border-slate-800 rounded-2xl p-5 space-y-4">
        <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-3 border-b border-slate-800 pb-3">
          <div>
            <h3 className="text-sm font-bold text-white flex items-center gap-2">
              <Wand2 className="w-4 h-4 text-amber-400" />
              Asistente IA: Auto-Mapear JSON Externo → Tarjeta y Gráficos
            </h3>
            <p className="text-xs text-slate-400 mt-0.5">
              Pega el JSON crudo de cualquier plataforma externa (colegios, finanzas, seguimiento) y la IA generará la regla <code className="text-emerald-300">theme_config.mapping</code> una sola vez para que tus envíos diarios corran en 50 ms sin costo de tokens.
            </p>
          </div>
          {providers.length > 0 && (
            <select
              value={selectedProviderCode}
              onChange={(e) => setSelectedProviderCode(e.target.value)}
              className="bg-slate-950 border border-slate-700 rounded-xl px-3 py-2 text-xs text-violet-300 font-semibold"
            >
              {providers.map((p) => (
                <option key={p.provider_code} value={p.provider_code}>
                  {p.name} ({p.model_name})
                </option>
              ))}
            </select>
          )}
        </div>

        <div className="grid grid-cols-1 lg:grid-cols-2 gap-5">
          <div className="space-y-3">
            <div className="grid grid-cols-1 sm:grid-cols-2 gap-3">
              <div>
                <label className="block text-[11px] font-semibold text-slate-400 mb-1">Nombre de Empresa / Cliente</label>
                <input
                  type="text"
                  value={companyName}
                  onChange={(e) => setCompanyName(e.target.value)}
                  className="w-full bg-slate-950 border border-slate-800 rounded-xl px-3 py-2 text-xs text-white"
                  placeholder="Ej: Red Educacional Norte"
                />
              </div>
              <div>
                <label className="block text-[11px] font-semibold text-slate-400 mb-1">¿Qué quieres destacar? (Instrucción)</label>
                <input
                  type="text"
                  value={instruction}
                  onChange={(e) => setInstruction(e.target.value)}
                  className="w-full bg-slate-950 border border-slate-800 rounded-xl px-3 py-2 text-xs text-white"
                  placeholder="Ej: Comparar en barras o dona..."
                />
              </div>
            </div>

            <div>
              <label className="block text-[11px] font-semibold text-slate-400 mb-1">JSON Crudo de la Plataforma Externa</label>
              <textarea
                rows={10}
                value={sampleJsonText}
                onChange={(e) => setSampleJsonText(e.target.value)}
                className="w-full bg-slate-950 border border-slate-800 rounded-xl p-3 font-mono text-xs text-emerald-300 focus:outline-none focus:border-violet-500"
              />
            </div>

            {mappingError && (
              <div className="p-3 rounded-xl bg-rose-500/15 border border-rose-500/30 text-rose-300 text-xs">
                {mappingError}
              </div>
            )}

            <button
              type="button"
              onClick={handleRunAutoMap}
              disabled={mappingLoading || providers.length === 0}
              className="w-full evo-btn-primary text-xs py-2.5 rounded-xl flex items-center justify-center gap-2 cursor-pointer disabled:opacity-50"
            >
              {mappingLoading ? <RefreshCw className="w-4 h-4 animate-spin" /> : <Sparkles className="w-4 h-4" />}
              {mappingLoading ? 'Analizando JSON con IA...' : 'Generar Mapeo y Vista Previa con IA'}
            </button>
          </div>

          <div className="bg-slate-950/70 border border-slate-800 rounded-2xl p-4 flex flex-col justify-between space-y-3">
            {mappingResult ? (
              <>
                <div className="flex items-center justify-between text-[11px] text-slate-400">
                  <span>
                    Generado por <strong className="text-violet-300">{mappingResult.ai_model}</strong> en {mappingResult.ai_latency_ms} ms · PNG en {mappingResult.render_time_ms} ms
                  </span>
                  <button
                    type="button"
                    onClick={copyThemeConfig}
                    className="bg-slate-800 hover:bg-slate-700 text-sky-300 px-2.5 py-1 rounded-lg flex items-center gap-1 cursor-pointer"
                  >
                    {copiedMapping ? <Check className="w-3 h-3 text-emerald-400" /> : <Copy className="w-3 h-3" />}
                    {copiedMapping ? 'Copiado' : 'Copiar theme_config'}
                  </button>
                </div>
                {mappingResult.image_base64 && (
                  <img
                    src={mappingResult.image_base64}
                    alt="Vista previa generada con IA"
                    className="w-full rounded-xl border border-slate-800 shadow-lg"
                  />
                )}
                <pre className="bg-slate-900 border border-slate-800 rounded-xl p-3 text-[11px] font-mono text-amber-200 overflow-x-auto max-h-40">
                  {JSON.stringify(mappingResult.theme_config, null, 2)}
                </pre>
              </>
            ) : (
              <div className="h-full min-h-[260px] flex flex-col items-center justify-center text-center text-slate-500 space-y-2">
                <Sparkles className="w-7 h-7 text-slate-600" />
                <p className="text-xs max-w-xs">
                  Aquí verás la tarjeta PNG generada automáticamente y el JSON de mapeo listo para guardar en tus plantillas o tareas PULL.
                </p>
              </div>
            )}
          </div>
        </div>
      </div>
      )}

      {/* Modal Agregar / Editar Proveedor IA */}
      {modalOpen && (
        <div className="fixed inset-0 z-50 bg-slate-950/85 backdrop-blur-md flex items-center justify-center p-4 overflow-y-auto">
          <div className="bg-slate-900 border border-slate-800 rounded-3xl max-w-xl w-full p-6 space-y-5 shadow-2xl my-auto">
            <div className="flex items-center justify-between border-b border-slate-800 pb-3">
              <div className="flex items-center gap-2.5">
                <div className="w-9 h-9 rounded-xl bg-violet-500/15 border border-violet-500/30 flex items-center justify-center text-violet-400">
                  <Cpu className="w-4 h-4" />
                </div>
                <div>
                  <h3 className="text-sm font-bold text-white">
                    {editingCode ? 'Editar Plataforma IA' : 'Conectar Nueva Plataforma IA'}
                  </h3>
                  <p className="text-[11px] text-slate-400">Se guarda cifrado/seguro en PostgreSQL.</p>
                </div>
              </div>
              <button onClick={() => setModalOpen(false)} className="text-slate-400 hover:text-white cursor-pointer">
                <X className="w-5 h-5" />
              </button>
            </div>

            {formError && (
              <div className="p-3 rounded-xl bg-rose-500/15 border border-rose-500/30 text-rose-300 text-xs">
                {formError}
              </div>
            )}

            <form onSubmit={handleSaveProvider} className="space-y-4">
              <div className="grid grid-cols-1 sm:grid-cols-2 gap-3">
                <div>
                  <label className="block text-xs font-semibold text-slate-300 mb-1">Plataforma IA *</label>
                  <select
                    value={providerType}
                    onChange={(e) => handlePlatformChange(e.target.value)}
                    className="w-full bg-slate-950 border border-slate-800 rounded-xl px-3 py-2 text-xs text-white font-semibold"
                  >
                    {catalog.map((c) => (
                      <option key={c.type} value={c.type}>
                        {c.label}
                      </option>
                    ))}
                  </select>
                </div>
                <div>
                  <label className="block text-xs font-semibold text-slate-300 mb-1">Nombre Descriptivo *</label>
                  <input
                    type="text"
                    required
                    value={name}
                    onChange={(e) => setName(e.target.value)}
                    className="w-full bg-slate-950 border border-slate-800 rounded-xl px-3 py-2 text-xs text-white"
                    placeholder="Ej: Gemini Flash Producción"
                  />
                </div>
              </div>

              {currentCatalogItem && (
                <p className="text-[11px] text-slate-400 bg-slate-950/70 border border-slate-800/80 px-3 py-2 rounded-xl">
                  💡 {currentCatalogItem.description}
                </p>
              )}

              <div>
                <label className="block text-xs font-semibold text-slate-300 mb-1">
                  API Key {editingCode ? '(dejar vacío para mantener la actual)' : '*'}
                </label>
                <div className="relative">
                  <input
                    type={showKey ? 'text' : 'password'}
                    value={apiKey}
                    onChange={(e) => setApiKey(e.target.value)}
                    placeholder={editingCode ? '•••••••••••• (sin cambios)' : 'sk-... / AIza... / nvapi-...'}
                    className="w-full bg-slate-950 border border-slate-800 rounded-xl px-3 py-2 pr-10 text-xs text-amber-300 font-mono"
                  />
                  <button
                    type="button"
                    onClick={() => setShowKey(!showKey)}
                    className="absolute right-2.5 top-2 text-slate-400 hover:text-white cursor-pointer"
                  >
                    {showKey ? <EyeOff className="w-4 h-4" /> : <Eye className="w-4 h-4" />}
                  </button>
                </div>
              </div>

              <div>
                <div className="flex items-center justify-between mb-1">
                  <label className="text-xs font-semibold text-slate-300">Modelo a Utilizar *</label>
                  <button
                    type="button"
                    onClick={() => setCustomModel(!customModel)}
                    className="text-[11px] text-violet-400 hover:text-violet-300 cursor-pointer"
                  >
                    {customModel ? 'Elegir de lista sugerida' : 'Escribir modelo manualmente'}
                  </button>
                </div>
                {customModel || !currentCatalogItem?.models?.length ? (
                  <input
                    type="text"
                    required
                    value={modelName}
                    onChange={(e) => setModelName(e.target.value)}
                    className="w-full bg-slate-950 border border-slate-800 rounded-xl px-3 py-2 text-xs text-sky-300 font-mono"
                    placeholder="Ej: meta/llama-3.3-70b-instruct"
                  />
                ) : (
                  <select
                    value={modelName}
                    onChange={(e) => setModelName(e.target.value)}
                    className="w-full bg-slate-950 border border-slate-800 rounded-xl px-3 py-2 text-xs text-sky-300 font-mono"
                  >
                    {currentCatalogItem.models.map((m) => (
                      <option key={m} value={m}>
                        {m}
                      </option>
                    ))}
                  </select>
                )}
              </div>

              <div>
                <label className="block text-xs font-semibold text-slate-300 mb-1">Endpoint Base URL</label>
                <input
                  type="text"
                  value={baseUrl}
                  onChange={(e) => setBaseUrl(e.target.value)}
                  className="w-full bg-slate-950 border border-slate-800 rounded-xl px-3 py-2 text-xs text-slate-300 font-mono"
                />
              </div>

              <div className="grid grid-cols-2 gap-3">
                <div>
                  <label className="block text-xs font-semibold text-slate-300 mb-1">Temperatura ({temperature})</label>
                  <input
                    type="number"
                    step="0.1"
                    min="0"
                    max="2"
                    value={temperature}
                    onChange={(e) => setTemperature(parseFloat(e.target.value) || 0)}
                    className="w-full bg-slate-950 border border-slate-800 rounded-xl px-3 py-2 text-xs text-white font-mono"
                  />
                </div>
                <div>
                  <label className="block text-xs font-semibold text-slate-300 mb-1">Max Tokens</label>
                  <input
                    type="number"
                    min="128"
                    max="32000"
                    value={maxTokens}
                    onChange={(e) => setMaxTokens(parseInt(e.target.value, 10) || 1500)}
                    className="w-full bg-slate-950 border border-slate-800 rounded-xl px-3 py-2 text-xs text-white font-mono"
                  />
                </div>
              </div>

              <div className="flex items-center gap-6 pt-1">
                <label className="flex items-center gap-2 text-xs text-slate-300 cursor-pointer">
                  <input
                    type="checkbox"
                    checked={isActive}
                    onChange={(e) => setIsActive(e.target.checked)}
                    className="rounded border-slate-700"
                  />
                  Proveedor Activo
                </label>
                <label className="flex items-center gap-2 text-xs text-slate-300 cursor-pointer">
                  <input
                    type="checkbox"
                    checked={isDefault}
                    onChange={(e) => setIsDefault(e.target.checked)}
                    className="rounded border-slate-700"
                  />
                  Usar como Predeterminado
                </label>
              </div>

              <div className="flex justify-end gap-3 pt-3 border-t border-slate-800">
                <button
                  type="button"
                  onClick={() => setModalOpen(false)}
                  className="px-4 py-2 rounded-xl bg-slate-800 text-slate-300 text-xs font-semibold cursor-pointer"
                >
                  Cancelar
                </button>
                <button
                  type="submit"
                  disabled={saving}
                  className="px-5 py-2 rounded-xl bg-violet-600 hover:bg-violet-500 text-white text-xs font-bold cursor-pointer disabled:opacity-50"
                >
                  {saving ? 'Guardando...' : 'Guardar Proveedor IA'}
                </button>
              </div>
            </form>
          </div>
        </div>
      )}
    </div>
  );
};
