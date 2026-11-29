"""Endpoints HTTP de productos e inventario: /api/v1/products (SIGEM-006).

Listar, ver y consultar el historial: cualquier usuario con sesión. Crear, editar,
desactivar, activar y ajustar stock: solo Administrador. Las reglas están en service.py.
"""

from typing import Annotated, Literal

from fastapi import APIRouter, Depends, Query, status
from sqlalchemy.orm import Session

from app.core.db import get_session
from app.core.pagination import Page, Pagination
from app.modules.auth.dependencies import CurrentUser, require_role
from app.modules.inventory.schemas import MovementOut, StockAdjustmentIn
from app.modules.products import service
from app.modules.products.models import Producto
from app.modules.products.schemas import ProductCreateIn, ProductIn, ProductOut
from app.modules.users.models import Role, User

router = APIRouter(prefix="/products", tags=["products"])

DbSession = Annotated[Session, Depends(get_session)]
# Usuario con rol Administrador (403 si es Vendedor). Su id queda en el historial.
AdminUser = Annotated[User, Depends(require_role(Role.ADMIN))]


def _one(db: Session, producto: Producto) -> ProductOut:
    """Un producto con el nombre de su proveedor."""
    return service.to_out(db, [producto])[0]


@router.get("")
def list_products(
    db: DbSession,
    _: CurrentUser,
    pagination: Pagination,
    q: Annotated[str | None, Query(max_length=100)] = None,
    status: Literal["active", "inactive"] | None = None,
) -> Page[ProductOut]:
    active = None if status is None else status == "active"
    rows, total = service.list_products(db, query=q, active=active, page=pagination)
    return Page[ProductOut](
        items=service.to_out(db, rows), total=total, page=pagination.page, size=pagination.size
    )


@router.get("/{product_id}")
def get_product(product_id: int, db: DbSession, _: CurrentUser) -> ProductOut:
    return _one(db, service.get(db, product_id))


@router.post("", status_code=status.HTTP_201_CREATED)
def create_product(body: ProductCreateIn, db: DbSession, user: AdminUser) -> ProductOut:
    return _one(db, service.create(db, body, user_id=user.id))


@router.put("/{product_id}")
def update_product(product_id: int, body: ProductIn, db: DbSession, _: AdminUser) -> ProductOut:
    return _one(db, service.update(db, product_id, body))


@router.post("/{product_id}/deactivate")
def deactivate_product(product_id: int, db: DbSession, _: AdminUser) -> ProductOut:
    return _one(db, service.set_active(db, product_id, active=False))


@router.post("/{product_id}/activate")
def activate_product(product_id: int, db: DbSession, _: AdminUser) -> ProductOut:
    return _one(db, service.set_active(db, product_id, active=True))


@router.post("/{product_id}/stock-adjustments", status_code=status.HTTP_201_CREATED)
def adjust_stock(
    product_id: int, body: StockAdjustmentIn, db: DbSession, user: AdminUser
) -> ProductOut:
    """Ajuste manual de stock (+ o −) con motivo. 409 si el stock quedaría negativo."""
    producto = service.adjust_stock(
        db, product_id, quantity=body.quantity, reason=body.reason, user_id=user.id
    )
    return _one(db, producto)


@router.get("/{product_id}/stock-movements")
def stock_movements(
    product_id: int, db: DbSession, _: CurrentUser, pagination: Pagination
) -> Page[MovementOut]:
    """Historial de stock del producto, del más reciente al más antiguo."""
    items, total = service.movements(db, product_id, pagination)
    return Page[MovementOut](items=items, total=total, page=pagination.page, size=pagination.size)
