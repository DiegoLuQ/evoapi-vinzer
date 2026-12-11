import React, { useState, useEffect } from 'react';
import {
  Users,
  X,
  UserPlus,
  ShieldCheck,
  ShieldOff,
  Trash2,
  RefreshCw,
  Search,
  Building2,
} from 'lucide-react';
import { api } from '../../services/api';
import type { BroadcastGroup } from '../../types';

interface GroupMembersModalProps {
  group: BroadcastGroup | null;
  onClose: () => void;
  onUpdated?: () => void;
}

export const GroupMembersModal: React.FC<GroupMembersModalProps> = ({
  group,
  onClose,
  onUpdated,
}) => {
  const [participants, setParticipants] = useState<any[]>([]);
  const [loading, setLoading] = useState(false);
  const [actionPhone, setActionPhone] = useState<string | null>(null);
  const [newPhone, setNewPhone] = useState('');
  const [adding, setAdding] = useState(false);
  const [searchTerm, setSearchTerm] = useState('');
  const [error, setError] = useState<string | null>(null);

  const loadMembers = async () => {
    if (!group) return;
    setLoading(true);
    setError(null);
    try {
      const res = await api.getBroadcastGroupParticipants(group.group_code);
      setParticipants(Array.isArray(res.participants) ? res.participants : []);
    } catch (err: any) {
      setError(err?.message || 'No se pudieron cargar los miembros del grupo.');
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    if (group) {
      setParticipants([]);
      setSearchTerm('');
      setNewPhone('');
      setError(null);
      loadMembers();
    }
  }, [group?.group_code]);

  if (!group) return null;

  const handleAddMember = async (e: React.FormEvent) => {
    e.preventDefault();
    const clean = newPhone.replace(/\D/g, '');
    if (clean.length < 8) {
      setError('Ingresa un número válido con código de país (ej. 56912345678).');
      return;
    }
    setAdding(true);
    setError(null);
    try {
      const res = await api.updateBroadcastGroupParticipant(group.group_code, 'add', clean);
      setParticipants(Array.isArray(res.participants) ? res.participants : []);
      setNewPhone('');
      onUpdated?.();
    } catch (err: any) {
      setError(err?.message || 'No se pudo agregar al participante.');
    } finally {
      setAdding(false);
    }
  };

  const handleParticipantAction = async (
    participant: any,
    action: 'remove' | 'promote' | 'demote'
  ) => {
    const targetId = participant.id || participant.phone;
    const displayLabel = participant.phone ? `+${participant.phone}` : `LID ${participant.lid || targetId}`;
    if (
      action === 'remove' &&
      !confirm(`¿Eliminar a ${displayLabel} del grupo "${group.subject}"?`)
    ) {
      return;
    }
    setActionPhone(targetId);
    setError(null);
    try {
      const res = await api.updateBroadcastGroupParticipant(group.group_code, action, targetId);
      setParticipants(Array.isArray(res.participants) ? res.participants : []);
      onUpdated?.();
    } catch (err: any) {
      setError(err?.message || 'Error ejecutando la acción (verifica que el bot sea Admin del grupo).');
    } finally {
      setActionPhone(null);
    }
  };

  const filtered = participants.filter((p) => {
    if (!searchTerm.trim()) return true;
    const q = searchTerm.toLowerCase();
    return (
      (p.phone || '').includes(q) ||
      (p.lid || '').includes(q) ||
      (p.name || '').toLowerCase().includes(q) ||
      (p.tenant?.tenant_name || '').toLowerCase().includes(q) ||
      (p.tenant?.external_ref || '').toLowerCase().includes(q)
    );
  });

  const adminCount = participants.filter((p) => p.admin === 'admin' || p.admin === 'superadmin').length;

  return (
    <div
      className="fixed inset-0 z-50 bg-black/75 backdrop-blur-sm flex items-center justify-center p-3 sm:p-6"
      onClick={onClose}
    >
      <div
        className="bg-[#111827] border border-slate-800 rounded-2xl max-w-2xl w-full max-h-[88vh] flex flex-col shadow-2xl overflow-hidden"
        onClick={(e) => e.stopPropagation()}
      >
        {/* Header */}
        <div className="px-6 py-4 border-b border-slate-800 bg-[#0b1120] flex items-center justify-between gap-3">
          <div className="flex items-center gap-3 min-w-0">
            <div className="w-10 h-10 rounded-xl bg-emerald-500/10 border border-emerald-500/25 flex items-center justify-center text-emerald-400 shrink-0">
              <Users className="w-5 h-5" />
            </div>
            <div className="min-w-0">
              <h3 className="text-base font-bold text-white truncate">
                Miembros — {group.subject}
              </h3>
              <p className="text-[11px] text-slate-400 font-mono flex items-center gap-2 flex-wrap">
                <span>{group.group_code}</span>
                <span>•</span>
                <span className="text-emerald-400 font-semibold">{participants.length} miembros</span>
                <span>•</span>
                <span className="text-sky-400">{adminCount} admins</span>
              </p>
            </div>
          </div>

          <div className="flex items-center gap-2 shrink-0">
            <button
              type="button"
              onClick={loadMembers}
              disabled={loading}
              className="evo-btn-secondary p-2 cursor-pointer"
              title="Actualizar lista desde WhatsApp"
            >
              <RefreshCw className={`w-4 h-4 ${loading ? 'animate-spin' : ''}`} />
            </button>
            <button
              type="button"
              onClick={onClose}
              className="p-2 rounded-xl text-slate-400 hover:text-white hover:bg-slate-800 transition cursor-pointer"
            >
              <X className="w-4 h-4" />
            </button>
          </div>
        </div>

        {/* Add Member + Search */}
        <div className="p-4 sm:p-5 border-b border-slate-800 space-y-3 bg-[#111827]">
          <form onSubmit={handleAddMember} className="flex flex-col sm:flex-row gap-2">
            <input
              type="text"
              value={newPhone}
              onChange={(e) => setNewPhone(e.target.value)}
              placeholder="Agregar número (ej. 56912345678)..."
              className="flex-1 bg-[#0b1120] border border-slate-800 focus:border-emerald-500/60 rounded-xl px-3.5 py-2 text-xs font-mono text-white placeholder-slate-500 focus:outline-none"
            />
            <button
              type="submit"
              disabled={adding || !newPhone.trim()}
              className="evo-btn-primary text-xs px-4 py-2 flex items-center justify-center gap-1.5 cursor-pointer disabled:opacity-50 shrink-0"
            >
              <UserPlus className="w-3.5 h-3.5" />
              {adding ? 'Agregando...' : 'Agregar al Grupo'}
            </button>
          </form>

          <div className="relative">
            <Search className="w-3.5 h-3.5 text-slate-500 absolute left-3.5 top-1/2 -translate-y-1/2" />
            <input
              type="text"
              value={searchTerm}
              onChange={(e) => setSearchTerm(e.target.value)}
              placeholder="Buscar por teléfono, nombre o tenant..."
              className="w-full bg-[#0b1120] border border-slate-800 rounded-xl pl-9 pr-3 py-2 text-xs text-white placeholder-slate-500 focus:outline-none focus:border-sky-500/50"
            />
          </div>

          {error && (
            <div className="p-3 rounded-xl bg-rose-500/10 border border-rose-500/30 text-rose-300 text-xs">
              {error}
            </div>
          )}
        </div>

        {/* Members List */}
        <div className="flex-1 overflow-y-auto p-4 sm:p-5 space-y-2">
          {loading && participants.length === 0 ? (
            <p className="text-center text-xs text-slate-500 py-10">
              Consultando miembros en vivo desde WhatsApp...
            </p>
          ) : filtered.length === 0 ? (
            <p className="text-center text-xs text-slate-500 py-10">
              No se encontraron miembros.
            </p>
          ) : (
            filtered.map((m) => {
              const isSuperAdmin = m.admin === 'superadmin';
              const isAdmin = m.admin === 'admin' || isSuperAdmin;
              const targetId = m.id || m.phone;
              const isBusy = actionPhone === targetId;

              return (
                <div
                  key={m.id || m.phone}
                  className="bg-[#0b1120] border border-slate-800 rounded-xl p-3 flex flex-col sm:flex-row sm:items-center justify-between gap-2.5"
                >
                  <div className="min-w-0 space-y-1">
                    <div className="flex items-center gap-2 flex-wrap">
                      {m.phone ? (
                        <span className="font-mono text-xs font-bold text-white">
                          +{m.phone}
                        </span>
                      ) : (
                        <span
                          className="font-mono text-xs font-semibold text-slate-300"
                          title="WhatsApp oculta el número real en este grupo usando un identificador privado LID"
                        >
                          LID {m.lid || m.id}
                        </span>
                      )}
                      {m.name && (
                        <span className="text-xs text-slate-400 truncate">
                          ({m.name})
                        </span>
                      )}
                      {isSuperAdmin ? (
                        <span className="text-[10px] font-bold px-2 py-0.5 rounded bg-emerald-500/15 text-emerald-300 border border-emerald-500/30">
                          Creador / SuperAdmin
                        </span>
                      ) : isAdmin ? (
                        <span className="text-[10px] font-bold px-2 py-0.5 rounded bg-sky-500/15 text-sky-300 border border-sky-500/30">
                          Admin
                        </span>
                      ) : (
                        <span className="text-[10px] px-2 py-0.5 rounded bg-slate-800 text-slate-400 border border-slate-700">
                          Miembro
                        </span>
                      )}
                      {m.tenant && (
                        <span className="text-[10px] font-medium px-2 py-0.5 rounded bg-amber-500/10 text-amber-300 border border-amber-500/25 flex items-center gap-1">
                          <Building2 className="w-3 h-3" />
                          {m.tenant.tenant_name} ({m.tenant.external_ref})
                        </span>
                      )}
                    </div>
                  </div>

                  {!isSuperAdmin && (
                    <div className="flex items-center gap-1.5 shrink-0">
                      {isAdmin ? (
                        <button
                          type="button"
                          disabled={isBusy}
                          onClick={() => handleParticipantAction(m, 'demote')}
                          className="evo-btn-secondary text-[11px] px-2.5 py-1.5 flex items-center gap-1 cursor-pointer disabled:opacity-50"
                          title="Quitar permisos de administrador"
                        >
                          <ShieldOff className="w-3.5 h-3.5 text-amber-400" />
                          Quitar Admin
                        </button>
                      ) : (
                        <button
                          type="button"
                          disabled={isBusy}
                          onClick={() => handleParticipantAction(m, 'promote')}
                          className="evo-btn-secondary text-[11px] px-2.5 py-1.5 flex items-center gap-1 cursor-pointer disabled:opacity-50"
                          title="Asignar como administrador del grupo"
                        >
                          <ShieldCheck className="w-3.5 h-3.5 text-emerald-400" />
                          Hacer Admin
                        </button>
                      )}
                      <button
                        type="button"
                        disabled={isBusy}
                        onClick={() => handleParticipantAction(m, 'remove')}
                        className="p-1.5 rounded-xl text-slate-400 hover:text-rose-400 hover:bg-rose-500/10 border border-transparent hover:border-rose-500/25 transition cursor-pointer disabled:opacity-50"
                        title="Eliminar miembro del grupo"
                      >
                        <Trash2 className="w-3.5 h-3.5" />
                      </button>
                    </div>
                  )}
                </div>
              );
            })
          )}
        </div>
      </div>
    </div>
  );
};
