"""Tabla `producto`: lo que se vende, su precio, su IVA y su stock (API en SIGEM-006).

Reglas de AGENTS.md §3 que se ven aquí:
- §3.3 Stock nunca negativo: CHECK (stock >= 0) en la BD, además de la validación del service.
- §3.5 Dinero en DECIMAL(14,2) / Decimal en Python. float redondea mal: 0.1 + 0.2 = 0.30000000004
- §3.7 IVA por producto: solo 0 %, 5 % o 19 %.
"""

from datetime import datetime
from decimal import Decimal

from sqlalchemy import CheckConstraint, DateTime, ForeignKey, Numeric, String, func, true
from sqlalchemy.orm import Mapped, mapped_column

from app.core.db import Base


class Producto(Base):
    __tablename__ = "producto"
    __table_args__ = (
        CheckConstraint("stock >= 0", name="ck_producto_stock"),
        CheckConstraint("porcentaje_iva IN (0, 5, 19)", name="ck_producto_porcentaje_iva"),
    )

    id_producto: Mapped[int] = mapped_column(primary_key=True)
    # Cada producto pertenece a un proveedor. RESTRICT: no se puede borrar un proveedor
    # que todavía tenga productos.
    id_proveedor: Mapped[int] = mapped_column(
        ForeignKey("proveedor.id_proveedor", ondelete="RESTRICT")
    )
    nombre: Mapped[str] = mapped_column(String(45))
    precio_compra: Mapped[Decimal] = mapped_column(Numeric(14, 2))  # 14 dígitos, 2 decimales
    precio_venta: Mapped[Decimal] = mapped_column(Numeric(14, 2))
    porcentaje_iva: Mapped[Decimal] = mapped_column(Numeric(5, 2))
    stock: Mapped[int]  # sin mapped_column: SQLAlchemy deduce INTEGER NOT NULL del tipo
    activo: Mapped[bool] = mapped_column(default=True, server_default=true())
    fecha_creacion: Mapped[datetime] = mapped_column(DateTime, server_default=func.now())
    fecha_actualizacion: Mapped[datetime] = mapped_column(
        DateTime, server_default=func.now(), onupdate=func.now()
    )
