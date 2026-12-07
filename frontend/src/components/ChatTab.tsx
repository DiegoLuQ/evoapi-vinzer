import { useState, useEffect } from 'react';
import { Send, Phone, UserCheck, CheckCheck, Smartphone, ArrowLeft, SlidersHorizontal, MessageSquare } from 'lucide-react';
import { api } from '../services/api';
import type { ChatMessage, ApiClient } from '../types';

interface ChatTabProps {
  selectedPlatform?: ApiClient | null;
}

export const ChatTab: React.FC<ChatTabProps> = ({ selectedPlatform }) => {
  const [phone, setPhone] = useState('');
  const [messages, setMessages] = useState<ChatMessage[]>([]);
  const [inputText, setInputText] = useState('');
  const [loading, setLoading] = useState(false);
  const [mobileView, setMobileView] = useState<'thread' | 'contact'>('thread');

  const fetchHistory = async () => {
    if (!phone) {
      setMessages([]);
      return;
    }
    const history = await api.getChatHistory(phone);
    setMessages(history);
  };

  useEffect(() => {
    fetchHistory();
  }, [phone]);

  const handleSend = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!inputText.trim() || !phone) return;
    setLoading(true);
    try {
      await api.sendChatMessage(phone, inputText.trim(), {
        from_instance: selectedPlatform?.assigned_channel || undefined,
      });
      setInputText('');
      await fetchHistory();
    } catch (err: any) {
      alert('Error enviando mensaje: ' + err.message);
    } finally {
      setLoading(false);
    }
  };

  return (
    <div className="bg-[#111827] rounded-2xl border border-slate-800 shadow-xl overflow-hidden flex flex-col md:flex-row h-[calc(100vh-14rem)] min-h-[540px] md:h-[650px]">
      {/* Sidebar de contacto (visible en desktop o en móvil cuando mobileView === 'contact') */}
      <div
        className={`${
          mobileView === 'contact' ? 'flex' : 'hidden'
        } md:flex flex-col w-full md:w-80 border-b md:border-b-0 md:border-r border-slate-800 p-4 bg-[#0b1120] space-y-4 flex-1 md:flex-initial`}
      >
        <div className="flex items-center justify-between md:hidden border-b border-slate-800 pb-3">
          <span className="text-xs font-bold text-white flex items-center gap-2">
            <Phone className="w-4 h-4 text-emerald-400" />
            Configurar Contacto
          </span>
          <button
            type="button"
            onClick={() => setMobileView('thread')}
            className="evo-btn-secondary text-xs px-2.5 py-1.5 flex items-center gap-1 cursor-pointer"
          >
            <ArrowLeft className="w-3.5 h-3.5" />
            Volver al chat
          </button>
        </div>

        {selectedPlatform && (
          <div className="bg-[#111827] p-3 rounded-xl border border-slate-800 text-[11px] space-y-1">
            <span className="text-slate-400 font-medium flex items-center gap-1.5">
              <Smartphone className="w-3.5 h-3.5 text-emerald-400" /> Línea Saliente Asignada
            </span>
            <p className="font-mono text-emerald-300 font-bold">
              {selectedPlatform.assigned_number || selectedPlatform.assigned_channel}
            </p>
            <p className="text-[10px] text-slate-500 truncate">
              {selectedPlatform.name}
            </p>
          </div>
        )}

        <h3 className="text-[11px] font-bold text-slate-400 uppercase tracking-wider">Contacto Activo</h3>
        <div>
          <label className="block text-[11px] text-slate-400 mb-1.5">Teléfono Chileno (569XXXXXXXX):</label>
          <div className="flex items-center gap-2 bg-[#111827] border border-slate-800 focus-within:border-emerald-500/60 rounded-xl px-3 py-2 transition">
            <Phone className="w-4 h-4 text-emerald-400 shrink-0" />
            <input
              type="text"
              value={phone}
              onChange={(e) => setPhone(e.target.value.replace(/\D/g, ''))}
              placeholder="56912345678"
              className="bg-transparent text-sm font-mono text-white focus:outline-none w-full"
            />
          </div>
        </div>

        <div className="p-3.5 bg-[#111827] rounded-xl border border-slate-800 text-xs text-slate-400 space-y-2">
          <div className="flex items-center gap-2 text-emerald-400 font-semibold">
            <UserCheck className="w-4 h-4" />
            <span>Opt-In Confirmado</span>
          </div>
          <p className="text-[11px] leading-relaxed">
            Los mensajes enviados desde este simulador aplican delays humanos (1.8s) y respetan las restricciones de WhatsApp.
          </p>
        </div>

        <button
          type="button"
          onClick={() => setMobileView('thread')}
          className="md:hidden evo-btn-primary text-xs py-2.5 w-full flex items-center justify-center gap-1.5 cursor-pointer mt-auto"
        >
          <MessageSquare className="w-4 h-4" />
          Abrir conversación con +{phone || '...'}
        </button>
      </div>

      {/* Área del Chat (visible en desktop o en móvil cuando mobileView === 'thread') */}
      <div
        className={`${
          mobileView === 'thread' ? 'flex' : 'hidden'
        } md:flex flex-1 flex-col justify-between bg-[#090d16] min-h-0`}
      >
        {/* Cabecera del hilo */}
        <div className="px-4 py-3 border-b border-slate-800 bg-[#111827] flex items-center justify-between gap-2">
          <div className="flex items-center gap-2.5 min-w-0">
            <div className="w-8 h-8 rounded-full bg-emerald-500/10 border border-emerald-500/25 flex items-center justify-center text-emerald-400 shrink-0">
              <Phone className="w-4 h-4" />
            </div>
            <div className="min-w-0">
              <p className="text-xs font-bold text-white font-mono truncate">
                {phone ? `+${phone}` : 'Sin número'}
              </p>
              <p className="text-[10px] text-slate-400">
                {messages.length} mensaje(s) en el hilo
              </p>
            </div>
          </div>

          <button
            type="button"
            onClick={() => setMobileView('contact')}
            className="md:hidden evo-btn-secondary text-[11px] px-2.5 py-1.5 flex items-center gap-1.5 cursor-pointer shrink-0"
          >
            <SlidersHorizontal className="w-3.5 h-3.5 text-sky-400" />
            Cambiar número
          </button>
        </div>

        {/* Hilo de mensajes */}
        <div className="flex-1 p-4 overflow-y-auto space-y-3">
          {messages.length === 0 ? (
            <div className="text-center py-20 text-xs text-slate-500">
              No hay mensajes con el número <span className="font-mono text-slate-400">+{phone}</span>. Envía un mensaje para iniciar el hilo.
            </div>
          ) : (
            messages.map((m) => {
              const isOut = m.direction === 'outgoing';
              return (
                <div key={m.id} className={`flex ${isOut ? 'justify-end' : 'justify-start'}`}>
                  <div
                    className={`max-w-[85%] sm:max-w-md rounded-2xl px-4 py-2.5 text-xs shadow-md space-y-1 ${
                      isOut
                        ? 'bg-emerald-600 text-white rounded-br-sm'
                        : 'bg-[#111827] text-slate-200 border border-slate-800 rounded-bl-sm'
                    }`}
                  >
                    <p className="whitespace-pre-wrap leading-relaxed">{m.content_text}</p>
                    <div className="flex items-center justify-end gap-1 text-[10px] opacity-75">
                      <span>{m.created_at ? m.created_at.substring(11, 16) : ''}</span>
                      {isOut && <CheckCheck className="w-3.5 h-3.5 text-sky-200" />}
                    </div>
                  </div>
                </div>
              );
            })
          )}
        </div>

        {/* Formulario de envío */}
        <form onSubmit={handleSend} className="p-3 border-t border-slate-800 bg-[#111827] flex gap-2">
          <input
            type="text"
            value={inputText}
            onChange={(e) => setInputText(e.target.value)}
            placeholder="Escribe un mensaje de prueba..."
            className="flex-1 bg-[#0b1120] border border-slate-800 rounded-xl px-4 py-2.5 text-xs text-white placeholder-slate-500 focus:outline-none focus:border-emerald-500/60"
          />
          <button
            type="submit"
            disabled={loading || !phone || !inputText.trim()}
            className="evo-btn-primary disabled:opacity-50 px-4 py-2.5 text-xs flex items-center gap-1.5 cursor-pointer shrink-0"
          >
            <Send className="w-4 h-4" />
            <span className="hidden sm:inline">Enviar</span>
          </button>
        </form>
      </div>
    </div>
  );
};
