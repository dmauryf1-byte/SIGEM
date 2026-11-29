"""Login, renovación y cierre de sesión (SIGEM-004).

Sesión = JWT de acceso (15 min) + token de renovación opaco que dura 45 min y se rota en cada uso.
Ninguna sesión pasa de 1 día desde el login.

Línea de tiempo de una sesión:
    login ──► JWT (15 min) ──vence──► /refresh ──► JWT nuevo + refresh nuevo (el viejo se revoca)
    Si pasan 45 min sin usar la app, el refresh vence y hay que volver a iniciar sesión.

Capa service (AGENTS.md §2): aquí viven las reglas y aquí se hace commit/rollback.
"""

import secrets
from dataclasses import dataclass
from datetime import datetime, timedelta

from sqlalchemy.orm import Session as DbSession

from app.core import security
from app.core.errors import AppError
from app.modules.auth import repository
from app.modules.auth.models import RefreshToken
from app.modules.users import service as users_service  # otro módulo: solo por su service
from app.modules.users.models import User

REFRESH_IDLE_TTL = timedelta(minutes=45)  # inactividad máxima
SESSION_MAX_AGE = timedelta(days=1)  # tope absoluto aunque se use sin parar


@dataclass(frozen=True)
class Session:
    """Resultado de un login o renovación: lo que el router pone en las cookies."""

    user: User
    access_token: str
    refresh_token: str
    refresh_expires_at: datetime


# ---------------------------------------------------------------- errores con mensaje fijo


def _invalid_credentials() -> AppError:
    # Mismo mensaje si falla el usuario o la clave: no revela qué usuarios existen
    return AppError(401, "invalid_credentials", "Usuario o contraseña incorrectos")


def _account_locked() -> AppError:
    return AppError(
        423,  # 423 = recurso bloqueado
        "account_locked",
        "Cuenta bloqueada temporalmente. Intenta de nuevo en 15 minutos o pide al "
        "administrador que la desbloquee.",
    )


def _session_expired() -> AppError:
    return AppError(401, "session_expired", "La sesión terminó. Inicia sesión de nuevo")


# ---------------------------------------------------------------- emitir tokens


def _issue(
    db: DbSession, user: User, session_id: str, started_at: datetime, now: datetime
) -> Session:
    """Crea un refresh nuevo (guarda su hash) y un JWT de acceso para la misma sesión."""
    token, token_hash = security.new_refresh_token()
    # Vence a los 45 min, pero nunca después del tope de 1 día desde el login
    expires_at = min(now + REFRESH_IDLE_TTL, started_at + SESSION_MAX_AGE)
    repository.add(
        db,
        RefreshToken(
            user_id=user.id,
            session_id=session_id,
            token_hash=token_hash,
            session_started_at=started_at,
            expires_at=expires_at,
        ),
    )
    access = security.create_access_token(
        user_id=user.id, role=user.role.value, session_id=session_id, now=now
    )
    return Session(
        user=user, access_token=access, refresh_token=token, refresh_expires_at=expires_at
    )


# ---------------------------------------------------------------- casos de uso


def login(db: DbSession, *, username: str, password: str, now: datetime) -> Session:
    """Valida usuario y contraseña, aplica el bloqueo por intentos y abre la sesión."""
    # Se bloquea la fila del usuario para que dos intentos a la vez no se pisen el contador
    user = users_service.get_by_username_for_update(db, username)
    if user is None:
        db.rollback()
        security.verify_password(security.DUMMY_HASH, password)  # mismo tiempo que un usuario real
        raise _invalid_credentials()
    if users_service.is_locked(user, now):
        db.rollback()
        security.verify_password(security.DUMMY_HASH, password)  # no delatar el bloqueo por tiempo
        raise _account_locked()
    if not security.verify_password(user.password_hash, password):
        users_service.register_failed_login(user, now)  # suma 1 fallo (al 5.º bloquea)
        db.commit()  # el fallo se guarda aunque la respuesta sea error
        raise _account_locked() if users_service.is_locked(user, now) else _invalid_credentials()
    if not user.is_active:
        db.rollback()
        raise _invalid_credentials()

    # Todo correcto: se reinicia el contador y se crea una sesión con id aleatorio
    users_service.register_successful_login(user)
    result = _issue(db, user, secrets.token_urlsafe(32), now, now)
    db.commit()
    return result


def refresh(db: DbSession, token: str, now: datetime) -> Session:
    """Cambia un refresh válido por uno nuevo (rotación) y emite un JWT nuevo."""
    stored = repository.get_by_hash_for_update(db, security.hash_refresh_token(token))
    if stored is None:
        raise _session_expired()
    if stored.revoked_at is not None:
        # Un token ya usado vuelve a aparecer: puede ser robado, se cierra toda la sesión
        repository.revoke_session(db, stored.session_id, now)
        db.commit()
        raise _session_expired()
    user = users_service.get_by_id(db, stored.user_id)
    if (
        now >= stored.expires_at  # pasó el tiempo de inactividad
        or now >= stored.session_started_at + SESSION_MAX_AGE  # pasó el día máximo
        or user is None
        or not user.is_active
    ):
        db.rollback()
        raise _session_expired()

    stored.revoked_at = now  # el token usado ya no sirve más (rotación)
    result = _issue(db, user, stored.session_id, stored.session_started_at, now)
    db.commit()
    return result


def is_session_active(db: DbSession, session_id: str) -> bool:
    """Una sesión cerrada (logout, reset-password, token reutilizado) invalida su JWT de acceso."""
    return repository.session_is_active(db, session_id)


def logout(db: DbSession, token: str, now: datetime) -> None:
    stored = repository.get_by_hash_for_update(db, security.hash_refresh_token(token))
    if stored is not None:
        repository.revoke_session(db, stored.session_id, now)
    db.commit()


def reset_password(db: DbSession, username: str, new_password: str, now: datetime) -> User:
    """Cambia la clave y cierra todas las sesiones abiertas del usuario (una sola transacción)."""
    user = users_service.change_password(db, username, new_password)
    repository.revoke_user(db, user.id, now)
    db.commit()
    return user
