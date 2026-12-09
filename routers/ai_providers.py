"""
Router de Gestión de Proveedores de Inteligencia Artificial (/api/ui/ai/*)
y Asistente de Auto-Mapeo JSON para Broadcast.
"""
import base64
import json
from typing import Optional, Dict, Any
from fastapi import APIRouter, HTTPException
from pydantic import BaseModel

from database import (
    list_ai_providers,
    get_ai_provider,
    get_default_ai_provider,
    upsert_ai_provider,
    set_default_ai_provider,
    delete_ai_provider,
)
from ai_service import (
    AI_PROVIDER_CATALOG,
    test_ai_provider_connection,
    generate_broadcast_mapping_with_ai,
    generate_push_agent_spec_with_ai,
)
from broadcast_service import (
    extract_report_structure,
    render_report_image_png,
    render_report_text,
)

router = APIRouter(tags=["AI Providers & Auto-Mapper"])


class AiProviderUpsertPayload(BaseModel):
    provider_code: Optional[str] = None
    provider_type: str
    name: str
    api_key: str = ""
    base_url: str = ""
    model_name: str
    temperature: float = 0.2
    max_tokens: int = 1500
    extra_config: Optional[Dict[str, Any]] = None
    is_active: bool = True
    is_default: bool = False


class AiAutoMapPayload(BaseModel):
    sample_json: Dict[str, Any]
    instruction: str = ""
    provider_code: Optional[str] = None
    company_name: Optional[str] = None


class AiPushSpecPayload(BaseModel):
    requirement: str
    group_code: str
    group_subject: str = ""
    publish_url: str = "https://gateway-evoapi.vinzer.cl/v1/broadcast/publish"
    api_key: str = "TU_API_KEY_DE_CLIENTE"
    client_name: str = ""
    provider_code: Optional[str] = None


@router.get("/api/ui/ai/catalog")
async def ui_get_ai_catalog():
    """Retorna el catálogo de plataformas IA soportadas (Gemini, OpenAI, Claude, OpenRouter, DeepSeek, NVIDIA, etc.)."""
    return {"success": True, "catalog": list(AI_PROVIDER_CATALOG.values())}


@router.get("/api/ui/ai/providers")
async def ui_list_ai_providers():
    """Lista los proveedores IA configurados en BD (con API Key enmascarada)."""
    return {"success": True, "providers": list_ai_providers(mask_key=True)}


@router.post("/api/ui/ai/providers")
async def ui_create_ai_provider(payload: AiProviderUpsertPayload):
    """Crea o actualiza un proveedor IA en la base de datos."""
    if not payload.name.strip():
        raise HTTPException(status_code=400, detail="El nombre del proveedor es obligatorio.")
    if not payload.model_name.strip():
        raise HTTPException(status_code=400, detail="Debes seleccionar o escribir un modelo.")
    created = upsert_ai_provider(
        provider_code=payload.provider_code,
        provider_type=payload.provider_type,
        name=payload.name,
        api_key=payload.api_key,
        base_url=payload.base_url,
        model_name=payload.model_name,
        temperature=payload.temperature,
        max_tokens=payload.max_tokens,
        extra_config=payload.extra_config,
        is_active=payload.is_active,
        is_default=payload.is_default,
    )
    return {"success": True, "provider": created}


@router.put("/api/ui/ai/providers/{provider_code}")
async def ui_update_ai_provider(provider_code: str, payload: AiProviderUpsertPayload):
    """Actualiza un proveedor IA existente en la base de datos."""
    existing = get_ai_provider(provider_code, mask_key=False)
    if not existing:
        raise HTTPException(status_code=404, detail="Proveedor IA no encontrado.")
    updated = upsert_ai_provider(
        provider_code=provider_code,
        provider_type=payload.provider_type,
        name=payload.name,
        api_key=payload.api_key,
        base_url=payload.base_url,
        model_name=payload.model_name,
        temperature=payload.temperature,
        max_tokens=payload.max_tokens,
        extra_config=payload.extra_config,
        is_active=payload.is_active,
        is_default=payload.is_default,
    )
    return {"success": True, "provider": updated}


@router.post("/api/ui/ai/providers/{provider_code}/default")
async def ui_set_default_ai_provider(provider_code: str):
    """Marca un proveedor IA como predeterminado del sistema."""
    updated = set_default_ai_provider(provider_code)
    if not updated:
        raise HTTPException(status_code=404, detail="Proveedor IA no encontrado.")
    return {"success": True, "provider": updated}


@router.post("/api/ui/ai/providers/{provider_code}/test")
async def ui_test_ai_provider(provider_code: str):
    """Prueba la conexión en vivo contra la API del proveedor IA configurado."""
    provider = get_ai_provider(provider_code, mask_key=False)
    if not provider:
        raise HTTPException(status_code=404, detail="Proveedor IA no encontrado.")
    try:
        res = await test_ai_provider_connection(provider)
        return res
    except Exception as ex:
        raise HTTPException(status_code=400, detail=f"Fallo de conexión IA: {str(ex)}")


@router.delete("/api/ui/ai/providers/{provider_code}")
async def ui_delete_ai_provider(provider_code: str):
    """Elimina un proveedor IA de la base de datos."""
    ok = delete_ai_provider(provider_code)
    if not ok:
        raise HTTPException(status_code=404, detail="Proveedor IA no encontrado.")
    return {"success": True, "message": "Proveedor IA eliminado."}


@router.post("/api/ui/ai/auto-map-broadcast")
async def ui_ai_auto_map_broadcast(payload: AiAutoMapPayload):
    """
    Usa el proveedor IA seleccionado (o el predeterminado) para analizar un JSON externo
    y generar automáticamente `theme_config.mapping` + vista previa PNG inmediata.
    """
    provider = (
        get_ai_provider(payload.provider_code, mask_key=False)
        if payload.provider_code
        else get_default_ai_provider()
    )
    if not provider:
        raise HTTPException(
            status_code=400,
            detail="No hay ningún proveedor IA activo configurado. Agrega uno en la pestaña 'Proveedores IA'."
        )
    try:
        ai_res = await generate_broadcast_mapping_with_ai(
            provider=provider,
            sample_json=payload.sample_json,
            instruction=payload.instruction,
        )
        mapping = ai_res["mapping"]
        structure = extract_report_structure(
            data=payload.sample_json,
            theme_config={"mapping": mapping},
            company_name=payload.company_name,
        )
        png_bytes, render_ms = render_report_image_png(structure)
        rendered_text = render_report_text(structure=structure, data=payload.sample_json)
        img_uri = f"data:image/png;base64,{base64.b64encode(png_bytes).decode('utf-8')}"
        return {
            "success": True,
            "mapping": mapping,
            "theme_config": {"mapping": mapping},
            "structure": structure,
            "image_base64": img_uri,
            "rendered_text": rendered_text,
            "render_time_ms": render_ms,
            "ai_latency_ms": ai_res["latency_ms"],
            "ai_model": ai_res["model"],
            "ai_provider_type": ai_res["provider_type"],
        }
    except Exception as ex:
        raise HTTPException(status_code=400, detail=f"No se pudo generar el mapeo con IA: {str(ex)}")


@router.post("/api/ui/ai/generate-push-spec")
async def ui_ai_generate_push_spec(payload: AiPushSpecPayload):
    """
    Genera una especificación Markdown a medida para el agente de una plataforma externa
    a partir de un requerimiento en lenguaje natural, junto con su vista previa PNG.
    """
    req_text = (payload.requirement or "").strip()
    if not req_text:
        raise HTTPException(status_code=400, detail="Describe qué datos o métricas necesitas recibir.")

    provider = (
        get_ai_provider(payload.provider_code, mask_key=False)
        if payload.provider_code
        else get_default_ai_provider()
    )
    if not provider:
        raise HTTPException(
            status_code=400,
            detail="No hay ningún proveedor IA activo configurado. Agrega uno en la pestaña 'Proveedores IA'."
        )

    try:
        ai_res = await generate_push_agent_spec_with_ai(
            provider=provider,
            requirement=req_text,
            group_code=payload.group_code,
            group_subject=payload.group_subject,
            client_name=payload.client_name,
        )
        json_payload = ai_res["json_payload"]
        company_label = payload.client_name or payload.group_subject or payload.group_code
        structure = extract_report_structure(
            data=json_payload,
            theme_config=None,
            company_name=company_label,
        )
        png_bytes, render_ms = render_report_image_png(structure)
        img_uri = f"data:image/png;base64,{base64.b64encode(png_bytes).decode('utf-8')}"

        body_obj = {
            "group_code": payload.group_code,
            "send_mode": "both",
            "json_payload": json_payload,
        }
        reqs_md = "\n".join(f"- {item}" for item in (ai_res["data_requirements"] or [])) or "- Calcula y envía las métricas solicitadas con datos reales del día."
        publish_url = (payload.publish_url or "https://gateway-evoapi.vinzer.cl/v1/broadcast/publish").strip()
        base_origin = publish_url.rsplit("/v1/", 1)[0] if "/v1/" in publish_url else publish_url.rstrip("/")
        api_key = (payload.api_key or "TU_API_KEY_DE_CLIENTE").strip()

        markdown_doc = (
            f"# Instrucción de Integración EvoAPI — {company_label}\n\n"
            f"**Objetivo:** {ai_res['summary'] or req_text}\n\n"
            f"## 1. Credenciales y Variables de Entorno (`.env`)\n"
            f"Agrega estas variables al `.env` del backend externo (nunca las expongas en frontend):\n"
            f"```env\n"
            f"EVOAPI_URL={base_origin}\n"
            f"EVOAPI_PUBLISH_URL={publish_url}\n"
            f"EVOAPI_API_KEY={api_key}\n"
            f"EVOAPI_GROUP_CODE={payload.group_code}\n"
            f"```\n\n"
            f"## 2. Endpoint y Autenticación\n"
            f"- **Método:** `POST`\n"
            f"- **URL:** `{publish_url}`\n"
            f"- **Headers obligatorios:**\n"
            f"  - `Content-Type: application/json`\n"
            f"  - `x-api-key: {api_key}` *(leer desde `EVOAPI_API_KEY`)*\n\n"
            f"## 3. Datos que debes calcular y enviar\n"
            f"{reqs_md}\n\n"
            f"**Cuándo disparar el envío:** {ai_res['trigger_note'] or 'Al finalizar la ejecución del proceso principal.'}\n\n"
            f"## 4. Estructura JSON exacta a enviar\n"
            f"Reemplaza los valores de ejemplo con los datos reales calculados en tu sistema manteniendo exactamente las mismas claves (`kpis`, `bar`, `comparison`, `donut`, `rows`):\n\n"
            f"```json\n{json.dumps(body_obj, ensure_ascii=False, indent=2)}\n```\n\n"
            f"## 5. Reglas de Implementación\n"
            f"1. Ejecuta esta petición HTTP desde el backend/worker al completar tu proceso (timeout recomendado: `15s`).\n"
            f"2. Envuelve la llamada en `try/except` o `try/catch` para que un fallo de red no interrumpa tu flujo principal.\n"
            f"3. Verifica `response.status === 200` y registra `dispatch.status` en logs.\n"
        )

        return {
            "success": True,
            "markdown": markdown_doc,
            "json_payload": json_payload,
            "image_base64": img_uri,
            "render_time_ms": render_ms,
            "ai_latency_ms": ai_res["latency_ms"],
            "ai_model": ai_res["model"],
            "ai_provider_type": ai_res["provider_type"],
        }
    except Exception as ex:
        raise HTTPException(status_code=400, detail=f"No se pudo generar la instrucción con IA: {str(ex)}")
