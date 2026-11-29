"""Configuración del backend leída del archivo `.env` (en la raíz del repo).

Pydantic Settings lee cada variable del .env y la convierte al tipo indicado. Ejemplo:
    en .env:   DB_PORT=3306        →  aquí:  settings.db_port == 3306 (int, no texto)
Si falta una variable obligatoria (sin valor por defecto), la app NO arranca y avisa cuál falta.

Para agregar una configuración nueva:
  1. Agregar el campo aquí con su tipo (y valor por defecto si tiene).
  2. Agregarla a `.env.example` para que los demás sepan que existe.
  3. Usarla en el código como `settings.nombre_del_campo`.
"""

from pathlib import Path

from pydantic import Field, SecretStr
from pydantic_settings import BaseSettings, SettingsConfigDict
from sqlalchemy import URL

# parents[3] sube 3 carpetas desde este archivo: core → app → backend → raíz del repo
ROOT_ENV_FILE = Path(__file__).resolve().parents[3] / ".env"


class Settings(BaseSettings):
    # extra="ignore": el .env tiene variables de otros servicios (Docker) que aquí no se usan
    model_config = SettingsConfigDict(env_file=ROOT_ENV_FILE, extra="ignore")

    # --- Conexión a MySQL (los valores por defecto sirven para el Docker local) ---
    db_host: str = "127.0.0.1"
    db_port: int = 3306
    db_name: str = "sigem"
    db_user: str = "sigem"
    # SecretStr: si alguien imprime la configuración, la clave sale como '**********'
    mysql_password: SecretStr  # obligatoria: sin valor por defecto

    # --- Seguridad ---
    jwt_secret: SecretStr = Field(min_length=32)  # HS256 pide al menos 32 bytes (RFC 7518)
    cookie_secure: bool = True  # en local por http se pone false en .env

    def database_url(self, database: str | None = None) -> URL:
        """Arma la URL de conexión: mysql+pymysql://usuario:clave@host:puerto/base."""
        # URL.create escapa la contraseña: puede tener caracteres especiales
        return URL.create(
            "mysql+pymysql",  # MySQL usando el driver PyMySQL
            username=self.db_user,
            password=self.mysql_password.get_secret_value(),
            host=self.db_host,
            port=self.db_port,
            database=database or self.db_name,  # los tests pasan otra base (sigem_test)
            query={"charset": "utf8mb4"},  # utf8mb4 = soporta tildes, ñ y emojis
        )


# Una sola instancia para todo el backend: `from app.core.config import settings`
settings = Settings()
