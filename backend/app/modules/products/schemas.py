"""Contratos de la API de productos (SIGEM-006).

La API habla en inglés y la tabla `producto` en español (ADR-0003):
    name → nombre · supplier_id → id_proveedor · purchase_price → precio_compra
    sale_price → precio_venta · vat_rate → porcentaje_iva · stock → stock · is_active → activo

Los montos viajan como texto ("28500.00") para no perder exactitud en JSON (AGENTS.md §3.5).
"""

from datetime import datetime
from decimal import Decimal
from typing import Annotated, Literal

from pydantic import BaseModel, Field

from app.core.money import Money
from app.core.validation import required_text

MAX_STOCK = 1_000_000  # tope del stock inicial: evita errores de digitación enormes

VatRate = Literal[0, 5, 19]  # tarifas de IVA de Colombia que maneja SIGEM (AGENTS.md §3.7)


class ProductIn(BaseModel):
    """Lo que envía el formulario al editar (PUT). El stock NO se edita aquí: solo con ajustes."""

    name: Annotated[str, required_text(45, "El nombre es obligatorio")]
    supplier_id: int
    purchase_price: Annotated[Money, Field(ge=0)]
    sale_price: Annotated[Money, Field(gt=0)]  # vender a $0 no tiene sentido
    vat_rate: VatRate


class ProductCreateIn(ProductIn):
    """Al crear (POST) además va el stock inicial."""

    # strict=True: 2.5 o "3" se rechazan; solo enteros de verdad
    stock: Annotated[int, Field(strict=True, ge=0, le=MAX_STOCK)]


class ProductOut(BaseModel):
    """Un producto como lo ve el frontend, con el nombre de su proveedor para la tabla."""

    id: int
    name: str
    supplier_id: int
    supplier_name: str
    purchase_price: Decimal
    sale_price: Decimal
    vat_rate: int
    stock: int
    is_active: bool
    created_at: datetime
    updated_at: datetime
