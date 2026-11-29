"""Conexión a la base de datos con SQLAlchemy.

Tres piezas:
- engine: el "motor" que mantiene abiertas las conexiones a MySQL (un pool reutilizable).
- SessionLocal: fábrica de sesiones. Una sesión = una conversación con la BD (consultas + commit).
- Base: clase madre de todos los modelos (tablas). Cada models.py hereda de ella.
"""

from collections.abc import Iterator

from sqlalchemy import create_engine
from sqlalchemy.orm import DeclarativeBase, Session, sessionmaker

from app.core.config import settings

engine = create_engine(
    settings.database_url(),
    pool_pre_ping=True,  # antes de usar una conexión vieja, comprueba que siga viva
    connect_args={"connect_timeout": 5},  # si MySQL cae, el health responde 503 rápido
)
# autoflush=False: no manda cambios a la BD hasta que el service lo decida.
# expire_on_commit=False: después del commit los objetos se pueden seguir leyendo.
SessionLocal = sessionmaker(bind=engine, autoflush=False, expire_on_commit=False)


def get_session() -> Iterator[Session]:
    """Dependencia de FastAPI: entrega una sesión por petición y la cierra al terminar.

    En un endpoint se pide así:  db: Annotated[Session, Depends(get_session)]
    El `with` garantiza que la sesión se cierre aunque ocurra un error.
    """
    with SessionLocal() as session:
        yield session  # FastAPI usa la sesión en el endpoint y luego vuelve aquí a cerrarla


class Base(DeclarativeBase):
    """Todas las tablas heredan de aquí. Alembic la usa para comparar modelos con la BD."""

    pass
