"""API de proveedores (SIGEM-008) contra MySQL real (sigem_test)."""

from collections.abc import Callable
from typing import Any

import pytest
from fastapi.testclient import TestClient

from app.modules.users.models import Role

URL = "/api/v1/suppliers"
LoginAs = Callable[[Role], TestClient]  # fixture login_as de conftest.py


def supplier(**overrides: Any) -> dict[str, Any]:
    data: dict[str, Any] = {
        "business_name": "Distribuidora Andina S.A.S.",
        "document_type": "NIT",
        "document_number": "900.987.654-3",
        "contact_name": "Laura Méndez",
        "email": "Ventas@Andina.co",
        "phone": "601 345 6789",
        "address": "Carrera 50 # 30-15",
        "city": "Medellín",
    }
    data.update(overrides)
    return data


def create(client: TestClient, **overrides: Any) -> dict[str, Any]:
    response = client.post(URL, json=supplier(**overrides))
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
    assert client.request(method, path, json=supplier()).status_code == 401


def test_vendedor_solo_puede_listar_y_ver(login_as: LoginAs) -> None:
    created = create(login_as(Role.ADMIN))
    client = login_as(Role.SELLER)

    assert client.get(URL).status_code == 200
    assert client.get(f"{URL}/{created['id']}").status_code == 200
    for method, path in [
        ("POST", URL),
        ("PUT", f"{URL}/{created['id']}"),
        ("POST", f"{URL}/{created['id']}/deactivate"),
        ("POST", f"{URL}/{created['id']}/activate"),
    ]:
        response = client.request(method, path, json=supplier())
        assert response.status_code == 403, (method, path)
        assert error_of(response)["code"] == "forbidden"


# ---------------------------------------------------------------- crear y validar


def test_crear_responde_201_normalizando_documento_y_correo(login_as: LoginAs) -> None:
    body = create(login_as(Role.ADMIN))

    assert body["id"] > 0
    assert body["business_name"] == "Distribuidora Andina S.A.S."
    assert body["document_number"] == "900987654-3"
    assert body["contact_name"] == "Laura Méndez"
    assert body["email"] == "ventas@andina.co"
    assert body["city"] == "Medellín"
    assert body["is_active"] is True


def test_documento_repetido_responde_409(login_as: LoginAs) -> None:
    client = login_as(Role.ADMIN)
    create(client)

    response = client.post(URL, json=supplier(document_number="900987654-3"))

    assert response.status_code == 409
    assert error_of(response) == {
        "field": "document_number",
        "code": "supplier_document_taken",
        "message": "Ya existe un proveedor con ese tipo y número de documento",
    }


@pytest.mark.parametrize(
    ("field", "value"),
    [
        ("business_name", ""),
        ("business_name", "x" * 46),
        ("document_type", "RUT"),
        ("document_number", "12AB"),
        ("contact_name", " "),
        ("contact_name", "x" * 46),
        ("email", ""),
        ("email", "no-es-correo"),
        ("email", "a@b"),
        ("phone", "123"),
        ("address", ""),
        ("address", "x" * 151),
        ("city", ""),
        ("city", "x" * 151),
    ],
)
def test_validacion_responde_422_con_el_campo(login_as: LoginAs, field: str, value: str) -> None:
    response = login_as(Role.ADMIN).post(URL, json=supplier(**{field: value}))

    assert response.status_code == 422
    assert error_of(response)["field"] == field


# ---------------------------------------------------------------- ver, editar, desactivar


def test_ver_y_404(login_as: LoginAs) -> None:
    client = login_as(Role.ADMIN)
    created = create(client)

    assert client.get(f"{URL}/{created['id']}").json() == created
    response = client.get(f"{URL}/999999")
    assert response.status_code == 404
    assert error_of(response)["code"] == "supplier_not_found"


def test_editar_y_409_con_documento_de_otro(login_as: LoginAs) -> None:
    client = login_as(Role.ADMIN)
    create(client, document_number="900111222")
    other = create(client, document_number="900333444")

    updated = client.put(
        f"{URL}/{other['id']}",
        json=supplier(document_number="900333444", contact_name="Pedro Ruiz"),
    )
    assert updated.status_code == 200
    assert updated.json()["contact_name"] == "Pedro Ruiz"

    conflict = client.put(f"{URL}/{other['id']}", json=supplier(document_number="900111222"))
    assert conflict.status_code == 409
    assert client.put(f"{URL}/999999", json=supplier()).status_code == 404


def test_admin_desactiva_y_reactiva(login_as: LoginAs) -> None:
    client = login_as(Role.ADMIN)
    created = create(client)

    assert client.post(f"{URL}/{created['id']}/deactivate").json()["is_active"] is False
    inactive = client.get(URL, params={"status": "inactive"}).json()
    assert [s["id"] for s in inactive["items"]] == [created["id"]]
    assert client.post(f"{URL}/{created['id']}/activate").json()["is_active"] is True
    assert client.post(f"{URL}/999999/activate").status_code == 404


# ---------------------------------------------------------------- listado


def test_listado_pagina_y_ordena_por_razon_social(login_as: LoginAs) -> None:
    client = login_as(Role.ADMIN)
    for index, name in enumerate(["Cerámicas", "Aceros", "Bodegas"]):
        create(client, business_name=name, document_number=f"90000000{index}")

    first = client.get(URL, params={"page": 1, "size": 2}).json()
    second = client.get(URL, params={"page": 2, "size": 2}).json()

    assert first["total"] == 3
    assert [s["business_name"] for s in first["items"]] == ["Aceros", "Bodegas"]
    assert [s["business_name"] for s in second["items"]] == ["Cerámicas"]


@pytest.mark.parametrize(
    ("q", "expected"),
    [
        ("andina", ["Distribuidora Andina S.A.S."]),  # razón social
        ("pedro", ["Tornillos del Sur"]),  # contacto
        ("900333", ["Tornillos del Sur"]),  # documento
        ("cali", ["Tornillos del Sur"]),  # ciudad
        ("%", []),  # comodín literal
    ],
)
def test_busqueda(login_as: LoginAs, q: str, expected: list[str]) -> None:
    client = login_as(Role.ADMIN)
    create(client, document_number="900111222")
    create(
        client,
        business_name="Tornillos del Sur",
        contact_name="Pedro Ruiz",
        document_number="900333444",
        city="Cali",
    )

    body = client.get(URL, params={"q": q}).json()

    assert [s["business_name"] for s in body["items"]] == expected


def test_filtro_activos(login_as: LoginAs) -> None:
    client = login_as(Role.ADMIN)
    active = create(client, document_number="900111222")
    inactive = create(client, business_name="Otro", document_number="900333444")
    client.post(f"{URL}/{inactive['id']}/deactivate")

    items = client.get(URL, params={"status": "active"}).json()["items"]
    assert [s["id"] for s in items] == [active["id"]]
