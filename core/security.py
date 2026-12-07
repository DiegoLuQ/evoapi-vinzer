"""
Módulo de Seguridad, Autenticación y Autorización de EvoAPI Gateway.
Gestiona JWT para el Dashboard, API Keys Bearer para Vinzer B2B y Rate Limiting.
"""
import os
import hmac
import hashlib
import secrets
import asyncio
from datetime import datetime, timedelta
from typing import Optional, Dict, List
import jwt
from fastapi import Request, HTTPException, Header
from env_required import require_env
from database import (
    get_api_client_by_api_key,
    get_api_client_by_admin_key,
    get_dashboard_user_by_username,
)

JWT_SECRET_KEY = require_env("JWT_SECRET_KEY")
JWT_ALGORITHM = "HS256"
JWT_EXPIRATION_DAYS = 7

VINZER_API_KEY = os.getenv("VINZER_API_KEY", "")
VINZER_ADMIN_KEY = os.getenv("VINZER_ADMIN_KEY", "")

_ACCOUNT_RPM_BUCKETS: Dict[str, List[float]] = {}
_ORDER_DISPATCH_LOCKS: Dict[str, asyncio.Lock] = {}

V1_FAILED_ERROR_CODES = {
    "invalid_number",
    "no_whatsapp",
    "channel_unavailable",
    "contact_opted_out",
    "order_completed",
    "template_required",
    "retries_exhausted",
    "rate_limit_exceeded",
    "network_error",
}


def password_fingerprint(password_hash: str) -> str:
    """Huella del hash vigente. Va en el JWT para invalidar las sesiones al cambiar la contraseña."""
    return hmac.new(JWT_SECRET_KEY.encode("utf-8"), password_hash.encode("utf-8"), hashlib.sha256).hexdigest()[:32]


def create_dashboard_token(username: str) -> str:
    """Genera el JWT de sesión de un usuario del panel, ligado a su contraseña actual."""
    user = get_dashboard_user_by_username(username)
    return create_access_token({
        "sub": user["username"],
        "role": user["role"],
        "id": user["id"],
        "pwd": password_fingerprint(user["password_hash"])
    })


def create_access_token(data: dict, expires_delta: Optional[timedelta] = None) -> str:
    """Genera un JWT para el dashboard administrativo."""
    to_encode = data.copy()
    expire = datetime.utcnow() + (expires_delta or timedelta(days=JWT_EXPIRATION_DAYS))
    to_encode.update({"exp": expire.timestamp()})
    return jwt.encode(to_encode, JWT_SECRET_KEY, algorithm=JWT_ALGORITHM)


def verify_access_token(token: str) -> Optional[dict]:
    """Valida un token JWT emitido para el dashboard."""
    if not token:
        return None
    try:
        payload = jwt.decode(token, JWT_SECRET_KEY, algorithms=[JWT_ALGORITHM])
    except Exception:
        return None
    user = get_dashboard_user_by_username(str(payload.get("sub") or ""))
    if not user or not hmac.compare_digest(str(payload.get("pwd") or ""), password_fingerprint(user["password_hash"])):
        return None
    return payload


def get_current_dashboard_user(
    request: Request,
    authorization: Optional[str] = Header(None)
) -> dict:
    """Dependencia de FastAPI para obtener el usuario autenticado del Dashboard."""
    token = None
    if authorization and authorization.lower().startswith("bearer "):
        token = authorization.split(" ", 1)[1].strip()
    elif "evoapi_token" in request.cookies:
        token = request.cookies.get("evoapi_token")

    if not token:
        raise HTTPException(status_code=401, detail="No autenticado. Inicie sesión para continuar.")

    payload = verify_access_token(token)
    if not payload or not payload.get("sub"):
        raise HTTPException(status_code=401, detail="Sesión expirada o token inválido.")

    return {"username": payload["sub"], "role": payload.get("role", "admin")}


def verify_v1_api_key(
    authorization: Optional[str] = Header(default=None),
    x_api_key: Optional[str] = Header(default=None)
):
    """Autenticación obligatoria para todo el tráfico Vinzer -> EvoAPI (/v1/*). Valida en BD y fallback a .env."""
    token = None
    if authorization and authorization.lower().startswith("bearer "):
        token = authorization[7:].strip()
    elif x_api_key:
        token = x_api_key.strip()

    if not token:
        raise HTTPException(
            status_code=401,
            detail="No autorizado. Se requiere cabecera 'Authorization: Bearer <API_KEY>' válida."
        )

    # 1. Búsqueda en Base de Datos (api_clients)
    client = get_api_client_by_api_key(token) or get_api_client_by_admin_key(token)
    if client:
        if client.get("status") == "suspended":
            raise HTTPException(
                status_code=403,
                detail={"error_code": "client_suspended", "message": f"La plataforma '{client.get('name')}' se encuentra suspendida."}
            )
        if client.get("status") == "revoked":
            raise HTTPException(
                status_code=401,
                detail={"error_code": "key_revoked", "message": "La API key ha sido revocada."}
            )
        return True

    # 2. Fallback a .env
    if (VINZER_API_KEY and secrets.compare_digest(token, VINZER_API_KEY)) or (
        VINZER_ADMIN_KEY and secrets.compare_digest(token, VINZER_ADMIN_KEY)
    ):
        return True

    raise HTTPException(
        status_code=401,
        detail="No autorizado. Se requiere cabecera 'Authorization: Bearer <API_KEY>' válida."
    )


def verify_v1_admin_key(
    authorization: Optional[str] = Header(default=None),
    x_evo_admin_key: Optional[str] = Header(default=None, alias="X-Evo-Admin-Key")
):
    """Autenticación de nivel SuperAdmin para gestión de instancias compartidas y auditoría global. Valida en BD y fallback a .env."""
    token = None
    if x_evo_admin_key:
        token = x_evo_admin_key.strip()
    elif authorization and authorization.lower().startswith("bearer "):
        token = authorization[7:].strip()

    if not token:
        raise HTTPException(
            status_code=403,
            detail="Acceso denegado. Se requiere cabecera 'X-Evo-Admin-Key' de SuperAdmin válida."
        )

    # 1. Búsqueda en Base de Datos
    client = get_api_client_by_admin_key(token)
    if client:
        if client.get("status") == "suspended":
            raise HTTPException(
                status_code=403,
                detail={"error_code": "client_suspended", "message": f"La plataforma '{client.get('name')}' se encuentra suspendida."}
            )
        if client.get("status") == "revoked":
            raise HTTPException(
                status_code=403,
                detail={"error_code": "key_revoked", "message": "La Admin key ha sido revocada."}
            )
        return True

    # 2. Fallback a .env
    if VINZER_ADMIN_KEY and secrets.compare_digest(token, VINZER_ADMIN_KEY):
        return True

    raise HTTPException(
        status_code=403,
        detail="Acceso denegado. Se requiere cabecera 'X-Evo-Admin-Key' de SuperAdmin válida."
    )


def verify_v1_api_or_admin_key(
    authorization: Optional[str] = Header(default=None),
    x_api_key: Optional[str] = Header(default=None),
    x_evo_admin_key: Optional[str] = Header(default=None, alias="X-Evo-Admin-Key")
):
    """Permite autenticar con X-Evo-Admin-Key o con Authorization: Bearer <API_KEY> vía BD o .env."""
    token = None
    if x_evo_admin_key:
        token = x_evo_admin_key.strip()
    elif authorization and authorization.lower().startswith("bearer "):
        token = authorization[7:].strip()
    elif x_api_key:
        token = x_api_key.strip()

    if not token:
        raise HTTPException(
            status_code=401,
            detail={"error_code": "unauthorized", "message": "Se requiere cabecera 'X-Evo-Admin-Key' o 'Authorization: Bearer <API_KEY>' válida."}
        )

    client = get_api_client_by_api_key(token) or get_api_client_by_admin_key(token)
    if client:
        if client.get("status") == "suspended":
            raise HTTPException(
                status_code=403,
                detail={"error_code": "client_suspended", "message": f"La plataforma '{client.get('name')}' se encuentra suspendida."}
            )
        if client.get("status") == "revoked":
            raise HTTPException(
                status_code=401,
                detail={"error_code": "key_revoked", "message": "La clave ha sido revocada."}
            )
        return True

    if (VINZER_API_KEY and secrets.compare_digest(token, VINZER_API_KEY)) or (
        VINZER_ADMIN_KEY and secrets.compare_digest(token, VINZER_ADMIN_KEY)
    ):
        return True

    raise HTTPException(
        status_code=401,
        detail={"error_code": "unauthorized", "message": "Se requiere cabecera 'X-Evo-Admin-Key' o 'Authorization: Bearer <API_KEY>' válida."}
    )


def check_account_rate_limit(account_code: str, max_rpm: int = 60) -> bool:
    """Verifica límite de peticiones por minuto por cuenta (devuelve False si supera `max_rpm`)."""
    import time as _t
    now_t = _t.monotonic()
    bucket = [ts for ts in _ACCOUNT_RPM_BUCKETS.get(account_code, []) if now_t - ts < 60.0]
    if len(bucket) >= max_rpm:
        _ACCOUNT_RPM_BUCKETS[account_code] = bucket
        return False
    bucket.append(now_t)
    _ACCOUNT_RPM_BUCKETS[account_code] = bucket
    return True


def _get_order_lock(account_code: str, order_id: Optional[str]) -> Optional[asyncio.Lock]:
    """Retorna un candado asíncrono para garantizar orden FIFO estricto por orden."""
    if not order_id:
        return None
    key = f"{account_code}:{order_id}"
    if key not in _ORDER_DISPATCH_LOCKS:
        if len(_ORDER_DISPATCH_LOCKS) > 1000:
            free_keys = [k for k, l in list(_ORDER_DISPATCH_LOCKS.items())[:300] if not l.locked()]
            for fk in free_keys[:200]:
                _ORDER_DISPATCH_LOCKS.pop(fk, None)
        _ORDER_DISPATCH_LOCKS[key] = asyncio.Lock()
    return _ORDER_DISPATCH_LOCKS[key]


def classify_v1_error(raw_err: str) -> str:
    """Clasifica un error crudo de red o Evolution API dentro de la lista cerrada oficial de `message.failed`."""
    low = (raw_err or "").lower()
    if "not_group_member" in low or "not member" in low or "not in group" in low or "participant" in low:
        return "not_group_member"
    if "channel_disconnected" in low or "disconnected" in low or "disconnect" in low:
        return "channel_disconnected"
    if "exists" in low or "no_whatsapp" in low or "not on whatsapp" in low or "jid" in low:
        return "no_whatsapp"
    if "invalid" in low or "number" in low:
        return "invalid_number"
    if "open" in low or "unavailable" in low or "qr" in low or "instance" in low:
        return "channel_unavailable"
    if "opt" in low or "baja" in low:
        return "contact_opted_out"
    if "429" in low or "rate" in low:
        return "rate_limit_exceeded"
    if "timeout" in low or "connect" in low or "network" in low or "50" in low:
        return "network_error"
    return "retries_exhausted"
