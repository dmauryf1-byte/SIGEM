"""Acceso a datos de `proveedor`. Solo consultas: sin reglas de negocio ni commit."""

from sqlalchemy import Select, func, or_, select
from sqlalchemy.orm import Session

from app.modules.suppliers.models import Proveedor


def get_by_id(session: Session, id_proveedor: int) -> Proveedor | None:
    return session.get(Proveedor, id_proveedor)


def add(session: Session, proveedor: Proveedor) -> None:
    session.add(proveedor)
    session.flush()  # un documento repetido falla aquí (IntegrityError)


def _filtered(query: str | None, active: bool | None) -> Select[Proveedor]:
    """SELECT con búsqueda y filtro de estado (sin paginar)."""
    statement = select(Proveedor)
    if query:
        # autoescape: % y _ escritos por la persona se buscan como texto, no como comodín
        statement = statement.where(
            or_(
                Proveedor.razon_social.contains(query, autoescape=True),
                Proveedor.nombre_contacto.contains(query, autoescape=True),
                Proveedor.documento_id.contains(query, autoescape=True),
                Proveedor.ciudad.contains(query, autoescape=True),
            )
        )
    if active is not None:
        statement = statement.where(Proveedor.activo.is_(active))
    return statement


def list_page(
    session: Session, *, query: str | None, active: bool | None, offset: int, limit: int
) -> tuple[list[Proveedor], int]:
    """Devuelve (proveedores de la página, total con ese filtro), ordenados por razón social."""
    statement = _filtered(query, active)
    total = session.scalar(select(func.count()).select_from(statement.subquery())) or 0
    rows = session.scalars(
        statement.order_by(Proveedor.razon_social, Proveedor.id_proveedor)
        .offset(offset)
        .limit(limit)
    ).all()
    return list(rows), total


def names_by_id(session: Session, ids: set[int]) -> dict[int, str]:
    """{id_proveedor: razón social} de los proveedores pedidos (para mostrar en otras tablas)."""
    if not ids:
        return {}
    rows = session.execute(
        select(Proveedor.id_proveedor, Proveedor.razon_social).where(
            Proveedor.id_proveedor.in_(ids)
        )
    )
    return {row.id_proveedor: row.razon_social for row in rows}


def ids_matching(session: Session, query: str) -> list[int]:
    """Ids de los proveedores cuya razón social contiene el texto (comodines literales)."""
    return list(
        session.scalars(
            select(Proveedor.id_proveedor).where(
                Proveedor.razon_social.contains(query, autoescape=True)
            )
        )
    )
