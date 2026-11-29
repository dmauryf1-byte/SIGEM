"""Contratos de entrada y salida de /auth (Pydantic).

Un schema dice qué forma tiene el JSON. FastAPI lo usa para:
- validar lo que llega (si falta `username` responde 422 sin entrar al endpoint), y
- filtrar lo que sale (UserOut no tiene password_hash, así que nunca se envía).
"""

from pydantic import BaseModel, ConfigDict, Field

from app.modules.users.models import Role


class LoginRequest(BaseModel):
    """JSON que envía el formulario de login: {"username": "...", "password": "..."}."""

    username: str = Field(min_length=1, max_length=50)
    password: str = Field(min_length=1, max_length=128)


class UserOut(BaseModel):
    """Datos públicos de un usuario (lo que puede ver el frontend)."""

    # from_attributes: permite crear el schema desde un objeto ORM (User) con model_validate
    model_config = ConfigDict(from_attributes=True)

    id: int
    username: str
    full_name: str
    role: Role


class LoginResponse(BaseModel):
    user: UserOut
