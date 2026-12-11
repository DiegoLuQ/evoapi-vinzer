import React, { useState } from 'react';
import { AlertTriangle, Trash2, X, RefreshCw } from 'lucide-react';
import { api } from '../services/api';

interface ResetSystemModalProps {
  isOpen: boolean;
  onClose: () => void;
}

export const ResetSystemModal: React.FC<ResetSystemModalProps> = ({ isOpen, onClose }) => {
  const [confirmText, setConfirmText] = useState('');
  const [wipeClients, setWipeClients] = useState(false);
  const [wipeAiProviders, setWipeAiProviders] = useState(false);
  const [wipeWhitelist, setWipeWhitelist] = useState(false);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);

  if (!isOpen) return null;

  const canConfirm = confirmText.trim().toUpperCase() === 'REINICIAR' && !loading;

  const handleReset = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!canConfirm) return;
    setLoading(true);
    setError(null);
    try {
      const res = await api.factoryResetSystem({
        confirm_text: 'REINICIAR',
        wipe_clients: wipeClients,
        wipe_ai_providers: wipeAiProviders,
        wipe_whitelist: wipeWhitelist,
      });
      alert(res.message || 'Sistema reiniciado desde cero.');
      onClose();
      window.location.reload();
    } catch (err: any) {
      setError(err?.message || 'No se pudo completar el reinicio.');
    } finally {
      setLoading(false);
    }
  };

  return (
    <div
      className="fixed inset-0 z-50 bg-black/80 backdrop-blur-sm flex items-center justify-center p-4"
      onClick={onClose}
    >
      <div
        className="bg-[#111827] border border-rose-500/40 rounded-2xl max-w-lg w-full p-6 shadow-2xl space-y-4"
        onClick={(e) => e.stopPropagation()}
      >
        <div className="flex items-start justify-between border-b border-slate-800 pb-3 gap-3">
          <div className="flex items-center gap-3">
            <div className="w-10 h-10 rounded-xl bg-rose-500/15 border border-rose-500/30 flex items-center justify-center text-rose-400 shrink-0">
              <AlertTriangle className="w-5 h-5" />
            </div>
            <div>
              <h3 className="text-base font-bold text-white">Reiniciar Sistema desde Cero</h3>
              <p className="text-xs text-slate-400">Esta acción no se puede deshacer.</p>
            </div>
          </div>
          <button
            type="button"
            onClick={onClose}
            className="p-1.5 rounded-xl text-slate-400 hover:text-white hover:bg-slate-800 transition cursor-pointer"
          >
            <X className="w-4 h-4" />
          </button>
        </div>

        <div className="bg-[#0b1120] border border-slate-800 rounded-xl p-3.5 text-xs text-slate-300 space-y-1.5">
          <p className="font-semibold text-rose-300">Se eliminará permanentemente:</p>
          <ul className="list-disc list-inside text-slate-400 space-y-1">
            <li>Todas las <strong>sesiones de WhatsApp</strong> en Evolution API (logout + delete).</li>
            <li>Todos los <strong>grupos de Broadcast</strong>, tareas PULL e historial de envíos.</li>
            <li>Todas las <strong>cuentas/tenants</strong>, órdenes, mensajes, logs y alertas.</li>
          </ul>
          <p className="text-[11px] text-emerald-400 pt-1">
            Se conservan tu usuario admin y las plantillas base de Broadcast.
          </p>
        </div>

        <div className="space-y-2 text-xs text-slate-300">
          <p className="text-[11px] font-semibold text-slate-400 uppercase tracking-wider">
            Opciones adicionales:
          </p>
          <label className="flex items-center gap-2 cursor-pointer select-none">
            <input
              type="checkbox"
              checked={wipeClients}
              onChange={(e) => setWipeClients(e.target.checked)}
              className="accent-rose-500 cursor-pointer"
            />
            <span>Eliminar también <strong>Plataformas B2B</strong> (API Keys de Vinzer, Colegios, etc.)</span>
          </label>
          <label className="flex items-center gap-2 cursor-pointer select-none">
            <input
              type="checkbox"
              checked={wipeAiProviders}
              onChange={(e) => setWipeAiProviders(e.target.checked)}
              className="accent-rose-500 cursor-pointer"
            />
            <span>Eliminar también <strong>Proveedores IA</strong></span>
          </label>
          <label className="flex items-center gap-2 cursor-pointer select-none">
            <input
              type="checkbox"
              checked={wipeWhitelist}
              onChange={(e) => setWipeWhitelist(e.target.checked)}
              className="accent-rose-500 cursor-pointer"
            />
            <span>Limpiar también <strong>Whitelist de Pruebas</strong></span>
          </label>
        </div>

        {error && (
          <div className="p-3 rounded-xl bg-rose-500/10 border border-rose-500/30 text-rose-300 text-xs">
            {error}
          </div>
        )}

        <form onSubmit={handleReset} className="space-y-3 pt-1">
          <div>
            <label className="block text-xs text-slate-400 mb-1.5">
              Escribe <code className="text-rose-300 font-bold">REINICIAR</code> para confirmar:
            </label>
            <input
              type="text"
              value={confirmText}
              onChange={(e) => setConfirmText(e.target.value)}
              placeholder="REINICIAR"
              className="w-full bg-[#0b1120] border border-slate-800 focus:border-rose-500/60 rounded-xl px-3.5 py-2 text-xs font-mono text-white focus:outline-none"
            />
          </div>

          <div className="flex justify-end gap-2 pt-1">
            <button
              type="button"
              onClick={onClose}
              className="evo-btn-secondary text-xs px-4 py-2 cursor-pointer"
            >
              Cancelar
            </button>
            <button
              type="submit"
              disabled={!canConfirm}
              className="bg-rose-600 hover:bg-rose-500 disabled:opacity-40 text-white font-bold text-xs px-4 py-2 rounded-xl flex items-center gap-1.5 transition cursor-pointer"
            >
              {loading ? (
                <>
                  <RefreshCw className="w-3.5 h-3.5 animate-spin" />
                  Reiniciando...
                </>
              ) : (
                <>
                  <Trash2 className="w-3.5 h-3.5" />
                  Confirmar Reinicio Total
                </>
              )}
            </button>
          </div>
        </form>
      </div>
    </div>
  );
};
