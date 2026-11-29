"""Formato único de errores de la API (AGENTS.md §4).

Todo error que sale de la API tiene esta forma, para que el frontend lo lea siempre igual:
    {"errors": [{"field": "email", "code": "invalid_format", "message": "El correo no es válido"}]}

- field:   qué campo del formulario falló (o null si es un error general).
- code:    identificador fijo para el programa (no cambia aunque cambie el texto).
- message: texto en español para mostrarle a la persona.

Uso desde un service:  raise AppError(409, "username_taken", "Ese usuario ya existe", "username")
"""

from fastapi import Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse


class AppError(Exception):
    """Error de negocio con el formato único de AGENTS.md §4."""

    def __init__(self, status_code: int, code: str, message: str, field: str | None = None) -> None:
        super().__init__(message)
        self.status_code = status_code  # código HTTP: 401, 403, 404, 409, 422…
        self.code = code
        self.message = message
        self.field = field


def error_body(code: str, message: str, field: str | None = None) -> dict[str, object]:
    """Arma el JSON de un error con el formato único."""
    return {"errors": [{"field": field, "code": code, "message": message}]}


async def app_error_handler(_: Request, exc: Exception) -> JSONResponse:
    """Convierte un AppError lanzado en cualquier parte en una respuesta HTTP."""
    if not isinstance(exc, AppError):  # FastAPI solo lo registra para AppError
        raise exc
    return JSONResponse(
        status_code=exc.status_code, content=error_body(exc.code, exc.message, exc.field)
    )


# Mensajes en español para los errores estándar de Pydantic más comunes. Los validadores
# propios de cada schema ya traen su mensaje en español (PydanticCustomError).
SPANISH_MESSAGES = {
    "missing": "Este campo es obligatorio",
    "enum": "Elige una opción de la lista",
    "literal_error": "Elige una opción de la lista",
    "string_type": "Debe ser un texto",
    "int_parsing": "Debe ser un número entero",
    "greater_than_equal": "El valor es demasiado pequeño",
    "less_than_equal": "El valor es demasiado grande",
}


async def validation_error_handler(_: Request, exc: Exception) -> JSONResponse:
    """Errores de Pydantic con el mismo formato único (AGENTS.md §4).

    Pydantic valida los schemas (ej. un campo obligatorio vacío) antes de entrar al endpoint;
    por defecto FastAPI responde en otro formato, y aquí se traduce al nuestro.
    """
    if not isinstance(exc, RequestValidationError):
        raise exc
    errors = [
        # e["loc"] es la ruta del campo, ej. ("body", "username"): el último elemento es el campo
        {
            "field": str(e["loc"][-1]) if e["loc"] else None,
            "code": e["type"],
            "message": SPANISH_MESSAGES.get(e["type"], e["msg"]),
        }
        for e in exc.errors()
    ]
    return JSONResponse(status_code=422, content={"errors": errors})
