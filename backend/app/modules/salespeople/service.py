"""Reglas de negocio de vendedores (SIGEM-007). Aquí se hace commit o rollback.

- Un vendedor no se borra: se desactiva (AGENTS.md §3.9). Sus facturas lo siguen apuntando.
- Tipo + número de documento no se repiten (índice único de la migración 0004 → error 409).
"""

from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.core.db import is_unique_violation
from app.core.errors import AppError
from app.core.money import round_money
from app.core.pagination import PageParams
from app.modules.salespeople import repository
from app.modules.salespeople.models import Vendedor
from app.modules.salespeople.schemas import SalespersonIn

DOCUMENT_CONSTRAINT = "uq_vendedor_documento"  # índice único (tipo_documento, documento_id)


def _not_found() -> AppError:
    return AppError(404, "salesperson_not_found", "El vendedor no existe")


def _document_taken() -> AppError:
    return AppError(
        409,
        "salesperson_document_taken",
        "Ya existe un vendedor con ese tipo y número de documento",
        field="document_number",
    )


def _apply(vendedor: Vendedor, data: SalespersonIn) -> None:
    """Copia los datos del formulario (en inglés) a las columnas (en español)."""
    vendedor.nombre = data.name
    vendedor.tipo_documento = data.document_type.value
    vendedor.documento_id = data.document_number
    vendedor.email = data.email
    vendedor.telefono = data.phone
    # Siempre con 2 decimales ("7" → 7.00), como lo devuelve la BD al leerlo
    vendedor.porcentaje_comision = round_money(data.commission_rate)


def _save(session: Session, vendedor: Vendedor) -> Vendedor:
    try:
        repository.add(session, vendedor)
        session.commit()
    except IntegrityError as exc:
        session.rollback()
        if is_unique_violation(exc, DOCUMENT_CONSTRAINT):
            raise _document_taken() from exc
        raise
    return vendedor


# ---------------------------------------------------------------- consultas


def get(session: Session, id_vendedor: int) -> Vendedor:
    vendedor = repository.get_by_id(session, id_vendedor)
    if vendedor is None:
        raise _not_found()
    return vendedor


def list_salespeople(
    session: Session, *, query: str | None, active: bool | None, page: PageParams
) -> tuple[list[Vendedor], int]:
    return repository.list_page(
        session,
        query=(query or "").strip() or None,
        active=active,
        offset=page.offset,
        limit=page.size,
    )


# ---------------------------------------------------------------- cambios


def create(session: Session, data: SalespersonIn) -> Vendedor:
    vendedor = Vendedor()
    _apply(vendedor, data)
    return _save(session, vendedor)


def update(session: Session, id_vendedor: int, data: SalespersonIn) -> Vendedor:
    vendedor = get(session, id_vendedor)
    _apply(vendedor, data)
    return _save(session, vendedor)


def set_active(session: Session, id_vendedor: int, active: bool) -> Vendedor:
    """Desactivar (False) o reactivar (True). El historial se conserva."""
    vendedor = get(session, id_vendedor)
    vendedor.activo = active
    session.commit()
    return vendedor
