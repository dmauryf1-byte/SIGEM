"""Historial de inventario (SIGEM-006).

Este service NO cambia el stock: eso lo hace products.service con la fila del producto
bloqueada. Aquí solo se anota el movimiento, dentro de la MISMA transacción (por eso no hay
commit: lo hace quien llama). Así, si algo falla, se deshacen juntos el stock y su registro.
"""

from sqlalchemy.orm import Session

from app.core.pagination import PageParams
from app.modules.inventory import repository
from app.modules.inventory.models import MovementType, MovimientoInventario
from app.modules.inventory.schemas import MovementOut
from app.modules.users import service as users_service


def record_movement(
    session: Session,
    *,
    product_id: int,
    user_id: int,
    movement_type: MovementType,
    quantity: int,
    resulting_stock: int,
    reason: str,
) -> None:
    """Anota un cambio de stock. Sin commit: va en la transacción de quien llama."""
    repository.add(
        session,
        MovimientoInventario(
            id_producto=product_id,
            id_usuario=user_id,
            tipo=movement_type.value,
            cantidad=quantity,
            stock_resultante=resulting_stock,
            motivo=reason,
        ),
    )


def list_for_product(
    session: Session, product_id: int, page: PageParams
) -> tuple[list[MovementOut], int]:
    """Página del historial de un producto, con el nombre de quien hizo cada movimiento."""
    rows, total = repository.list_for_product(
        session, product_id, offset=page.offset, limit=page.size
    )
    names = users_service.names_by_id(session, {row.id_usuario for row in rows})
    items = [
        MovementOut(
            id=row.id_movimiento,
            type=row.tipo,
            quantity=row.cantidad,
            resulting_stock=row.stock_resultante,
            reason=row.motivo,
            user_name=names.get(row.id_usuario, "—"),
            created_at=row.fecha,
        )
        for row in rows
    ]
    return items, total
