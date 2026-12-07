import React from 'react';
import { Download, Copy, Check, Mail } from 'lucide-react';
import type { BroadcastGroup } from '../../types';

interface InviteQrModalProps {
  group: BroadcastGroup | null;
  copiedKey: string | null;
  emailInput: string;
  setEmailInput: (val: string) => void;
  sendingEmail: boolean;
  onClose: () => void;
  onCopy: (text: string, key: string) => void;
  onSendInviteEmails: () => void;
}

export const InviteQrModal: React.FC<InviteQrModalProps> = ({
  group,
  copiedKey,
  emailInput,
  setEmailInput,
  sendingEmail,
  onClose,
  onCopy,
  onSendInviteEmails,
}) => {
  if (!group) return null;

  return (
    <div className="fixed inset-0 z-50 bg-slate-950/80 backdrop-blur-sm flex items-center justify-center p-4">
      <div className="bg-slate-900 border border-slate-800 rounded-3xl max-w-md w-full p-6 space-y-4 shadow-2xl text-center">
        <div className="flex items-center justify-between">
          <h3 className="text-sm font-bold text-white">{group.subject}</h3>
          <button
            onClick={onClose}
            className="text-slate-400 hover:text-white text-sm cursor-pointer"
          >
            ✕
          </button>
        </div>

        {group.qr_base64 && (
          <div className="bg-white p-4 rounded-2xl inline-block mx-auto shadow-xl">
            <img
              src={group.qr_base64}
              alt="QR Grupo WhatsApp"
              className="w-52 h-52 mx-auto"
            />
          </div>
        )}

        <div className="space-y-1">
          <p className="text-xs text-slate-300 font-medium">
            Escanea con la cámara del celular para unirte al canal
          </p>
          <p className="text-[11px] font-mono text-sky-400 break-all">
            {group.invite_url}
          </p>
        </div>

        <div className="flex items-center justify-center gap-2">
          <a
            href={group.qr_base64}
            download={`QR_${group.group_code}.png`}
            className="text-xs bg-slate-800 hover:bg-slate-700 text-white px-3.5 py-2 rounded-xl border border-slate-700 flex items-center gap-1.5"
          >
            <Download className="w-3.5 h-3.5 text-sky-400" /> Descargar PNG
          </a>
          <button
            type="button"
            onClick={() => onCopy(group.invite_url || '', 'modal_url')}
            className="text-xs bg-slate-800 hover:bg-slate-700 text-white px-3.5 py-2 rounded-xl border border-slate-700 flex items-center gap-1.5 cursor-pointer"
          >
            {copiedKey === 'modal_url' ? (
              <Check className="w-3.5 h-3.5 text-emerald-400" />
            ) : (
              <Copy className="w-3.5 h-3.5" />
            )}
            Copiar Enlace
          </button>
        </div>

        <div className="pt-3 border-t border-slate-800 text-left space-y-2">
          <label className="block text-xs font-semibold text-slate-300 flex items-center gap-1.5">
            <Mail className="w-3.5 h-3.5 text-emerald-400" />
            Enviar Invitación con QR por Correo:
          </label>
          <div className="flex gap-2">
            <input
              type="text"
              placeholder="correo1@empresa.cl, correo2@empresa.cl"
              value={emailInput}
              onChange={(e) => setEmailInput(e.target.value)}
              className="flex-1 bg-slate-950 border border-slate-800 rounded-xl px-3 py-2 text-xs text-white font-mono"
            />
            <button
              type="button"
              onClick={onSendInviteEmails}
              disabled={sendingEmail}
              className="bg-emerald-500 hover:bg-emerald-400 text-slate-950 font-bold text-xs px-3.5 py-2 rounded-xl cursor-pointer disabled:opacity-50"
            >
              {sendingEmail ? '...' : 'Enviar'}
            </button>
          </div>
        </div>
      </div>
    </div>
  );
};
