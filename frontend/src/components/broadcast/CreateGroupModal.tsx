import React, { useState, useEffect } from 'react';
import {
  Megaphone,
  AlertTriangle,
  Lock,
  MessageSquare,
  RefreshCw,
  Building2,
  Layers,
  CheckCircle2,
  Sparkles,
  Smartphone,
  Phone,
  X,
} from 'lucide-react';

interface CreateGroupModalProps {
  isOpen: boolean;
  onClose: () => void;
  connectedInstances: any[];
  accounts?: any[];
  groupForm: {
    subject: string;
    client_code: string;
    group_code: string;
    description: string;
    instance_name: string;
    group_jid: string;
    announce_only: boolean;
    invite_emails_raw: string;
  };
  setGroupForm: React.Dispatch<React.SetStateAction<any>>;
  creatingGroup: boolean;
  onSubmit: (e: React.FormEvent) => void;
}

export const CreateGroupModal: React.FC<CreateGroupModalProps> = ({
  isOpen,
  onClose,
  connectedInstances,
  accounts = [],
  groupForm,
  setGroupForm,
  creatingGroup,
  onSubmit,
}) => {
  const [platform, setPlatform] = useState<'vinzer' | 'other'>('vinzer');
  const [selectedAccountCode, setSelectedAccountCode] = useState<string>('');

  // Sincronizar selección inicial de cuenta si existe client_code
  useEffect(() => {
    if (groupForm.client_code && accounts.length > 0) {
      const match = accounts.find(
        (a: any) =>
          a.account_code === groupForm.client_code ||
          a.external_ref === groupForm.client_code
      );
      if (match) {
        setSelectedAccountCode(match.account_code);
        setPlatform('vinzer');
      }
    }
  }, [groupForm.client_code, accounts]);

  if (!isOpen) return null;

  const currentAccount = accounts.find((a: any) => a.account_code === selectedAccountCode);

  const handleAccountChange = (accCode: string) => {
    setSelectedAccountCode(accCode);
    if (!accCode) {
      setGroupForm((prev: any) => ({
        ...prev,
        client_code: '',
      }));
      return;
    }

    const acc = accounts.find((a: any) => a.account_code === accCode);
    if (!acc) return;

    const companyName = acc.tenant_name || acc.name || acc.external_ref || 'Empresa';
    const refCode = acc.external_ref || acc.account_code;
    
    // Slugify exacto desde el nombre de la empresa: "Garritas al Cielo" -> "grp_garritas_al_cielo"
    const nameSlug = companyName
      .normalize('NFD')
      .replace(/[\u0300-\u036f]/g, '')
      .toLowerCase()
      .replace(/[^a-z0-9]+/g, '_')
      .replace(/^_+|_+$/g, '');

    const autoGroupCode = `grp_${nameSlug}`;

    setGroupForm((prev: any) => ({
      ...prev,
      client_code: refCode,
      subject: `🚨 Alertas Operativas - ${companyName}`,
      group_code: autoGroupCode,
      description: `Canal Oficial de Alertas para ${companyName}`,
      // Si la cuenta tiene una sesión WhatsApp propia conectada, asignarla automáticamente
      instance_name:
        acc.channel_name && connectedInstances.some((i: any) => i.name === acc.channel_name)
          ? acc.channel_name
          : prev.instance_name,
    }));
  };

  return (
    <div className="fixed inset-0 z-50 bg-slate-950/85 backdrop-blur-md flex items-center justify-center p-3 sm:p-6 overflow-y-auto">
      <div className="bg-slate-900 border border-slate-800 rounded-3xl max-w-3xl w-full p-6 sm:p-8 space-y-6 shadow-2xl relative my-auto">
        {/* Encabezado */}
        <div className="flex items-start justify-between border-b border-slate-800/80 pb-4">
          <div className="flex items-center gap-3">
            <div className="w-11 h-11 rounded-2xl bg-emerald-500/15 border border-emerald-500/30 flex items-center justify-center text-emerald-400">
              <Megaphone className="w-6 h-6" />
            </div>
            <div>
              <h3 className="text-lg font-bold text-white flex items-center gap-2">
                Crear Nuevo Grupo en WhatsApp
                <span className="text-[11px] font-semibold px-2 py-0.5 rounded-full bg-emerald-500/20 text-emerald-300 border border-emerald-500/30">
                  En Vivo
                </span>
              </h3>
              <p className="text-xs text-slate-400 mt-0.5">
                EvoAPI creará el grupo directamente en WhatsApp con tu chip, configurará los permisos y generará el enlace con QR oficial.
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

        {connectedInstances.length === 0 ? (
          <div className="bg-rose-500/10 border border-rose-500/30 rounded-2xl p-5 text-left space-y-3 text-rose-200">
            <div className="flex items-center gap-2 text-rose-400 font-bold text-sm">
              <AlertTriangle className="w-5 h-5" />
              Requisito Obligatorio: No hay sesión de WhatsApp conectada
            </div>
            <p className="text-xs text-rose-200/90 leading-relaxed">
              Para poder crear un grupo real en WhatsApp y obtener su código QR oficial, se requiere obligatoriamente que al menos una sesión de WhatsApp esté conectada con su número escaneado en Evolution API.
            </p>
            <div className="p-3 bg-slate-950/60 rounded-xl border border-rose-500/20 text-xs">
              👉 Ve a la pestaña <strong>1️⃣ Sesiones WhatsApp & Red</strong> y escanea el código QR de la sesión administradora primero.
            </div>
          </div>
        ) : (
          <form onSubmit={onSubmit} className="space-y-5 text-left">
            {/* SECCIÓN 1: PLATAFORMA & ASIGNACIÓN A EMPRESA */}
            <div className="bg-slate-950/70 border border-slate-800/90 rounded-2xl p-4 sm:p-5 space-y-4">
              <div className="flex items-center justify-between">
                <span className="text-xs font-bold text-emerald-400 uppercase tracking-wider flex items-center gap-1.5">
                  <Layers className="w-4 h-4" /> Paso 1: Vincular Empresa o Plataforma
                </span>
                <span className="text-[11px] text-slate-400">
                  Asocia el grupo para que reciba notificaciones automáticas
                </span>
              </div>

              <div className="grid grid-cols-1 sm:grid-cols-2 gap-4">
                {/* 1.A Seleccionar Plataforma SaaS */}
                <div>
                  <label className="block text-xs font-semibold text-slate-300 mb-1.5">
                    1. Plataforma / Sistema SaaS *
                  </label>
                  <select
                    value={platform}
                    onChange={(e) => {
                      const p = e.target.value as 'vinzer' | 'other';
                      setPlatform(p);
                      if (p === 'other') {
                        setSelectedAccountCode('');
                      }
                    }}
                    className="w-full bg-slate-900 border border-slate-700/80 rounded-xl px-3.5 py-2.5 text-xs text-white font-medium focus:ring-2 focus:ring-emerald-500/30 focus:border-emerald-500 transition cursor-pointer"
                  >
                    <option value="vinzer">🐾 Vinzer SaaS (Crematorios de Mascotas)</option>
                    <option value="other">🌐 Otra Plataforma / Corporativo General</option>
                  </select>
                </div>

                {/* 1.B Seleccionar Empresa de esa Plataforma */}
                <div>
                  <label className="block text-xs font-semibold text-slate-300 mb-1.5">
                    2. Empresa / Cliente Asignado *
                  </label>
                  {platform === 'vinzer' ? (
                    <select
                      value={selectedAccountCode}
                      onChange={(e) => handleAccountChange(e.target.value)}
                      className="w-full bg-slate-900 border border-slate-700/80 rounded-xl px-3.5 py-2.5 text-xs text-sky-300 font-semibold focus:ring-2 focus:ring-sky-500/30 focus:border-sky-500 transition cursor-pointer"
                    >
                      <option value="">-- Seleccionar Empresa Vinzer --</option>
                      {accounts.map((a: any) => {
                        const name = a.tenant_name || a.name || 'Empresa sin nombre';
                        const ref = a.external_ref || a.account_code;
                        return (
                          <option key={a.account_code} value={a.account_code}>
                            🐾 {name} ({ref})
                          </option>
                        );
                      })}
                    </select>
                  ) : (
                    <input
                      type="text"
                      placeholder="Nombre de la empresa (ej. Clínica Veterinaria San Cristóbal)"
                      value={groupForm.client_code}
                      onChange={(e) => {
                        const val = e.target.value;
                        const nameSlug = val
                          .normalize('NFD')
                          .replace(/[\u0300-\u036f]/g, '')
                          .toLowerCase()
                          .replace(/[^a-z0-9]+/g, '_')
                          .replace(/^_+|_+$/g, '');
                        setGroupForm((prev: any) => ({
                          ...prev,
                          client_code: val,
                          group_code: nameSlug ? `grp_${nameSlug}` : prev.group_code,
                          subject: val ? `🚨 Alertas Operativas - ${val}` : prev.subject,
                          description: val ? `Canal Oficial de Alertas para ${val}` : prev.description,
                        }));
                      }}
                      className="w-full bg-slate-900 border border-slate-700/80 rounded-xl px-3.5 py-2.5 text-xs text-white placeholder-slate-500"
                    />
                  )}
                </div>
              </div>

              {/* Ficha resumen de la empresa seleccionada */}
              {currentAccount && (
                <div className="bg-sky-500/10 border border-sky-500/25 rounded-xl p-3 flex flex-wrap items-center justify-between gap-2 text-xs">
                  <div className="flex items-center gap-2">
                    <Building2 className="w-4 h-4 text-sky-400" />
                    <span className="font-bold text-white">
                      {currentAccount.tenant_name || currentAccount.name}
                    </span>
                    <span className="text-sky-300/80 text-[11px] font-mono">
                      (Ref: {currentAccount.external_ref || currentAccount.account_code})
                    </span>
                  </div>
                  <div className="flex items-center gap-2">
                    <span className="px-2 py-0.5 rounded-full bg-emerald-500/20 text-emerald-300 text-[10px] font-bold uppercase">
                      {currentAccount.channel_mode === 'dedicated_ultra' ? 'Plan ULTRA (Chip Dedicado)' : 'Plan PRO'}
                    </span>
                    {currentAccount.tenant_phone && (
                      <span className="text-slate-400 text-[11px] flex items-center gap-1 font-mono">
                        <Phone className="w-3 h-3" /> +{currentAccount.tenant_phone}
                      </span>
                    )}
                  </div>
                </div>
              )}
            </div>

            {/* SECCIÓN 2: SESIÓN CREADORA Y NOMBRE DEL GRUPO */}
            <div className="grid grid-cols-1 sm:grid-cols-2 gap-4">
              <div>
                <label className="block text-xs font-semibold text-slate-300 mb-1.5 flex items-center gap-1">
                  <Smartphone className="w-3.5 h-3.5 text-emerald-400" />
                  3. Sesión Creadora (Admin del Grupo) *
                </label>
                <select
                  value={groupForm.instance_name}
                  onChange={(e) => setGroupForm({ ...groupForm, instance_name: e.target.value })}
                  className="w-full bg-slate-950 border border-slate-800 rounded-xl px-3.5 py-2.5 text-xs text-white font-mono cursor-pointer focus:ring-2 focus:ring-emerald-500/30"
                >
                  {connectedInstances.map((inst: any) => {
                    const phone =
                      inst.phone_number ||
                      (inst.owner_jid && inst.owner_jid.includes('@')
                        ? inst.owner_jid.split('@')[0]
                        : inst.number);
                    return (
                      <option key={inst.name} value={inst.name}>
                        {inst.name} (📱 +{phone}) • Conectado
                      </option>
                    );
                  })}
                </select>
                <p className="text-[11px] text-amber-300/80 mt-1">
                  👑 <strong>Superadmin:</strong> Este número creará el grupo en WhatsApp y será el administrador para postear alertas.
                </p>
              </div>

              <div>
                <label className="block text-xs font-semibold text-slate-300 mb-1.5">
                  4. Nombre del Grupo en WhatsApp *
                </label>
                <input
                  type="text"
                  required
                  placeholder="Ej: 🚨 Alertas Operativas - Garritas al Cielo"
                  value={groupForm.subject}
                  onChange={(e) => {
                    const val = e.target.value;
                    const autoCode = groupForm.group_code
                      ? groupForm.group_code
                      : ('grp_' + val.toLowerCase().replace(/[^a-z0-9]/g, '_')).slice(0, 30);
                    setGroupForm({ ...groupForm, subject: val, group_code: autoCode });
                  }}
                  className="w-full bg-slate-950 border border-slate-800 rounded-xl px-3.5 py-2.5 text-xs text-white placeholder-slate-500 font-medium focus:ring-2 focus:ring-emerald-500/30"
                />
                <p className="text-[11px] text-slate-500 mt-1">
                  Nombre público visible para todos los miembros en WhatsApp.
                </p>
              </div>
            </div>

            {/* SECCIÓN 3: PERMISOS DE PARTICIPANTES */}
            <div>
              <label className="block text-xs font-semibold text-slate-300 mb-2">
                5. Política de Envío y Permisos de los Trabajadores *
              </label>
              <div className="grid grid-cols-1 sm:grid-cols-2 gap-3">
                <div
                  onClick={() => setGroupForm({ ...groupForm, announce_only: true })}
                  className={`p-3.5 rounded-2xl border cursor-pointer transition ${
                    groupForm.announce_only
                      ? 'bg-emerald-500/15 border-emerald-500/50 text-white ring-2 ring-emerald-500/30'
                      : 'bg-slate-950 border-slate-800/90 text-slate-400 hover:border-slate-700'
                  }`}
                >
                  <div className="flex items-center justify-between mb-1">
                    <span className="flex items-center gap-1.5 font-bold text-xs text-emerald-300">
                      <Lock className="w-4 h-4" /> Solo Bot / Admins (Modo Anuncio)
                    </span>
                    {groupForm.announce_only && (
                      <CheckCircle2 className="w-4 h-4 text-emerald-400" />
                    )}
                  </div>
                  <p className="text-[11px] text-slate-300/80 leading-relaxed">
                    Canal informativo unidireccional. Los miembros solo leen las tarjetas de alerta y no pueden chatear ni spamear.
                  </p>
                </div>

                <div
                  onClick={() => setGroupForm({ ...groupForm, announce_only: false })}
                  className={`p-3.5 rounded-2xl border cursor-pointer transition ${
                    !groupForm.announce_only
                      ? 'bg-purple-500/15 border-purple-500/50 text-white ring-2 ring-purple-500/30'
                      : 'bg-slate-950 border-slate-800/90 text-slate-400 hover:border-slate-700'
                  }`}
                >
                  <div className="flex items-center justify-between mb-1">
                    <span className="flex items-center gap-1.5 font-bold text-xs text-purple-300">
                      <MessageSquare className="w-4 h-4" /> Permitir Comentarios (Grupo Abierto)
                    </span>
                    {!groupForm.announce_only && (
                      <CheckCircle2 className="w-4 h-4 text-purple-400" />
                    )}
                  </div>
                  <p className="text-[11px] text-slate-300/80 leading-relaxed">
                    Grupo de coordinación interactivo. Choferes y operadores pueden responder *"Tomado, voy en camino"*.
                  </p>
                </div>
              </div>
            </div>

            {/* SECCIÓN 4: PARÁMETROS TÉCNICOS & DESCRIPCIÓN */}
            <div className="grid grid-cols-1 sm:grid-cols-2 gap-4">
              <div>
                <label className="block text-xs font-semibold text-slate-300 mb-1.5 flex items-center justify-between">
                  <span>6. Código Identificador para API (group_code) *</span>
                  <span className="text-[10px] text-emerald-400 font-mono bg-emerald-500/10 px-2 py-0.5 rounded-md border border-emerald-500/20 font-bold">
                    grp_[empresa]
                  </span>
                </label>
                <input
                  type="text"
                  placeholder="Ej: grp_garritas_al_cielo"
                  value={groupForm.group_code}
                  onChange={(e) => setGroupForm({ ...groupForm, group_code: e.target.value })}
                  className="w-full bg-slate-950 border border-slate-800 rounded-xl px-3.5 py-2.5 text-xs text-emerald-400 font-mono font-bold"
                />
                <p className="text-[11px] text-slate-500 mt-1">
                  Generado automáticamente como <code>grp_[empresa]</code>. Tu SaaS enviará las solicitudes a este código.
                </p>
              </div>

              <div>
                <label className="block text-xs font-semibold text-slate-300 mb-1.5">
                  7. Descripción del Grupo (WhatsApp)
                </label>
                <input
                  type="text"
                  placeholder="Canal Oficial Automatizado de Reportes"
                  value={groupForm.description}
                  onChange={(e) => setGroupForm({ ...groupForm, description: e.target.value })}
                  className="w-full bg-slate-950 border border-slate-800 rounded-xl px-3.5 py-2.5 text-xs text-white"
                />
              </div>
            </div>

            {/* SECCIÓN 5: INVITACIONES POR CORREO */}
            <div>
              <label className="block text-xs font-semibold text-slate-300 mb-1.5">
                8. Enviar Invitación con Código QR por Correo (Opcional)
              </label>
              <textarea
                rows={2}
                placeholder="operaciones@garritasalcielo.cl, chofer1@garritasalcielo.cl"
                value={groupForm.invite_emails_raw}
                onChange={(e) => setGroupForm({ ...groupForm, invite_emails_raw: e.target.value })}
                className="w-full bg-slate-950 border border-slate-800 rounded-xl px-3.5 py-2 text-xs text-white font-mono placeholder-slate-600"
              />
              <p className="text-[11px] text-slate-500 mt-1">
                EvoAPI enviará un correo automático a estos destinatarios con el enlace y el QR oficial para que se unan con 1 clic.
              </p>
            </div>

            {/* BOTONES DE ACCIÓN */}
            <div className="flex items-center justify-end gap-3 pt-3 border-t border-slate-800">
              <button
                type="button"
                onClick={onClose}
                className="px-5 py-2.5 rounded-xl bg-slate-800 hover:bg-slate-700 text-slate-300 text-xs font-semibold cursor-pointer transition"
              >
                Cancelar
              </button>
              <button
                type="submit"
                disabled={creatingGroup}
                className="px-6 py-2.5 rounded-xl bg-emerald-500 hover:bg-emerald-400 text-slate-950 font-bold text-xs cursor-pointer disabled:opacity-50 flex items-center gap-2 shadow-lg shadow-emerald-500/20 transition"
              >
                {creatingGroup ? (
                  <>
                    <RefreshCw className="w-4 h-4 animate-spin" />
                    Creando y Configurando en WhatsApp...
                  </>
                ) : (
                  <>
                    <Sparkles className="w-4 h-4" />
                    Crear Grupo en WhatsApp y Confirmar
                  </>
                )}
              </button>
            </div>
          </form>
        )}
      </div>
    </div>
  );
};
