import React, { useState, useEffect, useRef } from 'react';
import {
  Key, Server, Building2, MessageSquare, History, Shield, Database,
  ShieldCheck, ArrowLeft, ArrowUpCircle, Download, LogOut, Megaphone,
  Cpu, Settings, Menu, X, ChevronDown, ChevronRight, KeyRound, Trash2, BookOpen
} from 'lucide-react';
import { WhitelistModal } from './WhitelistModal';
import { ChangePasswordModal } from './ChangePasswordModal';
import { ResetSystemModal } from './ResetSystemModal';
import { TutorialModal } from './TutorialModal';
import { api } from '../services/api';
import type { ApiClient } from '../types';

interface NavbarProps {
  activeTab: string;
  setActiveTab: (tab: string) => void;
  dbProvider?: string;
  selectedPlatform?: ApiClient | null;
  onExitPlatform?: () => void;
  currentUser?: { username: string; role: string } | null;
  onLogout?: () => void;
}

interface TabItem {
  id: string;
  label: string;
  icon: React.ComponentType<{ className?: string }>;
}

export const Navbar: React.FC<NavbarProps> = ({
  activeTab,
  setActiveTab,
  dbProvider = 'PostgreSQL',
  selectedPlatform,
  onExitPlatform,
  currentUser,
  onLogout,
}) => {
  const [whitelistOpen, setWhitelistOpen] = useState(false);
  const [passwordOpen, setPasswordOpen] = useState(false);
  const [resetOpen, setResetOpen] = useState(false);
  const [tutorialOpen, setTutorialOpen] = useState(false);
  const [systemMenuOpen, setSystemMenuOpen] = useState(false);
  const [mobileMenuOpen, setMobileMenuOpen] = useState(false);
  const [downloadingBackup, setDownloadingBackup] = useState(false);
  const [engineVer, setEngineVer] = useState<{ installed_version?: string; latest_version?: string; update_available?: boolean } | null>(null);
  const systemMenuRef = useRef<HTMLDivElement | null>(null);

  const handleDownloadBackup = async () => {
    try {
      setDownloadingBackup(true);
      await api.downloadDatabaseBackup();
      setSystemMenuOpen(false);
    } catch (err: any) {
      alert(err?.message || 'Error al descargar la copia de seguridad de la base de datos');
    } finally {
      setDownloadingBackup(false);
    }
  };

  useEffect(() => {
    api.checkEngineVersion().then((data) => {
      if (data && data.success) setEngineVer(data);
    }).catch(() => {});
  }, []);

  useEffect(() => {
    const handleClickOutside = (e: MouseEvent) => {
      if (systemMenuRef.current && !systemMenuRef.current.contains(e.target as Node)) {
        setSystemMenuOpen(false);
      }
    };
    document.addEventListener('mousedown', handleClickOutside);
    return () => document.removeEventListener('mousedown', handleClickOutside);
  }, []);

  const globalTabs: TabItem[] = [
    { id: 'sessions', label: 'Sesiones WhatsApp', icon: Server },
    { id: 'clients', label: 'Plataformas B2B', icon: Key },
    { id: 'broadcast', label: 'Grupos & Broadcast', icon: Megaphone },
    { id: 'ai', label: 'Proveedores IA', icon: Cpu },
  ];

  const platformTabs: TabItem[] = [
    { id: 'accounts', label: 'Cuentas & Negocios', icon: Building2 },
    { id: 'phases', label: 'Etapas & STOPNOT', icon: Shield },
    { id: 'chat', label: 'Chat en Vivo', icon: MessageSquare },
    { id: 'logs', label: 'Bitácora Forense', icon: History },
  ];

  const currentTabs = selectedPlatform ? platformTabs : globalTabs;
  const activeTabLabel = currentTabs.find((t) => t.id === activeTab)?.label || '';

  const selectTab = (id: string) => {
    setActiveTab(id);
    setMobileMenuOpen(false);
  };

  return (
    <header className="sticky top-0 z-40 bg-[#090d16]/95 backdrop-blur-md border-b border-slate-800/90">
      {/* Fila Principal: Marca + Breadcrumb + Utilidades agrupadas */}
      <div className="max-w-7xl mx-auto px-4 sm:px-6 h-14 flex items-center justify-between gap-3">
        {/* Izquierda: Logo + Breadcrumb */}
        <div className="flex items-center gap-3 min-w-0">
          <button
            type="button"
            onClick={() => setMobileMenuOpen(!mobileMenuOpen)}
            className="md:hidden p-2 rounded-xl bg-slate-900 border border-slate-800 text-slate-300 hover:text-white hover:border-slate-700 cursor-pointer"
            aria-label="Abrir menú"
          >
            {mobileMenuOpen ? <X className="w-4 h-4" /> : <Menu className="w-4 h-4" />}
          </button>

          <div
            onClick={() => {
              if (selectedPlatform && onExitPlatform) onExitPlatform();
              else selectTab('sessions');
            }}
            className="flex items-center gap-2.5 cursor-pointer shrink-0"
          >
            <div className="w-8 h-8 rounded-xl bg-emerald-500/15 border border-emerald-500/40 flex items-center justify-center text-emerald-400">
              <Shield className="w-4 h-4" />
            </div>
            <div className="flex items-center gap-2">
              <h1 className="text-sm font-bold text-white tracking-tight">EvoAPI</h1>
              <span className="hidden sm:inline-flex items-center gap-1 text-[10px] font-mono font-semibold text-emerald-400 bg-emerald-500/10 border border-emerald-500/25 px-1.5 py-0.5 rounded-md">
                <span className="w-1.5 h-1.5 rounded-full bg-emerald-400" />
                v2.10
              </span>
            </div>
          </div>

          {/* Breadcrumb de contexto en Desktop */}
          {selectedPlatform && (
            <div className="hidden lg:flex items-center gap-1.5 text-xs text-slate-400 pl-2 border-l border-slate-800 truncate">
              <button
                onClick={onExitPlatform}
                className="hover:text-white transition cursor-pointer"
              >
                Plataformas
              </button>
              <ChevronRight className="w-3.5 h-3.5 text-slate-600 shrink-0" />
              <span className="text-white font-semibold truncate max-w-[160px]">{selectedPlatform.name}</span>
              <ChevronRight className="w-3.5 h-3.5 text-slate-600 shrink-0" />
              <span className="text-emerald-400 font-medium">{activeTabLabel}</span>
            </div>
          )}
        </div>

        {/* Derecha: Tutorial + Menú Sistema + Usuario + Salir */}
        <div className="flex items-center gap-2 shrink-0">
          {/* Botón Tutorial */}
          <button
            type="button"
            onClick={() => setTutorialOpen(true)}
            className="inline-flex items-center gap-1.5 px-2.5 py-1.5 rounded-xl text-xs font-medium bg-emerald-500/10 hover:bg-emerald-500/20 text-emerald-300 border border-emerald-500/30 transition cursor-pointer"
            title="Ver guía paso a paso y diagnóstico de configuración"
          >
            <BookOpen className="w-3.5 h-3.5 text-emerald-400" />
            <span className="hidden sm:inline">Tutorial</span>
          </button>

          {/* Botón Whitelist acceso rápido */}
          <button
            onClick={() => setWhitelistOpen(true)}
            className="hidden sm:inline-flex items-center gap-1.5 px-2.5 py-1.5 rounded-xl text-xs font-medium bg-slate-900 hover:bg-slate-800 text-slate-200 border border-slate-800 hover:border-slate-700 transition cursor-pointer"
            title="Gestionar Whitelist de Números Autorizados"
          >
            <ShieldCheck className="w-3.5 h-3.5 text-emerald-400" />
            <span>Whitelist</span>
          </button>

          {/* Dropdown Sistema (Backup, DB, Engine Version) */}
          <div className="relative" ref={systemMenuRef}>
            <button
              type="button"
              onClick={() => setSystemMenuOpen(!systemMenuOpen)}
              className="inline-flex items-center gap-1.5 px-2.5 py-1.5 rounded-xl text-xs font-medium bg-slate-900 hover:bg-slate-800 text-slate-200 border border-slate-800 hover:border-slate-700 transition cursor-pointer"
            >
              <Settings className="w-3.5 h-3.5 text-slate-400" />
              <span className="hidden sm:inline">Sistema</span>
              {engineVer?.update_available && (
                <span className="w-2 h-2 rounded-full bg-amber-400 animate-pulse" />
              )}
              <ChevronDown className="w-3 h-3 text-slate-500" />
            </button>

            {systemMenuOpen && (
              <div className="absolute right-0 mt-2 w-64 bg-[#111827] border border-slate-700/90 rounded-2xl shadow-2xl p-2 space-y-1 z-50">
                <div className="px-3 py-2 border-b border-slate-800 space-y-1">
                  <div className="flex items-center justify-between text-[11px]">
                    <span className="text-slate-400 flex items-center gap-1.5">
                      <Database className="w-3 h-3 text-sky-400" /> Base de Datos
                    </span>
                    <span className="font-mono text-sky-300 font-semibold">{dbProvider}</span>
                  </div>
                  <div className="flex items-center justify-between text-[11px]">
                    <span className="text-slate-400">Motor Evolution</span>
                    <span className="font-mono text-emerald-400 font-semibold">
                      v{engineVer?.installed_version || '2.3.8'}
                    </span>
                  </div>
                </div>

                {engineVer?.update_available && (
                  <button
                    onClick={() => {
                      setSystemMenuOpen(false);
                      selectTab('sessions');
                    }}
                    className="w-full text-left px-3 py-2 rounded-xl text-xs text-amber-300 hover:bg-amber-500/10 flex items-center gap-2 cursor-pointer"
                  >
                    <ArrowUpCircle className="w-3.5 h-3.5 text-amber-400" />
                    Actualizar a v{engineVer.latest_version}
                  </button>
                )}

                <button
                  onClick={() => {
                    setSystemMenuOpen(false);
                    setWhitelistOpen(true);
                  }}
                  className="w-full text-left px-3 py-2 rounded-xl text-xs text-slate-200 hover:bg-slate-800 flex items-center gap-2 cursor-pointer"
                >
                  <ShieldCheck className="w-3.5 h-3.5 text-emerald-400" />
                  Whitelist de Pruebas
                </button>

                <button
                  onClick={handleDownloadBackup}
                  disabled={downloadingBackup}
                  className="w-full text-left px-3 py-2 rounded-xl text-xs text-slate-200 hover:bg-slate-800 flex items-center gap-2 cursor-pointer disabled:opacity-50"
                >
                  <Download className={`w-3.5 h-3.5 text-sky-400 ${downloadingBackup ? 'animate-bounce' : ''}`} />
                  {downloadingBackup ? 'Generando respaldo...' : 'Descargar Backup SQL'}
                </button>

                <button
                  onClick={() => {
                    setSystemMenuOpen(false);
                    setPasswordOpen(true);
                  }}
                  className="w-full text-left px-3 py-2 rounded-xl text-xs text-slate-200 hover:bg-slate-800 flex items-center gap-2 cursor-pointer"
                >
                  <KeyRound className="w-3.5 h-3.5 text-amber-400" />
                  Cambiar contraseña
                </button>

                <div className="my-1 border-t border-slate-800" />

                <button
                  onClick={() => {
                    setSystemMenuOpen(false);
                    setResetOpen(true);
                  }}
                  className="w-full text-left px-3 py-2 rounded-xl text-xs text-rose-400 hover:bg-rose-500/10 flex items-center gap-2 cursor-pointer font-medium"
                >
                  <Trash2 className="w-3.5 h-3.5" />
                  Reiniciar Sistema (Desde Cero)
                </button>
              </div>
            )}
          </div>

          {/* Usuario */}
          <button
            type="button"
            onClick={() => setPasswordOpen(true)}
            className="hidden sm:flex items-center gap-1.5 px-2.5 py-1.5 rounded-xl bg-slate-900 hover:bg-slate-800 border border-slate-800 hover:border-slate-700 text-xs font-mono text-slate-300 transition cursor-pointer"
            title="Cambiar contraseña"
          >
            <span className="w-1.5 h-1.5 rounded-full bg-emerald-400" />
            <span className="font-semibold text-white">{currentUser?.username || 'admin'}</span>
            <KeyRound className="w-3 h-3 text-slate-500" />
          </button>

          {onLogout && (
            <button
              onClick={onLogout}
              className="inline-flex items-center gap-1.5 px-2.5 py-1.5 rounded-xl text-xs font-medium bg-slate-900 text-slate-400 hover:text-rose-400 hover:border-rose-500/40 border border-slate-800 transition cursor-pointer"
              title="Cerrar sesión"
            >
              <LogOut className="w-3.5 h-3.5" />
              <span className="hidden md:inline">Salir</span>
            </button>
          )}
        </div>
      </div>

      {/* Fila Secundaria Desktop: Navegación Limpia con Paleta Única */}
      <div className="hidden md:block border-t border-slate-800/70 bg-[#0b1120]/90">
        <div className="max-w-7xl mx-auto px-6 h-12 flex items-center justify-between gap-3">
          <nav className="flex items-center gap-1.5">
            {selectedPlatform && (
              <>
                <button
                  onClick={onExitPlatform}
                  className="flex items-center gap-1.5 px-3 py-1.5 rounded-xl text-xs font-semibold text-slate-300 hover:text-white bg-slate-900 hover:bg-slate-800 border border-slate-700/80 transition cursor-pointer mr-1"
                >
                  <ArrowLeft className="w-3.5 h-3.5" />
                  <span>Plataformas</span>
                </button>
                <span className="h-4 w-px bg-slate-800 mx-1" />
              </>
            )}

            {currentTabs.map((t) => {
              const Icon = t.icon;
              const isActive = activeTab === t.id;
              return (
                <button
                  key={t.id}
                  onClick={() => selectTab(t.id)}
                  className={`flex items-center gap-2 px-3.5 py-1.5 rounded-xl text-xs font-semibold transition cursor-pointer whitespace-nowrap border ${
                    isActive
                      ? 'bg-emerald-500/12 border-emerald-500/40 text-white'
                      : 'text-slate-400 border-transparent hover:text-slate-100 hover:bg-slate-900 hover:border-slate-800'
                  }`}
                >
                  <Icon className={`w-3.5 h-3.5 ${isActive ? 'text-emerald-400' : 'text-slate-500'}`} />
                  <span>{t.label}</span>
                  {isActive && <span className="w-1.5 h-1.5 rounded-full bg-emerald-400" />}
                </button>
              );
            })}
          </nav>

          <div className="flex items-center gap-2 text-[11px] font-mono text-slate-400">
            {selectedPlatform ? (
              <span className="bg-slate-900 border border-slate-800 px-2.5 py-1 rounded-lg">
                ID: <strong className="text-sky-400">{selectedPlatform.client_code}</strong>
              </span>
            ) : (
              <span className="flex items-center gap-1.5 bg-slate-900 border border-slate-800 px-2.5 py-1 rounded-lg">
                <span className="w-1.5 h-1.5 rounded-full bg-emerald-400" />
                Gateway Activo
              </span>
            )}
          </div>
        </div>
      </div>

      {/* Menú Deslizable Móvil (< md) */}
      {mobileMenuOpen && (
        <div className="md:hidden border-t border-slate-800 bg-[#0b1120] px-4 py-3 space-y-1.5 shadow-2xl">
          {selectedPlatform && (
            <button
              onClick={() => {
                setMobileMenuOpen(false);
                if (onExitPlatform) onExitPlatform();
              }}
              className="w-full flex items-center gap-2 px-3 py-2.5 rounded-xl text-xs font-semibold text-slate-200 bg-slate-900 border border-slate-800 mb-2 cursor-pointer"
            >
              <ArrowLeft className="w-4 h-4 text-emerald-400" />
              Volver a Plataformas B2B
            </button>
          )}
          {currentTabs.map((t) => {
            const Icon = t.icon;
            const isActive = activeTab === t.id;
            return (
              <button
                key={t.id}
                onClick={() => selectTab(t.id)}
                className={`w-full flex items-center justify-between px-3.5 py-2.5 rounded-xl text-xs font-semibold border transition cursor-pointer ${
                  isActive
                    ? 'bg-emerald-500/15 border-emerald-500/40 text-white'
                    : 'bg-slate-900/50 border-slate-800/80 text-slate-300'
                }`}
              >
                <span className="flex items-center gap-2.5">
                  <Icon className={`w-4 h-4 ${isActive ? 'text-emerald-400' : 'text-slate-400'}`} />
                  {t.label}
                </span>
                {isActive && <span className="w-2 h-2 rounded-full bg-emerald-400" />}
              </button>
            );
          })}
        </div>
      )}

      <WhitelistModal isOpen={whitelistOpen} onClose={() => setWhitelistOpen(false)} />
      {passwordOpen && <ChangePasswordModal username={currentUser?.username || 'admin'} onClose={() => setPasswordOpen(false)} />}
      <ResetSystemModal isOpen={resetOpen} onClose={() => setResetOpen(false)} />
      <TutorialModal
        isOpen={tutorialOpen}
        onClose={() => setTutorialOpen(false)}
        onNavigateTab={(tab) => {
          if (selectedPlatform && onExitPlatform) onExitPlatform();
          selectTab(tab);
        }}
      />
    </header>
  );
};
