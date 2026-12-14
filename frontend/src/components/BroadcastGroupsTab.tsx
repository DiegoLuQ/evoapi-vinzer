import React, { useState, useEffect } from 'react';
import {
  Megaphone, Plus, QrCode, Send, Eye, Trash2, Copy, Check,
  Lock, Image as ImageIcon, FileText, Code, RefreshCw, Sparkles, Clock,
  AlertTriangle, MessageSquare, Zap, Play, Pencil
} from 'lucide-react';
import { api } from '../services/api';
import type { BroadcastGroup, BroadcastTemplate, BroadcastDispatch, BroadcastPullTask } from '../types';
import {
  CreateGroupModal,
  EditGroupModal,
  InviteQrModal,
  PushDocsModal,
  PullTaskModal,
  HtmlDesignModal,
  BroadcastDocsModal,
  GroupMembersModal,
} from './broadcast';
import {
  Edit2, Layout, ArrowDownToLine, ArrowUpFromLine, Users
} from 'lucide-react';

const DEFAULT_SAMPLE_JSON = JSON.stringify(
  {
    title: 'Reporte Diario de Asistencia',
    subtitle: 'Consolidado General por Sede',
    Fecha: '28/11/2026',
    'Asistencia Macaya': '92%',
    'Asistencia Diego Portales': '91.5%',
    'Asistencia Sede Central': '88.4%',
    'Promedio Global': '90.6%',
  },
  null,
  2
);

const DEFAULT_SAMPLE_HTML = `<div class="report">
  <h1>Reporte Diario de Asistencia</h1>
  <h2>Consolidado General de Sedes</h2>
  <p>Fecha: 28/11/2026</p>
  <table>
    <tr><td>Asistencia Macaya</td><td>92%</td></tr>
    <tr><td>Asistencia Diego Portales</td><td>91.5%</td></tr>
    <tr><td>Asistencia Sede Central</td><td>88.4%</td></tr>
  </table>
</div>`;

export const BroadcastGroupsTab: React.FC = () => {
  const [groups, setGroups] = useState<BroadcastGroup[]>([]);
  const [templates, setTemplates] = useState<BroadcastTemplate[]>([]);
  const [dispatches, setDispatches] = useState<BroadcastDispatch[]>([]);
  const [instances, setInstances] = useState<any[]>([]);
  const [accounts, setAccounts] = useState<any[]>([]);
  const [clients, setClients] = useState<any[]>([]);
  const [loading, setLoading] = useState(true);
  const [feedback, setFeedback] = useState<{ type: 'success' | 'error'; message: string } | null>(null);
  const [copiedKey, setCopiedKey] = useState<string | null>(null);

  // Modal Crear Grupo
  const [createOpen, setCreateOpen] = useState(false);
  const [editingGroup, setEditingGroup] = useState<BroadcastGroup | null>(null);
  const [membersGroup, setMembersGroup] = useState<BroadcastGroup | null>(null);
  const [creatingGroup, setCreatingGroup] = useState(false);
  const [docsModalOpen, setDocsModalOpen] = useState(false);
  const [activeSubTab, setActiveSubTab] = useState<'groups' | 'pulls' | 'studio' | 'history'>('groups');
  const [groupForm, setGroupForm] = useState({
    subject: '',
    client_code: '',
    group_code: '',
    description: 'Canal Oficial Automatizado de Reportes',
    instance_name: '',
    group_jid: '',
    announce_only: true,
    invite_emails_raw: '',
  });

  // Modal Ver QR / Enviar Correo
  const [selectedQrGroup, setSelectedQrGroup] = useState<BroadcastGroup | null>(null);
  const [emailInput, setEmailInput] = useState('');
  const [sendingEmail, setSendingEmail] = useState(false);

  // --- Módulo PULL: Consultas Programadas a Plataforma Externa ---
  const [pullTasks, setPullTasks] = useState<BroadcastPullTask[]>([]);
  const [selectedPullGroup, setSelectedPullGroup] = useState<BroadcastGroup | null>(null);
  const [editingPullTask, setEditingPullTask] = useState<BroadcastPullTask | null>(null);
  const [runningTaskId, setRunningTaskId] = useState<string | null>(null);

  const [pullForm, setPullForm] = useState({
    name: '',
    endpoint_url: '',
    http_method: 'GET' as 'GET' | 'POST',
    headers_text: '{}',
    payload_text: '{}',
    schedule_time: '08:00',
    schedule_days: ['1', '2', '3', '4', '5', '6', '7'],
    template_code: 'asistencia_sedes',
    send_mode: 'both' as 'both' | 'image' | 'text',
    is_active: true,
  });
  const [pullTestLoading, setPullTestLoading] = useState(false);
  const [pullTestResult, setPullTestResult] = useState<any | null>(null);
  const [savingPullTask, setSavingPullTask] = useState(false);

  // --- Modal: Caja Única de Diseño (HTML + CSS + JS/SVG) ---
  const [showDesignModal, setShowDesignModal] = useState(false);
  const [designForm, setDesignForm] = useState({
    template_code: 'monitoreo_isp_fibra',
    name: 'Monitoreo de Red, Fibra & Caídas (ISP)',
    category: 'telecom_isp',
    render_mode: 'both' as 'both' | 'image' | 'text',
    single_box_code: `<div style="font-family:system-ui,-apple-system,sans-serif; background:#0b132b; color:#ffffff; padding:24px; border-radius:18px; border:1px solid #1c2541;">
  <div style="display:flex; justify-content:space-between; align-items:center; margin-bottom:16px;">
    <span style="background:#1c2541; color:#48cae4; font-size:12px; font-weight:bold; padding:4px 10px; border-radius:6px; border:1px solid #0077b6;">TELEMETRÍA RED FIBRA ISP</span>
    <span style="color:#94a3b8; font-size:13px;">{{ Fecha | default('Hoy') }}</span>
  </div>
  <h2 style="margin:0 0 16px 0; font-size:20px; color:#ffffff;">{{ title | default('Monitoreo Operativo de Nodos') }}</h2>

  <!-- Gráfico de Barras SVG Embebido -->
  <svg viewBox="0 0 400 120" style="width:100%; height:auto; background:#1c2541; border-radius:12px; padding:12px; margin-bottom:16px;">
    <rect x="20" y="30" width="80" height="70" rx="6" fill="#00b4d8" />
    <text x="60" y="22" fill="#ffffff" font-size="12" font-weight="bold" text-anchor="middle">99.9%</text>
    <text x="60" y="112" fill="#94a3b8" font-size="10" text-anchor="middle">Nodo Central</text>

    <rect x="120" y="45" width="80" height="55" rx="6" fill="#06d6a0" />
    <text x="160" y="37" fill="#ffffff" font-size="12" font-weight="bold" text-anchor="middle">99.5%</text>
    <text x="160" y="112" fill="#94a3b8" font-size="10" text-anchor="middle">Nodo Norte</text>

    <rect x="220" y="55" width="80" height="45" rx="6" fill="#7209b7" />
    <text x="260" y="47" fill="#ffffff" font-size="12" font-weight="bold" text-anchor="middle">98.2%</text>
    <text x="260" y="112" fill="#94a3b8" font-size="10" text-anchor="middle">Macaya</text>

    <rect x="320" y="70" width="60" height="30" rx="6" fill="#f72585" />
    <text x="350" y="62" fill="#ffffff" font-size="12" font-weight="bold" text-anchor="middle">94.8%</text>
    <text x="350" y="112" fill="#94a3b8" font-size="10" text-anchor="middle">Poniente</text>
  </svg>

  <div style="display:grid; grid-template-columns:1fr 1fr; gap:10px;">
    {% for item in metrics %}
    <div style="background:#1c2541; padding:10px 14px; border-radius:10px; display:flex; justify-content:space-between; align-items:center;">
      <span style="font-size:13px; color:#cbd5e1;">{{ item.label }}</span>
      <span style="font-size:14px; font-weight:bold; color:#48cae4;">{{ item.value }}</span>
    </div>
    {% endfor %}
  </div>
</div>`,
    text_template: `⚡ *{{ title | default('Monitoreo Operativo ISP') }}*\n📅 *Fecha:* {{ Fecha | default('Hoy') }}\n\n{% for item in metrics %}{{ item.icon }} *{{ item.label }}:* {{ item.value }}\n{% endfor %}\n📡 _Telemetría automática PULL_`,
    sample_json: JSON.stringify({
      title: "Telemetría Red Fibra Óptica",
      Fecha: "28/11/2026 14:00",
      columns: ["Nodo", "Disponibilidad", "Latencia"],
      rows: [
        ["Nodo Central OLT-01", "99.9%", "8ms"],
        ["Nodo Norte Fibra", "99.5%", "12ms"],
        ["Troncal Macaya", "98.2%", "15ms"],
        ["Anillo Poniente", "94.8%", "34ms"]
      ]
    }, null, 2)
  });
  const [designSaving, setDesignSaving] = useState(false);
  const [designPreviewLoading, setDesignPreviewLoading] = useState(false);
  const [designPreviewResult, setDesignPreviewResult] = useState<any | null>(null);

  // Modal Documentación API Externa (Endpoints PUSH)
  const [selectedApiGroup, setSelectedApiGroup] = useState<BroadcastGroup | null>(null);

  // Estudio de Publicación & Previsualizador JSON / HTML -> PNG
  const [selectedGroupCode, setSelectedGroupCode] = useState<string>('');
  const [selectedTemplateCode, setSelectedTemplateCode] = useState<string>('asistencia_sedes');
  const [inputMode, setInputMode] = useState<'json' | 'html'>('json');
  const [sendMode, setSendMode] = useState<'both' | 'image' | 'text'>('both');
  const [jsonPayloadText, setJsonPayloadText] = useState<string>(DEFAULT_SAMPLE_JSON);
  const [customHtmlText, setCustomHtmlText] = useState<string>(DEFAULT_SAMPLE_HTML);
  const [previewLoading, setPreviewLoading] = useState(false);
  const [publishLoading, setPublishLoading] = useState(false);
  const [previewResult, setPreviewResult] = useState<{
    image_base64?: string;
    rendered_text?: string;
    render_time_ms?: number;
  } | null>(null);

  // Helper para mostrar número y nombre de la sesión administradora
  const getInstanceDisplay = (instanceName: string) => {
    const inst = instances.find((i: any) => i.name === instanceName);
    if (!inst) return instanceName;
    const phone = inst.phone_number || (inst.owner_jid && inst.owner_jid.includes('@') ? inst.owner_jid.split('@')[0] : inst.number);
    return phone ? `+${phone} (${inst.name})` : inst.name;
  };

  const connectedInstances = instances.filter((i: any) => {
    const status = (i.connectionStatus || i.state || '').toLowerCase();
    const phone = i.phone_number || (i.owner_jid && i.owner_jid.includes('@') ? i.owner_jid.split('@')[0] : i.number);
    return status === 'open' && Boolean(phone);
  });

  const loadAll = async () => {
    setLoading(true);
    try {
      const [grps, tpls, disps, instRes, pulls, accsList, clientsList] = await Promise.all([
        api.getBroadcastGroups(),
        api.getBroadcastTemplates(),
        api.getBroadcastDispatches(),
        api.getInstances().catch(() => ({ instances: [] })),
        api.getBroadcastPullTasks().catch(() => []),
        api.getAccounts().catch(() => []),
        api.getClients().catch(() => []),
      ]);
      setGroups(grps);
      setTemplates(tpls);
      setDispatches(disps);
      setPullTasks(pulls);
      setAccounts(Array.isArray(accsList) ? accsList : []);
      setClients(Array.isArray(clientsList) ? clientsList : []);
      const instList = instRes?.instances || [];
      setInstances(instList);
      const openInst = instList.find((i: any) => (i.connectionStatus || i.state) === 'open');
      if (openInst && !groupForm.instance_name) {
        setGroupForm((prev) => ({ ...prev, instance_name: openInst.name }));
      } else if (instList.length > 0 && !groupForm.instance_name) {
        setGroupForm((prev) => ({ ...prev, instance_name: instList[0].name }));
      }
      if (grps.length > 0 && !selectedGroupCode) {
        setSelectedGroupCode(grps[0].group_code);
      }
    } catch (e: any) {
      setFeedback({ type: 'error', message: e?.message || 'Error al cargar datos del módulo Broadcast' });
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    loadAll();
    handlePreview();
  }, []);

  const copyToClipboard = (text: string, key: string) => {
    navigator.clipboard.writeText(text);
    setCopiedKey(key);
    setTimeout(() => setCopiedKey(null), 2000);
  };

  // --- Handlers de Tareas PULL ---
  const handleOpenPullModal = (group: BroadcastGroup, task?: BroadcastPullTask) => {
    setSelectedPullGroup(group);
    setPullTestResult(null);
    if (task) {
      setEditingPullTask(task);
      setPullForm({
        name: task.name,
        endpoint_url: task.endpoint_url,
        http_method: (task.http_method || 'GET') as 'GET' | 'POST',
        headers_text: JSON.stringify(task.headers || {}, null, 2),
        payload_text: JSON.stringify(task.payload || {}, null, 2),
        schedule_time: task.schedule_time || '08:00',
        schedule_days: task.schedule_days ? task.schedule_days.split(',') : ['1', '2', '3', '4', '5', '6', '7'],
        template_code: task.template_code || 'asistencia_sedes',
        send_mode: (task.send_mode || 'both') as 'both' | 'image' | 'text',
        is_active: Boolean(task.is_active),
      });
    } else {
      setEditingPullTask(null);
      setPullForm({
        name: `Consulta ${group.subject}`,
        endpoint_url: '',
        http_method: 'GET',
        headers_text: '{}',
        payload_text: '{}',
        schedule_time: '08:00',
        schedule_days: ['1', '2', '3', '4', '5', '6', '7'],
        template_code: group.default_template_code || 'asistencia_sedes',
        send_mode: 'both',
        is_active: true,
      });
    }
  };

  const handleTestPullEndpoint = async () => {
    if (!pullForm.endpoint_url.trim()) {
      setFeedback({ type: 'error', message: 'Ingresa una URL de endpoint válida para probar' });
      return;
    }
    setPullTestLoading(true);
    setPullTestResult(null);
    try {
      let parsedHeaders = {};
      let parsedPayload = {};
      try { parsedHeaders = JSON.parse(pullForm.headers_text || '{}'); } catch {}
      try { parsedPayload = JSON.parse(pullForm.payload_text || '{}'); } catch {}

      const res = await api.testPullEndpoint({
        endpoint_url: pullForm.endpoint_url.trim(),
        http_method: pullForm.http_method,
        headers: parsedHeaders,
        payload: parsedPayload,
        group_code: selectedPullGroup?.group_code,
        template_code: pullForm.template_code,
        send_mode: pullForm.send_mode,
      });
      setPullTestResult(res);
      if (res.success) {
        setFeedback({ type: 'success', message: `✔ Endpoint respondió HTTP ${res.status_code} en ${res.elapsed_ms}ms con JSON válido` });
      } else {
        setFeedback({ type: 'error', message: res.error || `HTTP ${res.status_code}` });
      }
    } catch (e: any) {
      setPullTestResult({ error: e?.message || 'Error de conexión con el endpoint externo' });
      setFeedback({ type: 'error', message: e?.message || 'Error de conexión' });
    } finally {
      setPullTestLoading(false);
    }
  };

  const handleSavePullTask = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!selectedPullGroup) return;
    if (!pullForm.name.trim() || !pullForm.endpoint_url.trim()) {
      setFeedback({ type: 'error', message: 'El nombre y la URL del endpoint son obligatorios' });
      return;
    }

    setSavingPullTask(true);
    try {
      let parsedHeaders = {};
      let parsedPayload = {};
      try { parsedHeaders = JSON.parse(pullForm.headers_text || '{}'); } catch {
        setFeedback({ type: 'error', message: 'El formato de Headers debe ser un JSON válido' });
        setSavingPullTask(false);
        return;
      }
      try { parsedPayload = JSON.parse(pullForm.payload_text || '{}'); } catch {}

      const payload = {
        group_code: selectedPullGroup.group_code,
        name: pullForm.name.trim(),
        endpoint_url: pullForm.endpoint_url.trim(),
        http_method: pullForm.http_method,
        headers: parsedHeaders,
        payload: parsedPayload,
        schedule_time: pullForm.schedule_time || '08:00',
        schedule_days: pullForm.schedule_days.join(','),
        timezone: 'America/Santiago',
        template_code: pullForm.template_code,
        send_mode: pullForm.send_mode,
        is_active: pullForm.is_active,
      };

      if (editingPullTask) {
        await api.updateBroadcastPullTask(editingPullTask.task_code, payload);
        setFeedback({ type: 'success', message: `✔ Tarea '${pullForm.name}' actualizada con éxito` });
      } else {
        await api.createBroadcastPullTask(payload);
        setFeedback({ type: 'success', message: `✔ Tarea PULL programada creada para las ${pullForm.schedule_time} hrs` });
      }
      setSelectedPullGroup(null);
      setEditingPullTask(null);
      await loadAll();
    } catch (err: any) {
      setFeedback({ type: 'error', message: err?.message || 'Error al guardar la tarea PULL' });
    } finally {
      setSavingPullTask(false);
    }
  };

  const handleTogglePullTask = async (task: BroadcastPullTask) => {
    try {
      const newActive = !task.is_active;
      await api.updateBroadcastPullTask(task.task_code, { is_active: newActive });
      setFeedback({
        type: 'success',
        message: newActive ? `✔ Tarea '${task.name}' activada` : `⏸ Tarea '${task.name}' pausada`,
      });
      await loadAll();
    } catch (e: any) {
      setFeedback({ type: 'error', message: e?.message || 'Error al alternar estado de la tarea' });
    }
  };

  const handleRunPullTask = async (task: BroadcastPullTask) => {
    setRunningTaskId(task.task_code);
    try {
      const res = await api.runBroadcastPullTask(task.task_code);
      if (res.success) {
        setFeedback({
          type: 'success',
          message: `✔ Tarea '${task.name}' ejecutada con éxito. Mensaje enviado a WhatsApp (HTTP ${res.status_code} en ${res.elapsed_ms}ms)`,
        });
      } else {
        setFeedback({
          type: 'error',
          message: res.error || res.message || 'Error en la ejecución de la tarea',
        });
      }
      await loadAll();
    } catch (e: any) {
      setFeedback({ type: 'error', message: e?.message || 'Fallo de ejecución de la tarea PULL' });
    } finally {
      setRunningTaskId(null);
    }
  };

  const handleDeletePullTask = async (taskCode: string) => {
    if (!window.confirm('¿Seguro que deseas eliminar esta tarea de consulta PULL?')) return;
    try {
      await api.deleteBroadcastPullTask(taskCode);
      setFeedback({ type: 'success', message: '✔ Tarea PULL eliminada correctamente' });
      await loadAll();
    } catch (e: any) {
      setFeedback({ type: 'error', message: e?.message || 'Error al eliminar la tarea' });
    }
  };

  // --- Handlers de Caja Única de Diseño ---
  const handleOpenDesignModal = (template?: BroadcastTemplate) => {
    if (template) {
      setDesignForm({
        template_code: template.template_code,
        name: template.name,
        category: template.category || 'telecom_isp',
        render_mode: (template.render_mode || 'both') as 'both' | 'image' | 'text',
        single_box_code: template.html_template || '',
        text_template: template.text_template || '',
        sample_json: JSON.stringify(template.sample_payload || {}, null, 2),
      });
    }
    setDesignPreviewResult(null);
    setShowDesignModal(true);
  };

  const handlePreviewDesignTemplate = async () => {
    setDesignPreviewLoading(true);
    setDesignPreviewResult(null);
    try {
      let parsedData = {};
      try { parsedData = JSON.parse(designForm.sample_json || '{}'); } catch {}
      const res = await api.previewBroadcastReport({
        template_code: designForm.template_code,
        custom_html: designForm.single_box_code,
        custom_text: designForm.text_template,
        mode: designForm.render_mode,
        data: parsedData,
      });
      setDesignPreviewResult(res);
    } catch (e: any) {
      setDesignPreviewResult({ error: e?.message || 'Error al generar vista previa' });
    } finally {
      setDesignPreviewLoading(false);
    }
  };

  const handleSaveDesignTemplate = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!designForm.template_code.trim() || !designForm.name.trim()) {
      setFeedback({ type: 'error', message: 'El código y nombre de la plantilla son obligatorios' });
      return;
    }
    setDesignSaving(true);
    try {
      let parsedSample = {};
      try { parsedSample = JSON.parse(designForm.sample_json || '{}'); } catch {}
      await api.upsertBroadcastTemplate({
        template_code: designForm.template_code.trim(),
        name: designForm.name.trim(),
        category: designForm.category,
        render_mode: designForm.render_mode,
        html_template: designForm.single_box_code,
        text_template: designForm.text_template,
        sample_payload: parsedSample,
      });
      setFeedback({ type: 'success', message: `✔ Plantilla '${designForm.name}' guardada exitosamente` });
      setShowDesignModal(false);
      await loadAll();
    } catch (err: any) {
      setFeedback({ type: 'error', message: err?.message || 'Error al guardar la plantilla' });
    } finally {
      setDesignSaving(false);
    }
  };

  const handleCreateGroup = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!groupForm.subject.trim()) return;
    setCreatingGroup(true);
    setFeedback(null);
    try {
      const emails = groupForm.invite_emails_raw
        .split(/[,;\n]+/)
        .map((s) => s.trim())
        .filter((s) => s.includes('@'));

      const res = await api.createBroadcastGroup({
        subject: groupForm.subject.trim(),
        client_code: groupForm.client_code.trim() || undefined,
        group_code: groupForm.group_code.trim() || undefined,
        description: groupForm.description.trim(),
        instance_name: groupForm.instance_name || undefined,
        group_jid: groupForm.group_jid.trim() || undefined,
        announce_only: groupForm.announce_only,
        default_template_code: selectedTemplateCode || 'asistencia_sedes',
        invite_emails: emails,
      });

      setCreateOpen(false);
      setGroupForm({
        subject: '',
        client_code: '',
        group_code: '',
        description: 'Canal Oficial Automatizado de Reportes',
        instance_name: groupForm.instance_name,
        group_jid: '',
        announce_only: true,
        invite_emails_raw: '',
      });
      await loadAll();
      if (res?.group) {
        setSelectedGroupCode(res.group.group_code);
        setSelectedQrGroup(res.group);
      }
      setFeedback({
        type: 'success',
        message: `Grupo de WhatsApp "${res?.group?.subject}" creado y verificado exitosamente en los servidores de WhatsApp con su enlace y código QR oficial.`,
      });
    } catch (err: any) {
      setFeedback({ type: 'error', message: err?.message || 'Error al crear el grupo' });
    } finally {
      setCreatingGroup(false);
    }
  };

  const handleDeleteGroup = async (groupCode: string) => {
    if (!confirm('¿Eliminar este grupo del catálogo de difusión?')) return;
    const ok = await api.deleteBroadcastGroup(groupCode);
    if (ok) {
      await loadAll();
      setFeedback({ type: 'success', message: 'Grupo eliminado del registro.' });
    }
  };

  const handleSendInviteEmails = async () => {
    if (!selectedQrGroup || !emailInput.trim()) return;
    const emails = emailInput
      .split(/[,;\n]+/)
      .map((s) => s.trim())
      .filter((s) => s.includes('@'));
    if (emails.length === 0) {
      alert('Ingresa al menos un correo electrónico válido.');
      return;
    }
    setSendingEmail(true);
    try {
      const res = await api.sendBroadcastGroupInviteEmail(selectedQrGroup.group_code, emails);
      setEmailInput('');
      await loadAll();
      setFeedback({
        type: 'success',
        message: res?.message || `Invitación con QR enviada a ${emails.length} correo(s).`,
      });
    } catch (err: any) {
      setFeedback({ type: 'error', message: err?.message || 'Error al enviar correo' });
    } finally {
      setSendingEmail(false);
    }
  };

  const buildPayload = () => {
    let parsedData: Record<string, any> = {};
    if (inputMode === 'json') {
      try {
        parsedData = JSON.parse(jsonPayloadText);
      } catch (e) {
        throw new Error('El JSON ingresado no tiene un formato válido. Verifica comillas y comas.');
      }
    }
    return {
      group_code: selectedGroupCode || undefined,
      template_code: selectedTemplateCode,
      mode: sendMode,
      data: parsedData,
      custom_html: inputMode === 'html' ? customHtmlText : undefined,
    };
  };

  const handlePreview = async () => {
    setPreviewLoading(true);
    try {
      const payload = buildPayload();
      const res = await api.previewBroadcastReport(payload);
      setPreviewResult({
        image_base64: res.image_base64,
        rendered_text: res.rendered_text,
        render_time_ms: res.render_time_ms,
      });
    } catch (err: any) {
      setFeedback({ type: 'error', message: err?.message || 'Error al previsualizar' });
    } finally {
      setPreviewLoading(false);
    }
  };

  const handlePublish = async () => {
    if (!selectedGroupCode) {
      setFeedback({
        type: 'error',
        message: 'Primero crea o selecciona un Grupo de Difusión destino.',
      });
      return;
    }
    setPublishLoading(true);
    setFeedback(null);
    try {
      const payload = buildPayload();
      const res = await api.publishBroadcastReport(payload);
      setPreviewResult({
        image_base64: res.image_base64,
        rendered_text: res.rendered_text,
        render_time_ms: res.render_time_ms,
      });
      await loadAll();
      setFeedback({
        type: 'success',
        message: `Reporte publicado en el grupo (${res.dispatch?.status === 'sent' ? 'Enviado a WhatsApp' : 'Simulado en Sandbox'}) en ${res.render_time_ms}ms.`,
      });
    } catch (err: any) {
      setFeedback({ type: 'error', message: err?.message || 'Error al publicar reporte' });
    } finally {
      setPublishLoading(false);
    }
  };

  return (
    <div className="space-y-6">
      {/* Header Banner */}
      <div className="bg-[#111827] border border-slate-800 rounded-2xl p-5 flex flex-col lg:flex-row lg:items-center justify-between gap-4">
        <div className="flex items-start sm:items-center gap-3">
          <div className="w-10 h-10 rounded-xl bg-emerald-500/10 border border-emerald-500/30 text-emerald-400 flex items-center justify-center shrink-0">
            <Megaphone className="w-5 h-5" />
          </div>
          <div>
            <div className="flex items-center gap-2 flex-wrap">
              <h2 className="text-base sm:text-lg font-bold text-white">
                Grupos & Broadcast B2B
              </h2>
              <span className="text-[10px] font-mono font-semibold bg-emerald-500/10 text-emerald-400 border border-emerald-500/25 px-2 py-0.5 rounded-md flex items-center gap-1">
                <Lock className="w-2.5 h-2.5" /> Modo Anuncio
              </span>
            </div>
            <p className="text-xs text-slate-400 mt-0.5">
              Administra grupos corporativos, tareas PULL programadas, reportes gráficos PNG e historial de envíos.
            </p>
          </div>
        </div>

        <div className="flex items-center gap-2 flex-wrap">
          <button
            onClick={() => setDocsModalOpen(true)}
            className="evo-btn-secondary font-semibold text-xs px-3.5 py-2 rounded-xl flex items-center gap-1.5 cursor-pointer"
            title="Ver, copiar o descargar la documentación JSON/PUSH en Markdown para desarrolladores"
          >
            <FileText className="w-3.5 h-3.5 text-sky-400" />
            Docs API (.md)
          </button>
          <button
            onClick={() => setCreateOpen(true)}
            className="evo-btn-primary text-xs px-4 py-2 rounded-xl flex items-center gap-1.5 cursor-pointer"
          >
            <Plus className="w-4 h-4" />
            Nuevo Grupo
          </button>
        </div>
      </div>

      {/* Sub-Navegación Segmentada (4 vistas separadas) */}
      <div className="flex items-center gap-2 overflow-x-auto scrollbar-none pb-1 border-b border-slate-800/80">
        <button
          type="button"
          onClick={() => setActiveSubTab('groups')}
          className={`flex items-center gap-2 px-4 py-2 rounded-xl text-xs font-semibold border transition cursor-pointer whitespace-nowrap ${
            activeSubTab === 'groups'
              ? 'bg-emerald-500/12 border-emerald-500/40 text-white'
              : 'bg-[#111827] border-slate-800 text-slate-400 hover:text-white hover:border-slate-700'
          }`}
        >
          <QrCode className={`w-3.5 h-3.5 ${activeSubTab === 'groups' ? 'text-emerald-400' : 'text-slate-500'}`} />
          <span>Grupos & PULL</span>
          <span className="font-mono text-[10px] px-1.5 py-0.5 rounded-md bg-[#0b1120] border border-slate-800 text-slate-300">
            {groups.length}
          </span>
        </button>

        <button
          type="button"
          onClick={() => setActiveSubTab('pulls')}
          className={`flex items-center gap-2 px-4 py-2 rounded-xl text-xs font-semibold border transition cursor-pointer whitespace-nowrap ${
            activeSubTab === 'pulls'
              ? 'bg-amber-500/12 border-amber-500/40 text-white'
              : 'bg-[#111827] border-slate-800 text-slate-400 hover:text-white hover:border-slate-700'
          }`}
        >
          <ArrowDownToLine className={`w-3.5 h-3.5 ${activeSubTab === 'pulls' ? 'text-amber-400' : 'text-slate-500'}`} />
          <span>Tabla PULL</span>
          <span className="font-mono text-[10px] px-1.5 py-0.5 rounded-md bg-[#0b1120] border border-slate-800 text-slate-300">
            {pullTasks.length}
          </span>
        </button>

        <button
          type="button"
          onClick={() => setActiveSubTab('studio')}
          className={`flex items-center gap-2 px-4 py-2 rounded-xl text-xs font-semibold border transition cursor-pointer whitespace-nowrap ${
            activeSubTab === 'studio'
              ? 'bg-emerald-500/12 border-emerald-500/40 text-white'
              : 'bg-[#111827] border-slate-800 text-slate-400 hover:text-white hover:border-slate-700'
          }`}
        >
          <Sparkles className={`w-3.5 h-3.5 ${activeSubTab === 'studio' ? 'text-emerald-400' : 'text-slate-500'}`} />
          <span>Estudio de Reportes</span>
        </button>

        <button
          type="button"
          onClick={() => setActiveSubTab('history')}
          className={`flex items-center gap-2 px-4 py-2 rounded-xl text-xs font-semibold border transition cursor-pointer whitespace-nowrap ${
            activeSubTab === 'history'
              ? 'bg-emerald-500/12 border-emerald-500/40 text-white'
              : 'bg-[#111827] border-slate-800 text-slate-400 hover:text-white hover:border-slate-700'
          }`}
        >
          <Clock className={`w-3.5 h-3.5 ${activeSubTab === 'history' ? 'text-emerald-400' : 'text-slate-500'}`} />
          <span>Historial de Envíos</span>
          <span className="font-mono text-[10px] px-1.5 py-0.5 rounded-md bg-[#0b1120] border border-slate-800 text-slate-300">
            {dispatches.length}
          </span>
        </button>
      </div>

      {/* Feedback Banner */}
      {feedback && (
        <div
          className={`p-3.5 rounded-2xl border text-xs font-medium flex items-center justify-between shadow-lg ${
            feedback.type === 'success'
              ? 'bg-emerald-500/15 border-emerald-500/30 text-emerald-300'
              : 'bg-rose-500/15 border-rose-500/30 text-rose-300'
          }`}
        >
          <span>{feedback.message}</span>
          <button
            onClick={() => setFeedback(null)}
            className="text-slate-400 hover:text-white ml-3 text-xs cursor-pointer"
          >
            ✕
          </button>
        </div>
      )}

      {/* Sección 1: Catálogo de Grupos Corporativos y Códigos QR */}
      {activeSubTab === 'groups' && (
      <div className="bg-[#111827] border border-slate-800 rounded-2xl p-5 space-y-4">
        {/* Banner de Validación Paso 1: Requisito de Sesión WhatsApp Conectada */}
        {!loading && connectedInstances.length === 0 && (
          <div className="bg-amber-500/10 border border-amber-500/30 rounded-2xl p-4 flex flex-col sm:flex-row items-start sm:items-center justify-between gap-4 text-amber-200">
            <div className="flex items-center gap-3">
              <AlertTriangle className="w-5 h-5 text-amber-400 shrink-0" />
              <div>
                <h4 className="text-xs font-bold text-white">Paso 1 Requerido: No hay sesiones de WhatsApp conectadas</h4>
                <p className="text-xs text-amber-200/90 mt-0.5">
                  Para crear grupos de WhatsApp corporativos y generar códigos QR oficiales que funcionen, primero debes tener una sesión conectada con número escaneado en <strong>1️⃣ Sesiones WhatsApp & Red</strong>.
                </p>
              </div>
            </div>
          </div>
        )}

        <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-3">
          <div>
            <h3 className="text-sm font-bold text-white flex items-center gap-2">
              <QrCode className="w-4 h-4 text-sky-400" />
              Grupos de WhatsApp Administrados por el Bot ({groups.length})
            </h3>
            <p className="text-xs text-slate-400 mt-0.5">
              Los participantes se unen voluntariamente escaneando el QR oficial. El bot publica los reportes e imágenes directamente.
            </p>
          </div>
          <div className="flex items-center gap-2">
            <button
              onClick={() => {
                if (connectedInstances.length === 0) {
                  alert('No puedes crear un grupo porque no hay sesiones de WhatsApp conectadas. Ve a "1️⃣ Sesiones WhatsApp & Red" y escanea el código QR primero.');
                  return;
                }
                setCreateOpen(true);
              }}
              className="text-xs font-bold bg-emerald-500 hover:bg-emerald-400 text-slate-950 px-3.5 py-1.5 rounded-xl transition flex items-center gap-1.5 cursor-pointer shadow-md shadow-emerald-500/10"
            >
              <Plus className="w-3.5 h-3.5" /> Crear Nuevo Grupo
            </button>
            <button
              onClick={loadAll}
              className="text-xs text-slate-400 hover:text-white bg-slate-800 px-3 py-1.5 rounded-xl border border-slate-700 flex items-center gap-1.5 cursor-pointer"
            >
              <RefreshCw className={`w-3.5 h-3.5 ${loading ? 'animate-spin' : ''}`} />
              Refrescar
            </button>
          </div>
        </div>

        {groups.length === 0 ? (
          <div className="border border-dashed border-slate-800 rounded-2xl p-8 text-center space-y-3">
            <QrCode className="w-8 h-8 text-slate-600 mx-auto" />
            <p className="text-xs text-slate-400">
              Aún no has registrado ningún grupo corporativo de difusión en WhatsApp.
            </p>
            <button
              onClick={() => {
                if (connectedInstances.length === 0) {
                  alert('Para crear un grupo, primero debes conectar una sesión de WhatsApp escaneando el código QR en la pestaña 1.');
                  return;
                }
                setCreateOpen(true);
              }}
              className="inline-flex items-center gap-1.5 text-xs font-semibold bg-emerald-500/15 hover:bg-emerald-500/25 text-emerald-300 border border-emerald-500/30 px-3.5 py-2 rounded-xl transition cursor-pointer"
            >
              <Plus className="w-3.5 h-3.5" /> Crear Grupo en WhatsApp y Generar QR
            </button>
          </div>
        ) : (
          <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-3 gap-4">
            {groups.map((g) => {
              const isSelected = selectedGroupCode === g.group_code;
              const isConfirmed = Boolean(g.group_jid && !g.group_jid.startsWith('sandbox_') && g.group_jid.endsWith('@g.us'));
              return (
                <div
                  key={g.group_code}
                  onClick={() => setSelectedGroupCode(g.group_code)}
                  className={`rounded-2xl border p-4 transition cursor-pointer flex flex-col justify-between gap-3 ${
                    isSelected
                      ? 'bg-slate-800/90 border-sky-500/50 ring-1 ring-sky-500/30'
                      : 'bg-slate-950/60 border-slate-800 hover:border-slate-700'
                  }`}
                >
                  <div className="space-y-2">
                    <div className="flex items-start justify-between gap-2">
                      <div>
                        <h4 className="text-sm font-bold text-white">{g.subject}</h4>
                        <div className="flex flex-wrap items-center gap-1 mt-1 font-mono text-[10px]">
                          <span className="text-sky-400 bg-sky-500/10 px-2 py-0.5 rounded border border-sky-500/20">
                            ID: {g.group_code}
                          </span>
                          {g.client_code && g.client_code !== 'global' && (
                            <span className="text-amber-300 bg-amber-500/10 px-2 py-0.5 rounded border border-amber-500/20">
                              ISP: {g.client_code}
                            </span>
                          )}
                        </div>
                      </div>
                      {isConfirmed && g.qr_base64 && (
                        <img
                          src={g.qr_base64}
                          alt="QR"
                          onClick={(e) => {
                            e.stopPropagation();
                            setSelectedQrGroup(g);
                          }}
                          className="w-12 h-12 rounded-lg border border-white bg-white p-0.5 shrink-0 hover:scale-105 transition"
                          title="Clic para ampliar QR y enviar por correo"
                        />
                      )}
                    </div>

                    <p className="text-xs text-slate-400 line-clamp-2">
                      {g.description || 'Canal oficial de difusión corporativa'}
                    </p>

                    <div className="flex flex-wrap items-center gap-1.5 text-[10px] font-mono pt-1">
                      <span className={`px-2 py-0.5 rounded flex items-center gap-1 ${
                        g.announce_only
                          ? 'bg-emerald-500/10 text-emerald-300 border border-emerald-500/20'
                          : 'bg-purple-500/10 text-purple-300 border border-purple-500/20'
                      }`}>
                        {g.announce_only ? (
                          <>
                            <Lock className="w-2.5 h-2.5" /> Solo Bot Escribe
                          </>
                        ) : (
                          <>
                            <MessageSquare className="w-2.5 h-2.5" /> Comentarios Abiertos
                          </>
                        )}
                      </span>
                      {isConfirmed ? (
                        <span className="bg-emerald-500/15 text-emerald-300 border border-emerald-500/30 px-2 py-0.5 rounded flex items-center gap-1" title={`WhatsApp JID: ${g.group_jid}`}>
                          <Check className="w-2.5 h-2.5 text-emerald-400" /> WhatsApp Oficial
                        </span>
                      ) : (
                        <span className="bg-amber-500/15 text-amber-300 border border-amber-500/30 px-2 py-0.5 rounded flex items-center gap-1">
                          No Confirmado
                        </span>
                      )}
                      <span className="bg-slate-900 text-slate-300 border border-slate-800 px-2 py-0.5 rounded flex items-center gap-1" title="Número que administra el grupo y tiene permisos de envío">
                        👑 Admin: <strong className="text-white">{getInstanceDisplay(g.instance_name)}</strong>
                      </span>
                    </div>
                  </div>

                  {/* Barra de Acciones del Grupo */}
                  <div className="pt-2 border-t border-slate-800/80 flex flex-wrap items-center justify-between gap-1.5">
                    <div className="flex flex-wrap items-center gap-1.5">
                      {isConfirmed && g.invite_url ? (
                        <button
                          type="button"
                          onClick={(e) => {
                            e.stopPropagation();
                            setSelectedQrGroup(g);
                          }}
                          className="evo-btn-secondary text-[11px] py-1.5 px-2.5 flex items-center gap-1 cursor-pointer"
                          title="Ver código QR oficial y enlace"
                        >
                          <QrCode className="w-3.5 h-3.5 text-sky-400" /> QR & Enlace
                        </button>
                      ) : (
                        <span className="text-[10px] text-amber-400 font-mono py-1 px-2 bg-amber-500/10 border border-amber-500/20 rounded">
                          QR Pendiente
                        </span>
                      )}

                      <button
                        type="button"
                        onClick={(e) => {
                          e.stopPropagation();
                          setMembersGroup(g);
                        }}
                        className="evo-btn-secondary text-[11px] py-1.5 px-2.5 flex items-center gap-1 cursor-pointer"
                        title="Ver miembros, asignar admins o eliminar participantes"
                      >
                        <Users className="w-3.5 h-3.5 text-sky-400" /> Miembros{Array.isArray(g.participants) && g.participants.length > 0 ? ` (${g.participants.length})` : ''}
                      </button>

                      <button
                        type="button"
                        onClick={(e) => {
                          e.stopPropagation();
                          setSelectedGroupCode(g.group_code);
                          setActiveSubTab('studio');
                          setTimeout(() => {
                            const el = document.getElementById('broadcast-publisher-studio');
                            if (el) el.scrollIntoView({ behavior: 'smooth' });
                          }, 50);
                        }}
                        className="evo-btn-primary text-[11px] py-1.5 px-2.5 flex items-center gap-1 cursor-pointer"
                        title="Probar publicación manual inmediata"
                      >
                        <Zap className="w-3.5 h-3.5" /> Probar Envío
                      </button>

                      <button
                        type="button"
                        onClick={(e) => {
                          e.stopPropagation();
                          setSelectedApiGroup(g);
                        }}
                        className="evo-btn-secondary text-[11px] py-1.5 px-2.5 flex items-center gap-1 cursor-pointer"
                        title="Ver consola de envío PUSH desde tu servidor externo"
                      >
                        <ArrowUpFromLine className="w-3.5 h-3.5 text-sky-400" /> Envío PUSH (API)
                      </button>

                      <button
                        type="button"
                        onClick={(e) => {
                          e.stopPropagation();
                          handleOpenPullModal(g);
                        }}
                        className="evo-btn-secondary text-[11px] py-1.5 px-2.5 flex items-center gap-1 cursor-pointer"
                        title="Programar tarea de consulta PULL a tu plataforma externa"
                      >
                        <ArrowDownToLine className="w-3.5 h-3.5 text-amber-400" /> + Tarea PULL
                      </button>

                      <button
                        type="button"
                        onClick={(e) => {
                          e.stopPropagation();
                          handleOpenDesignModal();
                        }}
                        className="evo-btn-secondary text-[11px] py-1.5 px-2.5 flex items-center gap-1 cursor-pointer"
                        title="Abrir Caja Única de Diseño HTML/CSS/JS con Gráficos"
                      >
                        <Layout className="w-3.5 h-3.5 text-emerald-400" /> Caja de Diseño
                      </button>
                    </div>

                    <div className="flex items-center gap-1 ml-auto">
                      {g.invite_url && (
                        <button
                          type="button"
                          onClick={(e) => {
                            e.stopPropagation();
                            copyToClipboard(g.invite_url || '', `url_${g.group_code}`);
                          }}
                          className="p-1.5 rounded-lg bg-slate-900 hover:bg-slate-800 text-slate-300 border border-slate-800 cursor-pointer"
                          title="Copiar enlace oficial de WhatsApp"
                        >
                          {copiedKey === `url_${g.group_code}` ? (
                            <Check className="w-3.5 h-3.5 text-emerald-400" />
                          ) : (
                            <Copy className="w-3.5 h-3.5" />
                          )}
                        </button>
                      )}
                      <button
                        type="button"
                        onClick={(e) => {
                          e.stopPropagation();
                          setEditingGroup(g);
                        }}
                        className="p-1.5 rounded-lg bg-slate-900 hover:bg-sky-500/20 text-slate-400 hover:text-sky-400 border border-slate-800 hover:border-sky-500/30 cursor-pointer"
                        title="Configurar / Editar nombre y empresa asignada"
                      >
                        <Pencil className="w-3.5 h-3.5" />
                      </button>
                      <button
                        type="button"
                        onClick={(e) => {
                          e.stopPropagation();
                          handleDeleteGroup(g.group_code);
                        }}
                        className="p-1.5 rounded-lg bg-slate-900 hover:bg-rose-500/20 text-slate-400 hover:text-rose-400 border border-slate-800 hover:border-rose-500/30 cursor-pointer"
                        title="Eliminar grupo del catálogo"
                      >
                        <Trash2 className="w-3.5 h-3.5" />
                      </button>
                    </div>
                  </div>

                  {/* Sección de Cards Únicos: Tareas Programadas de Consulta (PULL) para este Grupo */}
                  {(() => {
                    const groupTasks = pullTasks.filter((t) => t.group_code === g.group_code);
                    return (
                      <div className="mt-3 pt-3 border-t border-slate-800/80 space-y-2">
                        <div className="flex items-center justify-between">
                          <h5 className="text-[11px] font-bold text-amber-400 uppercase tracking-wider flex items-center gap-1.5">
                            <Clock className="w-3.5 h-3.5 text-amber-400" />
                            Tareas PULL Programadas ({groupTasks.length})
                          </h5>
                          <button
                            type="button"
                            onClick={(e) => {
                              e.stopPropagation();
                              handleOpenPullModal(g);
                            }}
                            className="text-[10px] font-semibold text-amber-300 hover:text-amber-200 bg-amber-500/10 hover:bg-amber-500/20 border border-amber-500/30 px-2 py-0.5 rounded-md flex items-center gap-1 cursor-pointer transition"
                          >
                            <Plus className="w-3 h-3" /> Añadir Consulta
                          </button>
                        </div>

                        {groupTasks.length === 0 ? (
                          <div className="bg-slate-900/40 border border-dashed border-slate-800 rounded-xl p-2.5 flex flex-col sm:flex-row items-center justify-between gap-2 text-xs">
                            <span className="text-slate-400 text-[11px]">
                              Sin tareas PULL. Consulta endpoints externos a horas programadas (ej: 08:30 AM).
                            </span>
                            <button
                              type="button"
                              onClick={(e) => {
                                e.stopPropagation();
                                handleOpenPullModal(g);
                              }}
                              className="text-[10px] font-semibold text-amber-300 bg-amber-500/10 hover:bg-amber-500/20 border border-amber-500/20 px-2 py-0.5 rounded flex items-center gap-1 cursor-pointer"
                            >
                              <Plus className="w-3 h-3" /> Configurar
                            </button>
                          </div>
                        ) : (
                          <div className="grid grid-cols-1 gap-2">
                            {groupTasks.map((task) => (
                              <div
                                key={task.task_code}
                                onClick={(e) => e.stopPropagation()}
                                className="bg-slate-900/90 border border-slate-800 hover:border-slate-700 rounded-xl p-3 space-y-2 transition text-left shadow-sm"
                              >
                                {/* Fila Superior: Horario, Días y Switch Activo/Pausa */}
                                <div className="flex items-center justify-between gap-2">
                                  <div className="flex items-center gap-1.5 flex-wrap">
                                    <span className="bg-amber-500/20 text-amber-300 border border-amber-500/40 text-[11px] font-mono font-bold px-2 py-0.5 rounded-md flex items-center gap-1">
                                      ⏰ {task.schedule_time} hrs
                                    </span>
                                    <span className="text-[10px] font-mono text-slate-300 bg-slate-800 px-2 py-0.5 rounded">
                                      {task.schedule_days === '1,2,3,4,5,6,7' ? 'Todos los días' : `Días: ${task.schedule_days}`}
                                    </span>
                                    <span className="text-[10px] text-sky-400 bg-sky-500/10 border border-sky-500/20 px-1.5 py-0.5 rounded font-mono">
                                      Tpl: {task.template_code}
                                    </span>
                                  </div>
                                  <button
                                    type="button"
                                    onClick={() => handleTogglePullTask(task)}
                                    className={`text-[10px] font-bold px-2.5 py-0.5 rounded-full border transition flex items-center gap-1 cursor-pointer ${
                                      task.is_active
                                        ? 'bg-emerald-500/20 text-emerald-300 border-emerald-500/40 hover:bg-emerald-500/30'
                                        : 'bg-slate-800 text-slate-400 border-slate-700 hover:bg-slate-700'
                                    }`}
                                    title="Alternar estado activo/pausa"
                                  >
                                    {task.is_active ? '🟢 Activa' : '⏸ Pausada'}
                                  </button>
                                </div>

                                {/* Nombre y Endpoint URL */}
                                <div>
                                  <div className="text-xs font-bold text-white flex items-center gap-1.5">
                                    <span>{task.name}</span>
                                  </div>
                                  <div className="flex items-center gap-1.5 mt-1 font-mono text-[10px] text-slate-300 bg-slate-950/70 p-1.5 rounded-lg border border-slate-800">
                                    <span className="text-purple-400 font-bold shrink-0">[{task.http_method}]</span>
                                    <span className="truncate flex-1" title={task.endpoint_url}>{task.endpoint_url}</span>
                                    <button
                                      type="button"
                                      onClick={() => copyToClipboard(task.endpoint_url, `url_${task.task_code}`)}
                                      className="p-1 hover:text-white shrink-0 text-slate-400 cursor-pointer"
                                      title="Copiar URL"
                                    >
                                      {copiedKey === `url_${task.task_code}` ? (
                                        <Check className="w-3 h-3 text-emerald-400" />
                                      ) : (
                                        <Copy className="w-3 h-3" />
                                      )}
                                    </button>
                                  </div>
                                </div>

                                {/* Pie de la Card: Última Ejecución y Botones de Acción */}
                                <div className="flex flex-wrap items-center justify-between gap-2 pt-1.5 border-t border-slate-800/60 text-[10px]">
                                  <div className="flex items-center gap-1">
                                    {task.last_run_status === 'success' ? (
                                      <span className="text-emerald-400 flex items-center gap-1 font-mono" title={task.last_run_result || ''}>
                                        ✔ Último: {task.last_run_at?.slice(0, 16).replace('T', ' ') || 'OK'}
                                      </span>
                                    ) : task.last_run_status === 'error' ? (
                                      <span className="text-rose-400 flex items-center gap-1 font-mono" title={task.last_run_result || ''}>
                                        ✖ Error: {task.last_run_at?.slice(0, 16).replace('T', ' ') || 'Fallo'}
                                      </span>
                                    ) : (
                                      <span className="text-slate-500 font-mono">
                                        ⚪ Sin ejecuciones registradas
                                      </span>
                                    )}
                                  </div>

                                  <div className="flex items-center gap-1.5">
                                    <button
                                      type="button"
                                      disabled={runningTaskId === task.task_code}
                                      onClick={() => handleRunPullTask(task)}
                                      className="bg-amber-500/20 hover:bg-amber-500/30 text-amber-300 border border-amber-500/40 px-2 py-1 rounded-md text-[10px] font-bold flex items-center gap-1 transition cursor-pointer disabled:opacity-50"
                                      title="Ejecutar consulta ahora y enviar al grupo de WhatsApp"
                                    >
                                      {runningTaskId === task.task_code ? (
                                        <RefreshCw className="w-3 h-3 animate-spin text-amber-300" />
                                      ) : (
                                        <Play className="w-3 h-3 text-amber-400" />
                                      )}
                                      Ejecutar Ahora
                                    </button>
                                    <button
                                      type="button"
                                      onClick={() => handleOpenPullModal(g, task)}
                                      className="p-1 rounded-md bg-slate-800 hover:bg-slate-700 text-slate-300 border border-slate-700 cursor-pointer"
                                      title="Editar tarea PULL"
                                    >
                                      <Edit2 className="w-3 h-3" />
                                    </button>
                                    <button
                                      type="button"
                                      onClick={() => handleDeletePullTask(task.task_code)}
                                      className="p-1 rounded-md bg-slate-800 hover:bg-rose-500/20 text-slate-400 hover:text-rose-400 border border-slate-700 cursor-pointer"
                                      title="Eliminar tarea"
                                    >
                                      <Trash2 className="w-3 h-3" />
                                    </button>
                                  </div>
                                </div>
                              </div>
                            ))}
                          </div>
                        )}
                      </div>
                    );
                  })()}
                </div>
              );
            })}
          </div>
        )}
      </div>
      )}

      {/* Sección 2: Tabla Consolidada de Tareas PULL */}
      {activeSubTab === 'pulls' && (
        <div className="bg-[#111827] border border-slate-800 rounded-2xl p-5 space-y-4">
          <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-3">
            <div>
              <h3 className="text-sm font-bold text-white flex items-center gap-2">
                <ArrowDownToLine className="w-4 h-4 text-amber-400" />
                Consultas Automáticas PULL ({pullTasks.length})
              </h3>
              <p className="text-[11px] text-slate-400 mt-0.5">
                Hora Chile (<span className="font-mono text-amber-300">America/Santiago</span>). Pulsa <strong className="text-amber-300">Ejecutar y Enviar</strong> para consultar el endpoint y publicar al instante en el grupo de WhatsApp.
              </p>
            </div>
            <div className="flex items-center gap-2 shrink-0">
              {groups.length > 0 && (
                <button
                  type="button"
                  onClick={() => handleOpenPullModal(groups[0])}
                  className="bg-amber-500/15 hover:bg-amber-500/25 text-amber-300 border border-amber-500/40 text-xs font-semibold px-3 py-1.5 rounded-xl flex items-center gap-1.5 cursor-pointer transition"
                >
                  <Plus className="w-3.5 h-3.5" />
                  Nueva Consulta PULL
                </button>
              )}
              <button
                type="button"
                onClick={loadAll}
                className="evo-btn-secondary text-xs px-3 py-1.5 rounded-xl flex items-center gap-1.5 cursor-pointer"
              >
                <RefreshCw className={`w-3.5 h-3.5 ${loading ? 'animate-spin' : ''}`} />
                Refrescar
              </button>
            </div>
          </div>

          {pullTasks.length === 0 ? (
            <div className="bg-[#0b1120] border border-dashed border-slate-800 rounded-xl p-8 text-center space-y-2">
              <p className="text-xs text-slate-400">
                No hay tareas PULL registradas todavía.
              </p>
              {groups.length > 0 && (
                <button
                  type="button"
                  onClick={() => handleOpenPullModal(groups[0])}
                  className="inline-flex items-center gap-1.5 text-xs font-semibold text-amber-300 bg-amber-500/10 hover:bg-amber-500/20 border border-amber-500/30 px-3 py-1.5 rounded-xl cursor-pointer transition"
                >
                  <Plus className="w-3.5 h-3.5" /> Crear primera consulta PULL
                </button>
              )}
            </div>
          ) : (
            <>
              {/* Vista Tarjetas en Móvil (< md) */}
              <div className="md:hidden space-y-3">
                {pullTasks.map((task) => {
                  const targetGroup = groups.find((g) => g.group_code === task.group_code);
                  return (
                    <div
                      key={task.task_code}
                      className="bg-[#0b1120] border border-slate-800 rounded-xl p-3.5 space-y-2.5"
                    >
                      <div className="flex items-start justify-between gap-2">
                        <div>
                          <div className="text-xs font-bold text-white">{task.name}</div>
                          <div className="text-[11px] text-sky-400 font-mono mt-0.5">
                            {targetGroup?.subject || task.group_code}
                          </div>
                        </div>
                        <button
                          type="button"
                          onClick={() => handleTogglePullTask(task)}
                          className={`text-[10px] font-bold px-2.5 py-0.5 rounded-full border cursor-pointer shrink-0 ${
                            task.is_active
                              ? 'bg-emerald-500/20 text-emerald-300 border-emerald-500/40'
                              : 'bg-slate-800 text-slate-400 border-slate-700'
                          }`}
                        >
                          {task.is_active ? '🟢 Activa' : '⏸ Pausada'}
                        </button>
                      </div>

                      <div className="flex items-center gap-1.5 font-mono text-[10px] text-slate-300 bg-slate-950/70 p-1.5 rounded-lg border border-slate-800">
                        <span className="text-purple-400 font-bold shrink-0">[{task.http_method}]</span>
                        <span className="truncate flex-1">{task.endpoint_url}</span>
                      </div>

                      <div className="flex flex-wrap items-center gap-1.5 text-[10px]">
                        <span className="bg-amber-500/20 text-amber-300 border border-amber-500/40 font-mono font-bold px-2 py-0.5 rounded-md">
                          ⏰ {task.schedule_time} hrs
                        </span>
                        <span className="font-mono text-slate-400 bg-slate-900 px-2 py-0.5 rounded">
                          {task.schedule_days === '1,2,3,4,5,6,7' ? 'Todos los días' : `Días: ${task.schedule_days}`}
                        </span>
                      </div>

                      <div className="flex items-center justify-between gap-2 pt-2 border-t border-slate-800/80">
                        <span className="text-[10px] font-mono text-slate-400">
                          {task.last_run_status === 'success'
                            ? `✔ ${task.last_run_at?.slice(0, 16).replace('T', ' ') || 'OK'}`
                            : task.last_run_status === 'error'
                            ? `✖ ${task.last_run_at?.slice(0, 16).replace('T', ' ') || 'Error'}`
                            : '⚪ Sin ejecuciones'}
                        </span>
                        <div className="flex items-center gap-1.5">
                          <button
                            type="button"
                            disabled={runningTaskId === task.task_code}
                            onClick={() => handleRunPullTask(task)}
                            className="bg-amber-500/20 hover:bg-amber-500/30 text-amber-300 border border-amber-500/40 px-2.5 py-1 rounded-lg text-[11px] font-bold flex items-center gap-1 cursor-pointer disabled:opacity-50"
                          >
                            {runningTaskId === task.task_code ? (
                              <RefreshCw className="w-3 h-3 animate-spin" />
                            ) : (
                              <Play className="w-3 h-3" />
                            )}
                            Ejecutar y Enviar
                          </button>
                          {targetGroup && (
                            <button
                              type="button"
                              onClick={() => handleOpenPullModal(targetGroup, task)}
                              className="p-1.5 rounded-lg bg-slate-800 hover:bg-slate-700 text-slate-300 border border-slate-700 cursor-pointer"
                              title="Editar tarea PULL"
                            >
                              <Edit2 className="w-3 h-3" />
                            </button>
                          )}
                          <button
                            type="button"
                            onClick={() => handleDeletePullTask(task.task_code)}
                            className="p-1.5 rounded-lg bg-slate-800 hover:bg-rose-500/20 text-slate-400 hover:text-rose-400 border border-slate-700 cursor-pointer"
                            title="Eliminar tarea"
                          >
                            <Trash2 className="w-3 h-3" />
                          </button>
                        </div>
                      </div>
                    </div>
                  );
                })}
              </div>

              {/* Vista Tabla en Desktop (md+) */}
              <div className="hidden md:block overflow-x-auto">
                <table className="w-full text-left border-collapse text-xs">
                  <thead>
                    <tr className="border-b border-slate-800 text-[11px] text-slate-400 uppercase">
                      <th className="py-2.5 px-3">Tarea & Endpoint</th>
                      <th className="py-2.5 px-3">Grupo WhatsApp</th>
                      <th className="py-2.5 px-3">Horarios (Chile)</th>
                      <th className="py-2.5 px-3">Estado</th>
                      <th className="py-2.5 px-3">Última Ejecución</th>
                      <th className="py-2.5 px-3 text-right">Acciones</th>
                    </tr>
                  </thead>
                  <tbody className="divide-y divide-slate-800/70">
                    {pullTasks.map((task) => {
                      const targetGroup = groups.find((g) => g.group_code === task.group_code);
                      return (
                        <tr key={task.task_code} className="hover:bg-slate-900/50 transition">
                          <td className="py-3 px-3 max-w-[280px]">
                            <div className="font-bold text-white flex items-center gap-1.5">
                              <span className="truncate">{task.name}</span>
                              <span className="text-[10px] font-mono text-sky-400 bg-sky-500/10 border border-sky-500/20 px-1.5 py-0.5 rounded shrink-0">
                                {task.template_code}
                              </span>
                            </div>
                            <div className="flex items-center gap-1.5 mt-1 font-mono text-[10px] text-slate-400">
                              <span className="text-purple-400 font-bold shrink-0">[{task.http_method}]</span>
                              <span className="truncate" title={task.endpoint_url}>
                                {task.endpoint_url}
                              </span>
                              <button
                                type="button"
                                onClick={() => copyToClipboard(task.endpoint_url, `tbl_url_${task.task_code}`)}
                                className="p-0.5 hover:text-white shrink-0 text-slate-500 cursor-pointer"
                                title="Copiar URL"
                              >
                                {copiedKey === `tbl_url_${task.task_code}` ? (
                                  <Check className="w-3 h-3 text-emerald-400" />
                                ) : (
                                  <Copy className="w-3 h-3" />
                                )}
                              </button>
                            </div>
                          </td>

                          <td className="py-3 px-3">
                            <div className="font-semibold text-slate-200">
                              {targetGroup?.subject || 'Grupo desconocido'}
                            </div>
                            <div className="font-mono text-[10px] text-sky-400 mt-0.5">
                              {task.group_code}
                            </div>
                          </td>

                          <td className="py-3 px-3">
                            <div className="inline-flex items-center gap-1 bg-amber-500/15 text-amber-300 border border-amber-500/30 font-mono font-bold text-[11px] px-2 py-0.5 rounded-md">
                              ⏰ {task.schedule_time}
                            </div>
                            <div className="text-[10px] font-mono text-slate-400 mt-1">
                              {task.schedule_days === '1,2,3,4,5,6,7' ? 'Todos los días' : `Días: ${task.schedule_days}`}
                            </div>
                          </td>

                          <td className="py-3 px-3">
                            <button
                              type="button"
                              onClick={() => handleTogglePullTask(task)}
                              className={`text-[10px] font-bold px-2.5 py-1 rounded-full border transition cursor-pointer ${
                                task.is_active
                                  ? 'bg-emerald-500/20 text-emerald-300 border-emerald-500/40 hover:bg-emerald-500/30'
                                  : 'bg-slate-800 text-slate-400 border-slate-700 hover:bg-slate-700'
                              }`}
                              title="Alternar estado activo/pausa"
                            >
                              {task.is_active ? '🟢 Activa' : '⏸ Pausada'}
                            </button>
                          </td>

                          <td className="py-3 px-3 font-mono text-[11px]">
                            {task.last_run_status === 'success' ? (
                              <span
                                className="text-emerald-400 flex items-center gap-1"
                                title={task.last_run_result || ''}
                              >
                                ✔ {task.last_run_at?.slice(0, 16).replace('T', ' ') || 'OK'}
                              </span>
                            ) : task.last_run_status === 'error' ? (
                              <span
                                className="text-rose-400 flex items-center gap-1"
                                title={task.last_run_result || ''}
                              >
                                ✖ {task.last_run_at?.slice(0, 16).replace('T', ' ') || 'Error'}
                              </span>
                            ) : (
                              <span className="text-slate-500">⚪ Sin ejecuciones</span>
                            )}
                          </td>

                          <td className="py-3 px-3">
                            <div className="flex items-center justify-end gap-1.5">
                              <button
                                type="button"
                                disabled={runningTaskId === task.task_code}
                                onClick={() => handleRunPullTask(task)}
                                className="bg-amber-500/20 hover:bg-amber-500/30 text-amber-300 border border-amber-500/40 px-2.5 py-1.5 rounded-lg text-[11px] font-bold flex items-center gap-1.5 transition cursor-pointer disabled:opacity-50 whitespace-nowrap"
                                title="Consultar endpoint ahora y enviar resultado al grupo de WhatsApp"
                              >
                                {runningTaskId === task.task_code ? (
                                  <RefreshCw className="w-3.5 h-3.5 animate-spin text-amber-300" />
                                ) : (
                                  <Play className="w-3.5 h-3.5 text-amber-400" />
                                )}
                                Ejecutar y Enviar
                              </button>
                              {targetGroup && (
                                <button
                                  type="button"
                                  onClick={() => handleOpenPullModal(targetGroup, task)}
                                  className="p-1.5 rounded-lg bg-slate-800 hover:bg-slate-700 text-slate-300 border border-slate-700 cursor-pointer"
                                  title="Editar tarea PULL"
                                >
                                  <Edit2 className="w-3.5 h-3.5" />
                                </button>
                              )}
                              <button
                                type="button"
                                onClick={() => handleDeletePullTask(task.task_code)}
                                className="p-1.5 rounded-lg bg-slate-800 hover:bg-rose-500/20 text-slate-400 hover:text-rose-400 border border-slate-700 cursor-pointer"
                                title="Eliminar tarea"
                              >
                                <Trash2 className="w-3.5 h-3.5" />
                              </button>
                            </div>
                          </td>
                        </tr>
                      );
                    })}
                  </tbody>
                </table>
              </div>
            </>
          )}
        </div>
      )}

      {/* Sección 2: Estudio de Reportes (JSON o HTML -> Imagen PNG + WhatsApp) */}
      {activeSubTab === 'studio' && (
      <div className="grid grid-cols-1 lg:grid-cols-12 gap-6">
        {/* Panel Izquierdo: Configurador del Payload JSON / HTML */}
        <div className="lg:col-span-6 bg-[#111827] border border-slate-800 rounded-2xl p-5 space-y-4">
          <div className="flex items-center justify-between">
            <div>
              <h3 className="text-sm font-bold text-white flex items-center gap-2">
                <Sparkles className="w-4 h-4 text-emerald-400" />
                2. Generador de Reporte (JSON / HTML ➔ Imagen PNG)
              </h3>
              <p className="text-xs text-slate-400 mt-0.5">
                Simula el payload que enviará tu plataforma externa a <code className="text-emerald-300">POST /v1/broadcast/publish</code>
              </p>
            </div>
          </div>

          <div className="grid grid-cols-1 sm:grid-cols-2 gap-3">
            <div>
              <label className="block text-[11px] font-semibold text-slate-400 mb-1">
                Grupo Destino
              </label>
              <select
                value={selectedGroupCode}
                onChange={(e) => setSelectedGroupCode(e.target.value)}
                className="w-full bg-slate-950 border border-slate-800 rounded-xl px-3 py-2 text-xs text-white focus:outline-none focus:border-sky-500"
              >
                <option value="">-- Seleccionar grupo --</option>
                {groups.map((g) => (
                  <option key={g.group_code} value={g.group_code}>
                    {g.subject} ({g.group_code})
                  </option>
                ))}
              </select>
            </div>

            <div>
              <label className="block text-[11px] font-semibold text-slate-400 mb-1">
                Formato de Envío al Grupo
              </label>
              <select
                value={sendMode}
                onChange={(e) => setSendMode(e.target.value as any)}
                className="w-full bg-slate-950 border border-slate-800 rounded-xl px-3 py-2 text-xs text-white focus:outline-none focus:border-sky-500"
              >
                <option value="both">🖼️ Imagen PNG + Caption de Texto (Híbrido)</option>
                <option value="image">🖼️ Solo Imagen PNG</option>
                <option value="text">📝 Solo Texto con Plantilla</option>
              </select>
            </div>
          </div>

          {/* Selector de entrada: JSON o HTML */}
          <div className="flex items-center justify-between border-b border-slate-800 pb-2">
            <div className="flex items-center gap-1.5">
              <button
                type="button"
                onClick={() => setInputMode('json')}
                className={`px-3 py-1.5 rounded-lg text-xs font-semibold flex items-center gap-1.5 cursor-pointer transition ${
                  inputMode === 'json'
                    ? 'bg-emerald-500/15 text-emerald-300 border border-emerald-500/30'
                    : 'text-slate-400 hover:text-white'
                }`}
              >
                <Code className="w-3.5 h-3.5" /> Payload JSON
              </button>
              <button
                type="button"
                onClick={() => setInputMode('html')}
                className={`px-3 py-1.5 rounded-lg text-xs font-semibold flex items-center gap-1.5 cursor-pointer transition ${
                  inputMode === 'html'
                    ? 'bg-sky-500/15 text-sky-300 border border-sky-500/30'
                    : 'text-slate-400 hover:text-white'
                }`}
              >
                <FileText className="w-3.5 h-3.5" /> Bloque HTML
              </button>
            </div>

            {templates.length > 0 && inputMode === 'json' && (
              <select
                value={selectedTemplateCode}
                onChange={(e) => {
                  const code = e.target.value;
                  setSelectedTemplateCode(code);
                  const found = templates.find((t) => t.template_code === code);
                  if (found && found.sample_payload && Object.keys(found.sample_payload).length > 0) {
                    setJsonPayloadText(JSON.stringify(found.sample_payload, null, 2));
                  }
                }}
                className="bg-slate-950 border border-slate-800 rounded-lg px-2.5 py-1 text-[11px] text-slate-300"
              >
                {templates.map((t) => (
                  <option key={t.template_code} value={t.template_code}>
                    Plantilla: {t.name}
                  </option>
                ))}
              </select>
            )}
          </div>

          {inputMode === 'json' ? (
            <div>
              <textarea
                rows={10}
                value={jsonPayloadText}
                onChange={(e) => setJsonPayloadText(e.target.value)}
                className="w-full bg-slate-950 border border-slate-800 rounded-xl p-3 font-mono text-xs text-emerald-300 focus:outline-none focus:border-emerald-500/50"
              />
              <p className="text-[11px] text-slate-500 mt-1">
                Cualquier porcentaje (<code className="text-slate-300">92%</code>, <code className="text-slate-300">91.5%</code>) dibuja automáticamente su barra de progreso y semáforo de color.
              </p>
            </div>
          ) : (
            <div>
              <textarea
                rows={10}
                value={customHtmlText}
                onChange={(e) => setCustomHtmlText(e.target.value)}
                className="w-full bg-slate-950 border border-slate-800 rounded-xl p-3 font-mono text-xs text-sky-300 focus:outline-none focus:border-sky-500/50"
              />
              <p className="text-[11px] text-slate-500 mt-1">
                Soporta etiquetas <code className="text-slate-300">&lt;h1&gt;</code>, <code className="text-slate-300">&lt;h2&gt;</code>, <code className="text-slate-300">&lt;table&gt;&lt;tr&gt;&lt;td&gt;</code>, <code className="text-slate-300">&lt;p&gt;</code> y <code className="text-slate-300">&lt;li&gt;</code>.
              </p>
            </div>
          )}

          <div className="flex flex-wrap items-center gap-3 pt-1">
            <button
              type="button"
              onClick={handlePreview}
              disabled={previewLoading}
              className="flex-1 bg-slate-800 hover:bg-slate-700 text-white border border-slate-700 text-xs font-semibold py-2.5 px-4 rounded-xl flex items-center justify-center gap-2 transition cursor-pointer disabled:opacity-50"
            >
              <Eye className="w-4 h-4 text-sky-400" />
              {previewLoading ? 'Renderizando PNG...' : 'Previsualizar Imagen PNG'}
            </button>
            <button
              type="button"
              onClick={handlePublish}
              disabled={publishLoading}
              className="flex-1 bg-gradient-to-r from-emerald-500 to-teal-500 hover:from-emerald-400 hover:to-teal-400 text-slate-950 text-xs font-bold py-2.5 px-4 rounded-xl shadow-lg shadow-emerald-500/15 flex items-center justify-center gap-2 transition cursor-pointer disabled:opacity-50"
            >
              <Send className="w-4 h-4" />
              {publishLoading ? 'Publicando...' : 'Publicar en Grupo WhatsApp'}
            </button>
          </div>

          {/* Ejemplo de integración API Externa */}
          <div className="bg-slate-950/90 border border-slate-800/90 rounded-xl p-3.5 space-y-2">
            <div className="flex items-center justify-between">
              <span className="text-[11px] font-bold text-slate-300 font-mono">
                Endpoint para tu Plataforma Externa (PUSH):
              </span>
              <button
                type="button"
                onClick={() =>
                  copyToClipboard(
                    `POST ${typeof window !== 'undefined' ? window.location.origin : 'https://gateway-evoapi.vinzer.cl'}/v1/broadcast/publish\nHeaders: { "X-Api-Key": "<TU_API_KEY>" }\nBody: ${JSON.stringify(
                      {
                        group_code: selectedGroupCode || 'grp_asistencia_sedes',
                        mode: sendMode,
                        data: {
                          Fecha: '28/11/2026',
                          'Asistencia Macaya': '92%',
                          'Asistencia Diego Portales': '91.5%',
                        },
                      },
                      null,
                      2
                    )}`,
                    'curl_snippet'
                  )
                }
                className="text-[10px] font-mono text-sky-400 hover:text-sky-300 flex items-center gap-1 cursor-pointer"
              >
                {copiedKey === 'curl_snippet' ? <Check className="w-3 h-3" /> : <Copy className="w-3 h-3" />}
                Copiar Ejemplo
              </button>
            </div>
            <pre className="text-[10px] font-mono text-slate-400 overflow-x-auto">
{`POST ${typeof window !== 'undefined' ? window.location.origin : 'https://gateway-evoapi.vinzer.cl'}/v1/broadcast/publish
Headers: X-Api-Key: <API_KEY_DE_PLATAFORMA>
{
  "group_code": "${selectedGroupCode || 'grp_asistencia_sedes'}",
  "mode": "${sendMode}",
  "data": { "Fecha": "28/11/2026", "Asistencia Macaya": "92%", "Asistencia Diego Portales": "91.5%" }
}`}
            </pre>
          </div>
        </div>

        {/* Panel Derecho: Vista Previa en Vivo de la Imagen PNG y Caption */}
        <div className="lg:col-span-6 bg-slate-900/80 border border-slate-800 rounded-2xl p-5 flex flex-col justify-between space-y-4">
          <div className="flex items-center justify-between">
            <div>
              <h3 className="text-sm font-bold text-white flex items-center gap-2">
                <ImageIcon className="w-4 h-4 text-amber-400" />
                Vista Previa de lo que Recibe el Grupo en WhatsApp
              </h3>
              <p className="text-xs text-slate-400 mt-0.5">
                Imagen PNG generada en memoria sin saturar la base de datos PostgreSQL.
              </p>
            </div>
            {previewResult?.render_time_ms !== undefined && (
              <span className="text-[11px] font-mono bg-emerald-500/10 text-emerald-300 border border-emerald-500/30 px-2.5 py-1 rounded-full flex items-center gap-1">
                <Clock className="w-3 h-3" /> {previewResult.render_time_ms} ms
              </span>
            )}
          </div>

          <div className="bg-slate-950 border border-slate-800 rounded-2xl p-4 space-y-4 flex-1 flex flex-col justify-center">
            {previewResult?.image_base64 && sendMode !== 'text' && (
              <div className="space-y-2">
                <img
                  src={previewResult.image_base64}
                  alt="Reporte Generado PNG"
                  className="w-full rounded-xl border border-slate-800 shadow-xl"
                />
              </div>
            )}

            {previewResult?.rendered_text && (
              <div className="bg-emerald-950/30 border border-emerald-500/20 rounded-xl p-3.5">
                <div className="text-[10px] font-mono uppercase text-emerald-400 mb-1 font-semibold">
                  {sendMode === 'text' ? 'Mensaje de Texto WhatsApp:' : 'Pie de Foto (Caption) Adjunto:'}
                </div>
                <pre className="text-xs text-slate-200 whitespace-pre-wrap font-sans leading-relaxed">
                  {previewResult.rendered_text}
                </pre>
              </div>
            )}
          </div>
        </div>
      </div>
      )}

      {/* Sección 3: Historial Reciente de Reportes Enviados a Grupos */}
      {activeSubTab === 'history' && (
      <div className="bg-[#111827] border border-slate-800 rounded-2xl p-5 space-y-4">
        <div className="flex items-center justify-between gap-2">
          <h3 className="text-sm font-bold text-white">
            Bitácora de Reportes Publicados ({dispatches.length})
          </h3>
          <button
            onClick={loadAll}
            className="evo-btn-secondary text-xs px-3 py-1.5 rounded-xl flex items-center gap-1.5 cursor-pointer"
          >
            <RefreshCw className={`w-3.5 h-3.5 ${loading ? 'animate-spin' : ''}`} />
            Refrescar
          </button>
        </div>
        {dispatches.length === 0 ? (
          <p className="text-xs text-slate-500 py-8 text-center">
            Aún no hay reportes publicados en grupos.
          </p>
        ) : (
          <>
            {/* Vista Tarjetas en Móvil (< md) */}
            <div className="md:hidden space-y-3">
              {dispatches.slice(0, 20).map((d) => (
                <div key={d.dispatch_id} className="bg-[#0b1120] border border-slate-800 rounded-xl p-3.5 space-y-2">
                  <div className="flex items-center justify-between gap-2">
                    <span className="font-mono text-xs font-semibold text-sky-400">{d.group_code}</span>
                    <span
                      className={`px-2 py-0.5 rounded-md text-[10px] font-semibold font-mono ${
                        d.status === 'sent'
                          ? 'bg-emerald-500/15 text-emerald-300 border border-emerald-500/30'
                          : d.status === 'simulated'
                          ? 'bg-amber-500/15 text-amber-300 border border-amber-500/30'
                          : 'bg-rose-500/15 text-rose-300 border border-rose-500/30'
                      }`}
                    >
                      {d.status === 'sent' ? 'Enviado' : d.status === 'simulated' ? 'Sandbox' : 'Error'}
                    </span>
                  </div>
                  <p className="text-xs text-slate-300 line-clamp-2">
                    {d.rendered_text?.replace(/\n+/g, ' • ')}
                  </p>
                  <div className="flex items-center justify-between text-[11px] font-mono text-slate-500 pt-1 border-t border-slate-800/80">
                    <span>{d.created_at?.slice(0, 19).replace('T', ' ')}</span>
                    <span>{d.send_mode?.toUpperCase()} · {d.render_time_ms} ms</span>
                  </div>
                </div>
              ))}
            </div>

            {/* Vista Tabla en Desktop (md+) */}
            <div className="hidden md:block overflow-x-auto">
              <table className="w-full text-left border-collapse text-xs">
                <thead>
                  <tr className="border-b border-slate-800 text-[11px] text-slate-400 uppercase">
                    <th className="py-2.5 px-3">Fecha / Hora</th>
                    <th className="py-2.5 px-3">Grupo</th>
                    <th className="py-2.5 px-3">Modo</th>
                    <th className="py-2.5 px-3">Render PNG</th>
                    <th className="py-2.5 px-3">Resumen Renderizado</th>
                    <th className="py-2.5 px-3">Estado</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-slate-800/60">
                  {dispatches.slice(0, 20).map((d) => (
                    <tr key={d.dispatch_id} className="hover:bg-slate-800/40">
                      <td className="py-2.5 px-3 font-mono text-[11px] text-slate-400">
                        {d.created_at?.slice(0, 19).replace('T', ' ')}
                      </td>
                      <td className="py-2.5 px-3 font-mono text-sky-400">{d.group_code}</td>
                      <td className="py-2.5 px-3 uppercase font-mono text-[11px] text-slate-300">
                        {d.send_mode}
                      </td>
                      <td className="py-2.5 px-3 font-mono text-emerald-400">{d.render_time_ms} ms</td>
                      <td className="py-2.5 px-3 text-slate-300 max-w-md truncate">
                        {d.rendered_text?.replace(/\n+/g, ' • ')}
                      </td>
                      <td className="py-2.5 px-3">
                        <span
                          className={`px-2 py-0.5 rounded-md text-[10px] font-semibold font-mono ${
                            d.status === 'sent'
                              ? 'bg-emerald-500/15 text-emerald-300 border border-emerald-500/30'
                              : d.status === 'simulated'
                              ? 'bg-amber-500/15 text-amber-300 border border-amber-500/30'
                              : 'bg-rose-500/15 text-rose-300 border border-rose-500/30'
                          }`}
                        >
                          {d.status === 'sent' ? 'Enviado' : d.status === 'simulated' ? 'Sandbox' : 'Error'}
                        </span>
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          </>
        )}
      </div>
      )}

      {/* Modales Modulares B2B */}
      <CreateGroupModal
        isOpen={createOpen}
        onClose={() => setCreateOpen(false)}
        connectedInstances={connectedInstances}
        accounts={accounts}
        groupForm={groupForm}
        setGroupForm={setGroupForm}
        creatingGroup={creatingGroup}
        onSubmit={handleCreateGroup}
      />

      <EditGroupModal
        isOpen={Boolean(editingGroup)}
        onClose={() => setEditingGroup(null)}
        group={editingGroup}
        accounts={accounts}
        clients={clients}
        onUpdated={loadAll}
      />

      <InviteQrModal
        group={selectedQrGroup}
        copiedKey={copiedKey}
        emailInput={emailInput}
        setEmailInput={setEmailInput}
        sendingEmail={sendingEmail}
        onClose={() => setSelectedQrGroup(null)}
        onCopy={copyToClipboard}
        onSendInviteEmails={handleSendInviteEmails}
      />

      <PushDocsModal
        selectedApiGroup={selectedApiGroup}
        onClose={() => setSelectedApiGroup(null)}
        copiedKey={copiedKey}
        copyToClipboard={copyToClipboard}
      />

      <PullTaskModal
        selectedPullGroup={selectedPullGroup}
        editingPullTask={editingPullTask}
        templates={templates}
        pullForm={pullForm}
        setPullForm={setPullForm}
        pullTestLoading={pullTestLoading}
        pullTestResult={pullTestResult}
        savingPullTask={savingPullTask}
        onClose={() => {
          setSelectedPullGroup(null);
          setEditingPullTask(null);
        }}
        onTestEndpoint={handleTestPullEndpoint}
        onSave={handleSavePullTask}
      />

      <HtmlDesignModal
        isOpen={showDesignModal}
        onClose={() => setShowDesignModal(false)}
        designForm={designForm}
        setDesignForm={setDesignForm}
        designSaving={designSaving}
        designPreviewLoading={designPreviewLoading}
        designPreviewResult={designPreviewResult}
        onPreview={handlePreviewDesignTemplate}
        onSave={handleSaveDesignTemplate}
      />

      <BroadcastDocsModal
        isOpen={docsModalOpen}
        onClose={() => setDocsModalOpen(false)}
        groups={groups}
      />

      <GroupMembersModal
        group={membersGroup}
        onClose={() => setMembersGroup(null)}
        onUpdated={loadAll}
      />
    </div>
  );
};
