"""Dinero en SIGEM: siempre Decimal, nunca float (AGENTS.md §3.5).

float guarda los números en binario y no puede representar exacto 0.1: 0.1 + 0.2 da
0.30000000000000004. Con dinero eso termina en centavos perdidos, por eso se usa Decimal
(en Python) y DECIMAL(14,2) (en MySQL).

Este archivo es el ÚNICO lugar donde se define cómo se redondea. SIGEM-009 (facturas) lo usará
para calcular IVA y totales.
"""

from decimal import ROUND_HALF_UP, Decimal
from typing import Annotated

from pydantic import Field

CENT = Decimal("0.01")
MAX_DIGITS = 14  # DECIMAL(14,2): hasta 999.999.999.999,99
DECIMAL_PLACES = 2

# Tipo para los schemas: Pydantic rechaza (422) más de 2 decimales o más de 14 dígitos,
# en vez de redondear en silencio lo que escribió la persona.
Money = Annotated[Decimal, Field(max_digits=MAX_DIGITS, decimal_places=DECIMAL_PLACES)]


def round_money(value: Decimal) -> Decimal:
    """Redondea a centavos "a la mitad hacia arriba" (0,005 → 0,01), como en contabilidad."""
    return value.quantize(CENT, rounding=ROUND_HALF_UP)
