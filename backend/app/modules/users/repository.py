"""Acceso a datos de `users`. Solo consultas: sin reglas de negocio ni commit."""

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.modules.users.models import User


def get_by_id(session: Session, user_id: int) -> User | None:
    return session.get(User, user_id)  # busca por llave primaria


def get_by_username(session: Session, username: str) -> User | None:
    # SQL equivalente: SELECT * FROM users WHERE username = ?
    return session.scalar(select(User).where(User.username == username))


def get_by_username_for_update(session: Session, username: str) -> User | None:
    # FOR UPDATE: intentos de login simultáneos no pueden pisarse el contador de fallos
    return session.scalar(select(User).where(User.username == username).with_for_update())


def add(session: Session, user: User) -> None:
    session.add(user)
    session.flush()  # envía el INSERT ya: si el username está repetido, falla aquí


def names_by_id(session: Session, ids: set[int]) -> dict[int, str]:
    """{id: nombre completo} de los usuarios pedidos (ej. quién hizo un ajuste de stock)."""
    if not ids:
        return {}
    rows = session.execute(select(User.id, User.full_name).where(User.id.in_(ids)))
    return {row.id: row.full_name for row in rows}
