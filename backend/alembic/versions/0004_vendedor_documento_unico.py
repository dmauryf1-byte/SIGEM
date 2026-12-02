"""vendedor: tipo + número de documento no se repiten (SIGEM-007)

Revision ID: 0004
Revises: 0003
Create Date: 2026-12-01

Revisada a mano. La tabla `vendedor` de la 0002 no tenía índice único de documento; clientes
y proveedores sí. Decisión del humano (spec SIGEM-007): mismo comportamiento, 409 al repetir.
"""

from collections.abc import Sequence

from alembic import op

revision: str = "0004"
down_revision: str | None = "0003"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    """Agrega el índice único. Falla si ya hay documentos repetidos (hay que corregirlos antes)."""
    op.create_unique_constraint(
        "uq_vendedor_documento", "vendedor", ["tipo_documento", "documento_id"]
    )


def downgrade() -> None:
    """Quita el índice único."""
    op.drop_constraint("uq_vendedor_documento", "vendedor", type_="unique")
