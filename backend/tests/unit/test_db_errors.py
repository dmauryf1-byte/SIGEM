import pymysql
from sqlalchemy.exc import IntegrityError

from app.core.db import is_unique_violation


def integrity_error(code: int, message: str) -> IntegrityError:
    return IntegrityError("INSERT ...", {}, pymysql.err.IntegrityError(code, message))


def test_reconoce_la_restriccion_unica_por_su_nombre() -> None:
    exc = integrity_error(
        1062, "Duplicate entry 'NIT-900' for key 'clientes.uq_clientes_documento'"
    )

    assert is_unique_violation(exc, "uq_clientes_documento")


def test_otra_restriccion_unica_no_cuenta() -> None:
    exc = integrity_error(1062, "Duplicate entry '7' for key 'clientes.PRIMARY'")

    assert not is_unique_violation(exc, "uq_clientes_documento")


def test_un_error_que_no_es_de_duplicado_no_cuenta() -> None:
    exc = integrity_error(
        1452,
        "Cannot add or update a child row: a foreign key constraint fails (uq_clientes_documento)",
    )

    assert not is_unique_violation(exc, "uq_clientes_documento")
