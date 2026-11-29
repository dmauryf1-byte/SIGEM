"""API de clientes (SIGEM-005) contra MySQL real (sigem_test)."""

from collections.abc import Callable
from typing import Any

import pytest
from fastapi.testclient import TestClient
from sqlalchemy.orm import Session

from app.modules.users import service as users_service
from app.modules.users.models import Role

PASSWORD = "clave-segura-123"
URL = "/api/v1/customers"

LoginAs = Callable[[Role], TestClient]


@pytest.fixture
def login_as(client: TestClient, db: Session) -> LoginAs:
    """Crea un usuario del rol pedido e inicia sesión con él en el mismo cliente HTTP."""

    def login(role: Role) -> TestClient:
        username = "admin" if role is Role.ADMIN else "vendedor"
        if users_service.get_by_username(db, username) is None:
            users_service.create_user(
                db, username=username, full_name="Ana Gómez", password=PASSWORD, role=role
            )
        client.cookies.clear()
        response = client.post(
            "/api/v1/auth/login", json={"username": username, "password": PASSWORD}
        )
        assert response.status_code == 200
        return client

    return login


def customer(**overrides: Any) -> dict[str, Any]:
    data: dict[str, Any] = {
        "name": "Ferretería El Clavo",
        "document_type": "NIT",
        "document_number": "900.123.456-1",
        "business_name": "El Clavo S.A.S.",
        "address": "Calle 10 # 20-30",
        "phone": "310 123 4567",
        "city": "Bogotá",
    }
    data.update(overrides)
    return data


def create(client: TestClient, **overrides: Any) -> dict[str, Any]:
    response = client.post(URL, json=customer(**overrides))
    assert response.status_code == 201, response.text
    body: dict[str, Any] = response.json()
    return body


def error_of(response: Any) -> dict[str, Any]:
    first: dict[str, Any] = response.json()["errors"][0]
    return first


# ---------------------------------------------------------------- autenticación y permisos


@pytest.mark.parametrize(
    ("method", "path"),
    [
        ("GET", URL),
        ("POST", URL),
        ("GET", f"{URL}/1"),
        ("PUT", f"{URL}/1"),
        ("POST", f"{URL}/1/deactivate"),
        ("POST", f"{URL}/1/activate"),
    ],
)
def test_sin_sesion_responde_401(client: TestClient, method: str, path: str) -> None:
    response = client.request(method, path, json=customer())
    assert response.status_code == 401
    assert error_of(response)["code"] == "not_authenticated"


def test_vendedor_no_puede_desactivar_ni_activar(login_as: LoginAs) -> None:
    client = login_as(Role.SELLER)
    created = create(client)

    for action in ("deactivate", "activate"):
        response = client.post(f"{URL}/{created['id']}/{action}")
        assert response.status_code == 403
        assert error_of(response)["code"] == "forbidden"


# ---------------------------------------------------------------- crear


def test_crear_responde_201_con_el_cliente_completo_y_documento_normalizado(
    login_as: LoginAs,
) -> None:
    client = login_as(Role.SELLER)

    body = create(client, name="  Ferretería El Clavo  ", city="")

    assert body["id"] > 0
    assert body["name"] == "Ferretería El Clavo"
    assert body["document_type"] == "NIT"
    assert body["document_number"] == "900123456-1"
    assert body["business_name"] == "El Clavo S.A.S."
    assert body["phone"] == "310 123 4567"
    assert body["city"] is None
    assert body["is_active"] is True
    assert body["created_at"] and body["updated_at"]


def test_documento_repetido_responde_409_aunque_cambien_puntos_y_espacios(
    login_as: LoginAs,
) -> None:
    client = login_as(Role.SELLER)
    create(client, document_number="900.123.456-1")

    response = client.post(URL, json=customer(document_number=" 900123456-1 "))

    assert response.status_code == 409
    assert error_of(response) == {
        "field": "document_number",
        "code": "customer_document_taken",
        "message": "Ya existe un cliente con ese tipo y número de documento",
    }


def test_mismo_numero_con_otro_tipo_de_documento_si_se_permite(login_as: LoginAs) -> None:
    client = login_as(Role.SELLER)
    create(client, document_type="Cédula de ciudadanía", document_number="1020304050")

    create(client, document_type="Pasaporte", document_number="1020304050")


@pytest.mark.parametrize(
    ("field", "value"),
    [
        ("name", ""),
        ("name", "   "),
        ("name", "x" * 256),
        ("document_type", "RUT"),
        ("document_number", ""),
        ("document_number", "12AB"),  # NIT solo con dígitos y dígito de verificación
        ("document_number", "123"),  # NIT muy corto
        ("business_name", "x" * 151),
        ("address", ""),
        ("address", "x" * 101),
        ("phone", ""),
        ("phone", "310-ABC-4567"),
        ("phone", "12345"),  # menos de 7 dígitos
        ("phone", "1" * 21),
        ("city", "x" * 46),
    ],
)
def test_validacion_responde_422_con_el_campo(login_as: LoginAs, field: str, value: str) -> None:
    client = login_as(Role.SELLER)

    response = client.post(URL, json=customer(**{field: value}))

    assert response.status_code == 422
    assert error_of(response)["field"] == field


@pytest.mark.parametrize(
    ("document_type", "number", "valid"),
    [
        ("Cédula de ciudadanía", "1.020.304.050", True),
        ("Cédula de ciudadanía", "1234", False),
        ("Cédula de ciudadanía", "10203A", False),
        ("Cédula de extranjería", "e12345", True),  # se guarda en mayúsculas
        ("Pasaporte", "AB123456", True),
        ("Pasaporte", "AB-123", False),
        ("NIT", "900123456", True),
    ],
)
def test_documento_segun_su_tipo(
    login_as: LoginAs, document_type: str, number: str, valid: bool
) -> None:
    client = login_as(Role.SELLER)

    response = client.post(URL, json=customer(document_type=document_type, document_number=number))

    assert response.status_code == (201 if valid else 422), response.text
    if valid:
        assert response.json()["document_number"] == number.replace(".", "").upper()


def test_campo_obligatorio_ausente_responde_422(login_as: LoginAs) -> None:
    client = login_as(Role.SELLER)
    data = customer()
    del data["address"]

    response = client.post(URL, json=data)

    assert response.status_code == 422
    assert error_of(response) == {
        "field": "address",
        "code": "missing",
        "message": "Este campo es obligatorio",
    }


def test_tipo_de_documento_invalido_responde_en_espanol(login_as: LoginAs) -> None:
    client = login_as(Role.SELLER)

    response = client.post(URL, json=customer(document_type="RUT"))

    assert error_of(response)["message"] == "Elige una opción de la lista"


# ---------------------------------------------------------------- ver y editar


def test_ver_un_cliente_y_404_si_no_existe(login_as: LoginAs) -> None:
    client = login_as(Role.SELLER)
    created = create(client)

    assert client.get(f"{URL}/{created['id']}").json() == created
    response = client.get(f"{URL}/999999")
    assert response.status_code == 404
    assert error_of(response)["code"] == "customer_not_found"


def test_editar_actualiza_los_campos(login_as: LoginAs) -> None:
    client = login_as(Role.SELLER)
    created = create(client)

    response = client.put(
        f"{URL}/{created['id']}",
        json=customer(name="Ferretería La Tuerca", city="Medellín", business_name=""),
    )

    assert response.status_code == 200
    body = response.json()
    assert body["name"] == "Ferretería La Tuerca"
    assert body["city"] == "Medellín"
    assert body["business_name"] is None
    assert client.get(f"{URL}/{created['id']}").json()["name"] == "Ferretería La Tuerca"


def test_editar_con_el_documento_de_otro_cliente_responde_409(login_as: LoginAs) -> None:
    client = login_as(Role.SELLER)
    create(client, document_number="900111222")
    other = create(client, document_number="900333444")

    response = client.put(f"{URL}/{other['id']}", json=customer(document_number="900111222"))

    assert response.status_code == 409
    assert error_of(response)["code"] == "customer_document_taken"


def test_editar_conservando_su_propio_documento_funciona(login_as: LoginAs) -> None:
    client = login_as(Role.SELLER)
    created = create(client)

    response = client.put(f"{URL}/{created['id']}", json=customer(phone="6011234567"))

    assert response.status_code == 200
    assert response.json()["phone"] == "6011234567"


def test_editar_cliente_inexistente_responde_404(login_as: LoginAs) -> None:
    client = login_as(Role.SELLER)

    response = client.put(f"{URL}/999999", json=customer())

    assert response.status_code == 404


# ---------------------------------------------------------------- desactivar y activar


def test_admin_desactiva_y_reactiva(login_as: LoginAs) -> None:
    client = login_as(Role.ADMIN)
    created = create(client)

    deactivated = client.post(f"{URL}/{created['id']}/deactivate")
    assert deactivated.status_code == 200
    assert deactivated.json()["is_active"] is False

    listed = client.get(URL, params={"status": "inactive"}).json()
    assert [item["id"] for item in listed["items"]] == [created["id"]]

    activated = client.post(f"{URL}/{created['id']}/activate")
    assert activated.status_code == 200
    assert activated.json()["is_active"] is True


def test_desactivar_cliente_inexistente_responde_404(login_as: LoginAs) -> None:
    client = login_as(Role.ADMIN)

    assert client.post(f"{URL}/999999/deactivate").status_code == 404


# ---------------------------------------------------------------- listado


def test_listado_pagina_y_ordena_por_nombre(login_as: LoginAs) -> None:
    client = login_as(Role.SELLER)
    for index, name in enumerate(["Carlos", "Ana", "Beatriz"]):
        create(client, name=name, document_number=f"90000000{index}")

    first = client.get(URL, params={"page": 1, "size": 2}).json()
    second = client.get(URL, params={"page": 2, "size": 2}).json()

    assert first["total"] == 3
    assert (first["page"], first["size"]) == (1, 2)
    assert [c["name"] for c in first["items"]] == ["Ana", "Beatriz"]
    assert [c["name"] for c in second["items"]] == ["Carlos"]


def test_listado_vacio(login_as: LoginAs) -> None:
    client = login_as(Role.SELLER)

    assert client.get(URL).json() == {"items": [], "total": 0, "page": 1, "size": 20}


@pytest.mark.parametrize("params", [{"page": 0}, {"size": 0}, {"size": 101}, {"status": "todos"}])
def test_parametros_de_listado_invalidos_responden_422(
    login_as: LoginAs, params: dict[str, Any]
) -> None:
    client = login_as(Role.SELLER)

    assert client.get(URL, params=params).status_code == 422


@pytest.mark.parametrize(
    ("q", "expected"),
    [
        ("clavo", ["Ferretería El Clavo"]),  # nombre, sin distinguir mayúsculas
        ("tuercas s.a", ["La Tuerca"]),  # razón social
        ("900111", ["Ferretería El Clavo"]),  # documento
        ("medellín", ["La Tuerca"]),  # ciudad
        ("zzz", []),
    ],
)
def test_busqueda(login_as: LoginAs, q: str, expected: list[str]) -> None:
    client = login_as(Role.SELLER)
    create(client, document_number="900111222")
    create(
        client,
        name="La Tuerca",
        business_name="Tuercas S.A.",
        document_number="900333444",
        city="Medellín",
    )

    body = client.get(URL, params={"q": q}).json()

    assert [c["name"] for c in body["items"]] == expected
    assert body["total"] == len(expected)


def test_busqueda_trata_comodines_como_texto(login_as: LoginAs) -> None:
    client = login_as(Role.SELLER)
    create(client, name="Descuento 100% Ltda", document_number="900111222")
    create(client, name="Otro", document_number="900333444")

    assert [c["name"] for c in client.get(URL, params={"q": "%"}).json()["items"]] == [
        "Descuento 100% Ltda"
    ]
    assert client.get(URL, params={"q": "_"}).json()["total"] == 0


def test_filtro_por_estado(login_as: LoginAs) -> None:
    client = login_as(Role.ADMIN)
    active = create(client, name="Activo", document_number="900111222")
    inactive = create(client, name="Inactivo", document_number="900333444")
    client.post(f"{URL}/{inactive['id']}/deactivate")

    assert [c["id"] for c in client.get(URL, params={"status": "active"}).json()["items"]] == [
        active["id"]
    ]
    assert client.get(URL).json()["total"] == 2
