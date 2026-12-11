import React, { useState, useEffect } from 'react';
import {
  BookOpen,
  X,
  CheckCircle2,
  AlertTriangle,
  XCircle,
  Server,
  Key,
  Building2,
  Megaphone,
  ArrowRight,
  RefreshCw,
} from 'lucide-react';
import { api } from '../services/api';

interface TutorialModalProps {
  isOpen: boolean;
  onClose: () => void;
  onNavigateTab: (tab: string) => void;
}

export const TutorialModal: React.FC<TutorialModalProps> = ({
  isOpen,
  onClose,
  onNavigateTab,
}) => {
  const [diag, setDiag] = useState<any | null>(null);
  const [loading, setLoading] = useState(false);

  const loadDiagnostics = async () => {
    setLoading(true);
    try {
      const res = await api.getSystemDiagnostics();
      setDiag(res);
    } catch {
      setDiag(null);
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    if (isOpen) {
      loadDiagnostics();
    }
  }, [isOpen]);

  if (!isOpen) return null;

  const checks: any[] = diag?.checks || [];

  const steps = [
    {
      num: 1,
      title: 'Conectar un número de WhatsApp',
      tab: 'sessions',
      tabLabel: 'Ir a Conexiones WhatsApp',
      icon: Server,
      summary:
        'Crea una sesión (ej. vinzer_pro_shared para línea compartida o ultra_... para un chip dedicado) y escanea el QR con el WhatsApp físico.',
      tips: [
        'El estado debe quedar en verde: CONECTADO.',
        'Si WhatsApp dice "No se pudo vincular", usa el botón "QR Limpio".',
      ],
      checkId: 'whatsapp_sessions',
    },
    {
      num: 2,
      title: 'Registrar Plataforma B2B y vincular su número',
      tab: 'clients',
      tabLabel: 'Ir a Plataformas B2B',
      icon: Key,
      summary:
        'Crea tu plataforma externa (Vinzer SaaS, Colegio, Clínica, ISP) y asígnale una línea de WhatsApp conectada. Esto genera su API Key.',
      tips: [
        'Desde "Credenciales" copias la API Key, Admin Key y Webhook Secret.',
        'Si la plataforma no tiene canal asignado, no podrá enviar mensajes.',
      ],
      checkId: 'b2b_clients',
    },
    {
      num: 3,
      title: 'Configurar Cuentas / Tenants (Plan PRO vs ULTRA)',
      tab: 'clients',
      tabLabel: 'Ver Plataformas / Cuentas',
      icon: Building2,
      summary:
        'Dentro de Vinzer, cada crematorio es un tenant. En Plan PRO usa el número compartido; en Plan ULTRA usa su propio chip dedicado.',
      tips: [
        'Mientras un tenant esté en SANDBOX, solo envía a los teléfonos de la Whitelist.',
        'Cuando esté listo para familias reales, pásalo a PRODUCCIÓN desde el menú ⋮.',
      ],
      checkId: 'tenants',
    },
    {
      num: 4,
      title: 'Crear Grupos de WhatsApp y conectar PUSH / PULL',
      tab: 'broadcast',
      tabLabel: 'Ir a Grupos & Broadcast',
      icon: Megaphone,
      summary:
        'Crea un grupo administrado por el bot, compártelo con QR/enlace, asígnalo a una empresa o tenant y copia el Markdown para el agente externo.',
      tips: [
        'Quien publica en el grupo es el Bot Admin del grupo (funciona en PRO y ULTRA).',
        'Usa "Miembros" para ver participantes, agregar números o asignar administradores.',
      ],
      checkId: 'broadcast_groups',
    },
  ];

  const renderCheckBadge = (checkId: string) => {
    const c = checks.find((x) => x.id === checkId) || (checkId === 'whatsapp_sessions' ? checks.find((x) => x.id === 'evolution_engine') : null);
    if (!c) {
      return (
        <span className="text-[10px] px-2 py-0.5 rounded-md bg-slate-800 text-slate-400 border border-slate-700">
          Sin datos aún
        </span>
      );
    }
    if (c.status === 'ok') {
      return (
        <span className="text-[10px] font-semibold px-2 py-0.5 rounded-md bg-emerald-500/15 text-emerald-300 border border-emerald-500/30 flex items-center gap-1">
          <CheckCircle2 className="w-3 h-3 text-emerald-400" /> {c.title}
        </span>
      );
    }
    if (c.status === 'error') {
      return (
        <span className="text-[10px] font-semibold px-2 py-0.5 rounded-md bg-rose-500/15 text-rose-300 border border-rose-500/30 flex items-center gap-1">
          <XCircle className="w-3 h-3 text-rose-400" /> {c.title}
        </span>
      );
    }
    return (
      <span className="text-[10px] font-semibold px-2 py-0.5 rounded-md bg-amber-500/15 text-amber-300 border border-amber-500/30 flex items-center gap-1">
        <AlertTriangle className="w-3 h-3 text-amber-400" /> {c.title}
      </span>
    );
  };

  return (
    <div
      className="fixed inset-0 z-50 bg-black/80 backdrop-blur-sm flex items-center justify-center p-3 sm:p-6"
      onClick={onClose}
    >
      <div
        className="bg-[#111827] border border-slate-800 rounded-2xl max-w-3xl w-full max-h-[90vh] flex flex-col shadow-2xl overflow-hidden"
        onClick={(e) => e.stopPropagation()}
      >
        {/* Header */}
        <div className="px-6 py-4 border-b border-slate-800 bg-[#0b1120] flex items-center justify-between gap-3">
          <div className="flex items-center gap-3">
            <div className="w-10 h-10 rounded-xl bg-emerald-500/15 border border-emerald-500/30 flex items-center justify-center text-emerald-400 shrink-0">
              <BookOpen className="w-5 h-5" />
            </div>
            <div>
              <h3 className="text-base font-bold text-white">
                Tutorial & Guía de Configuración Rápida
              </h3>
              <p className="text-xs text-slate-400">
                Sigue estos 4 pasos en orden y revisa en vivo el estado de cada número y módulo.
              </p>
            </div>
          </div>

          <div className="flex items-center gap-2 shrink-0">
            <button
              type="button"
              onClick={loadDiagnostics}
              disabled={loading}
              className="evo-btn-secondary text-xs px-3 py-1.5 flex items-center gap-1.5 cursor-pointer"
            >
              <RefreshCw className={`w-3.5 h-3.5 ${loading ? 'animate-spin' : ''}`} />
              Verificar Todo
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

        {/* Body */}
        <div className="flex-1 overflow-y-auto p-5 sm:p-6 space-y-4">
          {steps.map((step) => {
            const Icon = step.icon;
            const c = checks.find((x) => x.id === step.checkId) || (step.checkId === 'whatsapp_sessions' ? checks.find((x) => x.id === 'evolution_engine') : null);
            return (
              <div
                key={step.num}
                className="bg-[#0b1120] border border-slate-800 rounded-2xl p-4 sm:p-5 space-y-3 hover:border-slate-700 transition"
              >
                <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-2">
                  <div className="flex items-center gap-2.5 flex-wrap">
                    <span className="w-7 h-7 rounded-lg bg-emerald-500/15 border border-emerald-500/30 text-emerald-400 font-bold text-xs flex items-center justify-center shrink-0">
                      {step.num}
                    </span>
                    <Icon className="w-4 h-4 text-sky-400 shrink-0" />
                    <h4 className="text-sm font-bold text-white">{step.title}</h4>
                  </div>
                  {renderCheckBadge(step.checkId)}
                </div>

                <p className="text-xs text-slate-300 leading-relaxed">{step.summary}</p>

                {c && c.status !== 'ok' && (
                  <div
                    className={`p-2.5 rounded-xl border text-[11px] ${
                      c.status === 'error'
                        ? 'bg-rose-500/10 border-rose-500/30 text-rose-300'
                        : 'bg-amber-500/10 border-amber-500/30 text-amber-300'
                    }`}
                  >
                    <strong>Diagnóstico:</strong> {c.detail}
                  </div>
                )}

                <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-3 pt-1 border-t border-slate-800/80">
                  <ul className="text-[11px] text-slate-400 space-y-1 list-disc list-inside">
                    {step.tips.map((t, i) => (
                      <li key={i}>{t}</li>
                    ))}
                  </ul>
                  <button
                    type="button"
                    onClick={() => {
                      onNavigateTab(step.tab);
                      onClose();
                    }}
                    className="evo-btn-secondary text-xs px-3 py-1.5 flex items-center gap-1.5 cursor-pointer shrink-0 self-start sm:self-auto"
                  >
                    <span>{step.tabLabel}</span>
                    <ArrowRight className="w-3.5 h-3.5 text-emerald-400" />
                  </button>
                </div>
              </div>
            );
          })}
        </div>
      </div>
    </div>
  );
};
