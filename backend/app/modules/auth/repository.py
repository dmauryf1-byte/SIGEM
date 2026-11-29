"""Acceso a datos de `refresh_tokens`. Solo consultas: sin reglas de negocio ni commit.

Capa repository (AGENTS.md §2): el service decide QUÉ hacer; el repository sabe CÓMO
leer o escribir en la BD. Así, si cambia una consulta, solo se toca este archivo.
"""

from datetime import datetime

from sqlalchemy import select, update
from sqlalchemy.orm import Session

from app.modules.auth.models import RefreshToken


def get_by_hash_for_update(session: Session, token_hash: str) -> RefreshToken | None:
    """Busca un token por su hash y bloquea la fila hasta el commit."""
    # FOR UPDATE: dos renovaciones simultáneas con el mismo token no pueden rotarlo las dos
    # SQL equivalente: SELECT * FROM refresh_tokens WHERE token_hash = ? FOR UPDATE
    return session.scalar(
        select(RefreshToken).where(RefreshToken.token_hash == token_hash).with_for_update()
    )


def session_is_active(session: Session, session_id: str) -> bool:
    """True si la sesión tiene al menos un token sin revocar."""
    return (
        session.scalar(
            select(RefreshToken.id)
            .where(RefreshToken.session_id == session_id, RefreshToken.revoked_at.is_(None))
            .limit(1)  # basta con encontrar uno
        )
        is not None
    )


def add(session: Session, token: RefreshToken) -> None:
    session.add(token)
    session.flush()  # flush envía el INSERT (y obtiene el id) pero sin commit todavía


def revoke_session(session: Session, session_id: str, now: datetime) -> None:
    """Revoca todos los tokens vivos de una sesión (cerrar sesión en este navegador)."""
    session.execute(
        update(RefreshToken)
        .where(RefreshToken.session_id == session_id, RefreshToken.revoked_at.is_(None))
        .values(revoked_at=now)
    )


def revoke_user(session: Session, user_id: int, now: datetime) -> None:
    """Revoca todas las sesiones de un usuario (ej. al cambiarle la contraseña)."""
    session.execute(
        update(RefreshToken)
        .where(RefreshToken.user_id == user_id, RefreshToken.revoked_at.is_(None))
        .values(revoked_at=now)
    )
