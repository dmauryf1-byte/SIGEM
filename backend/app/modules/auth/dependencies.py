"""Dependencias de FastAPI para proteger endpoints: "¿quién eres?" y "¿tienes permiso?".

Cómo se usan en un endpoint:
    @router.get("/me")
    def me(user: CurrentUser): ...          → exige sesión iniciada (si no, 401)

    @router.post("/customers", dependencies=[Depends(require_role(Role.ADMIN))])
    def crear(...): ...                     → además exige rol Administrador (si no, 403)

FastAPI ejecuta estas funciones ANTES del endpoint; si lanzan error, el endpoint no corre.
"""

from collections.abc import Callable
from typing import Annotated

from fastapi import Cookie, Depends
from sqlalchemy.orm import Session

from app.core import security
from app.core.db import get_session
from app.core.errors import AppError
from app.modules.auth import service as auth_service
from app.modules.users import service as users_service
from app.modules.users.models import Role, User

ACCESS_COOKIE = "sigem_access"  # nombre de la cookie donde viaja el JWT de acceso


def get_current_user(
    session: Annotated[Session, Depends(get_session)],
    sigem_access: Annotated[str | None, Cookie()] = None,  # FastAPI lee la cookie por su nombre
) -> User:
    """Devuelve el usuario dueño de la cookie de acceso, o responde 401."""
    not_authenticated = AppError(401, "not_authenticated", "Inicia sesión para continuar")
    # 1. ¿Trae cookie?
    if not sigem_access:
        raise not_authenticated
    # 2. ¿El JWT es válido (firma correcta y no vencido)?
    try:
        claims = security.decode_access_token(sigem_access)
    except security.InvalidTokenError as exc:
        raise not_authenticated from exc
    # 3. ¿El usuario sigue existiendo y activo?
    # El rol y el estado salen de la BD, no del token: un usuario desactivado pierde acceso ya
    user = users_service.get_by_id(session, claims.user_id)
    if user is None or not user.is_active:
        raise not_authenticated
    # 4. ¿La sesión no fue cerrada (logout o cambio de contraseña)?
    if not auth_service.is_session_active(session, claims.session_id):
        raise not_authenticated
    return user


# Atajo de tipo: escribir `user: CurrentUser` equivale a pedir get_current_user
CurrentUser = Annotated[User, Depends(get_current_user)]


def require_role(*roles: Role) -> Callable[[User], User]:
    """Fábrica de dependencias: require_role(Role.ADMIN) deja pasar solo a administradores."""

    def check(user: CurrentUser) -> User:
        if user.role not in roles:
            raise AppError(403, "forbidden", "No tienes permiso para esta acción")
        return user

    return check
