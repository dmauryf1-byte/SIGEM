"""Configuración de Alembic: el programa que crea y modifica las tablas de MySQL.

Alembic guarda cada cambio de esquema como un archivo en alembic/versions/ (0001, 0002…).
Comandos útiles (desde backend/):
    uv run alembic upgrade head        → aplica todas las migraciones pendientes
    uv run alembic downgrade -1        → deshace la última
    uv run alembic current             → muestra en qué versión está la BD
    uv run alembic revision -m "texto" → crea un archivo de migración vacío para escribirlo
"""

from logging.config import fileConfig

from alembic import context
from sqlalchemy import create_engine

from app.core.config import settings
from app.core.db import Base

# Importar cada models.py "registra" sus tablas en Base.metadata. Si se crea un módulo nuevo
# con tablas, hay que importarlo aquí para que Alembic lo vea.
from app.modules.auth import models as auth_models  # noqa: F401  registra las tablas en Base
from app.modules.customers import models as customers_models  # noqa: F401
from app.modules.inventory import models as inventory_models  # noqa: F401
from app.modules.invoices import models as invoices_models  # noqa: F401
from app.modules.payments import models as payments_models  # noqa: F401
from app.modules.products import models as products_models  # noqa: F401
from app.modules.salespeople import models as salespeople_models  # noqa: F401
from app.modules.suppliers import models as suppliers_models  # noqa: F401
from app.modules.users import models as users_models  # noqa: F401

if context.config.config_file_name is not None:
    fileConfig(context.config.config_file_name)  # configura los logs según alembic.ini

target_metadata = Base.metadata  # la "foto" de todas las tablas definidas en Python
# Los tests migran sigem_test pasando config.attributes["database"]
DATABASE = context.config.attributes.get("database")


def run_migrations_offline() -> None:
    """Modo offline: genera el SQL sin conectarse (uv run alembic upgrade head --sql)."""
    context.configure(
        url=settings.database_url(DATABASE).render_as_string(hide_password=False),
        target_metadata=target_metadata,
        literal_binds=True,
    )
    with context.begin_transaction():
        context.run_migrations()


def run_migrations_online() -> None:
    """Modo normal: se conecta a MySQL y aplica las migraciones."""
    with create_engine(settings.database_url(DATABASE)).connect() as connection:
        context.configure(connection=connection, target_metadata=target_metadata)
        with context.begin_transaction():
            context.run_migrations()


if context.is_offline_mode():
    run_migrations_offline()
else:
    run_migrations_online()
