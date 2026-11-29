"""Endpoints HTTP de autenticación: /api/v1/auth/login, /refresh, /logout y /me.

Capa router (AGENTS.md §2): recibe la petición, llama al service y arma la respuesta
(código HTTP, cookies, JSON). Las reglas (bloqueo, vencimientos…) están en service.py.

Por qué cookies HttpOnly y no localStorage: JavaScript no puede leer una cookie HttpOnly,
así que si alguien inyecta un script (XSS) no puede robar la sesión (AGENTS.md §5.7).
"""

from typing import Annotated

from fastapi import APIRouter, Cookie, Depends, Response
from sqlalchemy.orm import Session

from app.core import security
from app.core.clock import utcnow
from app.core.config import settings
from app.core.db import get_session
from app.core.errors import AppError
from app.modules.auth import service
from app.modules.auth.dependencies import ACCESS_COOKIE, CurrentUser
from app.modules.auth.schemas import LoginRequest, LoginResponse, UserOut

router = APIRouter(prefix="/auth", tags=["auth"])  # todas las rutas de aquí empiezan con /auth

REFRESH_COOKIE = "sigem_refresh"
# path = rutas a las que el navegador envía cada cookie. La de renovación solo viaja a /auth,
# así no se expone en cada petición.
ACCESS_PATH = "/api"
REFRESH_PATH = "/api/v1/auth"

# Atajos de tipo para no repetir la anotación completa en cada endpoint
DbSession = Annotated[Session, Depends(get_session)]
RefreshCookie = Annotated[str | None, Cookie(alias=REFRESH_COOKIE)]


# ---------------------------------------------------------------- ayudantes de cookies


def _set_cookie(response: Response, name: str, value: str, max_age: int, path: str) -> None:
    response.set_cookie(
        name,
        value,
        max_age=max_age,  # segundos que dura en el navegador
        path=path,
        httponly=True,  # JavaScript no la puede leer
        secure=settings.cookie_secure,  # solo por HTTPS (false en local con http)
        samesite="strict",  # no se envía desde otros sitios: protege contra CSRF
    )


def _set_cookies(response: Response, session: service.Session) -> None:
    access_ttl = int(security.ACCESS_TOKEN_TTL.total_seconds())
    refresh_ttl = int((session.refresh_expires_at - utcnow()).total_seconds())
    _set_cookie(response, ACCESS_COOKIE, session.access_token, access_ttl, ACCESS_PATH)
    _set_cookie(response, REFRESH_COOKIE, session.refresh_token, refresh_ttl, REFRESH_PATH)


def _clear_cookies(response: Response) -> None:
    response.delete_cookie(ACCESS_COOKIE, path=ACCESS_PATH)
    response.delete_cookie(REFRESH_COOKIE, path=REFRESH_PATH)


# ---------------------------------------------------------------- endpoints


@router.post("/login")
def login(body: LoginRequest, db: DbSession, response: Response) -> LoginResponse:
    """Recibe usuario y contraseña; si son correctos, deja las dos cookies de sesión."""
    # `body` ya llega validado por Pydantic (LoginRequest); si no, FastAPI responde 422 solo
    session = service.login(db, username=body.username, password=body.password, now=utcnow())
    _set_cookies(response, session)
    return LoginResponse(user=UserOut.model_validate(session.user))  # nunca devuelve el hash


@router.post("/refresh")
def refresh(db: DbSession, response: Response, token: RefreshCookie = None) -> LoginResponse:
    """El frontend lo llama solo cuando el JWT vence (401) para seguir sin pedir clave."""
    try:
        session = service.refresh(db, token or "", utcnow())
    except AppError:
        _clear_cookies(response)  # sesión inválida: se borran las cookies del navegador
        raise
    _set_cookies(response, session)
    return LoginResponse(user=UserOut.model_validate(session.user))


@router.post("/logout", status_code=204)  # 204 = éxito sin contenido
def logout(db: DbSession, response: Response, token: RefreshCookie = None) -> None:
    if token:
        service.logout(db, token, utcnow())
    _clear_cookies(response)


@router.get("/me")
def me(user: CurrentUser) -> UserOut:
    """Datos del usuario de la sesión (el marco de la app muestra su nombre y rol)."""
    return UserOut.model_validate(user)
