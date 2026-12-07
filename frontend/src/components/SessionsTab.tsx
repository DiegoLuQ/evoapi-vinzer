import React, { useState, useEffect } from 'react';
import { QrCode, Wifi, RefreshCw, Smartphone, Plus, Trash2, LogOut, CheckCircle2, AlertCircle, RotateCcw, ArrowUpCircle, Sparkles, ExternalLink } from 'lucide-react';
import { api } from '../services/api';

export const SessionsTab: React.FC = () => {
  const [instances, setInstances] = useState<any[]>([]);
  const [loading, setLoading] = useState(false);
  const [qrCode, setQrCode] = useState<string | null>(null);
  const [activeQrInstance, setActiveQrInstance] = useState<string | null>(null);
  const [isModalOpen, setIsModalOpen] = useState(false);
  const [newInstanceName, setNewInstanceName] = useState('vinzer_pro_shared');
  const [actionMsg, setActionMsg] = useState<{ type: 'success' | 'error'; text: string } | null>(null);

  // Version Sentinel State
  const [engineInfo, setEngineInfo] = useState<any>(null);
  const [checkingVer, setCheckingVer] = useState(false);
  const [updatingEngine, setUpdatingEngine] = useState(false);

  const fetchInstances = async () => {
    setLoading(true);
    try {
      const data = await api.getInstances();
      setInstances(data.instances || []);
    } catch (err: any) {
      console.error('Error fetching instances:', err);
    } finally {
      setLoading(false);
    }
  };

  const fetchEngineInfo = async (force: boolean = false) => {
    setCheckingVer(true);
    try {
      const data = await api.checkEngineVersion(force);
      if (data && data.success) {
        setEngineInfo(data);
        if (force) {
          if (data.update_available) {
            setActionMsg({ type: 'success', text: `¡Nueva versión encontrada! Evolution API ${data.latest_version} está disponible.` });
          } else {
            setActionMsg({ type: 'success', text: `Evolution API está al día en la última versión (${data.installed_version}).` });
          }
        }
      }
    } catch (err: any) {
      console.error('Error fetching engine info:', err);
    } finally {
      setCheckingVer(false);
    }
  };

  const handleUpdateEngine = async () => {
    if (!confirm(`¿Actualizar Evolution API a la versión ${engineInfo?.latest_version}? Los contenedores se descargarán y reiniciarán automáticamente.`)) return;
    setUpdatingEngine(true);
    try {
      setActionMsg({ type: 'success', text: 'Descargando e instalando la última versión de Evolution API... Esto puede tomar un minuto.' });
      const res = await api.updateEngine();
      if (res.success) {
        setActionMsg({ type: 'success', text: '¡Evolution API actualizado y reiniciado con éxito!' });
        await fetchEngineInfo(true);
        await fetchInstances();
      } else {
        setActionMsg({ type: 'error', text: 'Error al actualizar: ' + (res.error || res.message) });
      }
    } catch (err: any) {
      setActionMsg({ type: 'error', text: 'Error durante la actualización: ' + err.message });
    } finally {
      setUpdatingEngine(false);
    }
  };

  useEffect(() => {
    fetchInstances();
    fetchEngineInfo(false);
    const interval = setInterval(fetchInstances, 12000);
    return () => clearInterval(interval);
  }, []);

  // Polling when QR is open to auto-close on connect
  useEffect(() => {
    if (!activeQrInstance) return;
    const pollInterval = setInterval(async () => {
      const data = await api.getInstances();
      const current = (data.instances || []).find((x: any) => x.name === activeQrInstance);
      if (current && current.state === 'open') {
        setQrCode(null);
        setActiveQrInstance(null);
        setActionMsg({ type: 'success', text: `¡WhatsApp vinculado exitosamente a ${current.name}!` });
        fetchInstances();
      }
    }, 3000);
    return () => clearInterval(pollInterval);
  }, [activeQrInstance]);

  const handleRequestQr = async (instanceName: string) => {
    try {
      setLoading(true);
      const data = await api.getQr(instanceName);
      if (data.qrcode && data.qrcode.base64) {
        setQrCode(data.qrcode.base64);
        setActiveQrInstance(instanceName);
      } else if (data.base64) {
        setQrCode(data.base64);
        setActiveQrInstance(instanceName);
      } else if (data.pairingCode) {
        alert(`Código de vinculación: ${data.pairingCode}`);
      } else {
        alert(data.message || 'La sesión ya está conectada o no requiere nuevo código QR.');
      }
    } catch (err: any) {
      alert('Error solicitando QR: ' + err.message);
    } finally {
      setLoading(false);
    }
  };

  const handleCleanQr = async (instanceName: string) => {
    try {
      setLoading(true);
      setActionMsg({
        type: 'success',
        text: `Purgando sesión previa de '${instanceName}' para generar un código QR 100% limpio y evitar rechazo de WhatsApp...`
      });
      try {
        await api.logoutInstance(instanceName);
      } catch (e) {
        // Ignorar si ya estaba desconectado
      }
      await new Promise(r => setTimeout(r, 1200));
      const data = await api.getQr(instanceName);
      if (data.qrcode && data.qrcode.base64) {
        setQrCode(data.qrcode.base64);
        setActiveQrInstance(instanceName);
      } else if (data.base64) {
        setQrCode(data.base64);
        setActiveQrInstance(instanceName);
      }
      await fetchInstances();
    } catch (err: any) {
      setActionMsg({ type: 'error', text: 'Error generando QR limpio: ' + err.message });
    } finally {
      setLoading(false);
    }
  };

  const handleCreateInstance = async (e: React.FormEvent) => {
    e.preventDefault();
    const clean = newInstanceName.trim().toLowerCase().replace(/[^a-z0-9_-]/g, '_');
    if (!clean) return;

    try {
      setLoading(true);
      await api.createInstance(clean);
      setIsModalOpen(false);
      setActionMsg({ type: 'success', text: `Instancia '${clean}' creada correctamente. Generando código QR...` });
      await fetchInstances();
      await handleCleanQr(clean);
    } catch (err: any) {
      setActionMsg({ type: 'error', text: 'Error creando instancia: ' + err.message });
    } finally {
      setLoading(false);
    }
  };

  const handleLogout = async (name: string) => {
    if (!confirm(`¿Desconectar el número de WhatsApp de '${name}'?`)) return;
    try {
      setLoading(true);
      await api.logoutInstance(name);
      setActionMsg({ type: 'success', text: `Instancia '${name}' desconectada.` });
      await fetchInstances();
    } catch (err: any) {
      setActionMsg({ type: 'error', text: 'Error desconectando: ' + err.message });
    } finally {
      setLoading(false);
    }
  };

  const handleDelete = async (name: string) => {
    if (!confirm(`¿Eliminar completamente la conexión '${name}'? Deberás escanear el QR nuevamente para volver a usarla.`)) return;
    try {
      setLoading(true);
      await api.deleteInstance(name);
      if (activeQrInstance === name) {
        setQrCode(null);
        setActiveQrInstance(null);
      }
      setActionMsg({ type: 'success', text: `Conexión '${name}' eliminada correctamente.` });
      await fetchInstances();
    } catch (err: any) {
      setActionMsg({ type: 'error', text: 'Error eliminando: ' + err.message });
    } finally {
      setLoading(false);
    }
  };

  return (
    <div className="space-y-6">
      {/* Engine & Version Sentinel Card */}
      <div className="bg-[#111827] rounded-2xl border border-slate-800 p-5 shadow-xl space-y-4">
        <div className="flex flex-col md:flex-row md:items-center justify-between gap-4">
          <div className="space-y-1">
            <div className="flex items-center gap-2 flex-wrap">
              <Sparkles className="w-5 h-5 text-sky-400" />
              <h2 className="text-base font-bold text-white">Motor Evolution API & Versiones Oficiales</h2>
              <span className="text-[10px] font-bold bg-[#0b1120] text-sky-300 border border-slate-800 px-2.5 py-0.5 rounded-full font-mono">
                v{engineInfo?.installed_version || '2.3.8'}
              </span>
            </div>
            <p className="text-xs text-slate-400">
              Protocolo WhatsApp Web activo:{' '}
              <span className="font-mono text-emerald-400 font-semibold">2.3000.1028355510</span> (Handshake estricto para vinculación QR y recepción garantizada).
            </p>
          </div>

          <div className="flex items-center gap-2">
            {engineInfo?.update_available && engineInfo.can_self_update ? (
              <button
                onClick={handleUpdateEngine}
                disabled={updatingEngine}
                className="bg-rose-500 hover:bg-rose-400 text-white font-bold text-xs px-4 py-2.5 rounded-xl flex items-center gap-2 transition shadow-lg shadow-rose-500/20 cursor-pointer"
              >
                <ArrowUpCircle className="w-4 h-4" />
                {updatingEngine ? 'Actualizando...' : `Actualizar a v${engineInfo.latest_version}`}
              </button>
            ) : (
              <button
                onClick={() => fetchEngineInfo(true)}
                disabled={checkingVer}
                className="evo-btn-secondary text-xs px-3.5 py-2.5 flex items-center gap-2 cursor-pointer"
                title="Consultar la API oficial de GitHub para buscar nuevas versiones"
              >
                <RefreshCw className={`w-3.5 h-3.5 ${checkingVer ? 'animate-spin' : ''}`} />
                {checkingVer ? 'Verificando...' : 'Verificar Actualizaciones'}
              </button>
            )}
          </div>
        </div>

        {/* Update Available Highlight Banner */}
        {engineInfo?.update_available && (
          <div className="bg-rose-500/10 border border-rose-500/30 rounded-xl p-4 flex flex-col md:flex-row items-start md:items-center justify-between gap-3 text-xs">
            <div className="space-y-1">
              <div className="flex items-center gap-2 text-rose-300 font-bold">
                <AlertCircle className="w-4 h-4 text-rose-400" />
                <span>¡Nueva versión disponible en GitHub! Evolution API {engineInfo.latest_version}</span>
              </div>
              <p className="text-slate-300 text-[11px] leading-relaxed">
                {engineInfo.notes_snippet || 'Correcciones críticas de Baileys para recepción de stanzas de WhatsApp y mejoras de estabilidad.'}
              </p>
              {!engineInfo.can_self_update && (
                <p className="text-slate-400 text-[11px]">La actualización se aplica desde el servidor.</p>
              )}
            </div>
            {engineInfo.release_url && (
              <a
                href={engineInfo.release_url}
                target="_blank"
                rel="noreferrer"
                className="text-sky-400 hover:text-sky-300 flex items-center gap-1 text-[11px] shrink-0 font-medium underline"
              >
                <span>Ver Release Notes</span>
                <ExternalLink className="w-3 h-3" />
              </a>
            )}
          </div>
        )}
      </div>

      {/* Network & ISP Banner */}
      <div className="bg-[#111827] rounded-2xl border border-slate-800 p-5 sm:p-6 shadow-xl flex flex-col md:flex-row md:items-center justify-between gap-4">
        <div className="space-y-1">
          <div className="flex items-center gap-2 flex-wrap">
            <Wifi className="w-5 h-5 text-emerald-400" />
            <h2 className="text-base font-bold text-white">Red & Conexión WhatsApp</h2>
            <span className="text-[10px] font-semibold bg-emerald-500/10 text-emerald-400 border border-emerald-500/20 px-2.5 py-0.5 rounded-full">
              IP Residencial CL Estática
            </span>
          </div>
          <p className="text-xs text-slate-400">
            Conexión enrutada y protegida con emulación Baileys anti-bloqueo y delays aleatorios (2.5s - 4.5s).
          </p>
        </div>
        <div className="flex items-center gap-2 flex-wrap">
          <button
            onClick={fetchInstances}
            className="evo-btn-secondary text-xs px-3.5 py-2.5 flex items-center gap-2 cursor-pointer"
          >
            <RefreshCw className={`w-3.5 h-3.5 ${loading ? 'animate-spin' : ''}`} />
            Actualizar
          </button>
          <button
            onClick={() => setIsModalOpen(true)}
            className="evo-btn-primary text-xs px-4 py-2.5 flex items-center gap-2 cursor-pointer"
          >
            <Plus className="w-4 h-4" />
            Nueva Conexión de WhatsApp
          </button>
        </div>
      </div>

      {/* Action Notification */}
      {actionMsg && (
        <div
          className={`p-4 rounded-xl border flex items-center justify-between text-xs font-semibold ${
            actionMsg.type === 'success'
              ? 'bg-emerald-500/10 border-emerald-500/30 text-emerald-300'
              : 'bg-rose-500/10 border-rose-500/30 text-rose-300'
          }`}
        >
          <div className="flex items-center gap-2">
            {actionMsg.type === 'success' ? <CheckCircle2 className="w-4 h-4" /> : <AlertCircle className="w-4 h-4" />}
            <span>{actionMsg.text}</span>
          </div>
          <button onClick={() => setActionMsg(null)} className="text-slate-400 hover:text-white text-xs cursor-pointer">
            ✕
          </button>
        </div>
      )}

      {/* QR Code Section */}
      {qrCode && (
        <div className="bg-[#111827] rounded-2xl border border-emerald-500/40 p-6 shadow-2xl flex flex-col md:flex-row items-center justify-between gap-6">
          <div className="space-y-3 max-w-lg">
            <div className="flex items-center gap-2">
              <QrCode className="w-6 h-6 text-emerald-400" />
              <h3 className="text-lg font-bold text-white">Vincular Chip de WhatsApp ({activeQrInstance})</h3>
            </div>
            <p className="text-xs text-slate-300 leading-relaxed">
              1. Abre WhatsApp en tu celular físico.<br />
              2. Toca <strong>Ajustes</strong> o los tres puntos → <strong>Dispositivos vinculados</strong>.<br />
              3. Toca <strong>Vincular un dispositivo</strong> y apunta la cámara a este código QR.
            </p>
            <div className="bg-amber-500/10 border border-amber-500/25 rounded-xl p-3 text-[11px] text-amber-300 space-y-1">
              <p className="font-bold">Si WhatsApp dice "No se pudo vincular":</p>
              <p>
                Haz clic en <strong>"Regenerar QR Limpio"</strong> para purgar tokens residuales y generar una vinculación completamente nueva.
              </p>
            </div>
            <div className="pt-2 flex gap-2 flex-wrap">
              <button
                onClick={() => {
                  setQrCode(null);
                  setActiveQrInstance(null);
                }}
                className="evo-btn-secondary text-xs px-3.5 py-2 cursor-pointer"
              >
                Cerrar QR
              </button>
              {activeQrInstance && (
                <button
                  onClick={() => handleCleanQr(activeQrInstance)}
                  className="bg-amber-500/15 hover:bg-amber-500/25 text-amber-300 border border-amber-500/30 text-xs px-3.5 py-2 rounded-xl flex items-center gap-1.5 transition cursor-pointer font-semibold"
                >
                  <RotateCcw className="w-3.5 h-3.5" />
                  Regenerar QR Limpio
                </button>
              )}
            </div>
          </div>
          <div className="bg-white p-4 rounded-2xl shadow-2xl flex flex-col items-center shrink-0">
            <img src={qrCode} alt="WhatsApp QR Code" className="w-56 h-56 object-contain" />
            <span className="text-[10px] text-slate-600 font-mono mt-1">Escanear con WhatsApp</span>
          </div>
        </div>
      )}

      {/* Instances Grid */}
      {instances.length === 0 ? (
        <div className="bg-[#111827] rounded-2xl border border-slate-800 p-12 text-center space-y-4">
          <div className="w-16 h-16 rounded-2xl bg-emerald-500/10 border border-emerald-500/25 text-emerald-400 flex items-center justify-center mx-auto">
            <Smartphone className="w-8 h-8" />
          </div>
          <div className="space-y-1">
            <h3 className="text-base font-bold text-white">No hay conexiones de WhatsApp configuradas</h3>
            <p className="text-xs text-slate-400 max-w-md mx-auto">
              Todas las conexiones previas fueron eliminadas. Puedes crear una nueva conexión ahora para el número compartido PRO de Vinzer o para un chip dedicado.
            </p>
          </div>
          <button
            onClick={() => setIsModalOpen(true)}
            className="evo-btn-primary text-xs px-5 py-2.5 inline-flex items-center gap-2 cursor-pointer"
          >
            <Plus className="w-4 h-4" />
            Crear Nueva Conexión de WhatsApp
          </button>
        </div>
      ) : (
        <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
          {instances.map((inst: any) => {
            const isOpen = inst.state === 'open';
            const isConnecting = inst.state === 'connecting';
            const isShared = inst.name.includes('shared') || inst.name.includes('sandbox') || inst.name.includes('pro');

            return (
              <div
                key={inst.name}
                className={`bg-[#111827] rounded-2xl border border-slate-800 border-l-4 p-5 shadow-lg space-y-4 hover:border-slate-700 transition ${
                  isOpen
                    ? 'border-l-emerald-500'
                    : isConnecting
                    ? 'border-l-amber-500'
                    : 'border-l-rose-500'
                }`}
              >
                <div className="flex items-start justify-between gap-2">
                  <div className="flex items-center gap-3 min-w-0">
                    <div
                      className={`w-11 h-11 rounded-xl flex items-center justify-center shrink-0 border ${
                        isOpen
                          ? 'bg-emerald-500/10 text-emerald-400 border-emerald-500/25'
                          : isConnecting
                          ? 'bg-amber-500/10 text-amber-400 border-amber-500/25'
                          : 'bg-rose-500/10 text-rose-400 border-rose-500/25'
                      }`}
                    >
                      <Smartphone className="w-5 h-5" />
                    </div>
                    <div className="min-w-0">
                      <h3 className="text-base font-bold text-white truncate">{inst.name}</h3>
                      <p className="text-xs font-mono text-sky-300">
                        {inst.phone_number ? `+${inst.phone_number}` : 'Número pendiente de vincular'}
                      </p>
                    </div>
                  </div>
                  <span
                    className={`text-[10px] font-bold px-2.5 py-1 rounded-full border shrink-0 ${
                      isOpen
                        ? 'bg-emerald-500/10 text-emerald-300 border-emerald-500/25 flex items-center gap-1.5'
                        : isConnecting
                        ? 'bg-amber-500/10 text-amber-300 border-amber-500/25 flex items-center gap-1.5'
                        : 'bg-rose-500/10 text-rose-300 border-rose-500/25'
                    }`}
                  >
                    {isOpen && <span className="w-1.5 h-1.5 rounded-full bg-emerald-400 animate-pulse" />}
                    {isConnecting && <span className="w-1.5 h-1.5 rounded-full bg-amber-400 animate-pulse" />}
                    {isOpen ? 'CONECTADO' : isConnecting ? 'RECONECTANDO' : 'DESCONECTADO'}
                  </span>
                </div>

                <div className="bg-[#0b1120] p-3.5 rounded-xl border border-slate-800 text-xs text-slate-300 space-y-1.5">
                  <div className="flex justify-between gap-2">
                    <span className="text-slate-400">Rol de Canal:</span>
                    <span className="font-semibold text-white text-right">
                      {isShared ? 'Número Compartido (Plan PRO)' : 'Chip Dedicado (Plan ULTRA)'}
                    </span>
                  </div>
                  <div className="flex justify-between gap-2">
                    <span className="text-slate-400">Perfil Baileys:</span>
                    <span className="text-sky-300 font-mono text-[11px] truncate">
                      {inst.profile_name || 'Sin nombre asignado'}
                    </span>
                  </div>
                </div>

                <div className="flex items-center justify-between pt-1 gap-2">
                  <div className="flex gap-2 flex-wrap">
                    <button
                      onClick={() => handleRequestQr(inst.name)}
                      className={`text-xs px-3.5 py-2 flex items-center gap-1.5 cursor-pointer ${
                        isOpen ? 'evo-btn-secondary' : 'evo-btn-primary'
                      }`}
                    >
                      <QrCode className="w-3.5 h-3.5" />
                      Escanear QR
                    </button>
                    {!isOpen && (
                      <button
                        onClick={() => handleCleanQr(inst.name)}
                        className="evo-btn-secondary text-xs px-3 py-2 flex items-center gap-1.5 cursor-pointer"
                        title="Cierra sesiones residuales y genera un QR 100% fresco para vincular"
                      >
                        <RotateCcw className="w-3.5 h-3.5 text-amber-400" />
                        QR Limpio
                      </button>
                    )}
                    {isOpen && (
                      <button
                        onClick={() => handleLogout(inst.name)}
                        className="evo-btn-secondary text-xs px-3 py-2 flex items-center gap-1.5 cursor-pointer"
                        title="Desconectar sesión"
                      >
                        <LogOut className="w-3.5 h-3.5 text-rose-400" />
                        Desconectar
                      </button>
                    )}
                  </div>
                  <button
                    onClick={() => handleDelete(inst.name)}
                    className="text-slate-400 hover:text-rose-400 text-xs p-2 rounded-xl hover:bg-rose-500/10 border border-transparent hover:border-rose-500/25 transition cursor-pointer"
                    title="Eliminar esta sesión de WhatsApp"
                  >
                    <Trash2 className="w-4 h-4" />
                  </button>
                </div>
              </div>
            );
          })}
        </div>
      )}

      {/* Modal Nueva Conexión */}
      {isModalOpen && (
        <div className="fixed inset-0 z-50 bg-black/75 backdrop-blur-sm flex items-center justify-center p-4">
          <div className="bg-slate-900 border border-slate-800 rounded-2xl max-w-md w-full p-6 shadow-2xl space-y-4">
            <div className="flex items-center justify-between border-b border-slate-800 pb-3">
              <h3 className="text-base font-bold text-white flex items-center gap-2">
                <Smartphone className="w-5 h-5 text-sky-400" />
                Nueva Conexión de WhatsApp
              </h3>
              <button onClick={() => setIsModalOpen(false)} className="text-slate-400 hover:text-white">
                ✕
              </button>
            </div>

            <form onSubmit={handleCreateInstance} className="space-y-4">
              <div>
                <label className="text-xs font-semibold text-slate-300 block mb-1.5">
                  Nombre de la Sesión / Instancia:
                </label>
                <input
                  type="text"
                  value={newInstanceName}
                  onChange={(e) => setNewInstanceName(e.target.value)}
                  placeholder="ej: vinzer_pro_shared"
                  className="w-full bg-slate-950 border border-slate-700 rounded-xl px-3.5 py-2.5 text-xs text-white focus:outline-none focus:border-sky-400 font-mono"
                  required
                />
                <p className="text-[11px] text-slate-400 mt-1">
                  Usa letras minúsculas, números o guiones bajos (ej: <code className="text-sky-300">vinzer_pro_shared</code>).
                </p>
              </div>

              <div className="bg-slate-950/70 p-3.5 rounded-xl border border-slate-800 text-[11px] text-slate-300 space-y-1">
                <p className="font-semibold text-amber-300">Configuración Automática Anti-Ban:</p>
                <p>• Rechazo automático de llamadas de voz activado.</p>
                <p>• Ignorar grupos de WhatsApp (solo chats privados 1 a 1).</p>
                <p>• Simulación de digitación humana (2.5s a 4.5s).</p>
                <p>• Protocolo WhatsApp Web: 2.3000.1028355510.</p>
              </div>

              <div className="flex justify-end gap-2 pt-2 border-t border-slate-800">
                <button
                  type="button"
                  onClick={() => setIsModalOpen(false)}
                  className="px-4 py-2 rounded-xl text-xs font-semibold text-slate-400 hover:text-white transition"
                >
                  Cancelar
                </button>
                <button
                  type="submit"
                  disabled={loading}
                  className="bg-sky-500 hover:bg-sky-400 text-slate-950 font-bold text-xs px-4 py-2 rounded-xl transition cursor-pointer"
                >
                  {loading ? 'Creando...' : 'Crear y Mostrar QR'}
                </button>
              </div>
            </form>
          </div>
        </div>
      )}
    </div>
  );
};
