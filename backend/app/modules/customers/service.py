"""Reglas de negocio de clientes (SIGEM-005). Aquí se hace commit o rollback.

- Un cliente no se borra nunca: se desactiva (AGENTS.md §3.9).
- No puede haber dos clientes con el mismo tipo y número de documento: lo garantiza el índice
  único de MySQL y aquí se traduce a un error 409 entendible.
"""

from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.core.db import is_unique_violation
from app.core.errors import AppError
from app.core.pagination import PageParams
from app.modules.customers import repository
from app.modules.customers.models import Cliente
from app.modules.customers.schemas import CustomerIn

DOCUMENT_CONSTRAINT = "uq_clientes_documento"  # índice único (tipo_documento, documento_id)


def _not_found() -> AppError:
    return AppError(404, "customer_not_found", "El cliente no existe")


def _document_taken() -> AppError:
    return AppError(
        409,
        "customer_document_taken",
        "Ya existe un cliente con ese tipo y número de documento",
        field="document_number",
    )


def _apply(cliente: Cliente, data: CustomerIn) -> None:
    """Copia los datos del formulario (en inglés) a las columnas (en español)."""
    cliente.nombre = data.name
    cliente.tipo_documento = data.document_type.value
    cliente.documento_id = data.document_number
    cliente.razon_social = data.business_name
    cliente.direccion = data.address
    cliente.telefono = data.phone
    cliente.ciudad = data.city


def _save(session: Session, cliente: Cliente) -> Cliente:
    """Commit; si MySQL rechaza el documento repetido, rollback y error 409."""
    try:
        repository.add(session, cliente)
        session.commit()
    except IntegrityError as exc:
        session.rollback()
        if is_unique_violation(exc, DOCUMENT_CONSTRAINT):
            raise _document_taken() from exc
        raise
    return cliente


# ---------------------------------------------------------------- consultas


def get(session: Session, id_cliente: int) -> Cliente:
    cliente = repository.get_by_id(session, id_cliente)
    if cliente is None:
        raise _not_found()
    return cliente


def list_customers(
    session: Session, *, query: str | None, active: bool | None, page: PageParams
) -> tuple[list[Cliente], int]:
    return repository.list_page(
        session,
        query=(query or "").strip() or None,
        active=active,
        offset=page.offset,
        limit=page.size,
    )


# ---------------------------------------------------------------- cambios


def create(session: Session, data: CustomerIn) -> Cliente:
    cliente = Cliente()
    _apply(cliente, data)
    return _save(session, cliente)


def update(session: Session, id_cliente: int, data: CustomerIn) -> Cliente:
    cliente = get(session, id_cliente)
    _apply(cliente, data)
    return _save(session, cliente)


def set_active(session: Session, id_cliente: int, active: bool) -> Cliente:
    """Desactivar (active=False) o reactivar (True). El historial del cliente se conserva."""
    cliente = get(session, id_cliente)
    cliente.activo = active
    session.commit()
    return cliente
