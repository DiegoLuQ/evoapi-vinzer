import React, { useState, useEffect } from 'react';
import {
  Pencil,
  Building2,
  Lock,
  MessageSquare,
  CheckCircle2,
  RefreshCw,
  X,
} from 'lucide-react';
import { api } from '../../services/api';

interface EditGroupModalProps {
  isOpen: boolean;
  onClose: () => void;
  group: any;
  accounts?: any[];
  clients?: any[];
  onUpdated: () => void;
}

export const EditGroupModal: React.FC<EditGroupModalProps> = ({
  isOpen,
  onClose,
  group,
  accounts = [],
  clients = [],
  onUpdated,
}) => {
  const [subject, setSubject] = useState('');
  const [clientCode, setClientCode] = useState('');
  const [description, setDescription] = useState('');
  const [announceOnly, setAnnounceOnly] = useState(true);
  const [defaultSendMode, setDefaultSendMode] = useState<'both' | 'text' | 'image'>('both');
  const [saving, setSaving] = useState(false);
  const [error, setError] = useState('');

  useEffect(() => {
    if (group) {
      setSubject(group.subject || '');
      setClientCode(group.client_code || '');
      setDescription(group.description || '');
      setAnnounceOnly(Boolean(group.announce_only));
      const mode = (group.default_send_mode || 'both').toLowerCase();
      setDefaultSendMode(mode === 'text' || mode === 'image' ? mode : 'both');
      setError('');
    }
  }, [group]);

  if (!isOpen || !group) return null;

  const currentAccount = accounts.find(
    (a: any) =>
      a.account_code === clientCode ||
      a.external_ref === clientCode ||
      a.name === clientCode
  );
  const currentClient = clients.find(
    (c: any) =>
      c.client_code === clientCode ||
      c.name === clientCode
  );
  const hasKnownOption =
    !clientCode ||
    clientCode === 'global' ||
    accounts.some((a: any) => (a.external_ref || a.account_code) === clientCode) ||
    clients.some((c: any) => c.client_code === clientCode);

  const handleSave = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!subject.trim()) {
      setError('El nombre del grupo es obligatorio.');
      return;
    }
    setSaving(true);
    setError('');
    try {
      await api.updateBroadcastGroup(group.group_code, {
        subject: subject.trim(),
        client_code: clientCode.trim() || 'global',
        description: description.trim(),
        announce_only: announceOnly,
        default_send_mode: defaultSendMode,
      });
      onUpdated();
      onClose();
    } catch (err: any) {
      setError(err?.message || 'Error al actualizar el grupo.');
    } finally {
      setSaving(false);
    }
  };

  return (
    <div className="fixed inset-0 z-50 bg-slate-950/85 backdrop-blur-md flex items-center justify-center p-3 sm:p-6 overflow-y-auto">
      <div className="bg-slate-900 border border-slate-800 rounded-3xl max-w-2xl w-full p-6 sm:p-8 space-y-6 shadow-2xl relative my-auto">
        <div className="flex items-start justify-between border-b border-slate-800 pb-4">
          <div className="flex items-center gap-3">
            <div className="w-10 h-10 rounded-2xl bg-sky-500/15 border border-sky-500/30 flex items-center justify-center text-sky-400">
              <Pencil className="w-5 h-5" />
            </div>
            <div>
              <h3 className="text-base font-bold text-white flex items-center gap-2">
                Configurar / Editar Grupo de WhatsApp
              </h3>
              <p className="text-xs text-slate-400 mt-0.5">
                Código API: <code className="text-emerald-400 font-mono font-bold">{group.group_code}</code>
              </p>
            </div>
          </div>
          <button
            type="button"
            onClick={onClose}
            className="p-1.5 rounded-xl text-slate-400 hover:text-white hover:bg-slate-800 transition cursor-pointer"
          >
            <X className="w-5 h-5" />
          </button>
        </div>

        {error && (
          <div className="p-3 rounded-xl bg-rose-500/15 border border-rose-500/30 text-rose-300 text-xs">
            {error}
          </div>
        )}

        <form onSubmit={handleSave} className="space-y-4 text-left">
          {/* Asignar Empresa / Negocio */}
          <div>
            <label className="block text-xs font-semibold text-slate-300 mb-1 flex items-center gap-1.5">
              <Building2 className="w-3.5 h-3.5 text-sky-400" />
              Plataforma B2B o Empresa Asignada
            </label>
            <select
              value={clientCode}
              onChange={(e) => setClientCode(e.target.value)}
              className="w-full bg-slate-950 border border-slate-800 rounded-xl px-3.5 py-2.5 text-xs text-sky-300 font-semibold cursor-pointer focus:ring-2 focus:ring-sky-500/30"
            >
              <option value="">-- Sin vincular (Global / Sin empresa) --</option>
              {!hasKnownOption && (
                <option value={clientCode}>Actual: {clientCode}</option>
              )}
              {clients.length > 0 && (
                <optgroup label="Plataformas B2B Registradas">
                  {clients.map((c: any) => (
                    <option key={c.client_code} value={c.client_code}>
                      🏢 {c.name} ({c.category} · {c.client_code})
                    </option>
                  ))}
                </optgroup>
              )}
              {accounts.length > 0 && (
                <optgroup label="Cuentas / Crematorios (Vinzer SaaS)">
                  {accounts.map((a: any) => {
                    const name = a.tenant_name || a.name || 'Empresa sin nombre';
                    const ref = a.external_ref || a.account_code;
                    return (
                      <option key={a.account_code} value={ref}>
                        🐾 {name} ({ref})
                      </option>
                    );
                  })}
                </optgroup>
              )}
            </select>
            {(currentClient || currentAccount) && (
              <p className="text-[11px] text-emerald-400 mt-1 flex items-center gap-1">
                ✓ Vinculado a:{' '}
                <strong>
                  {currentClient
                    ? currentClient.name
                    : currentAccount.tenant_name || currentAccount.name}
                </strong>{' '}
                (Código: {currentClient ? currentClient.client_code : currentAccount.external_ref})
              </p>
            )}
          </div>

          {/* Nombre visible del Grupo */}
          <div>
            <label className="block text-xs font-semibold text-slate-300 mb-1">
              Nombre del Grupo en WhatsApp *
            </label>
            <input
              type="text"
              required
              value={subject}
              onChange={(e) => setSubject(e.target.value)}
              className="w-full bg-slate-950 border border-slate-800 rounded-xl px-3.5 py-2.5 text-xs text-white focus:ring-2 focus:ring-emerald-500/30 font-medium"
              placeholder="Ej: 🚨 Alertas Operativas - Garritas al Cielo"
            />
          </div>

          {/* Descripción */}
          <div>
            <label className="block text-xs font-semibold text-slate-300 mb-1">
              Descripción del Canal (Visible en WhatsApp)
            </label>
            <input
              type="text"
              value={description}
              onChange={(e) => setDescription(e.target.value)}
              className="w-full bg-slate-950 border border-slate-800 rounded-xl px-3.5 py-2.5 text-xs text-white"
              placeholder="Canal oficial automatizado de reportes"
            />
          </div>

          {/* Permisos */}
          <div>
            <label className="block text-xs font-semibold text-slate-300 mb-2">
              Política de Envío y Permisos de Participantes
            </label>
            <div className="grid grid-cols-1 sm:grid-cols-2 gap-3">
              <div
                onClick={() => setAnnounceOnly(true)}
                className={`p-3.5 rounded-2xl border cursor-pointer transition ${
                  announceOnly
                    ? 'bg-emerald-500/15 border-emerald-500/50 text-white ring-2 ring-emerald-500/30'
                    : 'bg-slate-950 border-slate-800/90 text-slate-400 hover:border-slate-700'
                }`}
              >
                <div className="flex items-center justify-between mb-1">
                  <span className="flex items-center gap-1.5 font-bold text-xs text-emerald-300">
                    <Lock className="w-4 h-4" /> Solo Bot / Admins
                  </span>
                  {announceOnly && <CheckCircle2 className="w-4 h-4 text-emerald-400" />}
                </div>
                <p className="text-[11px] text-slate-300/80">
                  Modo Anuncio: Los miembros solo leen, no pueden escribir en el grupo.
                </p>
              </div>

              <div
                onClick={() => setAnnounceOnly(false)}
                className={`p-3.5 rounded-2xl border cursor-pointer transition ${
                  !announceOnly
                    ? 'bg-purple-500/15 border-purple-500/50 text-white ring-2 ring-purple-500/30'
                    : 'bg-slate-950 border-slate-800/90 text-slate-400 hover:border-slate-700'
                }`}
              >
                <div className="flex items-center justify-between mb-1">
                  <span className="flex items-center gap-1.5 font-bold text-xs text-purple-300">
                    <MessageSquare className="w-4 h-4" /> Permitir Comentarios
                  </span>
                  {!announceOnly && <CheckCircle2 className="w-4 h-4 text-purple-400" />}
                </div>
                <p className="text-[11px] text-slate-300/80">
                  Grupo Abierto: Los miembros pueden responder y chatear.
                </p>
              </div>
            </div>
          </div>

          {/* Formato de Envío (Imagen vs Solo Texto) */}
          <div>
            <label className="block text-xs font-semibold text-slate-300 mb-2">
              Formato de Alertas al Grupo (Imagen PNG vs. Solo Texto)
            </label>
            <div className="grid grid-cols-1 sm:grid-cols-3 gap-2.5">
              <div
                onClick={() => setDefaultSendMode('both')}
                className={`p-3 rounded-2xl border cursor-pointer transition ${
                  defaultSendMode === 'both'
                    ? 'bg-sky-500/15 border-sky-500/50 text-white ring-2 ring-sky-500/30'
                    : 'bg-slate-950 border-slate-800/90 text-slate-400 hover:border-slate-700'
                }`}
              >
                <div className="flex items-center justify-between mb-1">
                  <span className="font-bold text-xs text-sky-300">🖼️ Imagen + Texto</span>
                  {defaultSendMode === 'both' && <CheckCircle2 className="w-3.5 h-3.5 text-sky-400" />}
                </div>
                <p className="text-[10px] text-slate-300/80">
                  Envía tarjeta visual PNG y texto con enlaces clickeables.
                </p>
              </div>

              <div
                onClick={() => setDefaultSendMode('text')}
                className={`p-3 rounded-2xl border cursor-pointer transition ${
                  defaultSendMode === 'text'
                    ? 'bg-emerald-500/15 border-emerald-500/50 text-white ring-2 ring-emerald-500/30'
                    : 'bg-slate-950 border-slate-800/90 text-slate-400 hover:border-slate-700'
                }`}
              >
                <div className="flex items-center justify-between mb-1">
                  <span className="font-bold text-xs text-emerald-300">💬 Solo Texto</span>
                  {defaultSendMode === 'text' && <CheckCircle2 className="w-3.5 h-3.5 text-emerald-400" />}
                </div>
                <p className="text-[10px] text-slate-300/80">
                  Sin imagen PNG. Solo mensaje de texto limpio y rápido.
                </p>
              </div>

              <div
                onClick={() => setDefaultSendMode('image')}
                className={`p-3 rounded-2xl border cursor-pointer transition ${
                  defaultSendMode === 'image'
                    ? 'bg-amber-500/15 border-amber-500/50 text-white ring-2 ring-amber-500/30'
                    : 'bg-slate-950 border-slate-800/90 text-slate-400 hover:border-slate-700'
                }`}
              >
                <div className="flex items-center justify-between mb-1">
                  <span className="font-bold text-xs text-amber-300">🎨 Solo Imagen</span>
                  {defaultSendMode === 'image' && <CheckCircle2 className="w-3.5 h-3.5 text-amber-400" />}
                </div>
                <p className="text-[10px] text-slate-300/80">
                  Envía únicamente la tarjeta PNG sin texto adjunto.
                </p>
              </div>
            </div>
          </div>

          {/* Botones */}
          <div className="flex items-center justify-end gap-3 pt-3 border-t border-slate-800">
            <button
              type="button"
              onClick={onClose}
              className="px-4 py-2 rounded-xl bg-slate-800 text-slate-300 text-xs font-semibold cursor-pointer"
            >
              Cancelar
            </button>
            <button
              type="submit"
              disabled={saving}
              className="px-5 py-2 rounded-xl bg-sky-500 hover:bg-sky-400 text-slate-950 font-bold text-xs cursor-pointer disabled:opacity-50 flex items-center gap-1.5"
            >
              {saving ? (
                <>
                  <RefreshCw className="w-3.5 h-3.5 animate-spin" /> Guardando...
                </>
              ) : (
                'Guardar Configuración'
              )}
            </button>
          </div>
        </form>
      </div>
    </div>
  );
};
