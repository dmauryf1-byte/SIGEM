"""Seguridad: contraseñas (Argon2id) y tokens (JWT de acceso + token de renovación).

Conceptos para la sustentación:
- Hash de contraseña: nunca se guarda la contraseña, sino un "resumen" del que no se puede
  volver atrás. Al iniciar sesión se calcula de nuevo y se compara. Argon2id es lento a propósito
  para que adivinar contraseñas por fuerza bruta sea muy costoso.
- JWT (JSON Web Token): un texto firmado con JWT_SECRET que dice "soy el usuario 5, rol X".
  El servidor lo verifica con la firma; si alguien lo altera, la firma ya no coincide.
- Token de renovación (refresh): texto aleatorio que permite pedir un JWT nuevo sin volver
  a escribir la contraseña. En la BD se guarda solo su hash (SHA-256).
"""

import hashlib
import secrets
from dataclasses import dataclass
from datetime import UTC, datetime, timedelta

import jwt
from argon2 import PasswordHasher
from argon2.exceptions import InvalidHashError, VerificationError

from app.core.config import settings

ACCESS_TOKEN_TTL = timedelta(minutes=15)  # TTL = tiempo de vida del JWT de acceso
JWT_ALGORITHM = "HS256"  # HMAC con SHA-256: misma clave para firmar y verificar

_hasher = PasswordHasher()  # Argon2id con los parámetros recomendados por la librería
# Usuario inexistente: se verifica contra este hash para no revelar por tiempo si existe
DUMMY_HASH = _hasher.hash(secrets.token_urlsafe(32))


class InvalidTokenError(Exception):
    """El JWT está vencido, alterado o le faltan datos."""

    pass


@dataclass(frozen=True)  # frozen: los datos no se pueden modificar después de crearlos
class AccessClaims:
    """Lo que viene dentro de un JWT de acceso ya verificado."""

    user_id: int
    role: str
    session_id: str


# ---------------------------------------------------------------- contraseñas


def hash_password(password: str) -> str:
    """Devuelve el hash Argon2id (incluye la sal aleatoria). Es lo que se guarda en la BD."""
    return _hasher.hash(password)


def verify_password(password_hash: str, password: str) -> bool:
    """True si la contraseña escrita corresponde al hash guardado."""
    try:
        return _hasher.verify(password_hash, password)
    except (VerificationError, InvalidHashError):  # contraseña incorrecta o hash dañado
        return False


# ---------------------------------------------------------------- JWT de acceso


def create_access_token(*, user_id: int, role: str, session_id: str, now: datetime) -> str:
    """Crea el JWT que viaja en la cookie `sigem_access` (dura 15 minutos)."""
    issued = now.replace(tzinfo=UTC)
    payload = {
        "sub": str(user_id),  # sub = "subject": a quién pertenece el token
        "role": role,
        "sid": session_id,  # sesión a la que pertenece: si se cierra, el token deja de servir
        "iat": issued,  # iat = "issued at": cuándo se emitió
        "exp": issued + ACCESS_TOKEN_TTL,  # exp = vencimiento; PyJWT lo revisa solo
    }
    return jwt.encode(payload, settings.jwt_secret.get_secret_value(), algorithm=JWT_ALGORITHM)


def decode_access_token(token: str) -> AccessClaims:
    """Verifica firma y vencimiento del JWT y devuelve sus datos. Si algo falla, lanza error."""
    try:
        payload = jwt.decode(
            token,
            settings.jwt_secret.get_secret_value(),
            algorithms=[JWT_ALGORITHM],  # se fija el algoritmo: evita el ataque "alg: none"
            options={"require": ["sub", "role", "sid", "exp"]},
        )
        return AccessClaims(
            user_id=int(payload["sub"]), role=str(payload["role"]), session_id=str(payload["sid"])
        )
    except (jwt.PyJWTError, ValueError) as exc:
        raise InvalidTokenError from exc


# ---------------------------------------------------------------- token de renovación


def hash_refresh_token(token: str) -> str:
    # SHA-256 basta: el token es aleatorio de 256 bits, no una contraseña elegida por una persona
    return hashlib.sha256(token.encode()).hexdigest()


def new_refresh_token() -> tuple[str, str]:
    """Devuelve (token, hash): el token va al navegador en una cookie y el hash a la BD."""
    token = secrets.token_urlsafe(32)  # `secrets` es aleatorio criptográfico (no usar `random`)
    return token, hash_refresh_token(token)
