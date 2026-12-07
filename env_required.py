"""
Lectura de variables de entorno obligatorias. Ninguna clave tiene valor por defecto en el código.
"""
import os


def require_env(name: str) -> str:
    """Retorna la variable de entorno `name` o detiene el arranque indicando cuál falta."""
    value = os.getenv(name, "").strip()
    if not value:
        raise RuntimeError(
            f"Falta la variable de entorno obligatoria {name}. "
            "Defínela en el archivo .env (ver .env.example)."
        )
    return value
