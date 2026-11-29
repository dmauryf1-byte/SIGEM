"""movimiento_inventario: historial de cambios de stock (SIGEM-006)

Revision ID: 0003
Revises: 0002
Create Date: 2026-11-29

Revisada a mano. Cada cambio de stock deja una fila: quién, cuándo, cuánto, por qué y con qué
stock quedó el producto. SIGEM-006 usa los tipos 'Inicial' y 'Ajuste'; SIGEM-009 agregará
'Venta' y 'Anulación' con su propia migración. FK con RESTRICT: el historial no se borra.
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

# Va después de la 0002 (necesita las tablas producto y users)
revision: str = "0003"
down_revision: str | None = "0002"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    """Crea la tabla del historial con sus restricciones."""
    op.create_table(
        "movimiento_inventario",
        sa.Column("id_movimiento", sa.Integer(), nullable=False),
        sa.Column("id_producto", sa.Integer(), nullable=False),
        sa.Column("id_usuario", sa.Integer(), nullable=False),
        sa.Column("tipo", sa.String(20), nullable=False),
        sa.Column("cantidad", sa.Integer(), nullable=False),
        sa.Column("stock_resultante", sa.Integer(), nullable=False),
        sa.Column("motivo", sa.String(255), nullable=False),
        sa.Column("fecha", sa.DateTime(), server_default=sa.func.now(), nullable=False),
        sa.PrimaryKeyConstraint("id_movimiento"),
        sa.ForeignKeyConstraint(["id_producto"], ["producto.id_producto"], ondelete="RESTRICT"),
        sa.ForeignKeyConstraint(["id_usuario"], ["users.id"], ondelete="RESTRICT"),
        sa.CheckConstraint("tipo IN ('Inicial', 'Ajuste')", name="ck_movimiento_tipo"),
        sa.CheckConstraint("cantidad <> 0", name="ck_movimiento_cantidad"),
        sa.CheckConstraint("stock_resultante >= 0", name="ck_movimiento_stock_resultante"),
    )
    # Índice para "últimos movimientos de un producto" (detalle del producto)
    op.create_index(
        "ix_movimiento_inventario_producto_fecha",
        "movimiento_inventario",
        ["id_producto", "fecha"],
    )


def downgrade() -> None:
    """Borra el historial (el índice cae con la tabla)."""
    op.drop_table("movimiento_inventario")
