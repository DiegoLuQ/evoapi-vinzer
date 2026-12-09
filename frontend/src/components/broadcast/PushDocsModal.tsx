import React, { useState, useMemo, useEffect } from 'react';
import { Code, Globe, Check, Layers, Terminal, Copy, FileText, Zap, RefreshCw, Play, CheckCircle2, Bot, Download, Key, Wand2, Sparkles } from 'lucide-react';
import type { BroadcastGroup, ApiClient } from '../../types';
import { api } from '../../services/api';

interface PushDocsModalProps {
  selectedApiGroup: BroadcastGroup | null;
  onClose: () => void;
  copiedKey: string | null;
  copyToClipboard: (text: string, key: string) => void;
}

export const PushDocsModal: React.FC<PushDocsModalProps> = ({
  selectedApiGroup,
  onClose,
  copiedKey,
  copyToClipboard,
}) => {
  const [apiLangTab, setApiLangTab] = useState<'curl' | 'python' | 'node' | 'php'>('curl');
  const [apiModeTab, setApiModeTab] = useState<'json' | 'html'>('json');
  const [apiTestLoading, setApiTestLoading] = useState(false);
  const [apiTestResult, setApiTestResult] = useState<any | null>(null);
  const [clients, setClients] = useState<ApiClient[]>([]);
  const [includeRealKey, setIncludeRealKey] = useState(true);
  const [aiRequirement, setAiRequirement] = useState('');
  const [aiSpecLoading, setAiSpecLoading] = useState(false);
  const [aiSpecError, setAiSpecError] = useState<string | null>(null);
  const [aiSpecResult, setAiSpecResult] = useState<any | null>(null);

  useEffect(() => {
    if (!selectedApiGroup) return;
    api.getClients()
      .then((list) => setClients(Array.isArray(list) ? list : []))
      .catch(() => setClients([]));
  }, [selectedApiGroup]);

  const linkedClient = useMemo(() => {
    if (!selectedApiGroup?.client_code || selectedApiGroup.client_code === 'global') return null;
    return (
      clients.find(
        (c) =>
          c.client_code === selectedApiGroup.client_code ||
          c.name === selectedApiGroup.client_code
      ) || null
    );
  }, [clients, selectedApiGroup]);

  const resolvedApiKey =
    includeRealKey && linkedClient?.api_key
      ? linkedClient.api_key
      : 'TU_API_KEY_DE_CLIENTE';

  const gatewayOrigin = typeof window !== 'undefined'
    ? window.location.origin
    : 'https://gateway-evoapi.vinzer.cl';
  const publishUrl = `${gatewayOrigin}/v1/broadcast/publish`;

  const agentMarkdown = useMemo(() => {
    if (!selectedApiGroup) return '';
    const clientLabel = selectedApiGroup.client_code && selectedApiGroup.client_code !== 'global'
      ? selectedApiGroup.client_code
      : 'tu plataforma (colegio, clínica, ISP o empresa)';

    return `# Integración EvoAPI Broadcast (PUSH a WhatsApp)

Usa esta especificación para integrar el envío automático de reportes e infografías hacia el grupo de WhatsApp **"${selectedApiGroup.subject}"** desde **${clientLabel}**.

## 1. Credenciales y Variables de Entorno (\`.env\`)
\`\`\`env
EVOAPI_URL=${gatewayOrigin}
EVOAPI_PUBLISH_URL=${publishUrl}
EVOAPI_API_KEY=${resolvedApiKey}
EVOAPI_GROUP_CODE=${selectedApiGroup.group_code}
\`\`\`

## 2. Endpoint y Autenticación
- **Método:** \`POST\`
- **URL:** \`${publishUrl}\`
- **Headers obligatorios:**
  - \`Content-Type: application/json\`
  - \`x-api-key: ${resolvedApiKey}\` *(leer desde \`EVOAPI_API_KEY\`, nunca hardcodear en frontend)*

## 2. Datos del Canal Destino
- **Grupo WhatsApp:** ${selectedApiGroup.subject}
- **\`group_code\`:** \`${selectedApiGroup.group_code}\`
- **JID:** \`${selectedApiGroup.group_jid}\`
- **Modos de envío (\`send_mode\`):**
  - \`"both"\` *(recomendado)*: Genera imagen PNG corporativa + caption de texto.
  - \`"image"\`: Solo imagen PNG.
  - \`"text"\`: Solo mensaje de texto.

## 3. Ejemplo de Payload (Métricas Simples)
\`\`\`json
{
  "group_code": "${selectedApiGroup.group_code}",
  "send_mode": "both",
  "json_payload": {
    "title": "Reporte Operacional ${selectedApiGroup.client_code || 'Diario'}",
    "subtitle": "${selectedApiGroup.subject}",
    "Fecha": "2026-12-09",
    "Indicador 1": "99.4%",
    "Indicador 2": "98.2%",
    "Registros": "1.420",
    "Alertas": "0",
    "Estado General": "Normal"
  }
}
\`\`\`

## 4. Bloques Visuales Avanzados (Opcional)
Además de pares clave-valor, \`json_payload\` soporta bloques gráficos en PNG:
- \`kpis\`: \`[{ "label": "Asistencia", "value": "94%", "color": "emerald" }]\`
- \`bar\`: \`{ "title": "Por Sede / Área", "items": [{ "label": "Sede A", "value": 92 }] }\`
- \`donut\`: \`{ "title": "Distribución", "items": [{ "label": "OK", "value": 85 }, { "label": "Pendiente", "value": 15 }] }\`
- \`comparison\`: \`{ "title": "Comparativa", "items": [{ "label": "Hoy", "current": 94, "previous": 89 }] }\`
- \`rows\`: \`[{ "label": "Detalle", "value": "Valor" }]\`

También puedes enviar HTML propio usando \`"send_mode": "image"\` y el campo \`"custom_html": "<div>...</div>"\` en lugar de \`json_payload\`.

## 5. Ejemplo cURL
\`\`\`bash
curl -X POST "${publishUrl}" \\
  -H "Content-Type: application/json" \\
  -H "x-api-key: ${resolvedApiKey}" \\
  -d '{
    "group_code": "${selectedApiGroup.group_code}",
    "send_mode": "both",
    "json_payload": {
      "title": "Reporte ${selectedApiGroup.subject}",
      "Fecha": "2026-12-09",
      "Cumplimiento": "99.4%",
      "Estado": "Operativo"
    }
  }'
\`\`\`

## 6. Reglas de Implementación para el Agente
1. Guarda la URL base (\`${gatewayOrigin}\`) y la \`x-api-key\` en variables de entorno del backend (\`.env\`).
2. Realiza la petición desde el servidor (backend/cron/webhook), con timeout recomendado de \`15s\`.
3. Verifica \`response.status === 200\` y \`result.dispatch?.status\` para registrar trazabilidad del envío.
`;
  }, [selectedApiGroup, publishUrl, resolvedApiKey]);

  if (!selectedApiGroup) return null;

  const getCodeSnippet = () => {
    const code = selectedApiGroup.group_code;
    const subj = selectedApiGroup.subject;
    const client = selectedApiGroup.client_code || 'ISP';

    if (apiLangTab === 'curl') {
      return apiModeTab === 'json'
        ? `curl -X POST "${publishUrl}" \\
  -H "Content-Type: application/json" \\
  -H "x-api-key: ${resolvedApiKey}" \\
  -d '{
    "group_code": "${code}",
    "send_mode": "both",
    "json_payload": {
      "title": "Reporte Operacional ${client}",
      "subtitle": "${subj}",
      "Fecha": "28/11/2026",
      "Disponibilidad Red": "99.4%",
      "SLA Cumplido": "98.2%",
      "Clientes Conectados": "1.420",
      "Incidentes Abiertos": "0",
      "Estado General": "Normal"
    }
  }'`
        : `curl -X POST "${publishUrl}" \\
  -H "Content-Type: application/json" \\
  -H "x-api-key: ${resolvedApiKey}" \\
  -d '{
    "group_code": "${code}",
    "send_mode": "image",
    "custom_html": "<div style=\\"font-family:sans-serif; background:#0f172a; color:#fff; padding:28px; border-radius:18px; border:1px solid #1e293b;\\"><h2 style=\\"margin:0;color:#38bdf8;\\">ALERTA OPERACIONAL</h2><p style=\\"color:#94a3b8;\\">Canal Oficial: ${subj}</p><div style=\\"background:#0284c7;color:#fff;padding:12px;border-radius:10px;font-weight:bold;margin-top:14px;\\">✔ Servicio 100% Operativo</div></div>"
  }'`;
    }

    if (apiLangTab === 'python') {
      return apiModeTab === 'json'
        ? `import requests

url = "${publishUrl}"
headers = {
    "Content-Type": "application/json",
    "x-api-key": "${resolvedApiKey}"
}

payload = {
    "group_code": "${code}",
    "send_mode": "both",  # Opciones: 'both' (imagen + texto), 'image' o 'text'
    "json_payload": {
        "title": "Reporte Operacional ${client}",
        "subtitle": "${subj}",
        "Fecha": "28/11/2026",
        "Disponibilidad Red": "99.4%",
        "SLA Cumplido": "98.2%",
        "Clientes Conectados": "1.420",
        "Incidentes Abiertos": "0",
        "Estado General": "Normal"
    }
}

response = requests.post(url, json=payload, headers=headers, timeout=15)
result = response.json()

print("Estado WhatsApp:", result.get("dispatch", {}).get("status"))
print("Tiempo de render:", result.get("render_time_ms"), "ms")
print("ID Mensaje:", result.get("dispatch", {}).get("provider_message_id"))`
        : `import requests

url = "${publishUrl}"
headers = {
    "Content-Type": "application/json",
    "x-api-key": "${resolvedApiKey}"
}

html_design = """
<div style="font-family:sans-serif; background:#0f172a; color:#fff; padding:28px; border-radius:18px; border:1px solid #1e293b;">
    <h2 style="margin:0;color:#38bdf8;">ALERTA OPERACIONAL</h2>
    <p style="color:#94a3b8;">Canal Oficial: ${subj}</p>
    <div style="background:#0284c7;color:#fff;padding:12px;border-radius:10px;font-weight:bold;margin-top:14px;">
        ✔ Servicio 100% Operativo
    </div>
</div>
"""

payload = {
    "group_code": "${code}",
    "send_mode": "image",
    "custom_html": html_design
}

response = requests.post(url, json=payload, headers=headers, timeout=15)
print(response.json())`;
    }

    if (apiLangTab === 'node') {
      return apiModeTab === 'json'
        ? `// Usando fetch nativo (Node 18+) o Axios
async function publicarReporteWhatsApp() {
  const url = '${publishUrl}';

  const payload = {
    group_code: '${code}',
    send_mode: 'both',
    json_payload: {
      title: 'Reporte Operacional ${client}',
      subtitle: '${subj}',
      Fecha: '28/11/2026',
      'Disponibilidad Red': '99.4%',
      'SLA Cumplido': '98.2%',
      'Clientes Conectados': '1.420',
      'Incidentes Abiertos': '0',
      'Estado General': 'Normal'
    }
  };

  const response = await fetch(url, {
    method: 'POST',
    headers: {
      'Content-Type': 'application/json',
      'x-api-key': '${resolvedApiKey}'
    },
    body: JSON.stringify(payload)
  });

  const data = await response.json();
  console.log('Respuesta de EvoAPI Gateway:', data);
}

publicarReporteWhatsApp();`
        : `async function publicarReporteHtmlWhatsApp() {
  const url = '${publishUrl}';

  const payload = {
    group_code: '${code}',
    send_mode: 'image',
    custom_html: \`<div style="font-family:sans-serif; background:#0f172a; color:#fff; padding:28px; border-radius:18px;">
      <h2 style="color:#38bdf8;">ALERTA OPERACIONAL</h2>
      <p>Servicio Operando con Normalidad</p>
    </div>\`
  };

  const response = await fetch(url, {
    method: 'POST',
    headers: {
      'Content-Type': 'application/json',
      'x-api-key': '${resolvedApiKey}'
    },
    body: JSON.stringify(payload)
  });

  console.log(await response.json());
}

publicarReporteHtmlWhatsApp();`;
    }

    return apiModeTab === 'json'
      ? `<?php
$url = "${publishUrl}";

$payload = [
    "group_code" => "${code}",
    "send_mode" => "both",
    "json_payload" => [
        "title" => "Reporte Operacional ${client}",
        "subtitle" => "${subj}",
        "Fecha" => "28/11/2026",
        "Disponibilidad Red" => "99.4%",
        "SLA Cumplido" => "98.2%",
        "Clientes Conectados" => "1.420",
        "Incidentes Abiertos" => "0",
        "Estado General" => "Normal"
    ]
];

$ch = curl_init($url);
curl_setopt($ch, CURLOPT_RETURNTRANSFER, true);
curl_setopt($ch, CURLOPT_POST, true);
curl_setopt($ch, CURLOPT_POSTFIELDS, json_encode($payload));
curl_setopt($ch, CURLOPT_HTTPHEADER, [
    'Content-Type: application/json',
    'x-api-key: ${resolvedApiKey}'
]);

$response = curl_exec($ch);
curl_close($ch);

echo "Respuesta de WhatsApp Gateway: " . $response;
?>`
      : `<?php
$url = "${publishUrl}";

$html = '<div style="font-family:sans-serif; background:#0f172a; color:#fff; padding:28px; border-radius:18px;"><h2>ALERTA OPERACIONAL</h2><p>Servicio Operando con Normalidad</p></div>';

$payload = [
    "group_code" => "${code}",
    "send_mode" => "image",
    "custom_html" => $html
];

$ch = curl_init($url);
curl_setopt($ch, CURLOPT_RETURNTRANSFER, true);
curl_setopt($ch, CURLOPT_POST, true);
curl_setopt($ch, CURLOPT_POSTFIELDS, json_encode($payload));
curl_setopt($ch, CURLOPT_HTTPHEADER, [
    'Content-Type: application/json',
    'x-api-key: ${resolvedApiKey}'
]);

$response = curl_exec($ch);
curl_close($ch);
echo $response;
?>`;
  };

  const handleDownloadAgentMarkdown = () => {
    const contentToDownload = aiSpecResult?.markdown || agentMarkdown;
    const blob = new Blob([contentToDownload], { type: 'text/markdown;charset=utf-8' });
    const url = URL.createObjectURL(blob);
    const a = document.createElement('a');
    a.href = url;
    a.download = `integracion-evoapi-${selectedApiGroup.group_code}.md`;
    document.body.appendChild(a);
    a.click();
    document.body.removeChild(a);
    URL.revokeObjectURL(url);
  };

  const handleGenerateAiPushSpec = async () => {
    if (!aiRequirement.trim()) return;
    setAiSpecLoading(true);
    setAiSpecError(null);
    try {
      const res = await api.generatePushAgentSpec({
        requirement: aiRequirement.trim(),
        group_code: selectedApiGroup.group_code,
        group_subject: selectedApiGroup.subject,
        publish_url: publishUrl,
        api_key: resolvedApiKey,
        client_name: linkedClient?.name || selectedApiGroup.client_code || '',
      });
      setAiSpecResult(res);
    } catch (err: any) {
      setAiSpecError(err?.message || 'Error generando instrucción con IA');
    } finally {
      setAiSpecLoading(false);
    }
  };

  const handleRunModalApiTest = async () => {
    setApiTestLoading(true);
    setApiTestResult(null);
    try {
      const payload: any = {
        group_code: selectedApiGroup.group_code,
        send_mode: 'both',
      };
      if (apiModeTab === 'json') {
        payload.json_payload = {
          title: `Reporte Operacional ${selectedApiGroup.client_code || 'General'}`,
          subtitle: selectedApiGroup.subject,
          Fecha: new Date().toLocaleDateString('es-CL'),
          'Disponibilidad Red': '99.8%',
          'SLA Cumplido': '99.1%',
          'Clientes Conectados': '1.450',
          'Incidentes Abiertos': '0',
          'Estado General': '✔ Todo Operativo',
        };
      } else {
        payload.custom_html = `
          <div style="font-family: sans-serif; background: #0f172a; color: #fff; padding: 28px; border-radius: 18px; border: 1px solid #1e293b;">
            <h2 style="margin: 0; color: #38bdf8;">ALERTA DE PRUEBA EN VIVO</h2>
            <p style="color: #94a3b8;">Canal Oficial: ${selectedApiGroup.subject}</p>
            <div style="background: #059669; color: #fff; padding: 12px; border-radius: 10px; font-weight: bold; margin-top: 14px;">
              ✔ Prueba Exitosa desde Consola de Integración EvoAPI
            </div>
          </div>
        `;
      }
      const res = await api.publishBroadcastReport(payload);
      setApiTestResult(res);
    } catch (err: any) {
      setApiTestResult({
        success: false,
        error: err.response?.data?.detail || err.message || 'Error en prueba',
      });
    } finally {
      setApiTestLoading(false);
    }
  };

  return (
    <div className="fixed inset-0 z-50 bg-slate-950/85 backdrop-blur-md flex items-center justify-center p-2 sm:p-4">
      <div className="bg-slate-900 border border-slate-800 rounded-3xl max-w-6xl w-full h-[94vh] flex flex-col shadow-2xl overflow-hidden animate-in fade-in zoom-in-95 duration-150">
        {/* Header del Modal */}
        <div className="px-6 py-4 border-b border-slate-800 bg-slate-950/70 flex items-center justify-between shrink-0">
          <div className="flex items-center gap-3">
            <div className="w-10 h-10 rounded-2xl bg-purple-500/15 border border-purple-500/30 flex items-center justify-center text-purple-400 shrink-0">
              <Code className="w-5 h-5" />
            </div>
            <div>
              <h3 className="text-base font-bold text-white flex items-center gap-2">
                Consola de Integración PUSH (Envío desde Plataforma Externa)
              </h3>
              <p className="text-xs text-slate-400 mt-0.5">
                Envía reportes, imágenes generadas en tiempo real y alertas desde tu ISP, CRM o plataforma hacia este grupo de WhatsApp.
              </p>
            </div>
          </div>
          <button
            onClick={() => {
              setApiTestResult(null);
              onClose();
            }}
            className="w-8 h-8 rounded-xl bg-slate-800 hover:bg-slate-700 text-slate-400 hover:text-white flex items-center justify-center text-sm cursor-pointer transition"
          >
            ✕
          </button>
        </div>

        {/* Barra de Metadatos y Contexto del Grupo */}
        <div className="px-6 py-2.5 bg-slate-950/90 border-b border-slate-800/80 flex flex-wrap items-center justify-between gap-2 shrink-0 text-xs">
          <div className="flex flex-wrap items-center gap-2 font-mono text-[11px]">
            <span className="bg-purple-500/15 text-purple-300 border border-purple-500/30 px-2.5 py-1 rounded-lg font-bold flex items-center gap-1.5">
              <Globe className="w-3.5 h-3.5 text-purple-400" /> POST /v1/broadcast/publish
            </span>
            <span className="bg-slate-900 text-slate-300 border border-slate-800 px-2.5 py-1 rounded-lg">
              Grupo: <strong className="text-white">{selectedApiGroup.subject}</strong>
            </span>
            <span className="bg-sky-500/10 text-sky-300 border border-sky-500/20 px-2.5 py-1 rounded-lg">
              group_code: <strong className="text-sky-200">{selectedApiGroup.group_code}</strong>
            </span>
            {selectedApiGroup.client_code && selectedApiGroup.client_code !== 'global' && (
              <span className="bg-amber-500/10 text-amber-300 border border-amber-500/20 px-2.5 py-1 rounded-lg">
                ISP: {selectedApiGroup.client_code}
              </span>
            )}
            <span className="bg-emerald-500/10 text-emerald-300 border border-emerald-500/20 px-2.5 py-1 rounded-lg flex items-center gap-1">
              <Check className="w-3 h-3 text-emerald-400" /> JID: {selectedApiGroup.group_jid}
            </span>
          </div>
          <div className="flex items-center gap-2 flex-wrap">
            {linkedClient?.api_key && (
              <label
                className="flex items-center gap-1.5 text-[11px] text-slate-300 bg-slate-900 border border-slate-800 px-2.5 py-1.5 rounded-xl cursor-pointer select-none"
                title="Inyecta la API Key real de la plataforma desde la Base de Datos en tu sesión actual"
              >
                <input
                  type="checkbox"
                  checked={includeRealKey}
                  onChange={(e) => setIncludeRealKey(e.target.checked)}
                  className="accent-emerald-500 rounded cursor-pointer"
                />
                <Key className="w-3 h-3 text-emerald-400" />
                <span>Incluir API Key de BD</span>
              </label>
            )}
            <button
              type="button"
              onClick={() => copyToClipboard(agentMarkdown, 'agent_md_copy')}
              className="px-3 py-1.5 rounded-xl bg-emerald-500/15 hover:bg-emerald-500/25 text-emerald-300 border border-emerald-500/40 text-[11px] font-semibold flex items-center gap-1.5 cursor-pointer transition"
              title="Copia un Markdown listo para pegarle al agente IA de un colegio, clínica, ISP o ERP"
            >
              {copiedKey === 'agent_md_copy' ? (
                <>
                  <Check className="w-3.5 h-3.5 text-emerald-400" />
                  <span>¡Markdown Copiado!</span>
                </>
              ) : (
                <>
                  <Bot className="w-3.5 h-3.5 text-emerald-400" />
                  <span>Copiar Markdown para Agente IA</span>
                </>
              )}
            </button>
            <button
              type="button"
              onClick={handleDownloadAgentMarkdown}
              className="px-2.5 py-1.5 rounded-xl bg-slate-900 hover:bg-slate-800 text-sky-300 border border-slate-700 text-[11px] font-semibold flex items-center gap-1.5 cursor-pointer transition"
              title="Descargar archivo .md de integración"
            >
              <Download className="w-3.5 h-3.5" />
              <span>.md</span>
            </button>
            <span className="text-[11px] font-mono text-slate-400 bg-slate-900 border border-slate-800 px-2.5 py-1 rounded-lg">
              {selectedApiGroup.announce_only ? '🔒 Modo Anuncio (Solo Bot escribe)' : '💬 Comentarios Abiertos'}
            </span>
          </div>
        </div>

        {/* Cuerpo Scrollable Principal del Modal */}
        <div className="flex-1 overflow-y-auto p-6 space-y-6 scrollbar-thin text-left">
          {/* Asistente IA: Diseñar Instrucción a Medida para Agente Externo */}
          <div className="bg-[#0b1120] border border-emerald-500/30 rounded-2xl p-4 sm:p-5 space-y-3">
            <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-2">
              <div>
                <h4 className="text-xs font-bold text-white uppercase tracking-wider flex items-center gap-2">
                  <Sparkles className="w-4 h-4 text-emerald-400" />
                  Diseñar Instrucción a Medida con IA (para el Agente de la Plataforma)
                </h4>
                <p className="text-xs text-slate-400 mt-0.5">
                  Describe en español qué métricas, comparativas o gráficos necesitas recibir. EvoAPI diseñará el JSON exacto, su vista previa PNG y el Markdown listo para enviar al agente del colegio, clínica o empresa.
                </p>
              </div>
            </div>

            <div className="flex flex-col sm:flex-row gap-2.5">
              <textarea
                rows={2}
                value={aiRequirement}
                onChange={(e) => setAiRequirement(e.target.value)}
                placeholder="Ej: Necesito la asistencia global del Colegio A y del Colegio B, una comparativa entre ambas, y la asistencia por nivel (pre-básica, básica y media) del día de hoy."
                className="flex-1 bg-slate-950 border border-slate-800 focus:border-emerald-500/60 rounded-xl p-3 text-xs text-white placeholder-slate-500 focus:outline-none resize-y"
              />
              <button
                type="button"
                onClick={handleGenerateAiPushSpec}
                disabled={aiSpecLoading || !aiRequirement.trim()}
                className="px-4 py-2.5 rounded-xl bg-emerald-500 hover:bg-emerald-400 text-slate-950 font-bold text-xs flex items-center justify-center gap-2 transition cursor-pointer disabled:opacity-50 shrink-0 self-start sm:self-stretch"
              >
                {aiSpecLoading ? (
                  <>
                    <RefreshCw className="w-4 h-4 animate-spin" />
                    <span>Diseñando...</span>
                  </>
                ) : (
                  <>
                    <Wand2 className="w-4 h-4" />
                    <span>Generar Instrucción IA</span>
                  </>
                )}
              </button>
            </div>

            {aiSpecError && (
              <div className="p-3 rounded-xl bg-rose-500/10 border border-rose-500/30 text-rose-300 text-xs">
                {aiSpecError}
              </div>
            )}

            {aiSpecResult && (
              <div className="grid grid-cols-1 lg:grid-cols-12 gap-4 pt-2 border-t border-slate-800/80">
                <div className="lg:col-span-5 space-y-2">
                  <div className="flex items-center justify-between text-[11px] text-slate-400">
                    <span>Vista previa estimada ({aiSpecResult.ai_model})</span>
                    <span className="font-mono text-emerald-400">{aiSpecResult.render_time_ms} ms</span>
                  </div>
                  {aiSpecResult.image_base64 && (
                    <img
                      src={aiSpecResult.image_base64}
                      alt="Vista previa reporte IA"
                      className="w-full rounded-xl border border-slate-800 shadow-lg"
                    />
                  )}
                </div>

                <div className="lg:col-span-7 flex flex-col space-y-2">
                  <div className="flex items-center justify-between gap-2 flex-wrap">
                    <span className="text-[11px] font-semibold text-emerald-300">
                      Instrucción Markdown lista para enviar al agente externo:
                    </span>
                    <div className="flex items-center gap-2">
                      <button
                        type="button"
                        onClick={() => copyToClipboard(aiSpecResult.markdown, 'ai_spec_md_copy')}
                        className="px-3 py-1 rounded-lg bg-emerald-500/15 hover:bg-emerald-500/25 text-emerald-300 border border-emerald-500/40 text-[11px] font-semibold flex items-center gap-1.5 cursor-pointer transition"
                      >
                        {copiedKey === 'ai_spec_md_copy' ? (
                          <>
                            <Check className="w-3.5 h-3.5 text-emerald-400" /> Copiado!
                          </>
                        ) : (
                          <>
                            <Copy className="w-3.5 h-3.5" /> Copiar Instrucción
                          </>
                        )}
                      </button>
                      <button
                        type="button"
                        onClick={handleDownloadAgentMarkdown}
                        className="px-2.5 py-1 rounded-lg bg-slate-900 hover:bg-slate-800 text-sky-300 border border-slate-700 text-[11px] font-semibold flex items-center gap-1 cursor-pointer transition"
                      >
                        <Download className="w-3 h-3" /> .md
                      </button>
                    </div>
                  </div>
                  <pre className="flex-1 max-h-80 overflow-y-auto bg-slate-950 border border-slate-800 rounded-xl p-3 text-[11px] font-mono text-slate-200 whitespace-pre-wrap leading-relaxed">
                    {aiSpecResult.markdown}
                  </pre>
                </div>
              </div>
            )}
          </div>

          {/* Selector de Modo de Envío (JSON vs HTML) */}
          <div className="bg-slate-950/60 border border-slate-800 rounded-2xl p-4 space-y-3">
            <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-2">
              <div>
                <h4 className="text-xs font-bold text-white uppercase tracking-wider flex items-center gap-2">
                  <Layers className="w-4 h-4 text-sky-400" /> 1. Elige el Formato de Envío desde tu Servidor
                </h4>
                <p className="text-xs text-slate-400 mt-0.5">
                  El Gateway recibe tu solicitud HTTP, renderiza la imagen PNG ultranítida (en ~90ms) y la despacha al grupo.
                </p>
              </div>
              <div className="flex items-center gap-1.5 bg-slate-900 p-1 rounded-xl border border-slate-800 self-start sm:self-auto">
                <button
                  type="button"
                  onClick={() => setApiModeTab('json')}
                  className={`px-3 py-1.5 rounded-lg text-xs font-bold cursor-pointer transition ${
                    apiModeTab === 'json'
                      ? 'bg-sky-500 text-slate-950 shadow-md shadow-sky-500/20'
                      : 'text-slate-400 hover:text-white'
                  }`}
                >
                  📊 JSON con Métricas (Recomendado)
                </button>
                <button
                  type="button"
                  onClick={() => setApiModeTab('html')}
                  className={`px-3 py-1.5 rounded-lg text-xs font-bold cursor-pointer transition ${
                    apiModeTab === 'html'
                      ? 'bg-amber-500 text-slate-950 shadow-md shadow-amber-500/20'
                      : 'text-slate-400 hover:text-white'
                  }`}
                >
                  🎨 Plantilla HTML Propia
                </button>
              </div>
            </div>

            <div className="text-xs text-slate-300 bg-slate-900/60 border border-slate-800/80 rounded-xl p-3">
              {apiModeTab === 'json' ? (
                <span>
                  💡 <strong>Modo JSON:</strong> Tu plataforma externa solo envía un diccionario de claves y valores (ej. <code>Asistencia Macaya: 92%</code>, <code>SLA: 98%</code>). El motor de EvoAPI genera automáticamente la tarjeta gráfica corporativa en PNG de alta resolución con degradados modernos y publica el texto estructurado en WhatsApp.
                </span>
              ) : (
                <span>
                  🎨 <strong>Modo HTML:</strong> Tu plataforma externa envía una cadena de HTML con tus propios estilos CSS. El motor de EvoAPI la convierte a PNG ultranítido en 100ms y la envía al grupo oficial.
                </span>
              )}
            </div>
          </div>

          {/* Selector de Lenguaje & Código de Integración */}
          <div className="space-y-3">
            <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-2">
              <h4 className="text-xs font-bold text-white uppercase tracking-wider flex items-center gap-2">
                <Terminal className="w-4 h-4 text-emerald-400" /> 2. Código de Integración Copiar &amp; Pegar
              </h4>
              {/* Pestañas de Lenguaje */}
              <div className="flex items-center gap-1 bg-slate-950 p-1 rounded-xl border border-slate-800 font-mono text-xs">
                {(['curl', 'python', 'node', 'php'] as const).map((lang) => (
                  <button
                    key={lang}
                    type="button"
                    onClick={() => setApiLangTab(lang)}
                    className={`px-3 py-1 rounded-lg font-semibold uppercase cursor-pointer transition ${
                      apiLangTab === lang
                        ? 'bg-purple-500/20 text-purple-300 border border-purple-500/40'
                        : 'text-slate-400 hover:text-white border border-transparent'
                    }`}
                  >
                    {lang === 'node' ? 'Node.js' : lang}
                  </button>
                ))}
              </div>
            </div>

            {/* Bloque de Código con Botón Copiar */}
            <div className="relative group">
              <pre className="bg-slate-950 p-4 rounded-2xl border border-slate-800/90 font-mono text-xs text-slate-200 overflow-x-auto leading-relaxed shadow-inner">
                {getCodeSnippet()}
              </pre>

              {/* Botón Flotante para Copiar */}
              <button
                onClick={() => copyToClipboard(getCodeSnippet(), 'api_code_copy')}
                className="absolute top-3 right-3 px-3 py-1.5 rounded-xl bg-slate-800 hover:bg-slate-700 text-slate-300 hover:text-white text-xs font-semibold flex items-center gap-1.5 cursor-pointer border border-slate-700 shadow-md transition"
              >
                {copiedKey === 'api_code_copy' ? (
                  <>
                    <Check className="w-3.5 h-3.5 text-emerald-400" /> Copiado!
                  </>
                ) : (
                  <>
                    <Copy className="w-3.5 h-3.5" /> Copiar Código
                  </>
                )}
              </button>
            </div>
          </div>

          {/* Diccionario de Parámetros del Request */}
          <div className="space-y-3">
            <h4 className="text-xs font-bold text-white uppercase tracking-wider flex items-center gap-2">
              <FileText className="w-4 h-4 text-purple-400" /> 3. Parámetros Aceptados en el Payload JSON
            </h4>
            <div className="border border-slate-800 rounded-2xl overflow-hidden bg-slate-950/60">
              <table className="w-full text-xs text-left">
                <thead className="bg-slate-950 text-slate-400 uppercase font-mono text-[10px] border-b border-slate-800">
                  <tr>
                    <th className="py-2.5 px-4 font-semibold">Campo</th>
                    <th className="py-2.5 px-4 font-semibold">Tipo</th>
                    <th className="py-2.5 px-4 font-semibold">Requerido</th>
                    <th className="py-2.5 px-4 font-semibold">Descripción</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-slate-800/80 text-slate-300 font-mono text-[11px]">
                  <tr>
                    <td className="py-2.5 px-4 text-sky-400 font-bold">group_code</td>
                    <td className="py-2.5 px-4 text-slate-400">string</td>
                    <td className="py-2.5 px-4 text-rose-400 font-bold">Sí</td>
                    <td className="py-2.5 px-4 text-slate-300 font-sans">
                      Identificador único del canal de difusión (ej. <code>"{selectedApiGroup.group_code}"</code>).
                    </td>
                  </tr>
                  <tr>
                    <td className="py-2.5 px-4 text-emerald-400 font-bold">send_mode</td>
                    <td className="py-2.5 px-4 text-slate-400">string</td>
                    <td className="py-2.5 px-4 text-slate-500">Opcional</td>
                    <td className="py-2.5 px-4 text-slate-300 font-sans">
                      <code>"both"</code> (envía Tarjeta Gráfica PNG + Resumen de Texto), <code>"image"</code> (solo PNG), o <code>"text"</code> (solo texto). Por defecto: <code>"both"</code>.
                    </td>
                  </tr>
                  <tr>
                    <td className="py-2.5 px-4 text-amber-400 font-bold">json_payload</td>
                    <td className="py-2.5 px-4 text-slate-400">object</td>
                    <td className="py-2.5 px-4 text-slate-400">Condicional</td>
                    <td className="py-2.5 px-4 text-slate-300 font-sans">
                      Objeto con las métricas a renderizar. El motor PIL genera la infografía automáticamente.
                    </td>
                  </tr>
                  <tr>
                    <td className="py-2.5 px-4 text-purple-400 font-bold">custom_html</td>
                    <td className="py-2.5 px-4 text-slate-400">string</td>
                    <td className="py-2.5 px-4 text-slate-400">Condicional</td>
                    <td className="py-2.5 px-4 text-slate-300 font-sans">
                      HTML personalizado con diseño propio para ser convertido a PNG.
                    </td>
                  </tr>
                </tbody>
              </table>
            </div>
          </div>

          {/* Tester Interactivo en Vivo: Ejecutar llamada directa */}
          <div className="bg-gradient-to-r from-slate-950 via-slate-900 to-slate-950 border border-slate-800 rounded-2xl p-5 space-y-4">
            <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-3">
              <div>
                <h4 className="text-sm font-bold text-white flex items-center gap-2">
                  <Zap className="w-4 h-4 text-emerald-400" /> 4. Banco de Pruebas en Vivo (Live Endpoint Tester)
                </h4>
                <p className="text-xs text-slate-400 mt-0.5">
                  Prueba la llamada de tu plataforma externa ahora mismo. Se enviará a WhatsApp y verás la respuesta de la API aquí.
                </p>
              </div>
              <button
                type="button"
                onClick={handleRunModalApiTest}
                disabled={apiTestLoading}
                className="bg-emerald-500 hover:bg-emerald-400 text-slate-950 font-bold text-xs px-4 py-2 rounded-xl flex items-center gap-2 cursor-pointer shadow-lg shadow-emerald-500/20 transition disabled:opacity-50"
              >
                {apiTestLoading ? (
                  <>
                    <RefreshCw className="w-3.5 h-3.5 animate-spin" /> Procesando Petición...
                  </>
                ) : (
                  <>
                    <Play className="w-3.5 h-3.5 fill-current" /> Ejecutar Prueba en Vivo
                  </>
                )}
              </button>
            </div>

            {/* Resultado de la Prueba en Vivo */}
            {apiTestResult && (
              <div className="bg-slate-950 p-4 rounded-xl border border-slate-800 space-y-3 animate-in fade-in duration-150">
                <div className="flex items-center justify-between">
                  <span className="text-xs font-bold font-mono flex items-center gap-1.5 text-emerald-400">
                    <CheckCircle2 className="w-4 h-4" /> Respuesta HTTP 200 OK de EvoAPI Gateway:
                  </span>
                  {apiTestResult.render_time_ms && (
                    <span className="text-[11px] font-mono text-slate-400 bg-slate-900 px-2 py-0.5 rounded border border-slate-800">
                      ⏱ Tiempo: {apiTestResult.render_time_ms} ms
                    </span>
                  )}
                </div>

                <div className="grid grid-cols-1 md:grid-cols-2 gap-4 items-start">
                  <div>
                    <span className="text-[10px] text-slate-400 font-mono block mb-1 uppercase">JSON de Respuesta Retornado:</span>
                    <pre className="bg-slate-900/90 p-3 rounded-lg border border-slate-800 font-mono text-[11px] text-sky-300 overflow-x-auto max-h-48">
                      {JSON.stringify(apiTestResult, null, 2)}
                    </pre>
                  </div>

                  {apiTestResult.image_base64 && (
                    <div>
                      <span className="text-[10px] text-slate-400 font-mono block mb-1 uppercase">Imagen PNG Entregada a WhatsApp:</span>
                      <img
                        src={apiTestResult.image_base64}
                        alt="Imagen Generada"
                        className="rounded-xl border border-slate-800 max-h-48 w-auto mx-auto shadow-md"
                      />
                    </div>
                  )}
                </div>
              </div>
            )}
          </div>
        </div>

        {/* Footer Fijo del Modal */}
        <div className="px-6 py-3.5 border-t border-slate-800 bg-slate-950/80 flex items-center justify-between shrink-0">
          <div className="text-xs text-slate-400 font-mono flex items-center gap-2">
            <span className="w-2 h-2 rounded-full bg-emerald-400" />
            <span>EvoAPI Broadcast Engine • Renderizado PIL Sub-150ms • WhatsApp Baileys Protocol</span>
          </div>
          <button
            onClick={() => {
              setApiTestResult(null);
              onClose();
            }}
            className="px-4 py-2 bg-slate-800 hover:bg-slate-700 text-slate-300 rounded-xl text-xs font-semibold cursor-pointer transition"
          >
            Cerrar Consola
          </button>
        </div>
      </div>
    </div>
  );
};
