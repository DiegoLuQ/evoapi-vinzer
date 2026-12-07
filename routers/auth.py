"""
Router de Autenticación y Sesiones del Dashboard (/api/auth).
"""
from fastapi import APIRouter, Response, Depends, HTTPException
from schemas.models import LoginRequest
from core.security import (
    create_access_token,
    get_current_dashboard_user,
    JWT_EXPIRATION_DAYS,
)
from database import authenticate_dashboard_user

router = APIRouter(prefix="/api/auth", tags=["Auth Dashboard"])


@router.post("/login")
async def auth_login_endpoint(req: LoginRequest, response: Response):
    """Valida usuario y contraseña en PostgreSQL y genera token JWT seguro."""
    user = authenticate_dashboard_user(req.username, req.password)
    if not user:
        raise HTTPException(status_code=401, detail="Usuario o contraseña incorrectos")

    token = create_access_token({
        "sub": user["username"],
        "role": user["role"],
        "id": user["id"]
    })

    response.set_cookie(
        key="evoapi_token",
        value=token,
        httponly=True,
        samesite="lax",
        max_age=86400 * JWT_EXPIRATION_DAYS,
        path="/"
    )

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


@router.get("/me")
async def auth_me_endpoint(user: dict = Depends(get_current_dashboard_user)):
    """Verifica el estado de autenticación de la sesión activa."""
    return {"success": True, "user": user}
