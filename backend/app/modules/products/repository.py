"""Acceso a datos de `producto`. Solo consultas: sin reglas de negocio ni commit."""

from sqlalchemy import Select, func, or_, select
from sqlalchemy.orm import Session

from app.modules.products.models import Producto


def get_by_id(session: Session, id_producto: int) -> Producto | None:
    return session.get(Producto, id_producto)


def get_for_update(session: Session, id_producto: int) -> Producto | None:
    """Lee el producto y BLOQUEA su fila hasta el commit o rollback (AGENTS.md §3.2).

    SQL: SELECT * FROM producto WHERE id_producto = ? FOR UPDATE
    Si otra transacción quiere cambiar el mismo stock, espera a que esta termine y luego lee el
    valor ya actualizado. Así dos ajustes a la vez nunca dejan el stock negativo.
    populate_existing: si el objeto ya estaba en la sesión, se recarga con el valor de la BD.
    """
    return session.scalar(
        select(Producto)
        .where(Producto.id_producto == id_producto)
        .with_for_update()
        .execution_options(populate_existing=True)
    )


def add(session: Session, producto: Producto) -> None:
    session.add(producto)
    session.flush()  # obtiene el id_producto para registrar el movimiento inicial


def _filtered(query: str | None, supplier_ids: list[int], active: bool | None) -> Select[Producto]:
    """SELECT con búsqueda (nombre del producto o de su proveedor) y filtro de estado."""
    statement = select(Producto)
    if query:
        conditions = [Producto.nombre.contains(query, autoescape=True)]
        if supplier_ids:  # proveedores cuyo nombre coincide (los busca el service de proveedores)
            conditions.append(Producto.id_proveedor.in_(supplier_ids))
        statement = statement.where(or_(*conditions))
    if active is not None:
        statement = statement.where(Producto.activo.is_(active))
    return statement


def list_page(
    session: Session,
    *,
    query: str | None,
    supplier_ids: list[int],
    active: bool | None,
    offset: int,
    limit: int,
) -> tuple[list[Producto], int]:
    """Devuelve (productos de la página, total con ese filtro), ordenados por nombre."""
    statement = _filtered(query, supplier_ids, active)
    total = session.scalar(select(func.count()).select_from(statement.subquery())) or 0
    rows = session.scalars(
        statement.order_by(Producto.nombre, Producto.id_producto).offset(offset).limit(limit)
    ).all()
    return list(rows), total
