"""Acceso a datos de `movimiento_inventario`. Solo consultas: sin reglas ni commit."""

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.modules.inventory.models import MovimientoInventario


def add(session: Session, movimiento: MovimientoInventario) -> None:
    session.add(movimiento)
    session.flush()


def list_for_product(
    session: Session, id_producto: int, *, offset: int, limit: int
) -> tuple[list[MovimientoInventario], int]:
    """Movimientos de un producto, del más reciente al más antiguo, y cuántos hay en total."""
    condition = MovimientoInventario.id_producto == id_producto
    total = (
        session.scalar(select(func.count()).select_from(MovimientoInventario).where(condition)) or 0
    )
    rows = session.scalars(
        select(MovimientoInventario)
        .where(condition)
        # id desc desempata movimientos del mismo segundo (DATETIME no guarda milisegundos)
        .order_by(MovimientoInventario.fecha.desc(), MovimientoInventario.id_movimiento.desc())
        .offset(offset)
        .limit(limit)
    ).all()
    return list(rows), total
