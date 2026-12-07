import React, { useState, useEffect, useMemo } from 'react';
import { FileText, Download, Copy, Check, X, Building2, Globe, Key } from 'lucide-react';
import { api } from '../../services/api';
import type { ApiClient, BroadcastGroup } from '../../types';

interface BroadcastDocsModalProps {
  isOpen: boolean;
  onClose: () => void;
  groups?: BroadcastGroup[];
}

export const BroadcastDocsModal: React.FC<BroadcastDocsModalProps> = ({
  isOpen,
  onClose,
  groups = [],
}) => {
  const [clients, setClients] = useState<ApiClient[]>([]);
  const [selectedClientCode, setSelectedClientCode] = useState<string>('');
  const [baseUrl, setBaseUrl] = useState<string>(
    typeof window !== 'undefined' ? window.location.origin : 'https://gateway-evoapi.vinzer.cl'
  );
  const [includeExtraKeys, setIncludeExtraKeys] = useState<boolean>(true);
  const [copied, setCopied] = useState(false);

  useEffect(() => {
    if (!isOpen) return;
    api.getClients()
      .then((list) => {
        setClients(list || []);
        if (list && list.length === 1 && !selectedClientCode) {
          setSelectedClientCode(list[0].client_code);
        }
      })
      .catch(() => {});
  }, [isOpen]);

  const selectedClient = useMemo(
    () => clients.find((c) => c.client_code === selectedClientCode) || null,
    [clients, selectedClientCode]
  );

  const relevantGroups = useMemo(() => {
    if (!selectedClient) return groups;
    const filtered = groups.filter(
      (g) =>
        g.client_code === selectedClient.client_code ||
        g.instance_name === selectedClient.assigned_channel ||
        g.client_code === 'global'
    );
    return filtered.length > 0 ? filtered : groups;
  }, [groups, selectedClient]);

  const markdownDoc = useMemo(() => {
    const cleanBase = (baseUrl || 'https://gateway-evoapi.vinzer.cl').trim().replace(/\/+$/, '');
    const apiKeyVal = selectedClient?.api_key || '<API_KEY>';
    const targetName = selectedClient ? selectedClient.name : 'Plataforma Externa (Genérico)';
    const firstGroupCode = relevantGroups[0]?.group_code || 'grp_operaciones';

    const credentialsSection = selectedClient
      ? `## 0. Credenciales Asignadas (${selectedClient.name})

| Parámetro | Valor |
|---|---|
| **Plataforma** | ${selectedClient.name} (\`${selectedClient.client_code}\`) |
| **URL Base EvoAPI** | \`${cleanBase}\` |
| **API Key (Uso Diario)** | \`${selectedClient.api_key}\` |
${includeExtraKeys ? `| **Admin Key (SuperAdmin)** | \`${selectedClient.admin_key}\` |
| **Webhook Secret (HMAC)** | \`${selectedClient.webhook_secret || 'No configurado'}\` |
` : ''}| **Canal / Sesión Asignada** | \`${selectedClient.assigned_channel}\` (${selectedClient.assigned_number || 'Sin número'}) |

> ⚠️ **Seguridad:** No expongas esta \`API_KEY\` en código frontend público; úsala únicamente desde tu servidor backend o agente.

---

`
      : '';

    const groupsListSection =
      relevantGroups.length > 0
        ? `### Grupos Disponibles para Publicar

| \`group_code\` | Nombre del Grupo | Modo Configurado | Canal |
|---|---|---|---|
${relevantGroups
  .map(
    (g) =>
      `| \`${g.group_code}\` | ${g.subject} | \`${g.default_send_mode || 'both'}\` | \`${g.instance_name}\` |`
  )
  .join('\n')}

`
        : '';

    return `# Guía de Integración PUSH — EvoAPI Broadcast (${targetName})

Documento técnico listo para desarrolladores y agentes integradores que publican alertas, fichas operativas o reportes gráficos en grupos de WhatsApp mediante EvoAPI.

---

${credentialsSection}## 1. Cabeceras y Endpoint

\`\`\`http
POST ${cleanBase}/v1/broadcast/publish
Content-Type: application/json
Authorization: Bearer ${apiKeyVal}
Idempotency-Key: <id_unico_del_evento>
\`\`\`

* **Autenticación:** Envía la llave en \`Authorization: Bearer ${apiKeyVal}\` (también acepta \`x-api-key: ${apiKeyVal}\`).
* **Idempotencia:** Enviar un \`Idempotency-Key\` único por evento evita envíos duplicados si tu sistema reintenta por red o timeout.
* **Vista previa sin enviar a WhatsApp:** Envía el mismo body a \`POST ${cleanBase}/v1/broadcast/preview\` (devuelve \`image_base64\` y \`rendered_text\` sin publicar).

${groupsListSection}---

## 2. Estructura Raíz del JSON (Keys por defecto y tipos)

| Key raíz | Tipo | Obligatorio | Descripción |
|---|---|---|---|
| \`group_code\` | \`string\` | Sí *(o \`group_jid\`)* | Código del grupo destino (ej. \`"${firstGroupCode}"\`). |
| \`send_mode\` | \`string\` | No *(defecto \`"both"\`)* | \`"both"\` (imagen PNG + texto), \`"text"\` (solo texto) o \`"image"\` (solo PNG). |
| \`title\` | \`string\` | No | Título principal de la tarjeta (también puede ir dentro de \`json_payload\`). |
| \`subtitle\` | \`string\` | No | Nombre de la empresa o área (aparece en el badge superior y subtítulo). |
| \`json_payload\` | \`object\` | **Sí** *(o \`data\`)* | Objeto con los datos del reporte (ver sección 3). |
| \`account_code\` | \`string\` | No | Código de cuenta si la plataforma maneja múltiples empresas (\`"acc_..."\`). |
| \`template_code\` | \`string\` | No | Solo si usan una plantilla con \`mapping\` personalizado en EvoAPI. |
| \`metadata\` | \`object\` | No | Datos internos libres (ej. \`{"alert_key": "oc_148", "test": true}\`); se devuelven en webhooks. |

---

## 3. ¿Cómo debe venir \`json_payload\`? (2 formatos válidos)

### Formato A: Simple clave-valor (ideal para formularios, avisos o fichas)

Todas las llaves simples (\`string\`, \`number\` o \`boolean\`) se dibujan automáticamente como filas limpias en la tarjeta:

* **Llaves reservadas especiales (opcionales):**
  * \`"title"\` (\`string\`): Título de la tarjeta.
  * \`"subtitle"\` (\`string\`): Empresa / subtítulo.
  * \`"Fecha"\` (\`string\`): Fecha visible arriba a la derecha (ej. \`"02/12/2026 14:00"\`).
  * \`"badge"\` (\`string\`): Texto personalizado del badge superior.
  * \`"footer"\` (\`string\`): Texto del pie de la tarjeta.
* **Porcentajes (\`"92.4%"\`):** Dibujan barra de progreso y semáforo automático (🟢/🟡/🔴).
* **URLs (\`http://...\` / \`https://...\`):** Se ocultan de la imagen PNG y quedan 100% clickeables en el texto adjunto de WhatsApp.

\`\`\`json
{
  "group_code": "${firstGroupCode}",
  "send_mode": "both",
  "json_payload": {
    "title": "NUEVO INGRESO • FORMULARIO WEB",
    "subtitle": "${selectedClient ? selectedClient.name : 'Mi Empresa'}",
    "Fecha": "02/12/2026 14:00",
    "Cliente": "Julio Montes",
    "Plan": "Plan Básico",
    "Estado": "Confirmado",
    "Seguimiento": "https://miapp.cl/track/123"
  }
}
\`\`\`

---

### Formato B: Con KPIs y Gráficos (para reportes ejecutivos)

Puedes incluir cualquiera de estos bloques dentro de \`json_payload\`:

* **\`kpis\`** (\`array\` de máx. 4 objetos):
  * \`label\` (\`string\`), \`value\` (\`string | number\`), \`delta\` (\`string\` opcional, ej. \`"+14%"\`), \`status\` (\`"ok" | "info" | "warn" | "alert"\`).
* **\`chart\`** (\`object\`):
  * \`type\`: \`"bar"\` (barras) o \`"donut"\` (circular).
  * \`title\` (\`string\`), \`items\` (\`array\` de \`{ "label": string, "value": number, "display"?: string }\`).
* **\`comparison\`** (\`object\`):
  * \`title\` (\`string\`), \`current\`: \`{ "label": string, "value": number, "display"?: string }\`, \`previous\`: \`{ "label": string, "value": number, "display"?: string }\`.

\`\`\`json
{
  "group_code": "${firstGroupCode}",
  "send_mode": "both",
  "json_payload": {
    "title": "Resumen Mensual de Órdenes",
    "subtitle": "${selectedClient ? selectedClient.name : 'Finanzas Corp'}",
    "Fecha": "Diciembre 2026",
    "kpis": [
      { "label": "Órdenes del Mes", "value": "148", "delta": "+14%", "status": "ok" },
      { "label": "Monto Total", "value": "$18.450.000", "status": "info" }
    ],
    "chart": {
      "type": "donut",
      "title": "Distribución por Estado",
      "items": [
        { "label": "Aprobadas", "value": 112, "display": "112" },
        { "label": "En Revisión", "value": 24, "display": "24" },
        { "label": "Rechazadas", "value": 12, "display": "12" }
      ]
    }
  }
}
\`\`\`
`;
  }, [selectedClient, baseUrl, includeExtraKeys, relevantGroups]);

  if (!isOpen) return null;

  const handleCopy = () => {
    navigator.clipboard.writeText(markdownDoc);
    setCopied(true);
    setTimeout(() => setCopied(false), 2000);
  };

  const handleDownload = () => {
    const blob = new Blob([markdownDoc], { type: 'text/markdown;charset=utf-8' });
    const url = URL.createObjectURL(blob);
    const a = document.createElement('a');
    const suffix = selectedClient ? selectedClient.client_code.toUpperCase() : 'GENERICO';
    a.href = url;
    a.download = `GUIA_PUSH_EVOAPI_${suffix}.md`;
    document.body.appendChild(a);
    a.click();
    document.body.removeChild(a);
    URL.revokeObjectURL(url);
  };

  return (
    <div className="fixed inset-0 z-50 bg-slate-950/85 backdrop-blur-md flex items-center justify-center p-3 sm:p-6">
      <div className="bg-slate-900 border border-slate-800 rounded-3xl max-w-4xl w-full max-h-[92vh] flex flex-col shadow-2xl overflow-hidden">
        {/* Header */}
        <div className="px-6 py-4 border-b border-slate-800 bg-slate-950/70 flex flex-wrap items-center justify-between gap-3 shrink-0">
          <div className="flex items-center gap-3">
            <div className="w-10 h-10 rounded-2xl bg-sky-500/15 border border-sky-500/30 flex items-center justify-center text-sky-400">
              <FileText className="w-5 h-5" />
            </div>
            <div>
              <h3 className="text-sm sm:text-base font-bold text-white">
                Generar Documentación API PUSH (.md)
              </h3>
              <p className="text-xs text-slate-400 mt-0.5">
                Elige para qué plataforma es el documento para incluir sus API Keys y grupos reales.
              </p>
            </div>
          </div>
          <div className="flex items-center gap-2">
            <button
              type="button"
              onClick={handleCopy}
              className="bg-slate-800 hover:bg-slate-700 text-slate-200 border border-slate-700 text-xs font-semibold px-3 py-2 rounded-xl flex items-center gap-1.5 cursor-pointer"
            >
              {copied ? <Check className="w-3.5 h-3.5 text-emerald-400" /> : <Copy className="w-3.5 h-3.5 text-sky-400" />}
              {copied ? 'Copiado' : 'Copiar MD'}
            </button>
            <button
              type="button"
              onClick={handleDownload}
              className="bg-sky-500 hover:bg-sky-400 text-slate-950 text-xs font-bold px-3.5 py-2 rounded-xl flex items-center gap-1.5 cursor-pointer"
            >
              <Download className="w-3.5 h-3.5" />
              Descargar .md
            </button>
            <button
              type="button"
              onClick={onClose}
              className="p-2 rounded-xl text-slate-400 hover:text-white hover:bg-slate-800 cursor-pointer"
            >
              <X className="w-4 h-4" />
            </button>
          </div>
        </div>

        {/* Selector de Destinatario / Plataforma + URL Base */}
        <div className="px-6 py-3.5 bg-slate-950/90 border-b border-slate-800 grid grid-cols-1 sm:grid-cols-12 gap-3 items-end shrink-0">
          <div className="sm:col-span-5">
            <label className="block text-[11px] font-semibold text-amber-300 mb-1 flex items-center gap-1.5">
              <Building2 className="w-3.5 h-3.5" /> ¿Para quién es este documento?
            </label>
            <select
              value={selectedClientCode}
              onChange={(e) => setSelectedClientCode(e.target.value)}
              className="w-full bg-slate-900 border border-slate-700 rounded-xl px-3 py-2 text-xs text-white font-semibold"
            >
              <option value="">-- Genérico (sin API Keys reales) --</option>
              {clients.map((c) => (
                <option key={c.client_code} value={c.client_code}>
                  {c.name} ({c.client_code})
                </option>
              ))}
            </select>
          </div>

          <div className="sm:col-span-4">
            <label className="block text-[11px] font-semibold text-slate-400 mb-1 flex items-center gap-1.5">
              <Globe className="w-3.5 h-3.5 text-sky-400" /> URL Base de EvoAPI
            </label>
            <input
              type="text"
              value={baseUrl}
              onChange={(e) => setBaseUrl(e.target.value)}
              className="w-full bg-slate-900 border border-slate-700 rounded-xl px-3 py-2 text-xs text-sky-300 font-mono"
              placeholder="https://gateway-evoapi.vinzer.cl"
            />
          </div>

          <div className="sm:col-span-3 flex items-center pb-2">
            <label className="flex items-center gap-2 text-[11px] text-slate-300 cursor-pointer select-none">
              <input
                type="checkbox"
                checked={includeExtraKeys}
                onChange={(e) => setIncludeExtraKeys(e.target.checked)}
                className="rounded border-slate-700"
              />
              <Key className="w-3.5 h-3.5 text-amber-400 shrink-0" />
              <span>Incluir Admin y Secret</span>
            </label>
          </div>
        </div>

        {/* Vista Previa del Markdown */}
        <div className="flex-1 overflow-y-auto p-5 bg-slate-950/60">
          <pre className="text-xs font-mono text-slate-200 whitespace-pre-wrap leading-relaxed">
            {markdownDoc}
          </pre>
        </div>
      </div>
    </div>
  );
};
