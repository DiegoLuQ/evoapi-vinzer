import React, { useState } from 'react';
import { createPortal } from 'react-dom';
import { KeyRound, X, Eye, EyeOff, CheckCircle2 } from 'lucide-react';
import { api } from '../services/api';

interface ChangePasswordModalProps {
  username: string;
  onClose: () => void;
}

const MIN_LENGTH = 12;

export const ChangePasswordModal: React.FC<ChangePasswordModalProps> = ({ username, onClose }) => {
  const [current, setCurrent] = useState('');
  const [next, setNext] = useState('');
  const [confirmation, setConfirmation] = useState('');
  const [visible, setVisible] = useState(false);
  const [saving, setSaving] = useState(false);
  const [done, setDone] = useState(false);
  const [errorMsg, setErrorMsg] = useState<string | null>(null);

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    if (next.length < MIN_LENGTH) {
      setErrorMsg(`La nueva contraseña debe tener al menos ${MIN_LENGTH} caracteres.`);
      return;
    }
    if (next !== confirmation) {
      setErrorMsg('La confirmación no coincide con la nueva contraseña.');
      return;
    }
    setSaving(true);
    setErrorMsg(null);
    try {
      await api.changePassword(current, next);
      setDone(true);
    } catch (err: any) {
      setErrorMsg(err.message);
    } finally {
      setSaving(false);
    }
  };

  const fields = [
    { id: 'current-password', label: 'Contraseña actual', value: current, set: setCurrent, autoComplete: 'current-password' },
    { id: 'new-password', label: `Nueva contraseña (mínimo ${MIN_LENGTH} caracteres)`, value: next, set: setNext, autoComplete: 'new-password' },
    { id: 'confirm-password', label: 'Repetir nueva contraseña', value: confirmation, set: setConfirmation, autoComplete: 'new-password' },
  ];

  return createPortal(
    <div className="fixed inset-0 z-[9999] bg-black/80 backdrop-blur-md flex items-center justify-center p-4 overflow-y-auto">
      <div role="dialog" aria-modal="true" aria-labelledby="password-title" className="bg-[#111827] border border-slate-700 rounded-2xl w-full max-w-sm p-5 shadow-2xl space-y-4">
        <div className="flex items-center justify-between">
          <h3 id="password-title" className="text-sm font-bold text-white flex items-center gap-2">
            <KeyRound className="w-4 h-4 text-amber-400" />
            Cambiar contraseña
          </h3>
          <button type="button" onClick={onClose} className="text-slate-400 hover:text-white cursor-pointer" aria-label="Cerrar">
            <X className="w-4 h-4" />
          </button>
        </div>

        {done ? (
          <div className="space-y-4">
            <p className="text-xs text-emerald-300 flex items-start gap-2">
              <CheckCircle2 className="w-4 h-4 shrink-0" />
              Contraseña actualizada. Las demás sesiones abiertas se cerraron.
            </p>
            <button type="button" onClick={onClose} className="evo-btn-primary w-full text-xs py-2.5 cursor-pointer">
              Listo
            </button>
          </div>
        ) : (
          <form onSubmit={handleSubmit} className="space-y-3">
            <input type="text" name="username" value={username} autoComplete="username" readOnly hidden />
            {fields.map((f) => (
              <div key={f.id}>
                <label htmlFor={f.id} className="block text-[11px] text-slate-400 mb-1">{f.label}</label>
                <input
                  id={f.id}
                  type={visible ? 'text' : 'password'}
                  value={f.value}
                  onChange={(e) => f.set(e.target.value)}
                  autoComplete={f.autoComplete}
                  required
                  className="w-full bg-[#0b1120] border border-slate-800 rounded-xl px-3 py-2 text-sm text-white focus:outline-none focus:border-emerald-500/60"
                />
              </div>
            ))}
            <button type="button" onClick={() => setVisible(!visible)} className="text-[11px] text-slate-400 hover:text-white flex items-center gap-1.5 cursor-pointer">
              {visible ? <EyeOff className="w-3.5 h-3.5" /> : <Eye className="w-3.5 h-3.5" />}
              {visible ? 'Ocultar contraseñas' : 'Mostrar contraseñas'}
            </button>
            {errorMsg && <p role="alert" className="text-xs text-rose-300">{errorMsg}</p>}
            <button type="submit" disabled={saving} className="evo-btn-primary w-full text-xs py-2.5 disabled:opacity-50 cursor-pointer">
              {saving ? 'Guardando...' : 'Guardar contraseña'}
            </button>
          </form>
        )}
      </div>
    </div>,
    document.body
  );
};
