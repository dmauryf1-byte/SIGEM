"""Tabla `movimiento_inventario`: historial de cada cambio de stock (SIGEM-006, migración 0003).

Cada fila dice qué producto cambió, quién lo hizo, cuándo, cuántas unidades (+ entra, − sale),
por qué (motivo) y con cuánto stock quedó. Nunca se borra ni se edita: es la auditoría del
inventario (AGENTS.md §3).
"""

from datetime import datetime
from enum import StrEnum

from sqlalchemy import CheckConstraint, DateTime, ForeignKey, Index, String, func
from sqlalchemy.orm import Mapped, mapped_column

from app.core.db import Base


class MovementType(StrEnum):
    """Por qué cambió el stock. SIGEM-009 agregará Venta y Anulación."""

    INITIAL = "Inicial"  # stock con el que se creó el producto
    ADJUSTMENT = "Ajuste"  # ajuste manual del Administrador (conteo, daño, pérdida…)


class MovimientoInventario(Base):
    __tablename__ = "movimiento_inventario"
    __table_args__ = (
        CheckConstraint("tipo IN ('Inicial', 'Ajuste')", name="ck_movimiento_tipo"),
        # Un cambio de 0 unidades no es un cambio
        CheckConstraint("cantidad <> 0", name="ck_movimiento_cantidad"),
        CheckConstraint("stock_resultante >= 0", name="ck_movimiento_stock_resultante"),
        Index("ix_movimiento_inventario_producto_fecha", "id_producto", "fecha"),
    )

    id_movimiento: Mapped[int] = mapped_column(primary_key=True)
    id_producto: Mapped[int] = mapped_column(
        ForeignKey("producto.id_producto", ondelete="RESTRICT")
    )
    id_usuario: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="RESTRICT"))
    tipo: Mapped[str] = mapped_column(String(20))
    cantidad: Mapped[int]  # positiva = entran unidades; negativa = salen
    stock_resultante: Mapped[int]  # stock del producto justo después del movimiento
    motivo: Mapped[str] = mapped_column(String(255))
    fecha: Mapped[datetime] = mapped_column(DateTime, server_default=func.now())
