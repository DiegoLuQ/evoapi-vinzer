import { useState, useEffect } from 'react';
import { PawPrint, ShieldAlert, Sparkles, Smartphone, Radio, RefreshCw, CheckCircle2, Bot, Copy, Save, Check, Lock } from 'lucide-react';
import { api } from '../services/api';

export const PhasesTab: React.FC = () => {
  const [accounts, setAccounts] = useState<any[]>([]);
  const [selectedCode, setSelectedCode] = useState<string>('vinzer_base');
  const [stages, setStages] = useState<any[]>([]);
  const [isCustom, setIsCustom] = useState<boolean>(false);
  const [optOutKeyword, setOptOutKeyword] = useState<string>('BAJA');
  const [optOutFooter, setOptOutFooter] = useState<string>("_Si no deseas recibir más avisos de este servicio, responde únicamente BAJA._");
  const [loading, setLoading] = useState<boolean>(true);
  const [selectedAccDetails, setSelectedAccDetails] = useState<any>(null);

  // Sub-tab view mode: 'stages' | 'bot_messages'
  const [viewMode, setViewMode] = useState<'stages' | 'bot_messages'>('stages');
  const [systemMessages, setSystemMessages] = useState<Record<string, string>>({
    welcome: '',
    unknown_reply: '',
    opt_out_confirm: '',
    reactivation_confirm: ''
  });
  const [copiedToken, setCopiedToken] = useState<string | null>(null);
  const [savingMessages, setSavingMessages] = useState<boolean>(false);
  const [saveSuccessMsg, setSaveSuccessMsg] = useState<string | null>(null);
  const [savingStages, setSavingStages] = useState<boolean>(false);
  const [saveStagesSuccess, setSaveStagesSuccess] = useState<string | null>(null);

  const handleStageTextChange = (idx: number, newText: string) => {
    setStages((prev) => {
      const copy = [...prev];
      copy[idx] = { ...copy[idx], message_template: newText };
      return copy;
    });
  };

  const handleSaveStages = async () => {
    setSavingStages(true);
    setSaveStagesSuccess(null);
    try {
      await api.saveWorkflowStages({
        account_code: selectedCode,
        stages: stages,
        opt_out_keyword: optOutKeyword,
        opt_out_footer_template: optOutFooter,
      });
      setSaveStagesSuccess('¡Etapas operativas guardadas exitosamente!');
      setTimeout(() => setSaveStagesSuccess(null), 4000);
      await loadStagesForTarget(selectedCode);
    } catch (err: any) {
      alert('Error guardando etapas: ' + (err?.message || 'Error'));
    } finally {
      setSavingStages(false);
    }
  };

  const loadAccounts = async () => {
    try {
      const data = await api.getWorkflowAccounts();
      setAccounts(Array.isArray(data) ? data : []);
    } catch (err) {
      console.error('Error cargando cuentas para workflow:', err);
    }
  };

  const loadStagesForTarget = async (code: string) => {
    setLoading(true);
    try {
      const res = await api.getWorkflowStages(code);
      if (res && res.success) {
        setStages(Array.isArray(res.stages) ? res.stages : []);
        setIsCustom(Boolean(res.is_custom));
        setOptOutKeyword(res.opt_out_keyword || 'BAJA');
        setOptOutFooter(res.opt_out_footer_template || "_Si no deseas recibir más avisos de este servicio, responde únicamente BAJA._");
        setSelectedAccDetails(res.account || null);
        if (res.system_messages) {
          const sys = { ...res.system_messages };
          if (!sys.welcome || !sys.welcome.trim()) {
            sys.welcome = "🕊️ Hola {family_name}, soy {assistant_name}, el angelito que acompañará a {pet_name} en su despedida. Trabajo para {tenant_name} y soy un asistente automático.\n\nEsto es lo que registraste:\n{summary_lines}\n{total_line}\n\nTe avisaré por aquí cada etapa del servicio. Puedes seguirlo en todo momento aquí: {tracking_url}\n\nSi necesitas hablar con el equipo de {tenant_name}, escribe al {support_phone}.";
          }
          setSystemMessages(sys);
        }
      }
    } catch (err) {
      console.error('Error cargando etapas:', err);
    } finally {
      setLoading(false);
    }
  };

  const handleCopyToken = (token: string) => {
    navigator.clipboard.writeText(token);
    setCopiedToken(token);
    setTimeout(() => setCopiedToken(null), 2000);
  };

  const handleSaveSystemMessages = async (e: React.FormEvent) => {
    e.preventDefault();
    setSavingMessages(true);
    setSaveSuccessMsg(null);
    try {
      await api.saveSystemMessages(selectedCode, systemMessages);
      setSaveSuccessMsg('¡Mensajes automáticos del sistema guardados exitosamente!');
      setTimeout(() => setSaveSuccessMsg(null), 5000);
    } catch (err: any) {
      alert('Error guardando mensajes: ' + err.message);
    } finally {
      setSavingMessages(false);
    }
  };

  useEffect(() => {
    loadAccounts();
  }, []);

  useEffect(() => {
    loadStagesForTarget(selectedCode);
  }, [selectedCode]);

  const activeAccount = accounts.find((a) => a.code === selectedCode);
  const isBase = selectedCode === 'vinzer_base';
  const isUltra = activeAccount?.channel_mode === 'dedicated_ultra' || selectedAccDetails?.channel_mode === 'dedicated_ultra';

  return (
    <div className="space-y-6">
      {/* Header Info */}
      <div className="bg-[#111827] rounded-2xl border border-slate-800 p-5 sm:p-6 shadow-xl flex flex-col lg:flex-row lg:items-center justify-between gap-4">
        <div>
          <h2 className="text-lg font-bold text-white flex items-center gap-2">
            <PawPrint className="w-5 h-5 text-emerald-400" />
            Flujo Operativo de Crematorios & Regla de Baja (BAJA)
          </h2>
          <p className="text-xs text-slate-400 mt-1 max-w-2xl">
            Cada crematorio tiene su catálogo dinámico de etapas y su pie de baja exclusivo. Vinzer sincroniza este flujo en tiempo real vía API cuando el crematorio modifica su operación.
          </p>
        </div>

        {/* Tenant selector */}
        <div className="flex items-center gap-2 flex-wrap">
          <span className="text-xs text-slate-400 font-medium whitespace-nowrap">Crematorio:</span>
          <select
            value={selectedCode}
            onChange={(e) => setSelectedCode(e.target.value)}
            className="bg-[#0b1120] border border-slate-800 rounded-xl px-3 py-2 text-xs font-semibold text-sky-300 focus:outline-none focus:border-emerald-500/60 max-w-xs truncate cursor-pointer"
          >
            {accounts.map((a) => (
              <option key={a.code} value={a.code}>
                {a.is_base ? '★ ' + a.name : `${a.name} (${a.channel_mode === 'dedicated_ultra' ? 'Plan ULTRA' : 'Plan PRO'})`}
              </option>
            ))}
          </select>
          <button
            onClick={() => {
              loadAccounts();
              loadStagesForTarget(selectedCode);
            }}
            className="evo-btn-secondary p-2 cursor-pointer"
            title="Refrescar etapas desde la Base de Datos"
          >
            <RefreshCw className={`w-3.5 h-3.5 ${loading ? 'animate-spin' : ''}`} />
          </button>
        </div>
      </div>

      {/* Account Mode & Sync Banner */}
      <div className="bg-[#111827] rounded-2xl border border-slate-800 p-4 flex flex-col md:flex-row md:items-center justify-between gap-3 text-xs">
        <div className="flex items-center gap-3">
          <div className={`w-9 h-9 rounded-xl flex items-center justify-center font-bold shrink-0 border ${
            isBase ? 'bg-amber-500/10 text-amber-400 border-amber-500/25' :
            isUltra ? 'bg-emerald-500/10 text-emerald-400 border-emerald-500/25' :
            'bg-sky-500/10 text-sky-400 border-sky-500/25'
          }`}>
            {isBase ? <Sparkles className="w-4 h-4" /> : isUltra ? <Smartphone className="w-4 h-4" /> : <Radio className="w-4 h-4" />}
          </div>
          <div>
            <div className="flex items-center gap-2 flex-wrap">
              <span className="font-bold text-white">
                {isBase ? 'Plantilla Base General de Vinzer' : activeAccount?.name || selectedAccDetails?.tenant_name || selectedCode}
              </span>
              {!isBase && (
                <span className={`text-[10px] font-bold px-2 py-0.5 rounded-md border ${
                  isUltra ? 'bg-emerald-500/10 text-emerald-300 border-emerald-500/25' : 'bg-sky-500/10 text-sky-300 border-sky-500/25'
                }`}>
                  {isUltra ? 'PLAN ULTRA (CHIP DEDICADO)' : 'PLAN PRO (MOON COMPARTIDO)'}
                </span>
              )}
            </div>
            <p className="text-[11px] text-slate-400 mt-0.5">
              {isBase
                ? 'Flujo estándar predeterminado. Los crematorios que no personalicen sus fases heredan esta plantilla.'
                : isUltra
                ? `Sale por chip propio (${activeAccount?.channel_name || 'Instancia Dedicada'}). Cada notificación se envía desde su línea directa.`
                : 'Sale por número central (Moon). El mensaje inyecta el nombre del crematorio y su teléfono de atención.'}
            </p>
          </div>
        </div>

        {!isBase && (
          <div className="shrink-0 flex items-center gap-1.5 self-start md:self-auto">
            {isCustom ? (
              <span className="bg-emerald-500/10 text-emerald-400 border border-emerald-500/25 px-2.5 py-1 rounded-lg text-[11px] font-semibold flex items-center gap-1.5">
                <CheckCircle2 className="w-3.5 h-3.5" />
                Flujo Personalizado por Vinzer
              </span>
            ) : (
              <span className="bg-[#0b1120] text-slate-400 border border-slate-800 px-2.5 py-1 rounded-lg text-[11px]">
                Heredando Plantilla Base
              </span>
            )}
          </div>
        )}
      </div>

      {/* Subtab Navigation (Segmented Control) */}
      <div className="inline-flex flex-wrap items-center gap-1.5 bg-[#0b1120] border border-slate-800 p-1.5 rounded-2xl">
        <button
          type="button"
          onClick={() => setViewMode('stages')}
          className={`px-4 py-2 rounded-xl text-xs font-semibold transition flex items-center gap-2 cursor-pointer ${
            viewMode === 'stages'
              ? 'bg-emerald-500/15 border border-emerald-500/40 text-emerald-300'
              : 'border border-transparent text-slate-400 hover:text-white hover:bg-slate-800/50'
          }`}
        >
          <PawPrint className="w-3.5 h-3.5" />
          <span>Etapas del Servicio ({stages.length})</span>
        </button>

        <button
          type="button"
          onClick={() => setViewMode('bot_messages')}
          className={`px-4 py-2 rounded-xl text-xs font-semibold transition flex items-center gap-2 cursor-pointer ${
            viewMode === 'bot_messages'
              ? 'bg-emerald-500/15 border border-emerald-500/40 text-emerald-300'
              : 'border border-transparent text-slate-400 hover:text-white hover:bg-slate-800/50'
          }`}
        >
          <Bot className="w-3.5 h-3.5" />
          <span>Mensajes Automáticos & BAJA (4)</span>
        </button>
      </div>

      {/* VISTA 1: ETAPAS DEL FLUJO OPERATIVO */}
      {viewMode === 'stages' && (
        <div className="space-y-6">
          {/* Opt-out Footer Card */}
          <div className="bg-[#111827] rounded-2xl border border-slate-800 p-5 shadow-lg space-y-3">
            <div className="flex items-center justify-between flex-wrap gap-2">
              <h3 className="text-sm font-bold text-white flex items-center gap-2">
                <ShieldAlert className="w-4 h-4 text-rose-400" />
                Pie de Baja Dinámico Obligatorio (BAJA)
              </h3>
              <span className="text-[10px] bg-rose-500/10 text-rose-400 border border-rose-500/20 px-2.5 py-0.5 rounded-full font-semibold">
                Ley 21.719 & Meta WhatsApp
              </span>
            </div>
            <div className="bg-[#0b1120] p-3.5 rounded-xl border border-slate-800 text-xs text-slate-300 font-mono">
              {optOutFooter.replace('{opt_out_keyword}', optOutKeyword)}
            </div>
            <p className="text-[11px] text-slate-400">
              Palabra clave activa para esta cuenta: <code className="text-rose-300 font-bold">{optOutKeyword}</code>. Si la familia responde esta palabra, EvoAPI activa el cortafuegos inmediato de baja.
            </p>
          </div>

          {/* Stages Timeline */}
          <div className="space-y-4">
            <div className="flex items-center justify-between flex-wrap gap-3 bg-[#111827] p-4 rounded-2xl border border-slate-800">
              <div>
                <h3 className="text-xs font-bold text-white uppercase tracking-wider flex items-center gap-2">
                  <PawPrint className="w-4 h-4 text-emerald-400" />
                  Etapas Dinámicas Operativas ({stages.length})
                </h3>
                <span className="text-[11px] text-slate-400">
                  Puedes editar directamente el mensaje que se enviará en cada fase del servicio.
                </span>
              </div>
              <button
                type="button"
                onClick={handleSaveStages}
                disabled={savingStages}
                className="evo-btn-primary text-xs px-4 py-2.5 flex items-center gap-1.5 cursor-pointer disabled:opacity-50"
              >
                <Save className="w-4 h-4" />
                <span>{savingStages ? 'Guardando Etapas...' : 'Guardar Cambios en Etapas'}</span>
              </button>
            </div>

            {saveStagesSuccess && (
              <div className="p-3.5 rounded-2xl bg-emerald-500/10 border border-emerald-500/30 text-emerald-300 text-xs font-semibold flex items-center gap-2">
                <CheckCircle2 className="w-4 h-4 text-emerald-400 shrink-0" />
                <span>{saveStagesSuccess}</span>
              </div>
            )}

            <div className="relative space-y-4 sm:pl-6 before:hidden sm:before:block before:absolute before:left-2.5 before:top-4 before:bottom-4 before:w-px before:bg-slate-800">
              {stages.map((st, idx) => (
                <div
                  key={st.stage_code || idx}
                  className="relative bg-[#111827] rounded-2xl border border-slate-800 p-4 sm:p-5 shadow space-y-3 hover:border-slate-700 transition text-left"
                >
                  <span
                    className={`hidden sm:flex absolute -left-[25px] top-6 w-3 h-3 rounded-full border-2 border-[#090d16] ${
                      st.is_final ? 'bg-emerald-400' : 'bg-sky-400'
                    }`}
                  />
                  <div className="flex items-center justify-between flex-wrap gap-2">
                    <div className="flex items-center gap-2 flex-wrap">
                      <span className="w-6 h-6 rounded-lg bg-emerald-500/10 border border-emerald-500/25 text-emerald-400 font-bold text-xs flex items-center justify-center">
                        {st.stage_order || idx + 1}
                      </span>
                      <h4 className="text-sm font-bold text-white">{st.stage_name}</h4>
                      <code className="text-[10px] bg-[#0b1120] text-sky-300 px-2 py-0.5 rounded font-mono border border-slate-800">
                        ID: {st.stage_code}
                      </code>
                    </div>
                    {st.is_final ? (
                      <span className="text-[10px] bg-emerald-500/10 text-emerald-300 border border-emerald-500/25 px-2.5 py-0.5 rounded-md font-semibold">
                        ETAPA FINAL
                      </span>
                    ) : (
                      <span className="text-[10px] bg-[#0b1120] text-slate-400 border border-slate-800 px-2.5 py-0.5 rounded-md font-medium">
                        EN PROCESO
                      </span>
                    )}
                  </div>

                  <div>
                    <label className="text-[11px] font-semibold text-slate-300 mb-1.5 flex items-center justify-between">
                      <span>Mensaje WhatsApp de la Etapa:</span>
                      <span className="text-[10px] text-slate-500 font-mono">Editable para este negocio</span>
                    </label>
                    <textarea
                      rows={3}
                      value={st.message_template || ''}
                      onChange={(e) => handleStageTextChange(idx, e.target.value)}
                      className="w-full bg-[#0b1120] border border-slate-800 hover:border-slate-700 focus:border-emerald-500/60 rounded-xl p-3 text-xs text-slate-100 font-mono leading-relaxed focus:outline-none transition resize-y"
                      placeholder="Escribe el mensaje de WhatsApp para esta etapa..."
                    />
                  </div>

                  <div className="flex flex-wrap items-center gap-1.5 text-[10px] pt-2 border-t border-slate-800">
                    <span className="text-slate-500 font-semibold">Insertar Variable:</span>
                    {[
                      { token: '{cliente}', label: 'Cliente' },
                      { token: '{mascota}', label: 'Mascota' },
                      { token: '{{numero_oc}}', label: 'N° Orden' },
                      { token: '{{codigo}}', label: 'Cód. Seguimiento' },
                      { token: '{tracking_url}', label: 'Enlace Seguimiento' },
                      { token: '[nombre de empresa]', label: 'Crematorio' },
                      { token: '[telefono crematorio]', label: 'Teléfono' },
                    ].map((tok) => (
                      <button
                        type="button"
                        key={tok.token}
                        onClick={() => {
                          const current = st.message_template || '';
                          handleStageTextChange(idx, current + (current.endsWith(' ') || !current ? '' : ' ') + tok.token);
                        }}
                        className="bg-[#0b1120] hover:bg-slate-800 text-slate-300 hover:text-sky-300 border border-slate-800 px-2 py-0.5 rounded font-mono cursor-pointer transition"
                      >
                        +{tok.token}
                      </button>
                    ))}
                  </div>
                </div>
              ))}
            </div>

            <div className="flex justify-end pt-2">
              <button
                type="button"
                onClick={handleSaveStages}
                disabled={savingStages}
                className="evo-btn-primary text-xs px-5 py-2.5 flex items-center gap-2 cursor-pointer disabled:opacity-50"
              >
                <Save className="w-4 h-4" />
                <span>{savingStages ? 'Guardando Etapas...' : 'Guardar Cambios en Etapas'}</span>
              </button>
            </div>
          </div>
        </div>
      )}

      {/* VISTA 2: MENSAJES DEL SISTEMA Y BOT */}
      {viewMode === 'bot_messages' && (
        <form onSubmit={handleSaveSystemMessages} className="space-y-6">
          {/* Banner explicativo PRO vs ULTRA */}
          <div className="bg-[#111827] rounded-2xl border border-slate-800 p-5 shadow-lg space-y-3">
            <div className="flex items-center justify-between flex-wrap gap-2">
              <h3 className="text-sm font-bold text-white flex items-center gap-2">
                <Bot className="w-4 h-4 text-emerald-400" />
                Mensajes Automáticos del Sistema ({isBase ? 'Plantilla Base Global' : isUltra ? 'Exclusivos Plan ULTRA' : 'Adherido a Plan PRO'})
              </h3>
              <span className={`text-[10px] font-bold px-2.5 py-0.5 rounded-full border ${
                isUltra ? 'bg-emerald-500/10 text-emerald-300 border-emerald-500/25' : 'bg-sky-500/10 text-sky-300 border-sky-500/25'
              }`}>
                {isBase ? 'GLOBAL MOON (PRO)' : isUltra ? 'PERSONALIZABLE (ULTRA)' : 'HEREDA BASE PRO'}
              </span>
            </div>

            <p className="text-xs text-slate-300 leading-relaxed">
              {isBase ? (
                <span>
                  Estás editando la <strong>Plantilla Base Global de Moon</strong>. Todos los crematorios en <strong>Plan PRO</strong> usarán estos textos oficiales por defecto inyectando su propio nombre y celular de soporte.
                </span>
              ) : isUltra ? (
                <span>
                  Este crematorio cuenta con <strong>Plan ULTRA (Chip Propio)</strong>. Puedes personalizar libremente los textos y la identidad del bot exclusivamente para este negocio.
                </span>
              ) : (
                <span className="text-amber-200/90 flex items-center gap-2 bg-amber-500/10 p-3 rounded-xl border border-amber-500/25">
                  <Lock className="w-4 h-4 shrink-0 text-amber-400" />
                  <span>
                    <strong>Modo Plan PRO Protegido:</strong> Este crematorio se adhiere a las plantillas estándar oficiales de Moon para garantizar la calidad y reputación del número común. Para editar la base global, selecciona <em>«Vinzer SaaS (Plantilla Base / General)»</em> en el selector superior.
                  </span>
                </span>
              )}
            </p>

            {/* Tokens / Elementos Dinámicos */}
            <div className="pt-3 border-t border-slate-800">
              <p className="text-[11px] font-bold text-slate-400 mb-2 uppercase tracking-wider flex items-center gap-1.5">
                <Sparkles className="w-3.5 h-3.5 text-sky-400" />
                Elementos Dinámicos Disponibles (Haz clic para copiar):
              </p>
              <div className="flex flex-wrap gap-2">
                {[
                  { token: '{cliente}', label: 'Nombre Cliente' },
                  { token: '{mascota}', label: 'Nombre Mascota' },
                  { token: '[nombre de empresa]', label: 'Nombre Crematorio' },
                  { token: '[telefono crematorio]', label: 'Teléfono Atención' },
                  { token: '{codigo}', label: 'Código de Orden' },
                  { token: '{opt_out_keyword}', label: 'Palabra BAJA' },
                ].map((item) => (
                  <button
                    key={item.token}
                    type="button"
                    onClick={() => handleCopyToken(item.token)}
                    className="bg-[#0b1120] hover:bg-slate-800 border border-slate-800 hover:border-sky-500/40 text-slate-300 hover:text-sky-300 text-xs px-2.5 py-1 rounded-lg font-mono flex items-center gap-1.5 transition cursor-pointer"
                    title={`Copiar ${item.token} (${item.label})`}
                  >
                    <span>{item.token}</span>
                    {copiedToken === item.token ? (
                      <Check className="w-3 h-3 text-emerald-400" />
                    ) : (
                      <Copy className="w-3 h-3 text-slate-500" />
                    )}
                  </button>
                ))}
              </div>
            </div>
          </div>

          {saveSuccessMsg && (
            <div className="p-3.5 rounded-2xl bg-emerald-500/10 border border-emerald-500/30 text-emerald-300 text-xs font-semibold flex items-center gap-2">
              <CheckCircle2 className="w-4 h-4 text-emerald-400 shrink-0" />
              <span>{saveSuccessMsg}</span>
            </div>
          )}

          {/* 4 Cards de Mensajes */}
          <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
            {/* Mensaje 1: Bienvenida Opt-In */}
            <div className="bg-[#111827] rounded-2xl border border-slate-800 p-5 shadow space-y-2.5">
              <div className="flex items-center justify-between gap-2">
                <h4 className="text-xs font-bold text-white uppercase tracking-wide">
                  1. Bienvenida Opt-In (Botón WhatsApp)
                </h4>
                <span className="text-[10px] bg-sky-500/10 text-sky-400 border border-sky-500/20 px-2 py-0.5 rounded-md shrink-0">Primer contacto</span>
              </div>
              <p className="text-[11px] text-slate-400">
                Se envía de inmediato cuando la familia pulsa el botón web para activar el seguimiento.
              </p>
              <textarea
                rows={7}
                value={systemMessages.welcome || ''}
                onChange={(e) => setSystemMessages({ ...systemMessages, welcome: e.target.value })}
                className="w-full bg-[#0b1120] border border-slate-800 rounded-xl p-3 text-xs text-slate-100 font-mono focus:outline-none focus:border-emerald-500/60"
              />
            </div>

            {/* Mensaje 2: Auto-responder a Desconocidos */}
            <div className="bg-[#111827] rounded-2xl border border-slate-800 p-5 shadow space-y-2.5">
              <div className="flex items-center justify-between gap-2">
                <h4 className="text-xs font-bold text-white uppercase tracking-wide">
                  2. Respuesta a Desconocidos (Plan ULTRA)
                </h4>
                <span className="text-[10px] bg-amber-500/10 text-amber-400 border border-amber-500/20 px-2 py-0.5 rounded-md shrink-0">
                  {!isUltra && !isBase ? 'Silenciado en PRO' : 'Línea Dedicada'}
                </span>
              </div>
              <p className="text-[11px] text-slate-400">
                {!isUltra && !isBase
                  ? 'En el Plan PRO (número compartido) está desactivado por diseño para evitar respuestas impersonales a palabras como "gracias" o spam. En Plan ULTRA permite dirigir al teléfono humano.'
                  : 'Responde cuando un número no registrado escribe al canal dedicado del crematorio, derivándolo a la atención humana.'}
              </p>
              <textarea
                rows={5}
                placeholder={!isUltra && !isBase ? '(Silenciado en Plan PRO para evitar respuestas fuera de lugar)' : 'Escribe el mensaje de derivación...'}
                value={systemMessages.unknown_reply || ''}
                onChange={(e) => setSystemMessages({ ...systemMessages, unknown_reply: e.target.value })}
                className="w-full bg-[#0b1120] border border-slate-800 rounded-xl p-3 text-xs text-slate-100 font-mono focus:outline-none focus:border-emerald-500/60"
              />
            </div>

            {/* Mensaje 3: Confirmación de Baja */}
            <div className="bg-[#111827] rounded-2xl border border-slate-800 p-5 shadow space-y-2.5">
              <div className="flex items-center justify-between gap-2">
                <h4 className="text-xs font-bold text-white uppercase tracking-wide">
                  3. Confirmación de Baja (BAJA)
                </h4>
                <span className="text-[10px] bg-rose-500/10 text-rose-400 border border-rose-500/20 px-2 py-0.5 rounded-md shrink-0">Obligatorio Ley</span>
              </div>
              <p className="text-[11px] text-slate-400">
                Confirma de inmediato que se han detenido los envíos para la orden y cómo reactivarse con ALTA.
              </p>
              <textarea
                rows={5}
                value={systemMessages.opt_out_confirm || ''}
                onChange={(e) => setSystemMessages({ ...systemMessages, opt_out_confirm: e.target.value })}
                className="w-full bg-[#0b1120] border border-slate-800 rounded-xl p-3 text-xs text-slate-100 font-mono focus:outline-none focus:border-emerald-500/60"
              />
            </div>

            {/* Mensaje 4: Reactivación Opt-In */}
            <div className="bg-[#111827] rounded-2xl border border-slate-800 p-5 shadow space-y-2.5">
              <div className="flex items-center justify-between gap-2">
                <h4 className="text-xs font-bold text-white uppercase tracking-wide">
                  4. Confirmación de Reactivación (ALTA)
                </h4>
                <span className="text-[10px] bg-emerald-500/10 text-emerald-400 border border-emerald-500/20 px-2 py-0.5 rounded-md shrink-0">Consentimiento</span>
              </div>
              <p className="text-[11px] text-slate-400">
                Confirma cuando el tutor responde con ALTA para volver a recibir avisos.
              </p>
              <textarea
                rows={5}
                value={systemMessages.reactivation_confirm || ''}
                onChange={(e) => setSystemMessages({ ...systemMessages, reactivation_confirm: e.target.value })}
                className="w-full bg-[#0b1120] border border-slate-800 rounded-xl p-3 text-xs text-slate-100 font-mono focus:outline-none focus:border-emerald-500/60"
              />
            </div>
          </div>

          {/* Botón Guardar Cambios */}
          <div className="flex justify-end pt-2">
            <button
              type="submit"
              disabled={savingMessages}
              className="evo-btn-primary text-xs px-5 py-2.5 flex items-center gap-2 cursor-pointer disabled:opacity-50"
            >
              <Save className="w-4 h-4" />
              <span>
                {savingMessages
                  ? 'Guardando...'
                  : isBase
                  ? 'Guardar Plantilla Base Global'
                  : `Guardar Mensajes de ${activeAccount?.name || 'este Crematorio'}`}
              </span>
            </button>
          </div>
        </form>
      )}
    </div>
  );
};
