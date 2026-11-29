"""Tabla `clientes` (SIGEM-018, ADR-0003: nombres en español según el diagrama del humano).

Regla de negocio: un cliente con facturas NO se borra, se desactiva con `activo = False`
(AGENTS.md §3.9). La API de clientes (router, schemas, service, repository) llega en SIGEM-005.

Para agregar una columna (ej. email):
  1. Agregar aquí: email: Mapped[str | None] = mapped_column(String(150))
  2. Crear la migración: uv run alembic revision -m "email en clientes"  y escribir
     op.add_column(...) en upgrade() y op.drop_column(...) en downgrade().
  3. Aplicarla: uv run alembic upgrade head
"""

from datetime import datetime

from sqlalchemy import DateTime, String, UniqueConstraint, func, true
from sqlalchemy.orm import Mapped, mapped_column

from app.core.db import Base


class Cliente(Base):
    __tablename__ = "clientes"
    # No puede haber dos clientes con el mismo tipo + número de documento (ej. CC 1234)
    __table_args__ = (
        UniqueConstraint("tipo_documento", "documento_id", name="uq_clientes_documento"),
    )

    id_cliente: Mapped[int] = mapped_column(primary_key=True)
    nombre: Mapped[str] = mapped_column(String(255))
    tipo_documento: Mapped[str] = mapped_column(String(45))  # CC, NIT, CE…
    documento_id: Mapped[str] = mapped_column(String(20))  # texto: puede tener ceros a la izquierda
    razon_social: Mapped[str | None] = mapped_column(String(150))  # `| None` = puede ir vacío
    direccion: Mapped[str] = mapped_column(String(100))
    telefono: Mapped[str] = mapped_column(String(20))
    ciudad: Mapped[str | None] = mapped_column(String(45))
    activo: Mapped[bool] = mapped_column(default=True, server_default=true())
    fecha_creacion: Mapped[datetime] = mapped_column(DateTime, server_default=func.now())
    # onupdate: MySQL/SQLAlchemy actualizan la fecha sola en cada modificación
    ultima_actualizacion: Mapped[datetime] = mapped_column(
        DateTime, server_default=func.now(), onupdate=func.now()
    )
