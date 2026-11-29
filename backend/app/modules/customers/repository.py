"""Acceso a datos de `clientes`. Solo consultas: sin reglas de negocio ni commit."""

from sqlalchemy import Select, func, or_, select
from sqlalchemy.orm import Session

from app.modules.customers.models import Cliente


def get_by_id(session: Session, id_cliente: int) -> Cliente | None:
    return session.get(Cliente, id_cliente)


def add(session: Session, cliente: Cliente) -> None:
    session.add(cliente)
    session.flush()  # envía el INSERT ya: un documento repetido falla aquí (IntegrityError)


def _filtered(query: str | None, active: bool | None) -> Select[Cliente]:
    """SELECT con los filtros de búsqueda y estado (sin paginar)."""
    statement = select(Cliente)
    if query:
        # autoescape=True: un % o _ escrito por la persona se busca como texto, no como comodín.
        # La colación de MySQL (utf8mb4_0900_ai_ci) ignora mayúsculas y tildes.
        statement = statement.where(
            or_(
                Cliente.nombre.contains(query, autoescape=True),
                Cliente.razon_social.contains(query, autoescape=True),
                Cliente.documento_id.contains(query, autoescape=True),
                Cliente.ciudad.contains(query, autoescape=True),
            )
        )
    if active is not None:
        statement = statement.where(Cliente.activo.is_(active))
    return statement


def list_page(
    session: Session, *, query: str | None, active: bool | None, offset: int, limit: int
) -> tuple[list[Cliente], int]:
    """Devuelve (clientes de la página, total con ese filtro), ordenados por nombre."""
    statement = _filtered(query, active)
    total = session.scalar(select(func.count()).select_from(statement.subquery())) or 0
    rows = session.scalars(
        statement.order_by(Cliente.nombre, Cliente.id_cliente).offset(offset).limit(limit)
    ).all()
    return list(rows), total
