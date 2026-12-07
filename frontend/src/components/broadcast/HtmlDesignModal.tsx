import React from 'react';
import { Layout, RefreshCw, Eye, Check } from 'lucide-react';

interface HtmlDesignModalProps {
  isOpen: boolean;
  onClose: () => void;
  designForm: {
    template_code: string;
    name: string;
    category: string;
    render_mode: string;
    single_box_code: string;
    sample_json: string;
  };
  setDesignForm: React.Dispatch<React.SetStateAction<any>>;
  designSaving: boolean;
  designPreviewLoading: boolean;
  designPreviewResult: any | null;
  onPreview: () => void;
  onSave: (e: React.FormEvent) => void;
}

export const HtmlDesignModal: React.FC<HtmlDesignModalProps> = ({
  isOpen,
  onClose,
  designForm,
  setDesignForm,
  designSaving,
  designPreviewLoading,
  designPreviewResult,
  onPreview,
  onSave,
}) => {
  if (!isOpen) return null;

  return (
    <div className="fixed inset-0 z-50 bg-slate-950/85 backdrop-blur-md flex items-center justify-center p-2 sm:p-4">
      <div className="bg-slate-900 border border-slate-800 rounded-3xl max-w-6xl w-full h-[94vh] flex flex-col shadow-2xl overflow-hidden animate-in fade-in zoom-in-95 duration-150">
        {/* Header del Modal */}
        <div className="px-6 py-4 border-b border-slate-800 bg-slate-950/70 flex items-center justify-between shrink-0">
          <div className="flex items-center gap-3">
            <div className="w-10 h-10 rounded-2xl bg-indigo-500/15 border border-indigo-500/30 flex items-center justify-center text-indigo-400 shrink-0">
              <Layout className="w-5 h-5" />
            </div>
            <div>
              <h3 className="text-base font-bold text-white flex items-center gap-2">
                Caja Única de Diseño • HTML, CSS y Gráficos Dinámicos
              </h3>
              <p className="text-xs text-slate-400 mt-0.5">
                Diseña tus reportes, tarjetas y gráficos SVG en una sola caja de código con previsualización en vivo.
              </p>
            </div>
          </div>
          <button
            onClick={onClose}
            className="w-8 h-8 rounded-xl bg-slate-800 hover:bg-slate-700 text-slate-400 hover:text-white flex items-center justify-center text-sm cursor-pointer transition"
          >
            ✕
          </button>
        </div>

        {/* Selector de Snippets Rápidos */}
        <div className="px-6 py-2.5 bg-slate-950/90 border-b border-slate-800/80 flex flex-wrap items-center justify-between gap-2 shrink-0 text-xs">
          <div className="flex items-center gap-2">
            <span className="text-slate-400 font-semibold">Snippets Rápidos:</span>
            <button
              type="button"
              onClick={() => {
                const barSvgSnippet = `<!-- Gráfico de Barras SVG -->\n<svg viewBox="0 0 400 110" style="width:100%; height:auto; background:#1e293b; border-radius:12px; padding:10px; margin-bottom:12px;">\n  <rect x="20" y="20" width="70" height="70" rx="6" fill="#38bdf8" />\n  <text x="55" y="15" fill="#ffffff" font-size="11" text-anchor="middle">99%</text>\n  <rect x="110" y="35" width="70" height="55" rx="6" fill="#4ade80" />\n  <text x="145" y="30" fill="#ffffff" font-size="11" text-anchor="middle">95%</text>\n  <rect x="200" y="50" width="70" height="40" rx="6" fill="#fbbf24" />\n  <text x="235" y="45" fill="#ffffff" font-size="11" text-anchor="middle">88%</text>\n  <rect x="290" y="65" width="70" height="25" rx="6" fill="#f87171" />\n  <text x="325" y="60" fill="#ffffff" font-size="11" text-anchor="middle">75%</text>\n</svg>`;
                setDesignForm((prev: any) => ({ ...prev, single_box_code: prev.single_box_code + '\n' + barSvgSnippet }));
              }}
              className="px-2.5 py-1 bg-slate-800 hover:bg-slate-700 text-sky-300 rounded-lg border border-slate-700 font-mono text-[11px] cursor-pointer"
            >
              + Gráfico de Barras SVG
            </button>
            <button
              type="button"
              onClick={() => {
                const donutSvgSnippet = `<!-- Gráfico Circular / Dona SVG -->\n<svg viewBox="0 0 160 160" style="width:130px; height:130px; margin:0 auto 12px auto; display:block;">\n  <circle cx="80" cy="80" r="60" fill="none" stroke="#1e293b" stroke-width="20" />\n  <circle cx="80" cy="80" r="60" fill="none" stroke="#34d399" stroke-width="20" stroke-dasharray="377" stroke-dashoffset="60" stroke-linecap="round" />\n  <text x="80" y="86" text-anchor="middle" font-size="18" font-weight="bold" fill="#ffffff">98.5%</text>\n</svg>`;
                setDesignForm((prev: any) => ({ ...prev, single_box_code: prev.single_box_code + '\n' + donutSvgSnippet }));
              }}
              className="px-2.5 py-1 bg-slate-800 hover:bg-slate-700 text-emerald-300 rounded-lg border border-slate-700 font-mono text-[11px] cursor-pointer"
            >
              + Gráfico de Dona SVG
            </button>
          </div>
          <button
            type="button"
            onClick={onPreview}
            disabled={designPreviewLoading}
            className="px-3 py-1 bg-indigo-500/20 hover:bg-indigo-500/30 text-indigo-300 border border-indigo-500/40 rounded-lg font-bold text-xs flex items-center gap-1.5 cursor-pointer"
          >
            {designPreviewLoading ? <RefreshCw className="w-3.5 h-3.5 animate-spin" /> : <Eye className="w-3.5 h-3.5" />}
            Actualizar Vista Previa
          </button>
        </div>

        {/* Cuerpo del Modal */}
        <form onSubmit={onSave} className="flex-1 overflow-y-auto p-6 space-y-4 scrollbar-thin text-left">
          <div className="grid grid-cols-1 lg:grid-cols-2 gap-6 h-full">
            {/* Columna Izquierda: Caja Única de Código */}
            <div className="space-y-3 flex flex-col">
              <div className="grid grid-cols-2 gap-3">
                <div>
                  <label className="block text-xs font-semibold text-slate-300 mb-1">
                    Código de Plantilla (ID Único)
                  </label>
                  <input
                    type="text"
                    required
                    value={designForm.template_code}
                    onChange={(e) => setDesignForm({ ...designForm, template_code: e.target.value })}
                    className="w-full bg-slate-950 border border-slate-800 rounded-xl px-3 py-1.5 text-xs text-white font-mono focus:border-indigo-500"
                  />
                </div>
                <div>
                  <label className="block text-xs font-semibold text-slate-300 mb-1">
                    Nombre de la Plantilla
                  </label>
                  <input
                    type="text"
                    required
                    value={designForm.name}
                    onChange={(e) => setDesignForm({ ...designForm, name: e.target.value })}
                    className="w-full bg-slate-950 border border-slate-800 rounded-xl px-3 py-1.5 text-xs text-white focus:border-indigo-500"
                  />
                </div>
              </div>

              <div className="flex-1 flex flex-col">
                <label className="block text-xs font-semibold text-slate-300 mb-1 flex items-center justify-between">
                  <span>Caja Única de Código (HTML + CSS + SVG)</span>
                  <span className="text-[10px] text-slate-500 font-mono">Render dinámico con Jinja2</span>
                </label>
                <textarea
                  rows={14}
                  value={designForm.single_box_code}
                  onChange={(e) => setDesignForm({ ...designForm, single_box_code: e.target.value })}
                  className="w-full flex-1 bg-slate-950 border border-slate-800 rounded-xl p-3 text-xs text-sky-200 font-mono focus:outline-none focus:border-indigo-500 scrollbar-thin resize-y"
                />
              </div>

              <div>
                <label className="block text-xs font-semibold text-slate-300 mb-1">
                  Datos de Muestra (JSON con Columnas y Valores)
                </label>
                <textarea
                  rows={5}
                  value={designForm.sample_json}
                  onChange={(e) => setDesignForm({ ...designForm, sample_json: e.target.value })}
                  className="w-full bg-slate-950 border border-slate-800 rounded-xl p-2.5 text-xs text-emerald-300 font-mono focus:outline-none focus:border-indigo-500"
                />
              </div>
            </div>

            {/* Columna Derecha: Vista Previa en Vivo */}
            <div className="space-y-3 flex flex-col">
              <div className="flex items-center justify-between">
                <h4 className="text-xs font-bold text-white uppercase tracking-wider flex items-center gap-2">
                  <Eye className="w-4 h-4 text-indigo-400" /> Previsualización en Tiempo Real
                </h4>
                <span className="text-[10px] text-slate-400 font-mono">
                  Render directo desde HTML/CSS
                </span>
              </div>

              <div className="flex-1 bg-slate-950 border border-slate-800 rounded-2xl p-4 overflow-y-auto max-h-[500px] scrollbar-thin flex flex-col justify-center items-center">
                {designPreviewResult?.image_base64 ? (
                  <div className="space-y-3 w-full">
                    <img
                      src={designPreviewResult.image_base64}
                      alt="Previsualización Renderizada"
                      className="w-full rounded-xl border border-slate-800 shadow-xl"
                    />
                    {designPreviewResult.rendered_text && (
                      <div className="bg-slate-900 border border-slate-800 rounded-xl p-3 text-xs text-slate-300 whitespace-pre-wrap">
                        {designPreviewResult.rendered_text}
                      </div>
                    )}
                  </div>
                ) : (
                  <div
                    className="w-full rounded-xl p-2"
                    dangerouslySetInnerHTML={{ __html: designForm.single_box_code }}
                  />
                )}
              </div>
            </div>
          </div>

          {/* Botón de Guardado */}
          <div className="pt-4 border-t border-slate-800 flex items-center justify-between">
            <button
              type="button"
              onClick={onClose}
              className="px-4 py-2 bg-slate-800 hover:bg-slate-700 text-slate-300 rounded-xl text-xs font-semibold cursor-pointer transition"
            >
              Cancelar
            </button>
            <button
              type="submit"
              disabled={designSaving}
              className="px-6 py-2.5 bg-gradient-to-r from-indigo-500 to-purple-600 hover:from-indigo-600 hover:to-purple-700 text-white font-bold rounded-xl text-xs flex items-center gap-2 cursor-pointer transition shadow-lg shadow-indigo-500/20 disabled:opacity-50"
            >
              {designSaving ? (
                <>
                  <RefreshCw className="w-4 h-4 animate-spin text-white" />
                  Guardando Plantilla...
                </>
              ) : (
                <>
                  <Check className="w-4 h-4 text-white" />
                  Guardar Plantilla en Catálogo
                </>
              )}
            </button>
          </div>
        </form>
      </div>
    </div>
  );
};
