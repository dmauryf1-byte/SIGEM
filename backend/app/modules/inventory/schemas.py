"""Contratos de la API del historial de inventario (SIGEM-006).

type → tipo · quantity → cantidad · resulting_stock → stock_resultante
reason → motivo · created_at → fecha · user_name → nombre de quien lo hizo
"""

from datetime import datetime
from typing import Annotated

from pydantic import BaseModel, Field, field_validator
from pydantic_core import PydanticCustomError

from app.core.validation import required_text

MAX_ADJUSTMENT = 1_000_000  # tope de unidades por ajuste: evita errores de digitación enormes


class StockAdjustmentIn(BaseModel):
    """Ajuste manual: cuántas unidades entran (+) o salen (−) y por qué."""

    # strict=True: 1.5 o "3" se rechazan; solo enteros de verdad
    quantity: Annotated[int, Field(strict=True, ge=-MAX_ADJUSTMENT, le=MAX_ADJUSTMENT)]
    reason: Annotated[str, required_text(255, "El motivo es obligatorio")]

    @field_validator("quantity")
    @classmethod
    def _not_zero(cls, value: int) -> int:
        if value == 0:  # un ajuste de 0 unidades no cambia nada
            raise PydanticCustomError("zero_quantity", "La cantidad no puede ser 0")
        return value


class MovementOut(BaseModel):
    """Una fila del historial tal como la ve el frontend."""

    id: int
    type: str
    quantity: int
    resulting_stock: int
    reason: str
    user_name: str
    created_at: datetime
