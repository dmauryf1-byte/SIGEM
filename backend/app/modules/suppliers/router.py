"""Endpoints HTTP de proveedores: /api/v1/suppliers (SIGEM-008).

Listar y ver: cualquier usuario con sesión. Crear, editar, desactivar y activar: solo
Administrador (los proveedores fijan costos de compra). Las reglas están en service.py.
"""

from typing import Annotated, Literal

from fastapi import APIRouter, Depends, Query, status
from sqlalchemy.orm import Session

from app.core.db import get_session
from app.core.pagination import Page, Pagination
from app.modules.auth.dependencies import CurrentUser, require_role
from app.modules.suppliers import service
from app.modules.suppliers.schemas import SupplierIn, SupplierOut
from app.modules.users.models import Role

router = APIRouter(prefix="/suppliers", tags=["suppliers"])

DbSession = Annotated[Session, Depends(get_session)]
AdminOnly = [Depends(require_role(Role.ADMIN))]


@router.get("")
def list_suppliers(
    db: DbSession,
    _: CurrentUser,
    pagination: Pagination,
    q: Annotated[str | None, Query(max_length=100)] = None,
    status: Literal["active", "inactive"] | None = None,
) -> Page[SupplierOut]:
    active = None if status is None else status == "active"
    rows, total = service.list_suppliers(db, query=q, active=active, page=pagination)
    return Page[SupplierOut](
        items=[SupplierOut.model_validate(row) for row in rows],
        total=total,
        page=pagination.page,
        size=pagination.size,
    )


@router.get("/{supplier_id}")
def get_supplier(supplier_id: int, db: DbSession, _: CurrentUser) -> SupplierOut:
    return SupplierOut.model_validate(service.get(db, supplier_id))


@router.post("", status_code=status.HTTP_201_CREATED, dependencies=AdminOnly)
def create_supplier(body: SupplierIn, db: DbSession) -> SupplierOut:
    return SupplierOut.model_validate(service.create(db, body))


@router.put("/{supplier_id}", dependencies=AdminOnly)
def update_supplier(supplier_id: int, body: SupplierIn, db: DbSession) -> SupplierOut:
    return SupplierOut.model_validate(service.update(db, supplier_id, body))


@router.post("/{supplier_id}/deactivate", dependencies=AdminOnly)
def deactivate_supplier(supplier_id: int, db: DbSession) -> SupplierOut:
    return SupplierOut.model_validate(service.set_active(db, supplier_id, active=False))


@router.post("/{supplier_id}/activate", dependencies=AdminOnly)
def activate_supplier(supplier_id: int, db: DbSession) -> SupplierOut:
    return SupplierOut.model_validate(service.set_active(db, supplier_id, active=True))
