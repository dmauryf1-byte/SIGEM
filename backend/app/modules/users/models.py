"""Tabla `users`: las personas que entran a SIGEM y su rol.

Los roles definen qué puede hacer cada uno (RBAC = control de acceso basado en roles).
Para agregar un rol: sumarlo a `Role` y crear una migración Alembic que cambie el ENUM.
"""

from datetime import datetime
from enum import StrEnum

from sqlalchemy import DateTime, Enum, String, func, true
from sqlalchemy.orm import Mapped, mapped_column

from app.core.db import Base


class Role(StrEnum):
    """Roles posibles. El valor (derecha) es el texto que se guarda en MySQL."""

    ADMIN = "Administrador"
    SELLER = "Vendedor"


class User(Base):
    __tablename__ = "users"

    id: Mapped[int] = mapped_column(primary_key=True)  # autoincremental
    username: Mapped[str] = mapped_column(String(50), unique=True)  # unique: no se repite
    full_name: Mapped[str] = mapped_column(String(120))
    password_hash: Mapped[str] = mapped_column(String(255))  # hash Argon2id, nunca la clave
    # values_callable: guarda "Administrador" (el valor) y no "ADMIN" (el nombre en Python)
    role: Mapped[Role] = mapped_column(
        Enum(Role, name="user_role", values_callable=lambda roles: [r.value for r in roles])
    )
    # default = valor en Python al crear; server_default = valor por defecto en MySQL
    is_active: Mapped[bool] = mapped_column(default=True, server_default=true())
    # Bloqueo por intentos fallidos (5 intentos → 15 minutos)
    failed_login_attempts: Mapped[int] = mapped_column(default=0, server_default="0")
    locked_until: Mapped[datetime | None] = mapped_column(DateTime)  # None = no bloqueado
    # Auditoría: cuándo se creó y cuándo se modificó por última vez
    created_at: Mapped[datetime] = mapped_column(DateTime, server_default=func.now())
    updated_at: Mapped[datetime] = mapped_column(
        DateTime, server_default=func.now(), onupdate=func.now()
    )
