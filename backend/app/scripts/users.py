"""Gestión de usuarios por consola (SIGEM-004). La contraseña se pide sin mostrarla.

uv run python -m app.scripts.users create --username admin --full-name "Ana" --role Administrador
uv run python -m app.scripts.users unlock <usuario>
uv run python -m app.scripts.users reset-password <usuario>

Existe porque todavía no hay pantalla de Usuarios (llega con SIGEM-017). Este script no tiene
reglas propias: llama a los mismos services que usará la API.
"""

import argparse
import sys
from collections.abc import Callable, Sequence
from getpass import getpass

from sqlalchemy.orm import Session

from app.core.clock import utcnow
from app.core.db import SessionLocal
from app.core.errors import AppError
from app.modules.auth import service as auth_service
from app.modules.users import service
from app.modules.users.models import Role


def ask_new_password(prompt: Callable[[str], str] = getpass) -> str:
    """Pide la contraseña dos veces. getpass no muestra lo que se escribe."""
    password = prompt("Contraseña nueva (mínimo 12 caracteres): ")
    if password != prompt("Repite la contraseña: "):
        raise AppError(422, "password_mismatch", "Las contraseñas no coinciden")
    return password


def run(
    argv: Sequence[str],
    # Estos dos parámetros existen para los tests: les pasan una BD de prueba y respuestas fijas
    session_factory: Callable[[], Session] = SessionLocal,
    prompt: Callable[[str], str] = getpass,
) -> int:
    """Lee los argumentos, ejecuta el comando y devuelve 0 (bien) o 1 (error)."""
    # --- Definición de los comandos (argparse genera la ayuda con --help) ---
    parser = argparse.ArgumentParser(prog="python -m app.scripts.users")
    commands = parser.add_subparsers(dest="command", required=True)
    create = commands.add_parser("create", help="Crear un usuario")
    create.add_argument("--username", required=True)
    create.add_argument("--full-name", required=True)
    create.add_argument("--role", choices=[r.value for r in Role], required=True)
    unlock = commands.add_parser("unlock", help="Desbloquear una cuenta bloqueada por intentos")
    unlock.add_argument("username")
    reset = commands.add_parser(
        "reset-password", help="Poner contraseña nueva, desbloquear y cerrar sus sesiones"
    )
    reset.add_argument("username")
    args = parser.parse_args(argv)

    # --- Ejecución ---
    try:
        with session_factory() as session:
            if args.command == "create":
                user = service.create_user(
                    session,
                    username=args.username,
                    full_name=args.full_name,
                    password=ask_new_password(prompt),
                    role=Role(args.role),
                )
                print(f"Usuario '{user.username}' creado con rol {user.role.value}.")
            elif args.command == "unlock":
                user = service.unlock_user(session, args.username)
                print(f"Usuario '{user.username}' desbloqueado.")
            else:  # reset-password
                # Se comprueba antes de pedir la clave: no tiene sentido pedirla si no existe
                if service.get_by_username(session, args.username) is None:
                    raise AppError(404, "user_not_found", "El usuario no existe")
                user = auth_service.reset_password(
                    session, args.username, ask_new_password(prompt), utcnow()
                )
                print(f"Contraseña de '{user.username}' cambiada; sus sesiones se cerraron.")
    except AppError as exc:
        print(f"Error: {exc.message}", file=sys.stderr)  # stderr = salida de errores
        return 1
    return 0


# Solo corre si se ejecuta el archivo directamente (no cuando un test lo importa)
if __name__ == "__main__":
    sys.exit(run(sys.argv[1:]))
