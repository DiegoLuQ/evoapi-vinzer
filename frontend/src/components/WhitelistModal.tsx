import React, { useState, useEffect } from 'react';
import { createPortal } from 'react-dom';
import { ShieldCheck, Plus, Trash2, Power, Phone, X, CheckCircle2, RotateCcw } from 'lucide-react';
import { api } from '../services/api';
import type { WhitelistItem } from '../types';

interface WhitelistModalProps {
  isOpen: boolean;
  onClose: () => void;
  onUpdated?: () => void;
}

export const WhitelistModal: React.FC<WhitelistModalProps> = ({ isOpen, onClose, onUpdated }) => {
  const [items, setItems] = useState<WhitelistItem[]>([]);
  const [loading, setLoading] = useState(false);
  const [resetting, setResetting] = useState(false);
  const [newPhone, setNewPhone] = useState('');
  const [newLabel, setNewLabel] = useState('');
  const [errorMsg, setErrorMsg] = useState<string | null>(null);
  const [successMsg, setSuccessMsg] = useState<string | null>(null);

  const loadWhitelist = async () => {
    try {
      setLoading(true);
      const data = await api.getWhitelist();
      setItems(data);
    } catch (err: any) {
      setErrorMsg('Error cargando whitelist: ' + err.message);
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    if (isOpen) {
      loadWhitelist();
      setErrorMsg(null);
      setSuccessMsg(null);
    }
  }, [isOpen]);

  if (!isOpen) return null;

  const handleAdd = async (e: React.FormEvent) => {
    e.preventDefault();
    const clean = newPhone.replace(/[^0-9]/g, '');
    if (clean.length < 8) {
      setErrorMsg('Ingresa un número chileno válido (ej: 56912345678)');
      return;
    }

    try {
      setLoading(true);
      setErrorMsg(null);
      await api.addWhitelistNumber(clean, newLabel.trim() || 'Número Autorizado');
      setNewPhone('');
      setNewLabel('');
      setSuccessMsg(`Número +${clean} agregado con éxito a la whitelist.`);
      await loadWhitelist();
      if (onUpdated) onUpdated();
    } catch (err: any) {
      setErrorMsg('Error al agregar: ' + err.message);
    } finally {
      setLoading(false);
    }
  };

  const handleToggle = async (phone: string) => {
    try {
      await api.toggleWhitelistNumber(phone);
      await loadWhitelist();
      if (onUpdated) onUpdated();
    } catch (err: any) {
      setErrorMsg('Error al cambiar estado: ' + err.message);
    }
  };

  const handleRemove = async (phone: string, label: string) => {
    if (!confirm(`¿Eliminar el número +${phone} (${label}) de la whitelist? No podrá recibir mensajes de prueba.`)) return;
    try {
      await api.removeWhitelistNumber(phone);
      setSuccessMsg(`Número +${phone} eliminado de la whitelist.`);
      await loadWhitelist();
      if (onUpdated) onUpdated();
    } catch (err: any) {
      setErrorMsg('Error al eliminar: ' + err.message);
    }
  };

  const handleResetContext = async () => {
    if (!confirm('¿Deseas limpiar y resetear la memoria de pruebas de los bots?\n\nEsto borrará:\n• El historial previo de chat de los números de prueba.\n• La vinculación de 30 días a crematorios anteriores (para evitar respuestas cruzadas).\n• Los cooldowns anti-spam de 1 hora para auto-respuestas.')) {
      return;
    }
    try {
      setResetting(true);
      setErrorMsg('');
      const res = await api.resetSandboxContext();
      setSuccessMsg(res.message || 'Memoria de pruebas limpiada con éxito.');
      if (onUpdated) onUpdated();
    } catch (err: any) {
      setErrorMsg('Error limpiando memoria: ' + (err.message || String(err)));
    } finally {
      setResetting(false);
    }
  };

  return createPortal(
    <div
      className="fixed inset-0 z-[9999] bg-black/80 backdrop-blur-md flex items-center justify-center p-4 overflow-y-auto"
      onClick={(e) => {
        if (e.target === e.currentTarget) onClose();
      }}
    >
      <div className="relative bg-slate-900 border border-slate-800 rounded-2xl max-w-lg w-full p-6 shadow-2xl space-y-4 my-auto ring-1 ring-white/10 animate-in fade-in zoom-in-95 duration-150">
        {/* Header */}
        <div className="flex items-center justify-between border-b border-slate-800 pb-3">
          <div className="flex items-center gap-2.5">
            <div className="w-8 h-8 rounded-xl bg-amber-500/10 border border-amber-500/20 text-amber-400 flex items-center justify-center">
              <ShieldCheck className="w-4 h-4" />
            </div>
            <div>
              <h3 className="text-sm font-bold text-white">Números Autorizados (Whitelist de Pruebas)</h3>
              <p className="text-[11px] text-slate-400">Protección anti-despachos a familias reales. En vivo en base de datos.</p>
            </div>
          </div>
          <button onClick={onClose} className="text-slate-400 hover:text-white transition cursor-pointer">
            <X className="w-4 h-4" />
          </button>
        </div>

        {/* Notifications */}
        {errorMsg && (
          <div className="p-3 rounded-xl bg-rose-500/15 border border-rose-500/30 text-rose-300 text-xs">
            {errorMsg}
          </div>
        )}
        {successMsg && (
          <div className="p-3 rounded-xl bg-emerald-500/15 border border-emerald-500/30 text-emerald-300 text-xs flex items-center gap-1.5">
            <CheckCircle2 className="w-3.5 h-3.5" />
            <span>{successMsg}</span>
          </div>
        )}

        {/* Add Number Form */}
        <form onSubmit={handleAdd} className="bg-slate-950/70 p-3.5 rounded-xl border border-slate-800/80 space-y-3">
          <p className="text-xs font-semibold text-slate-200 flex items-center gap-1.5">
            <Plus className="w-3.5 h-3.5 text-sky-400" /> Agregar Nuevo Teléfono de Pruebas
          </p>
          <div className="grid grid-cols-1 sm:grid-cols-2 gap-2">
            <div>
              <input
                type="text"
                placeholder="569XXXXXXXX"
                value={newPhone}
                onChange={(e) => setNewPhone(e.target.value)}
                className="w-full bg-slate-900 border border-slate-700/80 rounded-lg px-3 py-1.5 text-xs text-white placeholder-slate-500 font-mono focus:outline-none focus:border-amber-400"
                required
              />
            </div>
            <div>
              <input
                type="text"
                placeholder="Etiqueta (ej: Diego Celular)"
                value={newLabel}
                onChange={(e) => setNewLabel(e.target.value)}
                className="w-full bg-slate-900 border border-slate-700/80 rounded-lg px-3 py-1.5 text-xs text-white placeholder-slate-500 focus:outline-none focus:border-amber-400"
              />
            </div>
          </div>
          <div className="flex justify-end">
            <button
              type="submit"
              disabled={loading}
              className="bg-amber-400 hover:bg-amber-300 text-slate-950 font-bold text-xs px-3.5 py-1.5 rounded-lg flex items-center gap-1.5 transition cursor-pointer"
            >
              <Plus className="w-3.5 h-3.5" />
              {loading ? 'Guardando...' : 'Autorizar Número'}
            </button>
          </div>
        </form>

        {/* Numbers List */}
        <div className="space-y-2 max-h-60 overflow-y-auto pr-1">
          {items.length === 0 ? (
            <p className="text-xs text-slate-500 text-center py-4">No hay números autorizados registrados.</p>
          ) : (
            items.map((item) => {
              const isActive = Boolean(item.is_active);
              return (
                <div
                  key={item.phone}
                  className="bg-slate-950/60 p-2.5 px-3 rounded-xl border border-slate-800/80 flex items-center justify-between text-xs hover:border-slate-700 transition"
                >
                  <div className="flex items-center gap-2.5">
                    <Phone className={`w-3.5 h-3.5 ${isActive ? 'text-emerald-400' : 'text-slate-500'}`} />
                    <div>
                      <span className="font-mono font-bold text-white text-xs">+{item.phone}</span>
                      <span className="text-slate-400 ml-2 text-[11px] font-medium">{item.label}</span>
                    </div>
                  </div>

                  <div className="flex items-center gap-1.5">
                    <button
                      onClick={() => handleToggle(item.phone)}
                      className={`px-2 py-0.5 rounded-md text-[10px] font-bold flex items-center gap-1 transition cursor-pointer ${
                        isActive
                          ? 'bg-emerald-500/15 text-emerald-300 border border-emerald-500/30'
                          : 'bg-slate-800 text-slate-400 border border-slate-700'
                      }`}
                      title={isActive ? 'Pausar este número' : 'Activar este número'}
                    >
                      <Power className="w-2.5 h-2.5" />
                      {isActive ? 'ACTIVO' : 'PAUSADO'}
                    </button>
                    <button
                      onClick={() => handleRemove(item.phone, item.label)}
                      className="text-slate-400 hover:text-rose-400 p-1 rounded-md hover:bg-rose-500/10 transition cursor-pointer"
                      title="Eliminar de la lista"
                    >
                      <Trash2 className="w-3 h-3" />
                    </button>
                  </div>
                </div>
              );
            })
          )}
        </div>

        {/* Reset Sandbox Context Action */}
        <div className="bg-slate-950/80 p-3 rounded-xl border border-amber-500/20 flex items-center justify-between gap-3">
          <div className="text-[11px] text-slate-300">
            <span className="font-semibold text-amber-400 block">🧹 Limpiar Memoria de Bots y Pruebas</span>
            <span className="text-slate-400 text-[10px]">Borra ruteos a crematorios viejos y cooldowns de auto-respuesta para los números autorizados.</span>
          </div>
          <button
            type="button"
            disabled={resetting}
            onClick={handleResetContext}
            className="bg-amber-500/20 hover:bg-amber-500/30 text-amber-300 border border-amber-500/40 text-xs px-3 py-1.5 rounded-lg transition font-medium flex items-center gap-1.5 cursor-pointer whitespace-nowrap disabled:opacity-50"
          >
            <RotateCcw className={`w-3.5 h-3.5 ${resetting ? 'animate-spin' : ''}`} />
            {resetting ? 'Limpiando...' : 'Limpiar Memoria'}
          </button>
        </div>

        {/* Footer info */}
        <div className="pt-2 border-t border-slate-800 flex justify-between items-center text-[11px] text-slate-400">
          <span>⚡ Los cambios toman efecto inmediatamente sin reiniciar el servidor.</span>
          <button
            onClick={onClose}
            className="bg-slate-800 hover:bg-slate-700 text-white px-3 py-1.5 rounded-lg text-xs font-semibold cursor-pointer"
          >
            Cerrar
          </button>
        </div>
      </div>
    </div>,
    document.body
  );
};
