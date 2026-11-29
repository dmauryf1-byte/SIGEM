"""Reglas de negocio de proveedores (SIGEM-008). Aquí se hace commit o rollback.

- Un proveedor no se borra: se desactiva (AGENTS.md §3.9). Sus productos lo siguen apuntando.
- Tipo + número de documento no se repiten (índice único de MySQL → error 409).
"""

from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.core.db import is_unique_violation
from app.core.errors import AppError
from app.core.pagination import PageParams
from app.modules.suppliers import repository
from app.modules.suppliers.models import Proveedor
from app.modules.suppliers.schemas import SupplierIn

DOCUMENT_CONSTRAINT = "uq_proveedor_documento"  # índice único (tipo_documento, documento_id)


def _not_found() -> AppError:
    return AppError(404, "supplier_not_found", "El proveedor no existe")


def _document_taken() -> AppError:
    return AppError(
        409,
        "supplier_document_taken",
        "Ya existe un proveedor con ese tipo y número de documento",
        field="document_number",
    )


def _apply(proveedor: Proveedor, data: SupplierIn) -> None:
    """Copia los datos del formulario (en inglés) a las columnas (en español)."""
    proveedor.razon_social = data.business_name
    proveedor.tipo_documento = data.document_type.value
    proveedor.documento_id = data.document_number
    proveedor.nombre_contacto = data.contact_name
    proveedor.email = data.email
    proveedor.telefono = data.phone
    proveedor.direccion = data.address
    proveedor.ciudad = data.city


def _save(session: Session, proveedor: Proveedor) -> Proveedor:
    try:
        repository.add(session, proveedor)
        session.commit()
    except IntegrityError as exc:
        session.rollback()
        if is_unique_violation(exc, DOCUMENT_CONSTRAINT):
            raise _document_taken() from exc
        raise
    return proveedor


# ---------------------------------------------------------------- consultas


def get(session: Session, id_proveedor: int) -> Proveedor:
    proveedor = repository.get_by_id(session, id_proveedor)
    if proveedor is None:
        raise _not_found()
    return proveedor


def list_suppliers(
    session: Session, *, query: str | None, active: bool | None, page: PageParams
) -> tuple[list[Proveedor], int]:
    return repository.list_page(
        session,
        query=(query or "").strip() or None,
        active=active,
        offset=page.offset,
        limit=page.size,
    )


# ---------------------------------------------------------------- cambios


def create(session: Session, data: SupplierIn) -> Proveedor:
    proveedor = Proveedor()
    _apply(proveedor, data)
    return _save(session, proveedor)


def update(session: Session, id_proveedor: int, data: SupplierIn) -> Proveedor:
    proveedor = get(session, id_proveedor)
    _apply(proveedor, data)
    return _save(session, proveedor)


def set_active(session: Session, id_proveedor: int, active: bool) -> Proveedor:
    """Desactivar (False) o reactivar (True). El historial se conserva."""
    proveedor = get(session, id_proveedor)
    proveedor.activo = active
    session.commit()
    return proveedor


# ---------------------------------------------------------------- para otros módulos
# Productos (SIGEM-006) usa estas funciones; nunca el repository de proveedores (AGENTS.md §2).


def ensure_assignable(session: Session, id_proveedor: int, *, must_be_active: bool) -> None:
    """Valida que se pueda asignar ese proveedor a un producto; si no, 422 en `supplier_id`."""
    proveedor = repository.get_by_id(session, id_proveedor)
    if proveedor is None:
        raise AppError(422, "supplier_not_found", "El proveedor no existe", field="supplier_id")
    if must_be_active and not proveedor.activo:
        raise AppError(422, "supplier_inactive", "El proveedor está inactivo", field="supplier_id")


def names_by_id(session: Session, ids: set[int]) -> dict[int, str]:
    return repository.names_by_id(session, ids)


def ids_matching(session: Session, query: str) -> list[int]:
    return repository.ids_matching(session, query)
