"""Acceso a datos de `vendedor`. Solo consultas: sin reglas de negocio ni commit."""

from sqlalchemy import Select, func, or_, select
from sqlalchemy.orm import Session

from app.modules.salespeople.models import Vendedor


def get_by_id(session: Session, id_vendedor: int) -> Vendedor | None:
    return session.get(Vendedor, id_vendedor)


def add(session: Session, vendedor: Vendedor) -> None:
    session.add(vendedor)
    session.flush()  # un documento repetido falla aquí (IntegrityError)


def _filtered(query: str | None, active: bool | None) -> Select[Vendedor]:
    """SELECT con búsqueda y filtro de estado (sin paginar)."""
    statement = select(Vendedor)
    if query:
        # autoescape: % y _ escritos por la persona se buscan como texto, no como comodín
        statement = statement.where(
            or_(
                Vendedor.nombre.contains(query, autoescape=True),
                Vendedor.documento_id.contains(query, autoescape=True),
                Vendedor.email.contains(query, autoescape=True),
            )
        )
    if active is not None:
        statement = statement.where(Vendedor.activo.is_(active))
    return statement


def list_page(
    session: Session, *, query: str | None, active: bool | None, offset: int, limit: int
) -> tuple[list[Vendedor], int]:
    """Devuelve (vendedores de la página, total con ese filtro), ordenados por nombre."""
    statement = _filtered(query, active)
    total = session.scalar(select(func.count()).select_from(statement.subquery())) or 0
    rows = session.scalars(
        statement.order_by(Vendedor.nombre, Vendedor.id_vendedor).offset(offset).limit(limit)
    ).all()
    return list(rows), total
