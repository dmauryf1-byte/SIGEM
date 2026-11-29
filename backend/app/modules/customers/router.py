"""Endpoints HTTP de clientes: /api/v1/customers (SIGEM-005).

Todos piden sesión iniciada (CurrentUser → 401 si no). Desactivar y activar piden además
rol Administrador (require_role → 403 para un Vendedor). Las reglas están en service.py.
"""

from typing import Annotated, Literal

from fastapi import APIRouter, Depends, Query, status
from sqlalchemy.orm import Session

from app.core.db import get_session
from app.core.pagination import Page, Pagination
from app.modules.auth.dependencies import CurrentUser, require_role
from app.modules.customers import service
from app.modules.customers.schemas import CustomerIn, CustomerOut
from app.modules.users.models import Role

router = APIRouter(prefix="/customers", tags=["customers"])

DbSession = Annotated[Session, Depends(get_session)]
AdminOnly = [Depends(require_role(Role.ADMIN))]


@router.get("")
def list_customers(
    db: DbSession,
    _: CurrentUser,
    pagination: Pagination,
    q: Annotated[str | None, Query(max_length=100)] = None,  # texto del buscador
    status: Literal["active", "inactive"] | None = None,  # chips Activo / Inactivo
) -> Page[CustomerOut]:
    active = None if status is None else status == "active"
    rows, total = service.list_customers(db, query=q, active=active, page=pagination)
    return Page[CustomerOut](
        items=[CustomerOut.model_validate(row) for row in rows],
        total=total,
        page=pagination.page,
        size=pagination.size,
    )


@router.post("", status_code=status.HTTP_201_CREATED)  # 201 = creado (AGENTS.md §4)
def create_customer(body: CustomerIn, db: DbSession, _: CurrentUser) -> CustomerOut:
    return CustomerOut.model_validate(service.create(db, body))


@router.get("/{customer_id}")
def get_customer(customer_id: int, db: DbSession, _: CurrentUser) -> CustomerOut:
    return CustomerOut.model_validate(service.get(db, customer_id))


@router.put("/{customer_id}")
def update_customer(
    customer_id: int, body: CustomerIn, db: DbSession, _: CurrentUser
) -> CustomerOut:
    return CustomerOut.model_validate(service.update(db, customer_id, body))


@router.post("/{customer_id}/deactivate", dependencies=AdminOnly)
def deactivate_customer(customer_id: int, db: DbSession) -> CustomerOut:
    return CustomerOut.model_validate(service.set_active(db, customer_id, active=False))


@router.post("/{customer_id}/activate", dependencies=AdminOnly)
def activate_customer(customer_id: int, db: DbSession) -> CustomerOut:
    return CustomerOut.model_validate(service.set_active(db, customer_id, active=True))
