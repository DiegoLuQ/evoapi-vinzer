import React, { useState, useEffect } from 'react';
import {
  Building2,
  Copy,
  Check,
  RotateCw,
  Phone,
  Radio,
  Search,
  Building,
  Trash2,
  Smartphone,
  X,
  Settings2,
  ShieldAlert,
  Rocket,
  FlaskConical,
  Send,
  Bot,
  AlertTriangle,
  CheckCircle2,
  MessageSquare,
  Ban,
  UserCheck,
  RefreshCw,
  RotateCcw,
  MessageCircle,
  MoreVertical,
} from 'lucide-react';
import { api } from '../services/api';
import type { CrematorioAccount, AccountChatConversation } from '../types';

export const AccountsTab: React.FC = () => {
  const [accounts, setAccounts] = useState<CrematorioAccount[]>([]);
  const [loading, setLoading] = useState(true);
  const [searchTerm, setSearchTerm] = useState('');
  const [copiedCode, setCopiedCode] = useState<string | null>(null);

  // Estados de prueba y feedback en vivo
  const [testingAcc, setTestingAcc] = useState<string | null>(null);
  const [testFeedback, setTestFeedback] = useState<{
    account_code: string;
    success: boolean;
    message: string;
  } | null>(null);

  // Modal de Asignación de Canal/Chip y Entorno
  const [isAssignOpen, setIsAssignOpen] = useState(false);
  const [selectedAcc, setSelectedAcc] = useState<CrematorioAccount | null>(null);
  const [channelMode, setChannelMode] = useState<'shared_pro' | 'dedicated_ultra'>('shared_pro');
  const [channelName, setChannelName] = useState('vinzer_pro_shared');
  const [tenantPhone, setTenantPhone] = useState('');
  const [fallbackToShared, setFallbackToShared] = useState(true);
  const [scheduleMode, setScheduleMode] = useState<'diurnal' | '24_7'>('diurnal');
  const [accountEnv, setAccountEnv] = useState<'sandbox' | 'production'>('sandbox');
  const [availableInstances, setAvailableInstances] = useState<any[]>([]);

  // Modal de Visor de Chats y Bloqueo de Clientes
  const [chatModalAccount, setChatModalAccount] = useState<CrematorioAccount | null>(null);
  const [conversations, setConversations] = useState<AccountChatConversation[]>([]);
  const [loadingChats, setLoadingChats] = useState(false);
  const [selectedChatPhone, setSelectedChatPhone] = useState<string | null>(null);
  const [chatHistory, setChatHistory] = useState<any[]>([]);
  const [loadingHistory, setLoadingHistory] = useState(false);
  const [chatSearch, setChatSearch] = useState('');
  const [blockingPhone, setBlockingPhone] = useState<string | null>(null);
  const [replyText, setReplyText] = useState('');
  const [sendingReply, setSendingReply] = useState(false);
  const [resettingSandbox, setResettingSandbox] = useState(false);
  const [flushingAcc, setFlushingAcc] = useState<string | null>(null);
  const [openMenuAcc, setOpenMenuAcc] = useState<string | null>(null);

  useEffect(() => {
    if (!openMenuAcc) return;
    const handleOutside = () => setOpenMenuAcc(null);
    window.addEventListener('click', handleOutside);
    return () => window.removeEventListener('click', handleOutside);
  }, [openMenuAcc]);

  const handleFlushDeferred = async (acc: CrematorioAccount) => {
    const count = acc.deferred_count || 0;
    if (!confirm(`¿Enviar ahora mismo los ${count} mensaje(s) en espera nocturna de '${acc.tenant_name}'?\n\nSaldrán de inmediato por WhatsApp sin esperar a las 08:30 hrs.`)) {
      return;
    }
    try {
      setFlushingAcc(acc.account_code);
      setTestFeedback(null);
      const res = await api.flushDeferredMessages(acc.account_code);
      setTestFeedback({
        account_code: acc.account_code,
        success: true,
        message: res.message || `Se despacharon ${count} mensaje(s) pendiente(s).`,
      });
      await loadAccounts();
    } catch (err: any) {
      setTestFeedback({
        account_code: acc.account_code,
        success: false,
        message: err.message || 'Error al liberar mensajes pendientes.',
      });
    } finally {
      setFlushingAcc(null);
    }
  };

  const handleResetSandbox = async () => {
    if (!confirm('¿Deseas limpiar y resetear la memoria de pruebas de los bots?\n\nEsto borrará:\n• El historial previo de chat de los números de prueba.\n• La vinculación de 30 días a crematorios anteriores (para evitar respuestas cruzadas).\n• Los cooldowns anti-spam de 1 hora para auto-respuestas.')) {
      return;
    }
    try {
      setResettingSandbox(true);
      const res = await api.resetSandboxContext();
      alert(res.message || 'Memoria de pruebas limpiada con éxito.');
      await loadAccounts();
    } catch (err: any) {
      alert('Error limpiando memoria: ' + (err.message || String(err)));
    } finally {
      setResettingSandbox(false);
    }
  };

  const openChatModal = async (acc: CrematorioAccount) => {
    setChatModalAccount(acc);
    setSelectedChatPhone(null);
    setChatHistory([]);
    setChatSearch('');
    setLoadingChats(true);
    try {
      const list = await api.getAccountChats(acc.account_code);
      setConversations(list);
      if (list.length > 0) {
        setSelectedChatPhone(list[0].phone);
        loadChatHistory(acc.account_code, list[0].phone);
      }
    } catch (err) {
      console.error('Error cargando chats:', err);
    } finally {
      setLoadingChats(false);
    }
  };

  const loadChatHistory = async (accountCode: string, phone: string) => {
    setLoadingHistory(true);
    try {
      const data = await api.getAccountChatHistory(accountCode, phone);
      setChatHistory(data.messages || []);
      setConversations((prev) =>
        prev.map((c) => (c.phone === phone ? { ...c, is_blocked: data.is_blocked } : c))
      );
    } catch (err) {
      console.error('Error cargando historial:', err);
    } finally {
      setLoadingHistory(false);
    }
  };

  const handleToggleBlock = async (phone: string, currentBlocked: boolean) => {
    if (!chatModalAccount) return;
    const actionName = currentBlocked ? 'desbloquear' : 'bloquear';
    if (!confirm(`¿Estás seguro de que deseas ${actionName} el número +${phone} para ${chatModalAccount.tenant_name}?`)) {
      return;
    }
    setBlockingPhone(phone);
    try {
      const res = await api.toggleAccountContactBlock(chatModalAccount.account_code, phone, !currentBlocked);
      setConversations((prev) =>
        prev.map((c) => (c.phone === phone ? { ...c, is_blocked: res.is_blocked } : c))
      );
    } catch (err: any) {
      alert('Error al actualizar bloqueo: ' + err.message);
    } finally {
      setBlockingPhone(null);
    }
  };

  const handleSendDirectReply = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!replyText.trim() || !selectedChatPhone || !chatModalAccount) return;
    setSendingReply(true);
    try {
      await api.sendChatMessage(selectedChatPhone, replyText.trim(), {
        account_code: chatModalAccount.account_code,
      });
      setReplyText('');
      await loadChatHistory(chatModalAccount.account_code, selectedChatPhone);
    } catch (err: any) {
      alert('Error enviando mensaje: ' + err.message);
    } finally {
      setSendingReply(false);
    }
  };

  const loadAccounts = async () => {
    try {
      setLoading(true);
      const data = await api.getAccounts();
      setAccounts(Array.isArray(data) ? data : []);
    } catch (err) {
      console.error('Error al cargar cuentas de crematorios:', err);
    } finally {
      setLoading(false);
    }
  };

  const loadInstances = async () => {
    try {
      const data = await api.getInstances();
      setAvailableInstances(data.instances || []);
    } catch (err) {
      console.error('Error cargando instancias:', err);
    }
  };

  useEffect(() => {
    loadAccounts();
    loadInstances();
    const interval = setInterval(loadAccounts, 15000);
    return () => clearInterval(interval);
  }, []);

  const copyText = (text: string, id: string) => {
    navigator.clipboard.writeText(text);
    setCopiedCode(id);
    setTimeout(() => setCopiedCode(null), 2000);
  };

  const handleToggleEnvironment = async (acc: CrematorioAccount) => {
    const isCurrentlySandbox = (acc.environment || 'sandbox') === 'sandbox';
    const targetEnv = isCurrentlySandbox ? 'production' : 'sandbox';
    const confirmMsg = isCurrentlySandbox
      ? `¿Pasar '${acc.tenant_name}' a MODO PRODUCCIÓN?\n\nA partir de este momento, las notificaciones salientes se enviarán a los números reales de los clientes de este crematorio.`
      : `¿Regresar '${acc.tenant_name}' a MODO PRUEBAS (Sandbox)?\n\nEl sistema protegerá los envíos y solo permitirá mensajes hacia los números registrados en la Whitelist.`;

    if (!confirm(confirmMsg)) return;

    try {
      setLoading(true);
      await api.toggleAccountEnvironment(acc.account_code, targetEnv);
      await loadAccounts();
    } catch (err: any) {
      alert('Error cambiando entorno: ' + err.message);
    } finally {
      setLoading(false);
    }
  };

  const handleTestSend = async (acc: CrematorioAccount) => {
    try {
      setTestingAcc(acc.account_code);
      setTestFeedback(null);
      const res = await api.testSendAccount(acc.account_code);
      setTestFeedback({
        account_code: acc.account_code,
        success: true,
        message: res.message || 'Mensaje de prueba despachado con éxito a la Whitelist.',
      });
    } catch (err: any) {
      setTestFeedback({
        account_code: acc.account_code,
        success: false,
        message: err.message || 'Error al enviar mensaje de prueba.',
      });
    } finally {
      setTestingAcc(null);
    }
  };

  const handleInstanceSelectChange = (name: string) => {
    setChannelName(name);
    const match = availableInstances.find((i) => i.name === name);
    if (match && match.phone_number) {
      setTenantPhone(match.phone_number);
    }
  };

  const openAssignModal = async (acc: CrematorioAccount) => {
    setSelectedAcc(acc);
    const isUltra = acc.channel_mode === 'dedicated_ultra';
    setChannelMode(isUltra ? 'dedicated_ultra' : 'shared_pro');
    const chName = acc.channel_name || (isUltra ? 'ultra_vinzer_pet' : 'vinzer_pro_shared');
    setChannelName(chName);
    setFallbackToShared(Boolean(acc.fallback_to_shared));
    setAccountEnv(acc.environment === 'production' ? 'production' : 'sandbox');

    let initialSchedule: 'diurnal' | '24_7' = 'diurnal';
    if (acc.quiet_hours_json) {
      try {
        const qh = typeof acc.quiet_hours_json === 'string' ? JSON.parse(acc.quiet_hours_json) : acc.quiet_hours_json;
        if (qh && (qh.mode === '24_7' || qh.disabled === true)) {
          initialSchedule = '24_7';
        }
      } catch (e) {
        // default
      }
    }
    setScheduleMode(initialSchedule);

    try {
      const data = await api.getInstances();
      const list = data.instances || [];
      setAvailableInstances(list);
      if (isUltra) {
        const match = list.find((i: any) => i.name === chName);
        if (match && match.phone_number) {
          setTenantPhone(match.phone_number);
        } else {
          setTenantPhone(acc.tenant_phone || '');
        }
      } else {
        setTenantPhone(acc.tenant_phone || '');
      }
    } catch (e) {
      setTenantPhone(acc.tenant_phone || '');
    }

    setIsAssignOpen(true);
  };

  const handleSaveAssignment = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!selectedAcc) return;

    try {
      setLoading(true);
      const activeInst = availableInstances.find((i) => i.name === channelName);
      const effectivePhone = channelMode === 'dedicated_ultra'
        ? (activeInst?.phone_number || tenantPhone || '').trim() || undefined
        : tenantPhone.trim() || undefined;

      await api.assignAccountChannel(selectedAcc.account_code, {
        channel_mode: channelMode,
        channel_name: channelName,
        fallback_to_shared: fallbackToShared,
        tenant_phone: effectivePhone,
        schedule_mode: scheduleMode,
        environment: accountEnv,
      });
      setIsAssignOpen(false);
      await loadAccounts();
    } catch (err: any) {
      alert('Error asignando configuración: ' + err.message);
    } finally {
      setLoading(false);
    }
  };

  const handleDeleteAccount = async (acc: CrematorioAccount) => {
    if (!confirm(`¿Eliminar la cuenta '${acc.tenant_name}' (${acc.account_code})?`)) return;
    try {
      setLoading(true);
      await api.deleteAccount(acc.account_code);
      await loadAccounts();
    } catch (err: any) {
      alert('Error eliminando cuenta: ' + err.message);
    } finally {
      setLoading(false);
    }
  };

  const handleClearAllAccounts = async () => {
    if (!confirm('ADVERTENCIA: ¿Eliminar TODAS las cuentas de crematorios para dejar la lista 100% en blanco?')) return;
    try {
      setLoading(true);
      await api.clearAllAccounts();
      await loadAccounts();
    } catch (err: any) {
      alert('Error al limpiar cuentas: ' + err.message);
    } finally {
      setLoading(false);
    }
  };

  const filtered = accounts.filter((acc) => {
    const q = searchTerm.toLowerCase();
    return (
      acc.tenant_name.toLowerCase().includes(q) ||
      acc.account_code.toLowerCase().includes(q) ||
      acc.external_ref.toLowerCase().includes(q) ||
      (acc.tenant_phone && acc.tenant_phone.includes(q))
    );
  });

  const totalPro = accounts.filter((a) => a.channel_mode === 'shared_pro' || a.channel_mode === 'shared').length;
  const totalUltra = accounts.filter((a) => a.channel_mode === 'dedicated_ultra' || a.channel_mode === 'ultra').length;
  const totalActive = accounts.filter((a) => a.status === 'active').length;
  const totalSandbox = accounts.filter((a) => (a.environment || 'sandbox') === 'sandbox').length;
  const totalProduction = accounts.filter((a) => a.environment === 'production').length;

  return (
    <div className="space-y-6">
      {/* Header */}
      <div className="bg-[#111827] rounded-2xl border border-slate-800 p-5 sm:p-6 shadow-xl flex flex-col lg:flex-row lg:items-center justify-between gap-4">
        <div>
          <h2 className="text-lg font-bold text-white flex items-center gap-2">
            <Building2 className="w-5 h-5 text-emerald-400" />
            Cuentas & Negocios Conectados (Tenants)
          </h2>
          <p className="text-xs text-slate-400 mt-1 max-w-2xl">
            Cada crematorio o negocio opera con su propio entorno independiente (
            <span className="text-amber-300 font-semibold">Sandbox</span> o{' '}
            <span className="text-emerald-300 font-semibold">Producción</span>) y canal asignado (PRO compartido o ULTRA dedicado).
          </p>
        </div>
        <div className="flex items-center gap-2 flex-wrap">
          {accounts.length > 0 && (
            <button
              onClick={handleClearAllAccounts}
              className="bg-rose-500/10 hover:bg-rose-500/20 text-rose-300 border border-rose-500/25 text-xs px-3 py-2 rounded-xl flex items-center gap-1.5 transition cursor-pointer"
              title="Limpiar todas las cuentas para empezar desde cero"
            >
              <Trash2 className="w-3.5 h-3.5 text-rose-400" />
              Limpiar Cuentas
            </button>
          )}
          <button
            onClick={handleResetSandbox}
            disabled={resettingSandbox}
            className="evo-btn-secondary text-xs px-3 py-2 flex items-center gap-1.5 cursor-pointer disabled:opacity-50"
            title="Limpia la memoria de pruebas, cooldowns y ruteos previos de los números autorizados en la Whitelist"
          >
            <RotateCcw className={`w-3.5 h-3.5 text-slate-300 ${resettingSandbox ? 'animate-spin' : ''}`} />
            {resettingSandbox ? 'Limpiando...' : 'Limpiar Pruebas'}
          </button>
          <button
            onClick={loadAccounts}
            className="evo-btn-secondary text-xs px-3 py-2 flex items-center gap-1.5 cursor-pointer"
          >
            <RotateCw className={`w-3.5 h-3.5 ${loading ? 'animate-spin' : ''}`} />
            Actualizar
          </button>
        </div>
      </div>

      {/* Metrics Cards */}
      <div className="grid grid-cols-2 sm:grid-cols-3 lg:grid-cols-5 gap-3 sm:gap-4">
        <div className="bg-[#111827] rounded-2xl border border-slate-800 p-4">
          <p className="text-[11px] font-medium text-slate-400">Total Negocios</p>
          <p className="text-2xl font-bold text-white mt-1">{accounts.length}</p>
          <p className="text-[10px] text-emerald-400 mt-0.5 font-semibold flex items-center gap-1">
            <span className="w-1.5 h-1.5 rounded-full bg-emerald-400 animate-pulse" />
            {totalActive} Activos
          </p>
        </div>
        <div className="bg-[#111827] rounded-2xl border border-slate-800 p-4">
          <p className="text-[11px] font-medium text-slate-400">En Pruebas (Sandbox)</p>
          <p className="text-2xl font-bold text-amber-400 mt-1 flex items-center gap-1.5">
            <FlaskConical className="w-5 h-5 text-amber-400" />
            {totalSandbox}
          </p>
          <p className="text-[10px] text-slate-500 mt-0.5">Protegido con Whitelist</p>
        </div>
        <div className="bg-[#111827] rounded-2xl border border-slate-800 p-4">
          <p className="text-[11px] font-medium text-slate-400">En Producción (Live)</p>
          <p className="text-2xl font-bold text-emerald-400 mt-1 flex items-center gap-1.5">
            <Rocket className="w-5 h-5 text-emerald-400" />
            {totalProduction}
          </p>
          <p className="text-[10px] text-slate-500 mt-0.5">Entrega a familias reales</p>
        </div>
        <div className="bg-[#111827] rounded-2xl border border-slate-800 p-4">
          <p className="text-[11px] font-medium text-slate-400">Plan PRO (Compartido)</p>
          <p className="text-2xl font-bold text-sky-400 mt-1">{totalPro}</p>
          <p className="text-[10px] text-slate-500 mt-0.5">Bot Moon oficial</p>
        </div>
        <div className="bg-[#111827] rounded-2xl border border-slate-800 p-4 col-span-2 sm:col-span-1">
          <p className="text-[11px] font-medium text-slate-400">Plan ULTRA (Dedicado)</p>
          <p className="text-2xl font-bold text-slate-100 mt-1">{totalUltra}</p>
          <p className="text-[10px] text-slate-500 mt-0.5">Chip y Bot propio</p>
        </div>
      </div>

      {/* Search Bar */}
      <div className="relative">
        <Search className="w-4 h-4 text-slate-400 absolute left-3.5 top-1/2 -translate-y-1/2" />
        <input
          type="text"
          placeholder="Buscar negocio por nombre, código acc_..., o referencia..."
          value={searchTerm}
          onChange={(e) => setSearchTerm(e.target.value)}
          className="w-full bg-[#0b1120] border border-slate-800 rounded-xl pl-10 pr-4 py-2.5 text-xs text-white placeholder-slate-500 focus:outline-none focus:border-emerald-500/60 focus:ring-1 focus:ring-emerald-500/30 transition"
        />
      </div>

      {/* Accounts List */}
      <div className="space-y-4">
        {filtered.length === 0 && !loading && (
          <div className="bg-[#111827] rounded-2xl border border-slate-800 p-12 text-center space-y-2">
            <Building className="w-10 h-10 text-slate-600 mx-auto" />
            <h3 className="text-sm font-bold text-white">No hay negocios registrados en este momento</h3>
            <p className="text-xs text-slate-400 max-w-md mx-auto">
              Cuando Vinzer se integre o registre un crematorio vía API, aparecerá aquí con modo de pruebas automático.
            </p>
          </div>
        )}

        {filtered.map((acc) => {
          const isPro = acc.channel_mode === 'shared_pro' || acc.channel_mode === 'shared';
          const isActive = acc.status === 'active';
          const isProduction = acc.environment === 'production';
          const isMenuOpen = openMenuAcc === acc.account_code;
          const is24_7 = (() => {
            if (!acc.quiet_hours_json) return false;
            try {
              const qh = typeof acc.quiet_hours_json === 'string' ? JSON.parse(acc.quiet_hours_json) : acc.quiet_hours_json;
              return qh && (qh.mode === '24_7' || qh.disabled === true);
            } catch {
              return false;
            }
          })();

          return (
            <div
              key={acc.account_code}
              className="bg-[#111827] rounded-2xl border border-slate-800 p-5 shadow-lg space-y-4 hover:border-slate-700 transition"
            >
              {/* Card Header */}
              <div className="flex flex-col lg:flex-row lg:items-center justify-between gap-3 border-b border-slate-800 pb-4">
                <div className="flex items-start sm:items-center gap-3">
                  <div
                    className={`w-10 h-10 rounded-xl flex items-center justify-center font-bold shrink-0 border ${
                      isProduction
                        ? 'bg-emerald-500/10 border-emerald-500/25 text-emerald-400'
                        : 'bg-amber-500/10 border-amber-500/25 text-amber-400'
                    }`}
                  >
                    <Building className="w-5 h-5" />
                  </div>
                  <div className="min-w-0">
                    <div className="flex items-center gap-2 flex-wrap">
                      <h3 className="text-base font-bold text-white">{acc.tenant_name}</h3>
                      <span className="text-[11px] bg-[#0b1120] text-sky-300 font-mono px-2 py-0.5 rounded-md border border-slate-800">
                        {acc.account_code}
                      </span>

                      {/* Badge de Entorno */}
                      {isProduction ? (
                        <span className="bg-emerald-500/10 text-emerald-300 border border-emerald-500/25 px-2 py-0.5 rounded-md text-[10px] font-bold flex items-center gap-1">
                          <Rocket className="w-3 h-3 text-emerald-400" />
                          PRODUCCIÓN
                        </span>
                      ) : (
                        <span className="bg-amber-500/10 text-amber-300 border border-amber-500/25 px-2 py-0.5 rounded-md text-[10px] font-bold flex items-center gap-1">
                          <FlaskConical className="w-3 h-3 text-amber-400" />
                          SANDBOX
                        </span>
                      )}

                      {/* Badge Bot Asignado */}
                      <span className="bg-[#0b1120] text-slate-300 border border-slate-800 px-2 py-0.5 rounded-md text-[10px] font-medium flex items-center gap-1">
                        <Bot className="w-3 h-3 text-sky-400" />
                        Bot: {acc.bot_name || 'Moon'}
                      </span>

                      {/* Badge Estado */}
                      {isActive ? (
                        <span className="bg-emerald-500/10 text-emerald-400 border border-emerald-500/20 px-2 py-0.5 rounded-md text-[10px] font-semibold flex items-center gap-1.5">
                          <span className="w-1.5 h-1.5 rounded-full bg-emerald-400" />
                          ACTIVO
                        </span>
                      ) : (
                        <span className="bg-rose-500/10 text-rose-400 border border-rose-500/20 px-2 py-0.5 rounded-md text-[10px] font-semibold">
                          SUSPENDIDO
                        </span>
                      )}

                      {/* Badge Horario */}
                      {is24_7 ? (
                        <span className="bg-[#0b1120] text-emerald-300 border border-slate-800 px-2 py-0.5 rounded-md text-[10px] font-medium">
                          24/7 Continuo
                        </span>
                      ) : (
                        <span className="bg-[#0b1120] text-amber-300 border border-slate-800 px-2 py-0.5 rounded-md text-[10px] font-medium">
                          Diurno Protegido
                        </span>
                      )}
                    </div>
                    <p className="text-xs text-slate-400 mt-1 flex items-center gap-2">
                      <span>Referencia Vinzer:</span>
                      <span className="text-sky-300 font-mono font-medium">{acc.external_ref}</span>
                    </p>
                  </div>
                </div>

                {/* Card Actions — Simplificadas + Menú ⋯ */}
                <div className="flex items-center gap-2 flex-wrap shrink-0">
                  {/* Botón Enviar Mensajes Diferidos / Nocturnos (si hay pendientes) */}
                  {(acc.deferred_count || 0) > 0 && (
                    <button
                      onClick={() => handleFlushDeferred(acc)}
                      disabled={flushingAcc === acc.account_code}
                      className="bg-amber-500/15 hover:bg-amber-500/25 text-amber-200 border border-amber-500/40 text-xs px-3 py-1.5 rounded-xl transition flex items-center gap-1.5 cursor-pointer font-semibold disabled:opacity-50"
                      title="Despachar inmediatamente los mensajes retenidos por horario nocturno sin esperar a las 08:30 hrs"
                    >
                      {flushingAcc === acc.account_code ? (
                        <RotateCw className="w-3.5 h-3.5 animate-spin text-amber-300" />
                      ) : (
                        <Send className="w-3.5 h-3.5 text-amber-300" />
                      )}
                      {flushingAcc === acc.account_code
                        ? 'Despachando...'
                        : `Enviar Pendientes (${acc.deferred_count})`}
                    </button>
                  )}

                  {/* Botón Ver Chats */}
                  <button
                    onClick={() => openChatModal(acc)}
                    className="evo-btn-secondary text-xs px-3 py-1.5 flex items-center gap-1.5 cursor-pointer"
                    title="Ver historial de mensajes con clientes y gestionar bloqueos"
                  >
                    <MessageSquare className="w-3.5 h-3.5 text-sky-400" />
                    Ver Chats
                  </button>

                  {/* Botón Principal: Configurar */}
                  <button
                    onClick={() => openAssignModal(acc)}
                    className="evo-btn-primary text-xs px-3.5 py-1.5 flex items-center gap-1.5 cursor-pointer"
                    title="Configurar modo PRO/ULTRA, horario o entorno"
                  >
                    <Settings2 className="w-3.5 h-3.5" />
                    Configurar
                  </button>

                  {/* Menú contextual ⋯ con acciones secundarias */}
                  <div className="relative" onClick={(e) => e.stopPropagation()}>
                    <button
                      onClick={() => setOpenMenuAcc(isMenuOpen ? null : acc.account_code)}
                      className={`evo-btn-secondary p-1.5 rounded-xl cursor-pointer transition ${
                        isMenuOpen ? 'border-emerald-500/50 text-white' : ''
                      }`}
                      title="Más acciones"
                    >
                      <MoreVertical className="w-4 h-4" />
                    </button>

                    {isMenuOpen && (
                      <div className="absolute right-0 mt-2 w-56 bg-[#0f172a] border border-slate-700 rounded-xl shadow-2xl py-1.5 z-30 text-xs">
                        <button
                          onClick={() => {
                            setOpenMenuAcc(null);
                            handleTestSend(acc);
                          }}
                          disabled={testingAcc === acc.account_code}
                          className="w-full px-3.5 py-2 text-left text-slate-200 hover:bg-slate-800 flex items-center gap-2.5 transition cursor-pointer disabled:opacity-50"
                        >
                          {testingAcc === acc.account_code ? (
                            <RotateCw className="w-3.5 h-3.5 animate-spin text-emerald-400" />
                          ) : (
                            <Send className="w-3.5 h-3.5 text-emerald-400" />
                          )}
                          <span>{testingAcc === acc.account_code ? 'Enviando prueba...' : 'Probar Envío (Whitelist)'}</span>
                        </button>


                        <button
                          onClick={() => {
                            setOpenMenuAcc(null);
                            handleToggleEnvironment(acc);
                          }}
                          className="w-full px-3.5 py-2 text-left text-slate-200 hover:bg-slate-800 flex items-center gap-2.5 transition cursor-pointer"
                        >
                          {isProduction ? (
                            <>
                              <FlaskConical className="w-3.5 h-3.5 text-amber-400" />
                              <span>Volver a Pruebas (Sandbox)</span>
                            </>
                          ) : (
                            <>
                              <Rocket className="w-3.5 h-3.5 text-emerald-400" />
                              <span>Pasar a Producción</span>
                            </>
                          )}
                        </button>

                        <button
                          onClick={() => {
                            copyText(acc.account_code, acc.account_code);
                            setOpenMenuAcc(null);
                          }}
                          className="w-full px-3.5 py-2 text-left text-slate-200 hover:bg-slate-800 flex items-center gap-2.5 transition cursor-pointer"
                        >
                          {copiedCode === acc.account_code ? (
                            <Check className="w-3.5 h-3.5 text-emerald-400" />
                          ) : (
                            <Copy className="w-3.5 h-3.5 text-slate-400" />
                          )}
                          <span>Copiar Código ({acc.account_code})</span>
                        </button>

                        <div className="my-1 border-t border-slate-800" />

                        <button
                          onClick={() => {
                            setOpenMenuAcc(null);
                            handleDeleteAccount(acc);
                          }}
                          className="w-full px-3.5 py-2 text-left text-rose-400 hover:bg-rose-500/10 flex items-center gap-2.5 transition cursor-pointer"
                        >
                          <Trash2 className="w-3.5 h-3.5" />
                          <span>Eliminar cuenta</span>
                        </button>
                      </div>
                    )}
                  </div>
                </div>
              </div>

              {/* Feedback Banner de Prueba si aplica */}
              {testFeedback && testFeedback.account_code === acc.account_code && (
                <div
                  className={`p-3 rounded-xl border text-xs flex items-start justify-between gap-2 transition ${
                    testFeedback.success
                      ? 'bg-emerald-950/50 border-emerald-500/40 text-emerald-200'
                      : 'bg-rose-950/50 border-rose-500/40 text-rose-200'
                  }`}
                >
                  <div className="flex items-center gap-2">
                    {testFeedback.success ? (
                      <CheckCircle2 className="w-4 h-4 text-emerald-400 shrink-0" />
                    ) : (
                      <AlertTriangle className="w-4 h-4 text-rose-400 shrink-0" />
                    )}
                    <span>{testFeedback.message}</span>
                  </div>
                  <button
                    onClick={() => setTestFeedback(null)}
                    className="text-slate-400 hover:text-white cursor-pointer"
                  >
                    <X className="w-3.5 h-3.5" />
                  </button>
                </div>
              )}

              {/* Banner Informativo del Entorno */}
              {!isProduction ? (
                <div className="text-[11px] bg-amber-500/10 border border-amber-500/20 text-amber-300/90 px-3.5 py-2 rounded-xl flex items-center gap-2">
                  <span className="text-base">🧪</span>
                  <span>
                    <strong>Ambiente en Modo Pruebas (Sandbox):</strong> Cuando Vinzer o el crematorio hagan pruebas de su flujo operativo, los mensajes solo se enviarán a los teléfonos autorizados en la <strong>Whitelist</strong>. De esta manera pueden verificar que el bot y los mensajes funcionen sin contactar a familias reales.
                  </span>
                </div>
              ) : (
                <div className="text-[11px] bg-emerald-500/10 border border-emerald-500/20 text-emerald-300/90 px-3.5 py-2 rounded-xl flex items-center gap-2">
                  <span className="text-base">🚀</span>
                  <span>
                    <strong>Ambiente en Modo Producción (En Vivo):</strong> Este negocio está formalmente habilitado. Cada actualización de etapa despachará el WhatsApp correspondiente al número de teléfono real de la familia.
                  </span>
                </div>
              )}

              {/* Grid Details */}
              <div className="grid grid-cols-1 md:grid-cols-3 gap-3 text-xs">
                {/* Modo y Canal */}
                <div className="bg-[#0b1120] p-3.5 rounded-xl border border-slate-800 space-y-1">
                  <div className="text-[11px] text-slate-400 flex items-center gap-1.5">
                    <Radio className="w-3.5 h-3.5 text-sky-400" /> Modo de Canal WhatsApp
                  </div>
                  <div className="font-semibold text-white">
                    {isPro ? (
                      <span className="text-sky-300 font-bold">Número compartido de Vinzer (PRO)</span>
                    ) : (
                      <span className="text-emerald-300 font-bold flex items-center gap-1">
                        <Smartphone className="w-3.5 h-3.5 text-emerald-400" /> Chip Propio Dedicado (ULTRA)
                      </span>
                    )}
                  </div>
                  <p className="text-[11px] text-slate-400">
                    Instancia de salida: <code className="text-sky-300 font-mono">{acc.channel_name}</code>
                  </p>
                </div>

                {/* Teléfono de Atención */}
                <div className="bg-[#0b1120] p-3.5 rounded-xl border border-slate-800 space-y-1">
                  <div className="text-[11px] text-slate-400 flex items-center gap-1.5">
                    <Phone className="w-3.5 h-3.5 text-emerald-400" /> Teléfono de Contacto del Negocio
                  </div>
                  <div className="font-mono text-sm font-bold text-emerald-300">
                    {acc.tenant_phone ? `+${acc.tenant_phone}` : 'No configurado'}
                  </div>
                  <p className="text-[11px] text-slate-500">
                    {isPro ? 'Se le entrega a la familia si preguntan por el crematorio' : 'Línea WhatsApp por donde salen los mensajes'}
                  </p>
                </div>

                {/* Respaldo y Sincronización */}
                <div className="bg-[#0b1120] p-3.5 rounded-xl border border-slate-800 space-y-1">
                  <div className="text-[11px] text-slate-400 flex items-center gap-1.5">
                    <ShieldAlert className="w-3.5 h-3.5 text-amber-400" /> Respaldo & Sincronización
                  </div>
                  <div className="font-semibold text-slate-200">
                    {acc.fallback_to_shared ? (
                      <span className="text-amber-300 text-xs">Fallback PRO Activo si se apaga</span>
                    ) : (
                      <span className="text-slate-400 text-xs">Estándar directo</span>
                    )}
                  </div>
                  <p className="text-[10px] text-slate-500">
                    Actualizado: {acc.updated_at ? acc.updated_at.split('.')[0].replace('T', ' ') : 'Reciente'}
                  </p>
                </div>
              </div>
            </div>
          );
        })}
      </div>

      {/* Modal Asignar Canal / Chip y Entorno a Crematorio */}
      {isAssignOpen && selectedAcc && (
        <div className="fixed inset-0 z-50 bg-black/75 backdrop-blur-sm flex items-center justify-center p-4">
          <div className="bg-slate-900 border border-slate-800 rounded-2xl max-w-lg w-full p-6 shadow-2xl space-y-4">
            <div className="flex items-center justify-between border-b border-slate-800 pb-3">
              <div>
                <h3 className="text-sm font-bold text-white flex items-center gap-2">
                  <Settings2 className="w-4 h-4 text-sky-400" />
                  Configurar Negocio: {selectedAcc.tenant_name}
                </h3>
                <p className="text-xs text-slate-400 font-mono mt-0.5">{selectedAcc.account_code}</p>
              </div>
              <button
                onClick={() => setIsAssignOpen(false)}
                className="text-slate-400 hover:text-white p-1 rounded-lg hover:bg-slate-800 transition cursor-pointer"
              >
                <X className="w-4 h-4" />
              </button>
            </div>

            <form onSubmit={handleSaveAssignment} className="space-y-4">
              {/* Entorno de Operación */}
              <div className="space-y-2">
                <label className="text-xs font-semibold text-slate-300 block">
                  Entorno de Operación (Seguridad de Envíos):
                </label>
                <div className="grid grid-cols-2 gap-2">
                  <button
                    type="button"
                    onClick={() => setAccountEnv('sandbox')}
                    className={`p-3 rounded-xl border text-left cursor-pointer transition ${
                      accountEnv === 'sandbox'
                        ? 'bg-amber-500/15 border-amber-400 text-white shadow-sm'
                        : 'bg-slate-950/60 border-slate-800 text-slate-400 hover:text-white'
                    }`}
                  >
                    <p className="text-xs font-bold flex items-center gap-1.5 text-amber-300">
                      <FlaskConical className="w-3.5 h-3.5" />
                      🧪 Modo Pruebas (Sandbox)
                    </p>
                    <p className="text-[10px] text-slate-400 mt-1">
                      Solo despacha a números de la Whitelist. Seguro para pruebas del nuevo crematorio.
                    </p>
                  </button>

                  <button
                    type="button"
                    onClick={() => setAccountEnv('production')}
                    className={`p-3 rounded-xl border text-left cursor-pointer transition ${
                      accountEnv === 'production'
                        ? 'bg-emerald-500/15 border-emerald-400 text-white shadow-sm'
                        : 'bg-slate-950/60 border-slate-800 text-slate-400 hover:text-white'
                    }`}
                  >
                    <p className="text-xs font-bold flex items-center gap-1.5 text-emerald-300">
                      <Rocket className="w-3.5 h-3.5" />
                      🚀 Modo Producción (Live)
                    </p>
                    <p className="text-[10px] text-slate-400 mt-1">
                      Despacha a los números de teléfono reales de las familias y clientes.
                    </p>
                  </button>
                </div>
              </div>

              {/* Selección de Modo de Canal */}
              <div className="space-y-2 pt-2 border-t border-slate-800">
                <label className="text-xs font-semibold text-slate-300 block">Modo de Canal WhatsApp:</label>
                <div className="grid grid-cols-2 gap-2">
                  <button
                    type="button"
                    onClick={() => {
                      setChannelMode('shared_pro');
                      setChannelName('vinzer_pro_shared');
                    }}
                    className={`p-3 rounded-xl border text-left cursor-pointer transition ${
                      channelMode === 'shared_pro'
                        ? 'bg-sky-500/15 border-sky-400 text-white shadow-sm'
                        : 'bg-slate-950/60 border-slate-800 text-slate-400 hover:text-white'
                    }`}
                  >
                    <p className="text-xs font-bold flex items-center gap-1.5 text-sky-300">
                      <Radio className="w-3.5 h-3.5" />
                      Plan PRO (Compartido)
                    </p>
                    <p className="text-[10px] text-slate-400 mt-1">
                      Utiliza la línea oficial central de Vinzer (Bot Moon).
                    </p>
                  </button>

                  <button
                    type="button"
                    onClick={() => {
                      setChannelMode('dedicated_ultra');
                      const ultraInst = availableInstances.find((i) => i.name.startsWith('ultra') || i.name !== 'vinzer_pro_shared') || availableInstances[0];
                      if (ultraInst) {
                        setChannelName(ultraInst.name);
                        if (ultraInst.phone_number) {
                          setTenantPhone(ultraInst.phone_number);
                        }
                      }
                    }}
                    className={`p-3 rounded-xl border text-left cursor-pointer transition ${
                      channelMode === 'dedicated_ultra'
                        ? 'bg-purple-500/15 border-purple-400 text-white shadow-sm'
                        : 'bg-slate-950/60 border-slate-800 text-slate-400 hover:text-white'
                    }`}
                  >
                    <p className="text-xs font-bold flex items-center gap-1.5 text-purple-300">
                      <Smartphone className="w-3.5 h-3.5" />
                      Plan ULTRA (Dedicado)
                    </p>
                    <p className="text-[10px] text-slate-400 mt-1">
                      Chip propio de WhatsApp conectado con nombre de bot personalizado.
                    </p>
                  </button>
                </div>
              </div>

              {/* Si es ULTRA: Asignar Chip Propio Unificado (Sesión + Teléfono en 1 solo selector) */}
              {channelMode === 'dedicated_ultra' && (
                <div className="bg-slate-950/80 p-3.5 rounded-xl border border-purple-500/30 space-y-3">
                  <div>
                    <label className="text-xs font-semibold text-purple-300 block mb-1">
                      Chip Propio Dedicado (Sesión WhatsApp):
                    </label>
                    {availableInstances.length === 0 ? (
                      <p className="text-[11px] text-amber-300/90 bg-amber-500/10 p-2 rounded-lg border border-amber-500/20">
                        ⚠️ No hay conexiones activas en "Sesiones WhatsApp". Crea primero una conexión para este chip.
                      </p>
                    ) : (
                      <select
                        value={channelName}
                        onChange={(e) => handleInstanceSelectChange(e.target.value)}
                        className="w-full bg-slate-900 border border-slate-700 rounded-lg px-3 py-2 text-xs text-white focus:outline-none focus:border-purple-400 font-mono"
                      >
                        {availableInstances.map((inst) => (
                          <option key={inst.name} value={inst.name}>
                            {inst.name} {inst.phone_number ? `(+${inst.phone_number})` : ''} — {inst.state === 'open' ? '🟢 Conectado' : inst.state}
                          </option>
                        ))}
                      </select>
                    )}
                  </div>

                  {/* Número vinculado detectado automáticamente */}
                  {(() => {
                    const matchedInst = availableInstances.find((i) => i.name === channelName);
                    const dispPhone = matchedInst?.phone_number || tenantPhone;
                    return dispPhone ? (
                      <div className="flex items-center gap-2.5 bg-purple-950/40 border border-purple-500/30 px-3 py-2.5 rounded-xl">
                        <div className="p-1.5 bg-purple-500/20 rounded-lg text-purple-300 shrink-0">
                          <Smartphone className="w-4 h-4" />
                        </div>
                        <div className="text-xs">
                          <div className="flex items-center gap-2">
                            <span className="text-purple-200 font-medium">Línea WhatsApp Vinculada:</span>
                            <span className="text-white font-mono font-bold text-[13px]">+{dispPhone}</span>
                          </div>
                          <span className="text-[11px] text-purple-300/70 block mt-0.5">
                            ✓ Vinculada automáticamente al chip de esta sesión (sin riesgo de error manual).
                          </span>
                        </div>
                      </div>
                    ) : (
                      <p className="text-[11px] text-amber-300/80 bg-amber-500/10 p-2 rounded-lg border border-amber-500/20">
                        ℹ️ Esta sesión no tiene un número vinculado aún. Escanea el código QR en la pestaña "Sesiones WhatsApp".
                      </p>
                    );
                  })()}

                  <div className="flex items-center gap-2 pt-1">
                    <input
                      type="checkbox"
                      id="fallbackCheck"
                      checked={fallbackToShared}
                      onChange={(e) => setFallbackToShared(e.target.checked)}
                      className="rounded bg-slate-900 border-slate-700 text-sky-500"
                    />
                    <label htmlFor="fallbackCheck" className="text-xs text-slate-300 cursor-pointer">
                      Respaldar en PRO si el chip se desconecta
                    </label>
                  </div>
                </div>
              )}

              {/* Si es PRO: Teléfono de soporte del crematorio */}
              {channelMode === 'shared_pro' && (
                <div>
                  <label className="text-xs font-semibold text-slate-300 block mb-1">
                    Teléfono de Contacto del Crematorio:
                  </label>
                  <input
                    type="text"
                    placeholder="569XXXXXXXX (opcional, para avisarle a la familia)"
                    value={tenantPhone}
                    onChange={(e) => setTenantPhone(e.target.value)}
                    className="w-full bg-slate-950 border border-slate-700 rounded-lg px-3 py-1.5 text-xs text-white font-mono focus:outline-none focus:border-sky-400"
                  />
                  <p className="text-[11px] text-slate-400 mt-1">
                    Moon le entregará este número a la familia si preguntan por el crematorio.
                  </p>
                </div>
              )}

              {/* Horario de Notificaciones */}
              <div className="space-y-2 pt-2 border-t border-slate-800">
                <label className="text-xs font-semibold text-slate-300 block">Horario Operativo de Envío:</label>
                <div className="grid grid-cols-2 gap-2">
                  <button
                    type="button"
                    onClick={() => setScheduleMode('diurnal')}
                    className={`p-2.5 rounded-xl border text-left cursor-pointer transition ${
                      scheduleMode === 'diurnal'
                        ? 'bg-amber-500/15 border-amber-400 text-white shadow-sm'
                        : 'bg-slate-950/60 border-slate-800 text-slate-400 hover:text-white'
                    }`}
                  >
                    <p className="text-xs font-bold flex items-center gap-1.5 text-amber-300">
                      ☀️ Diurno Protegido
                    </p>
                    <p className="text-[10px] text-slate-400 mt-1">
                      08:30 a 21:30 hrs. Avisos nocturnos quedan en espera hasta la mañana.
                    </p>
                  </button>

                  <button
                    type="button"
                    onClick={() => setScheduleMode('24_7')}
                    className={`p-2.5 rounded-xl border text-left cursor-pointer transition ${
                      scheduleMode === '24_7'
                        ? 'bg-emerald-500/15 border-emerald-400 text-white shadow-sm'
                        : 'bg-slate-950/60 border-slate-800 text-slate-400 hover:text-white'
                    }`}
                  >
                    <p className="text-xs font-bold flex items-center gap-1.5 text-emerald-300">
                      ⚡ Continuo 24/7
                    </p>
                    <p className="text-[10px] text-slate-400 mt-1">
                      Inmediato a cualquier hora (ideal para hornos o retiros nocturnos).
                    </p>
                  </button>
                </div>
              </div>

              <div className="flex justify-end gap-2 pt-2 border-t border-slate-800">
                <button
                  type="button"
                  onClick={() => setIsAssignOpen(false)}
                  className="px-4 py-2 rounded-xl text-xs font-semibold text-slate-400 hover:text-white transition cursor-pointer"
                >
                  Cancelar
                </button>
                <button
                  type="submit"
                  disabled={loading}
                  className="bg-sky-500 hover:bg-sky-400 text-slate-950 font-bold text-xs px-4 py-2 rounded-xl transition cursor-pointer"
                >
                  {loading ? 'Guardando...' : 'Guardar Configuración'}
                </button>
              </div>
            </form>
          </div>
        </div>
      )}

      {/* Modal Visor de Chats del Crematorio y Bloqueo de Clientes */}
      {chatModalAccount && (
        <div className="fixed inset-0 bg-black/75 backdrop-blur-sm z-50 flex items-center justify-center p-3 sm:p-5">
          <div className="bg-slate-900 border border-slate-700/80 rounded-2xl w-full max-w-5xl h-[85vh] max-h-[750px] shadow-2xl flex flex-col overflow-hidden animate-in fade-in zoom-in-95">
            {/* Modal Header */}
            <div className="px-5 py-4 border-b border-slate-800 bg-slate-950/80 flex items-center justify-between">
              <div className="flex items-center gap-3">
                <div className="p-2.5 rounded-xl bg-indigo-500/15 border border-indigo-500/30 text-indigo-400">
                  <MessageSquare className="w-5 h-5" />
                </div>
                <div>
                  <div className="flex items-center gap-2">
                    <h3 className="text-base font-bold text-white">
                      Chats con Clientes: {chatModalAccount.tenant_name}
                    </h3>
                    <span
                      className={`px-2 py-0.5 rounded-md text-[10px] font-bold uppercase tracking-wider ${
                        chatModalAccount.channel_mode === 'dedicated_ultra'
                          ? 'bg-purple-500/20 text-purple-300 border border-purple-500/30'
                          : 'bg-emerald-500/20 text-emerald-300 border border-emerald-500/30'
                      }`}
                    >
                      {chatModalAccount.channel_mode === 'dedicated_ultra' ? 'Plan Ultra' : 'Plan Pro'}
                    </span>
                  </div>
                  <p className="text-xs text-slate-400 mt-0.5">
                    Historial de mensajes bidireccionales, notificaciones del bot y control de bloqueo (Opt-Out).
                  </p>
                </div>
              </div>

              <div className="flex items-center gap-2">
                <button
                  type="button"
                  onClick={() => openChatModal(chatModalAccount)}
                  className="p-2 rounded-xl text-slate-400 hover:text-white hover:bg-slate-800 transition cursor-pointer"
                  title="Actualizar conversaciones"
                >
                  <RefreshCw className={`w-4 h-4 ${loadingChats ? 'animate-spin text-sky-400' : ''}`} />
                </button>
                <button
                  type="button"
                  onClick={() => setChatModalAccount(null)}
                  className="p-2 rounded-xl text-slate-400 hover:text-white hover:bg-slate-800 transition cursor-pointer"
                >
                  <X className="w-5 h-5" />
                </button>
              </div>
            </div>

            {/* Modal Body: Split view (Conversaciones a la izquierda, Chat a la derecha) */}
            <div className="flex-1 flex flex-col md:flex-row overflow-hidden">
              {/* Columna Izquierda: Lista de Clientes */}
              <div className="w-full md:w-80 border-b md:border-b-0 md:border-r border-slate-800 bg-slate-950/50 flex flex-col">
                <div className="p-3 border-b border-slate-800/80">
                  <div className="relative">
                    <Search className="w-3.5 h-3.5 text-slate-400 absolute left-3 top-1/2 -translate-y-1/2" />
                    <input
                      type="text"
                      value={chatSearch}
                      onChange={(e) => setChatSearch(e.target.value)}
                      placeholder="Buscar por teléfono o nombre..."
                      className="w-full bg-slate-900 border border-slate-800 rounded-xl pl-8 pr-3 py-1.5 text-xs text-slate-200 placeholder-slate-500 focus:outline-none focus:border-indigo-500/50"
                    />
                  </div>
                </div>

                <div className="flex-1 overflow-y-auto divide-y divide-slate-800/50">
                  {loadingChats ? (
                    <div className="p-8 text-center text-xs text-slate-500 flex flex-col items-center gap-2">
                      <RotateCw className="w-5 h-5 animate-spin text-indigo-400" />
                      Cargando conversaciones...
                    </div>
                  ) : conversations.length === 0 ? (
                    <div className="p-8 text-center text-xs text-slate-500">
                      No hay clientes registrados en este crematorio todavía.
                    </div>
                  ) : (
                    conversations
                      .filter((c) => {
                        const term = chatSearch.toLowerCase();
                        return (
                          c.phone.toLowerCase().includes(term) ||
                          (c.client_name && c.client_name.toLowerCase().includes(term)) ||
                          (c.pet_name && c.pet_name.toLowerCase().includes(term)) ||
                          (c.order_id && c.order_id.toLowerCase().includes(term))
                        );
                      })
                      .map((c) => {
                        const isSelected = selectedChatPhone === c.phone;
                        return (
                          <div
                            key={c.phone}
                            onClick={() => {
                              setSelectedChatPhone(c.phone);
                              loadChatHistory(chatModalAccount.account_code, c.phone);
                            }}
                            className={`p-3 transition cursor-pointer flex flex-col gap-1 ${
                              isSelected
                                ? 'bg-indigo-950/40 border-l-4 border-indigo-500'
                                : 'hover:bg-slate-900/80'
                            }`}
                          >
                            <div className="flex items-center justify-between">
                              <span className="text-xs font-semibold text-slate-200 truncate">
                                {c.client_name || 'Familia'}
                              </span>
                              <span className="text-[10px] text-slate-500 font-mono">
                                {c.last_message_at ? c.last_message_at.substring(11, 16) : ''}
                              </span>
                            </div>

                            <div className="flex items-center justify-between text-[11px]">
                              <span className="font-mono text-slate-400">+{c.phone}</span>
                              {c.is_blocked ? (
                                <span className="bg-rose-500/20 text-rose-300 border border-rose-500/30 px-1.5 py-0.2 rounded text-[9px] font-bold">
                                  Bloqueado
                                </span>
                              ) : (
                                <span className="bg-emerald-500/15 text-emerald-300 border border-emerald-500/30 px-1.5 py-0.2 rounded text-[9px] font-semibold">
                                  Activo
                                </span>
                              )}
                            </div>

                            {c.pet_name && (
                              <div className="text-[10px] text-amber-300/90 font-medium">
                                🐾 {c.pet_name} {c.order_id ? `(${c.order_id})` : ''}
                              </div>
                            )}

                            <p className="text-[11px] text-slate-400 truncate mt-0.5">
                              {c.last_direction === 'outgoing' ? '↗ ' : '↙ '}
                              {c.last_message || 'Sin mensajes'}
                            </p>
                          </div>
                        );
                      })
                  )}
                </div>
              </div>

              {/* Columna Derecha: Hilo de Mensajes & Acciones */}
              <div className="flex-1 flex flex-col bg-slate-900/60 overflow-hidden">
                {selectedChatPhone ? (
                  <>
                    {/* Header del Chat Seleccionado */}
                    {(() => {
                      const activeConv = conversations.find((c) => c.phone === selectedChatPhone);
                      return (
                        <div className="p-3.5 bg-slate-950/70 border-b border-slate-800 flex items-center justify-between flex-wrap gap-2">
                          <div className="flex items-center gap-2.5">
                            <div className="w-8 h-8 rounded-full bg-indigo-600/30 border border-indigo-500/40 flex items-center justify-center text-xs font-bold text-indigo-300">
                              {activeConv?.client_name ? activeConv.client_name.substring(0, 2).toUpperCase() : 'CL'}
                            </div>
                            <div>
                              <div className="flex items-center gap-2">
                                <h4 className="text-xs font-bold text-white">
                                  {activeConv?.client_name || 'Cliente'} {activeConv?.pet_name ? `• Mascota: ${activeConv.pet_name}` : ''}
                                </h4>
                                {activeConv?.is_blocked ? (
                                  <span className="bg-rose-500/20 text-rose-300 border border-rose-500/30 px-2 py-0.5 rounded text-[10px] font-bold flex items-center gap-1">
                                    <Ban className="w-3 h-3 text-rose-400" /> Bloqueado (Opt-Out)
                                  </span>
                                ) : (
                                  <span className="bg-emerald-500/20 text-emerald-300 border border-emerald-500/30 px-2 py-0.5 rounded text-[10px] font-semibold flex items-center gap-1">
                                    <CheckCircle2 className="w-3 h-3 text-emerald-400" /> Notificaciones Activas
                                  </span>
                                )}
                              </div>
                              <p className="text-[11px] font-mono text-slate-400">
                                +{selectedChatPhone} {activeConv?.order_id ? `• Orden: ${activeConv.order_id}` : ''}
                              </p>
                            </div>
                          </div>

                          {/* Botón de Bloqueo / Desbloqueo */}
                          <div className="flex items-center gap-2">
                            {activeConv?.is_blocked ? (
                              <button
                                type="button"
                                disabled={blockingPhone === selectedChatPhone}
                                onClick={() => handleToggleBlock(selectedChatPhone, true)}
                                className="bg-emerald-600/20 hover:bg-emerald-600/30 text-emerald-300 border border-emerald-500/40 text-xs px-3 py-1.5 rounded-xl transition flex items-center gap-1.5 font-medium cursor-pointer disabled:opacity-50"
                                title="Desbloquear para permitirle recibir notificaciones nuevamente"
                              >
                                {blockingPhone === selectedChatPhone ? (
                                  <RotateCw className="w-3.5 h-3.5 animate-spin text-emerald-400" />
                                ) : (
                                  <UserCheck className="w-3.5 h-3.5 text-emerald-400" />
                                )}
                                Desbloquear Número
                              </button>
                            ) : (
                              <button
                                type="button"
                                disabled={blockingPhone === selectedChatPhone}
                                onClick={() => handleToggleBlock(selectedChatPhone, false)}
                                className="bg-rose-500/15 hover:bg-rose-500/25 text-rose-300 border border-rose-500/40 text-xs px-3 py-1.5 rounded-xl transition flex items-center gap-1.5 font-medium cursor-pointer disabled:opacity-50"
                                title="Bloquear este número para que no reciba avisos automáticos de este crematorio"
                              >
                                {blockingPhone === selectedChatPhone ? (
                                  <RotateCw className="w-3.5 h-3.5 animate-spin text-rose-400" />
                                ) : (
                                  <Ban className="w-3.5 h-3.5 text-rose-400" />
                                )}
                                Bloquear Número
                              </button>
                            )}

                            <button
                              type="button"
                              onClick={() => loadChatHistory(chatModalAccount.account_code, selectedChatPhone)}
                              className="p-1.5 rounded-lg text-slate-400 hover:text-white hover:bg-slate-800 transition cursor-pointer"
                              title="Refrescar mensajes"
                            >
                              <RotateCw className={`w-3.5 h-3.5 ${loadingHistory ? 'animate-spin text-indigo-400' : ''}`} />
                            </button>
                          </div>
                        </div>
                      );
                    })()}

                    {/* Hilo de Mensajes */}
                    <div className="flex-1 p-4 overflow-y-auto space-y-3 bg-slate-950/30">
                      {loadingHistory ? (
                        <div className="py-20 text-center text-xs text-slate-500 flex flex-col items-center gap-2">
                          <RotateCw className="w-5 h-5 animate-spin text-indigo-400" />
                          Cargando historial de mensajes...
                        </div>
                      ) : chatHistory.length === 0 ? (
                        <div className="py-20 text-center text-xs text-slate-500">
                          No hay mensajes registrados con el número +{selectedChatPhone}.
                        </div>
                      ) : (
                        chatHistory.map((m) => {
                          const isOut = m.direction === 'outgoing' || m.direction === 'outbound';
                          return (
                            <div
                              key={m.id || Math.random()}
                              className={`flex ${isOut ? 'justify-end' : 'justify-start'}`}
                            >
                              <div
                                className={`max-w-lg rounded-2xl px-4 py-2.5 text-xs shadow-md space-y-1 ${
                                  isOut
                                    ? 'bg-emerald-950/40 border border-emerald-700/50 text-emerald-100 rounded-tr-none'
                                    : 'bg-slate-800 border border-slate-700 text-slate-200 rounded-tl-none'
                                }`}
                              >
                                <div className="flex items-center justify-between gap-3 text-[10px] opacity-75 font-semibold">
                                  <span>{isOut ? `🤖 Bot / ${chatModalAccount.tenant_name}` : '👤 Cliente'}</span>
                                  <span>{m.created_at ? m.created_at.substring(11, 16) : ''}</span>
                                </div>
                                <p className="whitespace-pre-wrap leading-relaxed text-xs">{m.content_text}</p>
                              </div>
                            </div>
                          );
                        })
                      )}
                    </div>

                    {/* Footer del Chat: Advertencia de bloqueo o Envío directo */}
                    {(() => {
                      const activeConv = conversations.find((c) => c.phone === selectedChatPhone);
                      if (activeConv?.is_blocked) {
                        return (
                          <div className="p-3 bg-rose-950/40 border-t border-rose-900/50 flex items-center justify-between text-xs text-rose-300">
                            <span className="flex items-center gap-2 font-medium">
                              <Ban className="w-4 h-4 text-rose-400 shrink-0" />
                              Este número está bloqueado para {chatModalAccount.tenant_name}. Todas las notificaciones salientes están suspendidas.
                            </span>
                            <button
                              type="button"
                              onClick={() => handleToggleBlock(selectedChatPhone, true)}
                              className="text-xs text-rose-200 underline font-semibold cursor-pointer hover:text-white"
                            >
                              Desbloquear ahora
                            </button>
                          </div>
                        );
                      }
                      return (
                        <form onSubmit={handleSendDirectReply} className="p-3 bg-slate-950/80 border-t border-slate-800 flex items-center gap-2">
                          <input
                            type="text"
                            value={replyText}
                            onChange={(e) => setReplyText(e.target.value)}
                            placeholder={`Escribir respuesta directa hacia +${selectedChatPhone}...`}
                            className="flex-1 bg-slate-900 border border-slate-800 rounded-xl px-3 py-2 text-xs text-slate-200 placeholder-slate-500 focus:outline-none focus:border-indigo-500"
                          />
                          <button
                            type="submit"
                            disabled={sendingReply || !replyText.trim()}
                            className="bg-indigo-600 hover:bg-indigo-500 disabled:opacity-40 text-white font-semibold text-xs px-4 py-2 rounded-xl transition flex items-center gap-1.5 cursor-pointer"
                          >
                            <Send className="w-3.5 h-3.5" />
                            {sendingReply ? 'Enviando...' : 'Enviar'}
                          </button>
                        </form>
                      );
                    })()}
                  </>
                ) : (
                  <div className="flex-1 flex flex-col items-center justify-center p-8 text-center text-slate-500">
                    <MessageCircle className="w-12 h-12 text-slate-700 mb-3" />
                    <p className="text-sm font-medium text-slate-400">Selecciona un cliente</p>
                    <p className="text-xs text-slate-600 max-w-sm mt-1">
                      Elige una conversación de la lista izquierda para revisar el historial completo de mensajes o bloquear el número.
                    </p>
                  </div>
                )}
              </div>
            </div>
          </div>
        </div>
      )}
    </div>
  );
};
