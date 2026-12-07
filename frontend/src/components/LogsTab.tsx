import { useState, useEffect } from 'react';
import { History, RotateCw, CheckCircle, XCircle, Wifi, Sparkles, UserX, Search, Clock } from 'lucide-react';
import { api } from '../services/api';
import type { AuditLog } from '../types';

export const LogsTab: React.FC = () => {
  const [logs, setLogs] = useState<AuditLog[]>([]);
  const [loading, setLoading] = useState(false);
  const [searchTerm, setSearchTerm] = useState('');
  const [statusFilter, setStatusFilter] = useState<'all' | 'sent' | 'connected' | 'opted_out' | 'error'>('all');

  const fetchLogs = async () => {
    setLoading(true);
    const data = await api.getAuditLogs();
    setLogs(data);
    setLoading(false);
  };

  useEffect(() => {
    fetchLogs();
  }, []);

  const filteredLogs = logs.filter((l) => {
    const s = (l.status || '').toLowerCase();
    const matchesStatus =
      statusFilter === 'all' ||
      (statusFilter === 'sent' && (s === 'sent' || s === 'delivered' || s === 'read')) ||
      (statusFilter === 'connected' && (s === 'connected' || s === 'open' || s === 'subscribed')) ||
      (statusFilter === 'opted_out' && s === 'opted_out') ||
      (statusFilter === 'error' && !['sent', 'delivered', 'read', 'connected', 'open', 'subscribed', 'opted_out'].includes(s));

    if (!matchesStatus) return false;
    if (!searchTerm.trim()) return true;
    const q = searchTerm.toLowerCase();
    return (
      (l.recipient || '').toLowerCase().includes(q) ||
      (l.action || l.message_type || '').toLowerCase().includes(q) ||
      (l.content || l.spintax_variation || '').toLowerCase().includes(q)
    );
  });

  const renderStatusBadge = (status: string) => {
    const s = (status || '').toLowerCase();
    if (s === 'sent' || s === 'delivered' || s === 'read') {
      const label = s === 'read' ? 'Leído' : s === 'delivered' ? 'Entregado' : 'Enviado';
      return (
        <span className="bg-emerald-500/10 text-emerald-400 border border-emerald-500/20 px-2.5 py-0.5 rounded-md text-[10px] font-semibold flex items-center gap-1.5 w-fit">
          <CheckCircle className="w-3 h-3 text-emerald-400" /> {label}
        </span>
      );
    }
    if (s === 'connected' || s === 'open') {
      return (
        <span className="bg-sky-500/10 text-sky-400 border border-sky-500/20 px-2.5 py-0.5 rounded-md text-[10px] font-semibold flex items-center gap-1.5 w-fit">
          <Wifi className="w-3 h-3 text-sky-400" /> Conectado
        </span>
      );
    }
    if (s === 'subscribed') {
      return (
        <span className="bg-sky-500/10 text-sky-300 border border-sky-500/20 px-2.5 py-0.5 rounded-md text-[10px] font-semibold flex items-center gap-1.5 w-fit">
          <Sparkles className="w-3 h-3 text-sky-400" /> Suscrito (QR)
        </span>
      );
    }
    if (s === 'opted_out') {
      return (
        <span className="bg-amber-500/10 text-amber-400 border border-amber-500/20 px-2.5 py-0.5 rounded-md text-[10px] font-semibold flex items-center gap-1.5 w-fit">
          <UserX className="w-3 h-3 text-amber-400" /> Baja (Opt-Out)
        </span>
      );
    }
    return (
      <span className="bg-rose-500/10 text-rose-400 border border-rose-500/20 px-2.5 py-0.5 rounded-md text-[10px] font-semibold flex items-center gap-1.5 w-fit">
        <XCircle className="w-3 h-3 text-rose-400" /> {status}
      </span>
    );
  };

  return (
    <div className="space-y-5">
      {/* Header */}
      <div className="bg-[#111827] rounded-2xl border border-slate-800 p-5 sm:p-6 shadow-xl flex flex-col md:flex-row md:items-center justify-between gap-4">
        <div>
          <h2 className="text-lg font-bold text-white flex items-center gap-2">
            <History className="w-5 h-5 text-emerald-400" />
            Bitácora Forense Anti-Bloqueo
          </h2>
          <p className="text-xs text-slate-400 mt-1 max-w-2xl">
            Auditoría en tiempo real con delays aplicados por WhatsApp Shield, estados de entrega y trazabilidad criptográfica.
          </p>
        </div>
        <button
          onClick={fetchLogs}
          className="evo-btn-secondary text-xs px-3.5 py-2.5 flex items-center gap-2 cursor-pointer self-start md:self-auto"
        >
          <RotateCw className={`w-3.5 h-3.5 ${loading ? 'animate-spin' : ''}`} />
          Refrescar Bitácora
        </button>
      </div>

      {/* Filter Bar */}
      <div className="flex flex-col md:flex-row md:items-center justify-between gap-3">
        <div className="relative flex-1 max-w-md">
          <Search className="w-4 h-4 text-slate-500 absolute left-3.5 top-1/2 -translate-y-1/2" />
          <input
            type="text"
            value={searchTerm}
            onChange={(e) => setSearchTerm(e.target.value)}
            placeholder="Filtrar por destinatario, acción o mensaje..."
            className="w-full bg-[#0b1120] border border-slate-800 rounded-xl pl-10 pr-4 py-2 text-xs text-white placeholder-slate-500 focus:outline-none focus:border-emerald-500/60"
          />
        </div>

        <div className="inline-flex flex-wrap items-center gap-1.5 bg-[#0b1120] border border-slate-800 p-1 rounded-xl">
          {[
            { id: 'all', label: `Todos (${logs.length})` },
            { id: 'sent', label: 'Enviados' },
            { id: 'connected', label: 'Conexiones' },
            { id: 'opted_out', label: 'Bajas' },
            { id: 'error', label: 'Alertas/Errores' },
          ].map((f) => (
            <button
              key={f.id}
              type="button"
              onClick={() => setStatusFilter(f.id as any)}
              className={`px-3 py-1.5 rounded-lg text-[11px] font-semibold transition cursor-pointer ${
                statusFilter === f.id
                  ? 'bg-emerald-500/15 text-emerald-300 border border-emerald-500/40'
                  : 'text-slate-400 hover:text-white border border-transparent'
              }`}
            >
              {f.label}
            </button>
          ))}
        </div>
      </div>

      {/* Desktop Table */}
      <div className="hidden md:block bg-[#111827] rounded-2xl border border-slate-800 p-4 shadow-lg overflow-x-auto">
        <table className="w-full text-left text-xs">
          <thead>
            <tr className="border-b border-slate-800 text-slate-400 uppercase text-[10px]">
              <th className="pb-3 pl-2">Fecha / Hora</th>
              <th className="pb-3">Destinatario</th>
              <th className="pb-3">Acción</th>
              <th className="pb-3">Contenido Renderizado</th>
              <th className="pb-3">Delay Humano</th>
              <th className="pb-3 pr-2">Estado</th>
            </tr>
          </thead>
          <tbody className="divide-y divide-slate-800/70">
            {filteredLogs.length === 0 ? (
              <tr>
                <td colSpan={6} className="py-10 text-center text-slate-500">
                  No hay registros que coincidan con el filtro actual.
                </td>
              </tr>
            ) : (
              filteredLogs.map((l) => {
                const delaySec = (
                  (typeof l.delay_applied_ms === 'number'
                    ? l.delay_applied_ms
                    : typeof l.delay_ms === 'number'
                    ? l.delay_ms
                    : 0) / 1000
                ).toFixed(1);
                return (
                  <tr key={l.id} className="hover:bg-[#0b1120]/80 transition font-mono">
                    <td className="py-3 pl-2 text-slate-400 text-[11px] whitespace-nowrap">
                      {l.created_at ? l.created_at.substring(5, 19) : '-'}
                    </td>
                    <td className="py-3 text-white font-semibold">{l.recipient}</td>
                    <td className="py-3 text-sky-400 font-semibold">{l.action || l.message_type || 'Aviso'}</td>
                    <td
                      className="py-3 text-slate-300 max-w-xs truncate font-sans text-[11px]"
                      title={l.content || l.spintax_variation || ''}
                    >
                      {l.content || l.spintax_variation || '-'}
                    </td>
                    <td className="py-3 text-amber-300 font-semibold">{delaySec}s</td>
                    <td className="py-3 pr-2">{renderStatusBadge(l.status)}</td>
                  </tr>
                );
              })
            )}
          </tbody>
        </table>
      </div>

      {/* Mobile Cards */}
      <div className="md:hidden space-y-3">
        {filteredLogs.length === 0 ? (
          <div className="bg-[#111827] rounded-2xl border border-slate-800 p-8 text-center text-xs text-slate-500">
            No hay registros que coincidan con el filtro actual.
          </div>
        ) : (
          filteredLogs.map((l) => {
            const delaySec = (
              (typeof l.delay_applied_ms === 'number'
                ? l.delay_applied_ms
                : typeof l.delay_ms === 'number'
                ? l.delay_ms
                : 0) / 1000
            ).toFixed(1);
            return (
              <div
                key={l.id}
                className="bg-[#111827] rounded-2xl border border-slate-800 p-4 space-y-2.5 text-xs"
              >
                <div className="flex items-start justify-between gap-2">
                  <div className="min-w-0">
                    <p className="font-mono font-bold text-white truncate">{l.recipient}</p>
                    <p className="text-[11px] text-sky-400 font-mono">{l.action || l.message_type || 'Aviso'}</p>
                  </div>
                  {renderStatusBadge(l.status)}
                </div>

                {(l.content || l.spintax_variation) && (
                  <p className="bg-[#0b1120] border border-slate-800 rounded-xl p-2.5 text-[11px] text-slate-300 line-clamp-3">
                    {l.content || l.spintax_variation}
                  </p>
                )}

                <div className="flex items-center justify-between text-[10px] text-slate-400 font-mono pt-1 border-t border-slate-800/80">
                  <span className="flex items-center gap-1">
                    <Clock className="w-3 h-3 text-slate-500" />
                    {l.created_at ? l.created_at.substring(5, 19) : '-'}
                  </span>
                  <span className="text-amber-300 font-semibold">Delay: {delaySec}s</span>
                </div>
              </div>
            );
          })
        )}
      </div>
    </div>
  );
};
