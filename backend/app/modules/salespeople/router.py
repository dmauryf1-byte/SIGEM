"""Endpoints HTTP de vendedores: /api/v1/salespeople (SIGEM-007).

Listar y ver: cualquier usuario con sesión (la factura elige el vendedor de esta lista).
Crear, editar, desactivar y activar: solo Administrador (la comisión es información
administrativa). Las reglas están en service.py.
"""

from typing import Annotated, Literal

from fastapi import APIRouter, Depends, Query, status
from sqlalchemy.orm import Session

from app.core.db import get_session
from app.core.pagination import Page, Pagination
from app.modules.auth.dependencies import CurrentUser, require_role
from app.modules.salespeople import service
from app.modules.salespeople.schemas import SalespersonIn, SalespersonOut
from app.modules.users.models import Role

router = APIRouter(prefix="/salespeople", tags=["salespeople"])

DbSession = Annotated[Session, Depends(get_session)]
AdminOnly = [Depends(require_role(Role.ADMIN))]


@router.get("")
def list_salespeople(
    db: DbSession,
    _: CurrentUser,
    pagination: Pagination,
    q: Annotated[str | None, Query(max_length=100)] = None,
    status: Literal["active", "inactive"] | None = None,
) -> Page[SalespersonOut]:
    active = None if status is None else status == "active"
    rows, total = service.list_salespeople(db, query=q, active=active, page=pagination)
    return Page[SalespersonOut](
        items=[SalespersonOut.model_validate(row) for row in rows],
        total=total,
        page=pagination.page,
        size=pagination.size,
    )


@router.get("/{salesperson_id}")
def get_salesperson(salesperson_id: int, db: DbSession, _: CurrentUser) -> SalespersonOut:
    return SalespersonOut.model_validate(service.get(db, salesperson_id))


@router.post("", status_code=status.HTTP_201_CREATED, dependencies=AdminOnly)
def create_salesperson(body: SalespersonIn, db: DbSession) -> SalespersonOut:
    return SalespersonOut.model_validate(service.create(db, body))


@router.put("/{salesperson_id}", dependencies=AdminOnly)
def update_salesperson(salesperson_id: int, body: SalespersonIn, db: DbSession) -> SalespersonOut:
    return SalespersonOut.model_validate(service.update(db, salesperson_id, body))


@router.post("/{salesperson_id}/deactivate", dependencies=AdminOnly)
def deactivate_salesperson(salesperson_id: int, db: DbSession) -> SalespersonOut:
    return SalespersonOut.model_validate(service.set_active(db, salesperson_id, active=False))


@router.post("/{salesperson_id}/activate", dependencies=AdminOnly)
def activate_salesperson(salesperson_id: int, db: DbSession) -> SalespersonOut:
    return SalespersonOut.model_validate(service.set_active(db, salesperson_id, active=True))
