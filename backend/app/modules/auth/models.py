"""Tabla `refresh_tokens`: los tokens de renovación de sesión.

Cada login crea una "sesión" (session_id). Cada vez que el navegador renueva, se crea una fila
nueva con el mismo session_id y la anterior queda revocada (revoked_at con fecha).
"""

from datetime import datetime

from sqlalchemy import CHAR, DateTime, ForeignKey, String, func
from sqlalchemy.orm import Mapped, mapped_column

from app.core.db import Base


class RefreshToken(Base):
    """Token de renovación: se guarda solo su hash. Los de un mismo login comparten session_id."""

    __tablename__ = "refresh_tokens"  # nombre real de la tabla en MySQL

    # Mapped[tipo] = tipo en Python; mapped_column(...) = cómo es la columna en MySQL
    id: Mapped[int] = mapped_column(primary_key=True)
    # ForeignKey: relaciona con users.id. ondelete=CASCADE: si se borra el usuario, se borran
    # sus tokens. index=True: crea un índice para buscar rápido por usuario.
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), index=True)
    session_id: Mapped[str] = mapped_column(String(43), index=True)
    token_hash: Mapped[str] = mapped_column(CHAR(64), unique=True)  # SHA-256 en hex = 64 chars
    session_started_at: Mapped[datetime] = mapped_column(DateTime)  # para el tope de 1 día
    expires_at: Mapped[datetime] = mapped_column(DateTime)
    revoked_at: Mapped[datetime | None] = mapped_column(DateTime)  # None = todavía válido
    created_at: Mapped[datetime] = mapped_column(DateTime, server_default=func.now())
