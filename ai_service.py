"""
Servicio Unificado de Inteligencia Artificial para EvoAPI.
Soporta múltiples plataformas (Gemini, OpenAI, Claude, OpenRouter, DeepSeek, NVIDIA NIM, Groq, Mistral y Custom OpenAI-Compatible)
y ofrece el Asistente de Auto-Mapeo JSON para reportes dinámicos en WhatsApp.
"""
import json
import re
import time
from typing import Dict, Any, List, Optional
import httpx


AI_PROVIDER_CATALOG: Dict[str, Dict[str, Any]] = {
    "gemini": {
        "type": "gemini",
        "label": "Google Gemini",
        "protocol": "gemini",
        "default_base_url": "https://generativelanguage.googleapis.com/v1beta",
        "models": [
            "gemini-2.5-flash",
            "gemini-2.5-pro",
            "gemini-2.0-flash",
            "gemini-2.0-flash-lite",
        ],
        "description": "Rápido, económico y nativo para respuestas JSON estructuradas.",
    },
    "openai": {
        "type": "openai",
        "label": "OpenAI",
        "protocol": "openai",
        "default_base_url": "https://api.openai.com/v1",
        "models": [
            "gpt-4o-mini",
            "gpt-4o",
            "gpt-4.1-mini",
            "o3-mini",
        ],
        "description": "Modelos GPT estándar de la industria con alta precisión.",
    },
    "claude": {
        "type": "claude",
        "label": "Anthropic Claude",
        "protocol": "anthropic",
        "default_base_url": "https://api.anthropic.com/v1",
        "models": [
            "claude-3-7-sonnet-latest",
            "claude-3-5-sonnet-latest",
            "claude-3-5-haiku-latest",
        ],
        "description": "Excelente razonamiento lógico y análisis de estructuras complejas.",
    },
    "openrouter": {
        "type": "openrouter",
        "label": "OpenRouter",
        "protocol": "openai",
        "default_base_url": "https://openrouter.ai/api/v1",
        "models": [
            "google/gemini-2.5-flash",
            "anthropic/claude-3.5-sonnet",
            "openai/gpt-4o-mini",
            "deepseek/deepseek-chat",
            "meta-llama/llama-3.3-70b-instruct",
        ],
        "description": "Gateway unificado a cientos de modelos con una sola API Key.",
    },
    "deepseek": {
        "type": "deepseek",
        "label": "DeepSeek",
        "protocol": "openai",
        "default_base_url": "https://api.deepseek.com/v1",
        "models": [
            "deepseek-chat",
            "deepseek-reasoner",
        ],
        "description": "Muy bajo costo por token y gran rendimiento en JSON/código.",
    },
    "nvidia": {
        "type": "nvidia",
        "label": "NVIDIA NIM",
        "protocol": "openai",
        "default_base_url": "https://integrate.api.nvidia.com/v1",
        "models": [
            "meta/llama-3.3-70b-instruct",
            "nvidia/llama-3.1-nemotron-70b-instruct",
            "deepseek-ai/deepseek-r1",
            "qwen/qwen2.5-72b-instruct",
        ],
        "description": "Inferencia acelerada en GPUs NVIDIA (Llama, Nemotron, Qwen, DeepSeek).",
    },
    "groq": {
        "type": "groq",
        "label": "Groq",
        "protocol": "openai",
        "default_base_url": "https://api.groq.com/openai/v1",
        "models": [
            "llama-3.3-70b-versatile",
            "llama-3.1-8b-instant",
            "mixtral-8x7b-32768",
        ],
        "description": "Velocidad extrema de respuesta en milisegundos.",
    },
    "mistral": {
        "type": "mistral",
        "label": "Mistral AI",
        "protocol": "openai",
        "default_base_url": "https://api.mistral.ai/v1",
        "models": [
            "mistral-small-latest",
            "mistral-large-latest",
            "codestral-latest",
        ],
        "description": "Modelos europeos eficientes y multilingües.",
    },
    "custom": {
        "type": "custom",
        "label": "Personalizado (OpenAI-Compatible)",
        "protocol": "openai",
        "default_base_url": "http://localhost:11434/v1",
        "models": [
            "llama3.1",
            "qwen2.5",
        ],
        "description": "Compatible con Ollama, vLLM, LM Studio, Azure o proxies propios.",
    },
}


def _strip_json_fences(raw_text: str) -> str:
    txt = (raw_text or "").strip()
    m = re.search(r"```(?:json)?\s*([\s\S]*?)```", txt, re.IGNORECASE)
    if m:
        return m.group(1).strip()
    return txt


async def call_ai_chat(
    provider: Dict[str, Any],
    system_prompt: str,
    user_prompt: str,
    json_mode: bool = False,
    timeout_s: float = 35.0,
) -> Dict[str, Any]:
    """Ejecuta una llamada de chat contra el proveedor configurado (Gemini, Claude u OpenAI-compatible)."""
    ptype = (provider.get("provider_type") or "custom").lower()
    meta = AI_PROVIDER_CATALOG.get(ptype, AI_PROVIDER_CATALOG["custom"])
    protocol = meta["protocol"]
    api_key = (provider.get("api_key") or "").strip()
    base_url = (provider.get("base_url") or meta["default_base_url"]).strip().rstrip("/")
    model_name = (provider.get("model_name") or "").strip()
    temperature = float(provider.get("temperature", 0.2))
    max_tokens = int(provider.get("max_tokens", 1500))
    extra_cfg = provider.get("extra_config") if isinstance(provider.get("extra_config"), dict) else {}

    if not api_key and ptype != "custom":
        raise ValueError(f"El proveedor '{provider.get('name')}' no tiene API Key configurada.")
    if not model_name:
        raise ValueError(f"El proveedor '{provider.get('name')}' no tiene modelo seleccionado.")

    t0 = time.perf_counter()
    async with httpx.AsyncClient(timeout=timeout_s) as client:
        if protocol == "gemini":
            url = f"{base_url}/models/{model_name}:generateContent?key={api_key}"
            gen_cfg: Dict[str, Any] = {
                "temperature": temperature,
                "maxOutputTokens": max_tokens,
            }
            if json_mode:
                gen_cfg["responseMimeType"] = "application/json"
            body = {
                "system_instruction": {"parts": [{"text": system_prompt}]},
                "contents": [{"role": "user", "parts": [{"text": user_prompt}]}],
                "generationConfig": gen_cfg,
            }
            res = await client.post(url, json=body)
            if res.status_code >= 400:
                raise RuntimeError(f"Gemini HTTP {res.status_code}: {res.text[:300]}")
            data = res.json()
            candidates = data.get("candidates") or []
            if not candidates:
                raise RuntimeError(f"Gemini no devolvió candidatos: {str(data)[:250]}")
            parts = (candidates[0].get("content") or {}).get("parts") or []
            text_out = "".join(p.get("text", "") for p in parts).strip()

        elif protocol == "anthropic":
            url = f"{base_url}/messages"
            headers = {
                "x-api-key": api_key,
                "anthropic-version": extra_cfg.get("anthropic_version", "2023-06-01"),
                "content-type": "application/json",
            }
            body = {
                "model": model_name,
                "max_tokens": max_tokens,
                "temperature": temperature,
                "system": system_prompt,
                "messages": [{"role": "user", "content": user_prompt}],
            }
            res = await client.post(url, headers=headers, json=body)
            if res.status_code >= 400:
                raise RuntimeError(f"Claude HTTP {res.status_code}: {res.text[:300]}")
            data = res.json()
            blocks = data.get("content") or []
            text_out = "".join(b.get("text", "") for b in blocks if b.get("type") == "text").strip()

        else:
            # Protocolo OpenAI-Compatible (OpenAI, OpenRouter, DeepSeek, NVIDIA, Groq, Mistral, Custom)
            url = f"{base_url}/chat/completions"
            headers = {"Content-Type": "application/json"}
            if api_key:
                headers["Authorization"] = f"Bearer {api_key}"
            if ptype == "openrouter":
                headers.setdefault("HTTP-Referer", "https://evoapi.vinzer.cl")
                headers.setdefault("X-Title", "EvoAPI Gateway")
            extra_headers = extra_cfg.get("headers")
            if isinstance(extra_headers, dict):
                for hk, hv in extra_headers.items():
                    headers[str(hk)] = str(hv)

            body = {
                "model": model_name,
                "messages": [
                    {"role": "system", "content": system_prompt},
                    {"role": "user", "content": user_prompt},
                ],
                "temperature": temperature,
                "max_tokens": max_tokens,
            }
            if json_mode and ptype in ("openai", "openrouter", "deepseek", "groq"):
                body["response_format"] = {"type": "json_object"}

            res = await client.post(url, headers=headers, json=body)
            if res.status_code >= 400:
                raise RuntimeError(f"{ptype.upper()} HTTP {res.status_code}: {res.text[:300]}")
            data = res.json()
            choices = data.get("choices") or []
            if not choices:
                raise RuntimeError(f"{ptype.upper()} no devolvió respuestas: {str(data)[:250]}")
            text_out = ((choices[0].get("message") or {}).get("content") or "").strip()

    latency_ms = max(1, int((time.perf_counter() - t0) * 1000))
    return {
        "text": text_out,
        "latency_ms": latency_ms,
        "model": model_name,
        "provider_type": ptype,
    }


async def test_ai_provider_connection(provider: Dict[str, Any]) -> Dict[str, Any]:
    """Envía un ping mínimo al proveedor para verificar API Key, URL y modelo."""
    res = await call_ai_chat(
        provider=provider,
        system_prompt="Responde únicamente con la palabra OK.",
        user_prompt="Ping de verificación.",
        json_mode=False,
        timeout_s=20.0,
    )
    return {
        "success": True,
        "reply": res["text"][:100],
        "latency_ms": res["latency_ms"],
        "model": res["model"],
        "provider_type": res["provider_type"],
    }


async def generate_broadcast_mapping_with_ai(
    provider: Dict[str, Any],
    sample_json: Dict[str, Any],
    instruction: str = "",
) -> Dict[str, Any]:
    """
    Analiza un JSON crudo de cualquier plataforma externa y genera automáticamente el objeto
    `mapping` compatible con `extract_report_structure` (`theme_config.mapping`).
    """
    system_prompt = (
        "Eres un arquitecto de datos de EvoAPI. Tu única tarea es analizar un JSON de entrada de una empresa "
        "y devolver EXCLUSIVAMENTE un objeto JSON válido con la clave 'mapping' (sin markdown ni texto extra).\n\n"
        "Esquema exacto soportado por EvoAPI:\n"
        "{\n"
        '  "mapping": {\n'
        '    "title": "ruta.opcional.al.titulo_o_empresa",\n'
        '    "subtitle": "ruta.opcional.al.subtitulo",\n'
        '    "kpis": [\n'
        '      {"label": "Etiqueta corta", "path": "ruta.al.campo", "prefix": "", "suffix": "", "status": "ok|info|warn|alert"}\n'
        "    ],\n"
        '    "comparison": {\n'
        '      "title": "Título comparativa",\n'
        '      "current_label": "Este Mes",\n'
        '      "current_path": "ruta.valor_actual",\n'
        '      "previous_label": "Mes Anterior",\n'
        '      "previous_path": "ruta.valor_anterior"\n'
        "    },\n"
        '    "chart": {\n'
        '      "type": "bar | donut",\n'
        '      "title": "Título del gráfico",\n'
        '      "source": "ruta.al.arreglo_de_objetos",\n'
        '      "label_key": "nombre_clave_etiqueta",\n'
        '      "value_key": "nombre_clave_numerica",\n'
        '      "display_key": "opcional_clave_texto_a_mostrar"\n'
        "    }\n"
        "  }\n"
        "}\n\n"
        "Reglas estrictas:\n"
        "1. Usa SOLO rutas (dot-notation) que existan literalmente en el JSON de entrada.\n"
        "2. Incluye 'kpis' (máximo 4) para métricas numéricas o totales principales.\n"
        "3. Incluye 'chart' ('bar' para comparar entidades/sedes/colegios, 'donut' para distribución de partes de un total) solo si hay un arreglo de objetos en el JSON.\n"
        "4. Incluye 'comparison' solo si el JSON tiene un par actual vs anterior.\n"
        "5. Omite las secciones que no apliquen. Responde SOLO JSON válido."
    )

    user_prompt = (
        f"Instrucción del usuario: {instruction.strip() or 'Genera la mejor visualización ejecutiva posible según los datos.'}\n\n"
        f"JSON de entrada:\n{json.dumps(sample_json, ensure_ascii=False, indent=2)}"
    )

    res = await call_ai_chat(
        provider=provider,
        system_prompt=system_prompt,
        user_prompt=user_prompt,
        json_mode=True,
        timeout_s=35.0,
    )
    cleaned = _strip_json_fences(res["text"])
    parsed = json.loads(cleaned)
    mapping_obj = parsed.get("mapping") if isinstance(parsed, dict) and "mapping" in parsed else parsed
    if not isinstance(mapping_obj, dict):
        raise ValueError("La IA no devolvió un objeto 'mapping' válido.")

    return {
        "mapping": mapping_obj,
        "latency_ms": res["latency_ms"],
        "model": res["model"],
        "provider_type": res["provider_type"],
    }


async def generate_push_agent_spec_with_ai(
    provider: Dict[str, Any],
    requirement: str,
    group_code: str,
    group_subject: str = "",
    client_name: str = "",
) -> Dict[str, Any]:
    """
    Convierte un requerimiento en lenguaje natural (ej. asistencia por colegio y nivel)
    en un contrato `json_payload` nativo de EvoAPI + requisitos de datos para el agente externo.
    """
    system_prompt = (
        "Eres un arquitecto de integración de EvoAPI. El usuario te dirá qué reporte o métricas quiere recibir "
        "por WhatsApp desde una plataforma externa (colegio, clínica, ISP, ERP, etc.).\n"
        "Debes devolver EXCLUSIVAMENTE un JSON válido (sin markdown ni texto extra) con esta estructura exacta:\n"
        "{\n"
        '  "summary": "Resumen breve de 1 línea de lo que hace el reporte",\n'
        '  "data_requirements": ["Dato 1 que el agente debe calcular/consultar", "Dato 2..."],\n'
        '  "trigger_note": "Cuándo debe enviarse (ej. al finalizar el registro diario de asistencia)",\n'
        '  "json_payload": {\n'
        '    "title": "Título ejecutivo del reporte",\n'
        '    "subtitle": "Subtítulo con institución y fecha ejemplo",\n'
        '    "kpis": [\n'
        '      {"label": "Etiqueta corta (máx 22 chars)", "value": "94.2%", "color": "emerald|blue|amber|rose"}\n'
        "    ],\n"
        '    "comparison": {\n'
        '      "title": "Título comparativa",\n'
        '      "items": [{"label": "Entidad A", "current": 94, "previous": 91}]\n'
        "    },\n"
        '    "bar": {\n'
        '      "title": "Título gráfico de barras",\n'
        '      "items": [{"label": "Categoría 1", "value": 92}]\n'
        "    },\n"
        '    "donut": {\n'
        '      "title": "Título gráfico circular",\n'
        '      "items": [{"label": "Segmento 1", "value": 80}]\n'
        "    },\n"
        '    "rows": [\n'
        '      {"label": "Detalle adicional", "value": "Valor de ejemplo"}\n'
        "    ]\n"
        "  }\n"
        "}\n\n"
        "Reglas estrictas para `json_payload`:\n"
        "1. Usa SOLO los bloques que realmente pidió el usuario (`kpis` máx 4, `comparison`, `bar`, `donut`, `rows`). Omite los que no pida.\n"
        "2. En `comparison.items`, `current` y `previous` deben ser números (0-100 si son porcentajes).\n"
        "3. En `bar.items` y `donut.items`, `value` debe ser numérico.\n"
        "4. Usa datos de ejemplo realistas en español acordes al negocio y al requerimiento del usuario.\n"
        "5. Responde SOLO JSON válido."
    )

    user_prompt = (
        f"Negocio/Plataforma: {client_name or 'Plataforma Externa'}\n"
        f"Grupo destino: {group_subject or group_code} (group_code: {group_code})\n\n"
        f"Requerimiento del usuario:\n{requirement.strip()}"
    )

    res = await call_ai_chat(
        provider=provider,
        system_prompt=system_prompt,
        user_prompt=user_prompt,
        json_mode=True,
        timeout_s=35.0,
    )
    cleaned = _strip_json_fences(res["text"])
    parsed = json.loads(cleaned)
    if not isinstance(parsed, dict) or not isinstance(parsed.get("json_payload"), dict):
        raise ValueError("La IA no devolvió un objeto 'json_payload' válido.")

    return {
        "summary": str(parsed.get("summary") or "").strip(),
        "data_requirements": parsed.get("data_requirements") if isinstance(parsed.get("data_requirements"), list) else [],
        "trigger_note": str(parsed.get("trigger_note") or "").strip(),
        "json_payload": parsed["json_payload"],
        "latency_ms": res["latency_ms"],
        "model": res["model"],
        "provider_type": res["provider_type"],
    }
