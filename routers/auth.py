"""
Router de Autenticación y Sesiones del Dashboard (/api/auth).
"""
from fastapi import APIRouter, Response, Depends, HTTPException
from schemas.models import LoginRequest, ChangePasswordRequest
from core.security import (
    create_dashboard_token,
    get_current_dashboard_user,
    JWT_EXPIRATION_DAYS,
)
from database import authenticate_dashboard_user, update_dashboard_user_password

router = APIRouter(prefix="/api/auth", tags=["Auth Dashboard"])

MIN_PASSWORD_LENGTH = 12
MAX_PASSWORD_BYTES = 72  # límite de bcrypt


def _set_session_cookie(response: Response, token: str) -> None:
    response.set_cookie(
        key="evoapi_token",
        value=token,
        httponly=True,
        samesite="lax",
        max_age=86400 * JWT_EXPIRATION_DAYS,
        path="/"
    )


@router.post("/login")
async def auth_login_endpoint(req: LoginRequest, response: Response):
    """Valida usuario y contraseña en PostgreSQL y genera token JWT seguro."""
    user = authenticate_dashboard_user(req.username, req.password)
    if not user:
        raise HTTPException(status_code=401, detail="Usuario o contraseña incorrectos")

    token = create_dashboard_token(user["username"])
    _set_session_cookie(response, token)

    return {
        "success": True,
        "token": token,
        "user": {
            "username": user["username"],
            "role": user["role"]
        }
    }


@router.post("/logout")
async def auth_logout_endpoint(response: Response):
    """Cierra la sesión del usuario eliminando la cookie de autenticación."""
    response.delete_cookie(key="evoapi_token", path="/")
    return {"success": True, "message": "Sesión cerrada correctamente"}


@router.post("/change-password")
async def auth_change_password_endpoint(
    req: ChangePasswordRequest,
    response: Response,
    user: dict = Depends(get_current_dashboard_user)
):
    """Cambia la contraseña del usuario conectado. Cierra sus demás sesiones y renueva la actual."""
    if not authenticate_dashboard_user(user["username"], req.current_password):
        raise HTTPException(status_code=400, detail="La contraseña actual no es correcta.")
    if len(req.new_password) < MIN_PASSWORD_LENGTH:
        raise HTTPException(status_code=400, detail=f"La nueva contraseña debe tener al menos {MIN_PASSWORD_LENGTH} caracteres.")
    if len(req.new_password.encode("utf-8")) > MAX_PASSWORD_BYTES:
        raise HTTPException(status_code=400, detail="La nueva contraseña es demasiado larga (máximo 72 caracteres).")
    if req.new_password == req.current_password:
        raise HTTPException(status_code=400, detail="La nueva contraseña debe ser distinta a la actual.")

    update_dashboard_user_password(user["username"], req.new_password)
    token = create_dashboard_token(user["username"])
    _set_session_cookie(response, token)
    return {"success": True, "token": token, "message": "Contraseña actualizada."}


@router.get("/me")
async def auth_me_endpoint(user: dict = Depends(get_current_dashboard_user)):
    """Verifica el estado de autenticación de la sesión activa."""
    return {"success": True, "user": user}
