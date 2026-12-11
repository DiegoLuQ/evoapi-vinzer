import { useState, useEffect } from 'react';
import { Navbar } from './components/Navbar';
import { LoginScreen } from './components/LoginScreen';
import { PlatformClientsTab } from './components/PlatformClientsTab';
import { BroadcastGroupsTab } from './components/BroadcastGroupsTab';
import { AccountsTab } from './components/AccountsTab';
import { SessionsTab } from './components/SessionsTab';
import { PhasesTab } from './components/PhasesTab';
import { ChatTab } from './components/ChatTab';
import { LogsTab } from './components/LogsTab';
import { AiProvidersTab } from './components/AiProvidersTab';
import { api } from './services/api';
import type { SystemAlert, ApiClient } from './types';
import { AlertTriangle, Check, ArrowLeft, Building2, Radio, CheckCircle2, XCircle, RefreshCw, ArrowRight } from 'lucide-react';

export function App() {
  const [currentUser, setCurrentUser] = useState<{ username: string; role: string } | null>(null);
  const [authLoading, setAuthLoading] = useState(true);
  const [activeTab, setActiveTab] = useState('sessions');
  const [selectedPlatform, setSelectedPlatform] = useState<ApiClient | null>(null);
  const [alerts, setAlerts] = useState<SystemAlert[]>([]);
  const [diagnostics, setDiagnostics] = useState<any | null>(null);

  useEffect(() => {
    api.getMe()
      .then((user) => {
        setCurrentUser(user);
      })
      .catch(() => {
        setCurrentUser(null);
      })
      .finally(() => {
        setAuthLoading(false);
      });

    const handleUnauthorized = () => {
      setCurrentUser(null);
    };
    window.addEventListener('evoapi_unauthorized', handleUnauthorized);
    return () => window.removeEventListener('evoapi_unauthorized', handleUnauthorized);
  }, []);

  useEffect(() => {
    if (!currentUser) return;
    const fetchAlerts = async () => {
      try {
        const data = await api.getAlerts();
        setAlerts(data);
      } catch (_) {}
    };
    const fetchDiagnostics = async () => {
      try {
        const d = await api.getSystemDiagnostics();
        setDiagnostics(d);
      } catch (_) {}
    };
    fetchAlerts();
    fetchDiagnostics();
    const interval = setInterval(() => {
      fetchAlerts();
      fetchDiagnostics();
    }, 15000);
    return () => clearInterval(interval);
  }, [currentUser]);

  const handleLogout = async () => {
    await api.logout();
    setCurrentUser(null);
  };

  const handleResolveAlert = async (id: number) => {
    await api.resolveAlert(id);
    setAlerts(alerts.filter((a) => a.id !== id));
  };

  const handleSelectPlatform = (client: ApiClient) => {
    setSelectedPlatform(client);
    setActiveTab('accounts');
  };

  const handleExitPlatform = () => {
    setSelectedPlatform(null);
    setActiveTab('clients');
  };

  if (authLoading) {
    return (
      <div className="min-h-screen bg-[#090d16] text-slate-100 flex flex-col items-center justify-center font-sans">
        <div className="w-8 h-8 border-2 border-emerald-400 border-t-transparent rounded-full animate-spin mb-3" />
        <p className="text-xs font-mono text-slate-400">Verificando credenciales de seguridad...</p>
      </div>
    );
  }

  if (!currentUser) {
    return <LoginScreen onLoginSuccess={(user) => setCurrentUser(user)} />;
  }

  return (
    <div className="min-h-screen bg-[#090d16] text-slate-100 flex flex-col font-sans">
      <Navbar
        activeTab={activeTab}
        setActiveTab={setActiveTab}
        dbProvider="PostgreSQL"
        selectedPlatform={selectedPlatform}
        onExitPlatform={handleExitPlatform}
        currentUser={currentUser}
        onLogout={handleLogout}
      />

      <main className="max-w-7xl mx-auto px-4 sm:px-6 py-6 flex-1 w-full space-y-6">
        {/* Diagnóstico en vivo del sistema */}
        {diagnostics && diagnostics.checks && (
          diagnostics.overall === 'ok' ? (
            <div className="bg-emerald-500/5 border border-emerald-500/20 rounded-xl px-4 py-2 flex items-center justify-between gap-2 text-xs">
              <div className="flex items-center gap-2 text-emerald-300">
                <CheckCircle2 className="w-4 h-4 text-emerald-400 shrink-0" />
                <span>
                  <strong>Sistema operativo:</strong>{' '}
                  {diagnostics.open_instances?.length || 0} línea(s) WhatsApp conectada(s) y configuraciones verificadas.
                </span>
              </div>
              <button
                type="button"
                onClick={async () => {
                  try {
                    setDiagnostics(await api.getSystemDiagnostics());
                  } catch (_) {}
                }}
                className="text-[11px] text-slate-400 hover:text-white flex items-center gap-1 cursor-pointer shrink-0"
                title="Volver a verificar conexiones"
              >
                <RefreshCw className="w-3 h-3" /> Verificar
              </button>
            </div>
          ) : (
            <div className="space-y-2">
              {diagnostics.checks
                .filter((c: any) => c.status !== 'ok')
                .map((c: any) => {
                  const isSameTab = !selectedPlatform && activeTab === c.target_tab;
                  return (
                    <div
                      key={c.id}
                      className={`rounded-xl border px-4 py-2.5 flex flex-col sm:flex-row sm:items-center justify-between gap-2 text-xs ${
                        c.status === 'error'
                          ? 'bg-rose-500/10 border-rose-500/35 text-rose-200'
                          : 'bg-amber-500/10 border-amber-500/35 text-amber-200'
                      }`}
                    >
                      <div className="flex items-start sm:items-center gap-2.5">
                        {c.status === 'error' ? (
                          <XCircle className="w-4 h-4 text-rose-400 shrink-0 mt-0.5 sm:mt-0" />
                        ) : (
                          <AlertTriangle className="w-4 h-4 text-amber-400 shrink-0 mt-0.5 sm:mt-0" />
                        )}
                        <div>
                          <span className="font-bold">{c.title}: </span>
                          <span className="opacity-90">{c.detail}</span>
                        </div>
                      </div>
                      {c.target_tab && (
                        <button
                          type="button"
                          onClick={() => {
                            if (selectedPlatform) setSelectedPlatform(null);
                            setActiveTab(c.target_tab);
                            setTimeout(() => {
                              document
                                .getElementById('evo-tab-content')
                                ?.scrollIntoView({ behavior: 'smooth', block: 'start' });
                            }, 60);
                          }}
                          className="evo-btn-secondary text-[11px] px-3 py-1.5 flex items-center gap-1 cursor-pointer shrink-0 self-start sm:self-auto"
                        >
                          <span>{isSameTab ? 'Ver abajo' : 'Ir a revisar'}</span>
                          <ArrowRight className={`w-3 h-3 text-emerald-400 ${isSameTab ? 'rotate-90' : ''}`} />
                        </button>
                      )}
                    </div>
                  );
                })}
            </div>
          )
        )}

        {/* Banner contextual de plataforma activa */}
        {selectedPlatform && (
          <div className="bg-[#111827] border border-slate-800 rounded-2xl p-4 flex flex-col sm:flex-row sm:items-center justify-between gap-3">
            <div className="flex items-center gap-3 min-w-0">
              <div className="w-10 h-10 rounded-xl bg-emerald-500/10 border border-emerald-500/30 flex items-center justify-center text-emerald-400 shrink-0">
                <Building2 className="w-5 h-5" />
              </div>
              <div className="min-w-0">
                <div className="flex items-center gap-2 flex-wrap">
                  <span className="text-[11px] font-medium text-slate-400">Plataforma:</span>
                  <h2 className="text-sm font-bold text-white truncate">{selectedPlatform.name}</h2>
                  <span className="text-[11px] font-mono text-sky-400 bg-[#0b1120] px-2 py-0.5 rounded-md border border-slate-800">
                    {selectedPlatform.client_code}
                  </span>
                </div>
                <p className="text-xs text-slate-400 mt-0.5 flex items-center gap-2 flex-wrap">
                  <span className="flex items-center gap-1 text-emerald-400 font-mono font-medium">
                    <Radio className="w-3 h-3" />
                    {selectedPlatform.assigned_number || selectedPlatform.assigned_channel}
                  </span>
                  <span className="text-slate-600">•</span>
                  <span className="text-slate-300 capitalize">{selectedPlatform.category}</span>
                </p>
              </div>
            </div>
            <button
              onClick={handleExitPlatform}
              className="evo-btn-secondary text-xs px-3 py-1.5 rounded-xl flex items-center gap-1.5 cursor-pointer self-start sm:self-auto shrink-0"
            >
              <ArrowLeft className="w-3.5 h-3.5" />
              Volver a Plataformas
            </button>
          </div>
        )}

        {/* Alertas del Sistema */}
        {alerts.length > 0 && (
          <div className="space-y-2">
            {alerts.map((alert) => (
              <div
                key={alert.id}
                className="bg-amber-500/10 border border-amber-500/30 rounded-2xl p-4 flex flex-col sm:flex-row sm:items-center justify-between gap-3 text-amber-200"
              >
                <div className="flex items-start sm:items-center gap-3">
                  <AlertTriangle className="w-5 h-5 text-amber-400 shrink-0 mt-0.5 sm:mt-0" />
                  <div>
                    <h4 className="text-xs font-bold text-white">{alert.title}</h4>
                    <p className="text-xs text-amber-200/90 mt-0.5">{alert.message}</p>
                  </div>
                </div>
                <button
                  onClick={() => handleResolveAlert(alert.id)}
                  className="evo-btn-secondary text-xs px-3 py-1.5 rounded-xl flex items-center gap-1.5 cursor-pointer self-start sm:self-auto shrink-0"
                >
                  <Check className="w-3.5 h-3.5 text-emerald-400" />
                  Marcar Resuelta
                </button>
              </div>
            ))}
          </div>
        )}

        {/* Contenido de la Pestaña Activa */}
        <div id="evo-tab-content" className="scroll-mt-16">
          {activeTab === 'sessions' && <SessionsTab />}
          {activeTab === 'clients' && (
            <PlatformClientsTab
              onSelectPlatform={handleSelectPlatform}
              onGoToSessions={() => setActiveTab('sessions')}
            />
          )}
          {activeTab === 'broadcast' && <BroadcastGroupsTab />}
          {activeTab === 'ai' && <AiProvidersTab />}
          {activeTab === 'accounts' && <AccountsTab />}
          {activeTab === 'phases' && <PhasesTab />}
          {activeTab === 'chat' && <ChatTab selectedPlatform={selectedPlatform} />}
          {activeTab === 'logs' && <LogsTab />}
        </div>
      </main>

      <footer className="border-t border-slate-800/80 bg-[#0b1120] py-4 px-4 text-center text-[11px] text-slate-500">
        EvoAPI Gateway • Plataforma Multi-Tenant de Mensajería WhatsApp
      </footer>
    </div>
  );
}

export default App;
