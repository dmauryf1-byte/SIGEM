"""Reglas de negocio de productos e inventario (SIGEM-006). Aquí se hace commit o rollback.

- El stock solo cambia al crear (stock inicial) y con un ajuste manual con motivo; cada cambio
  queda en el historial (inventory.service) dentro de la MISMA transacción.
- El ajuste bloquea la fila del producto (FOR UPDATE) y valida que el stock no quede negativo;
  además la BD tiene CHECK (stock >= 0) (AGENTS.md §3.2 y §3.3).
- El proveedor se valida a través de suppliers.service, nunca de su repository (AGENTS.md §2).
- Un producto no se borra: se desactiva (AGENTS.md §3.9).
"""

from decimal import Decimal

from sqlalchemy.orm import Session

from app.core.errors import AppError
from app.core.money import round_money
from app.core.pagination import PageParams
from app.modules.inventory import service as inventory_service
from app.modules.inventory.models import MovementType
from app.modules.inventory.schemas import MovementOut
from app.modules.products import repository
from app.modules.products.models import Producto
from app.modules.products.schemas import ProductCreateIn, ProductIn, ProductOut
from app.modules.suppliers import service as suppliers_service

INITIAL_STOCK_REASON = "Stock inicial"


def _not_found() -> AppError:
    return AppError(404, "product_not_found", "El producto no existe")


def _apply(producto: Producto, data: ProductIn) -> None:
    """Copia los datos del formulario (en inglés) a las columnas (en español)."""
    producto.nombre = data.name
    producto.id_proveedor = data.supplier_id
    # Ya traen como máximo 2 decimales (lo valida el schema): quantize solo deja "28500.00"
    producto.precio_compra = round_money(data.purchase_price)
    producto.precio_venta = round_money(data.sale_price)
    producto.porcentaje_iva = Decimal(data.vat_rate)  # 0, 5 o 19 (lo valida el schema)


# ---------------------------------------------------------------- salida


def to_out(session: Session, productos: list[Producto]) -> list[ProductOut]:
    """Arma la respuesta con el nombre del proveedor (una sola consulta para toda la página)."""
    names = suppliers_service.names_by_id(session, {p.id_proveedor for p in productos})
    return [
        ProductOut(
            id=p.id_producto,
            name=p.nombre,
            supplier_id=p.id_proveedor,
            supplier_name=names.get(p.id_proveedor, "—"),
            purchase_price=p.precio_compra,
            sale_price=p.precio_venta,
            vat_rate=int(p.porcentaje_iva),
            stock=p.stock,
            is_active=p.activo,
            created_at=p.fecha_creacion,
            updated_at=p.fecha_actualizacion,
        )
        for p in productos
    ]


# ---------------------------------------------------------------- consultas


def get(session: Session, id_producto: int) -> Producto:
    producto = repository.get_by_id(session, id_producto)
    if producto is None:
        raise _not_found()
    return producto


def list_products(
    session: Session, *, query: str | None, active: bool | None, page: PageParams
) -> tuple[list[Producto], int]:
    query = (query or "").strip() or None
    supplier_ids = suppliers_service.ids_matching(session, query) if query else []
    return repository.list_page(
        session,
        query=query,
        supplier_ids=supplier_ids,
        active=active,
        offset=page.offset,
        limit=page.size,
    )


def movements(
    session: Session, id_producto: int, page: PageParams
) -> tuple[list[MovementOut], int]:
    get(session, id_producto)  # 404 si el producto no existe
    return inventory_service.list_for_product(session, id_producto, page)


# ---------------------------------------------------------------- cambios


def create(session: Session, data: ProductCreateIn, *, user_id: int) -> Producto:
    """Crea el producto y, si trae stock inicial, lo anota en el historial. Una transacción."""
    suppliers_service.ensure_assignable(session, data.supplier_id, must_be_active=True)
    producto = Producto(stock=data.stock)
    _apply(producto, data)
    repository.add(session, producto)
    if data.stock > 0:
        inventory_service.record_movement(
            session,
            product_id=producto.id_producto,
            user_id=user_id,
            movement_type=MovementType.INITIAL,
            quantity=data.stock,
            resulting_stock=data.stock,
            reason=INITIAL_STOCK_REASON,
        )
    session.commit()
    return producto


def update(session: Session, id_producto: int, data: ProductIn) -> Producto:
    """Edita los datos del producto. El stock no se toca (solo cambia con un ajuste)."""
    producto = get(session, id_producto)
    # Un proveedor inactivo no se puede asignar, pero el producto puede conservar el que ya tenía
    changing_supplier = data.supplier_id != producto.id_proveedor
    suppliers_service.ensure_assignable(session, data.supplier_id, must_be_active=changing_supplier)
    _apply(producto, data)
    session.commit()
    return producto


def set_active(session: Session, id_producto: int, active: bool) -> Producto:
    """Desactivar (False) o reactivar (True). El historial se conserva."""
    producto = get(session, id_producto)
    producto.activo = active
    session.commit()
    return producto


def adjust_stock(
    session: Session, id_producto: int, *, quantity: int, reason: str, user_id: int
) -> Producto:
    """Suma (+) o resta (−) unidades con un motivo. Nunca deja el stock negativo.

    Paso a paso, todo en UNA transacción:
    1. Bloquear la fila del producto (FOR UPDATE): otro ajuste a la vez tiene que esperar.
    2. Calcular el stock nuevo y rechazar con 409 si quedaría negativo.
    3. Guardar el stock y anotar el movimiento en el historial.
    4. Commit (libera el bloqueo). Si algo falla antes, rollback y no cambia nada.
    """
    producto = repository.get_for_update(session, id_producto)
    if producto is None:
        session.rollback()
        raise _not_found()
    new_stock = producto.stock + quantity
    if new_stock < 0:
        available = producto.stock
        session.rollback()  # libera el bloqueo sin cambiar nada
        raise AppError(
            409,
            "insufficient_stock",
            f"No hay stock suficiente: hay {available} unidades",
            field="quantity",
        )
    producto.stock = new_stock
    inventory_service.record_movement(
        session,
        product_id=producto.id_producto,
        user_id=user_id,
        movement_type=MovementType.ADJUSTMENT,
        quantity=quantity,
        resulting_stock=new_stock,
        reason=reason,
    )
    session.commit()
    return producto
