"""API de vendedores (SIGEM-007) contra MySQL real (sigem_test)."""

from collections.abc import Callable
from typing import Any

import pytest
from fastapi.testclient import TestClient

from app.modules.users.models import Role

URL = "/api/v1/salespeople"
LoginAs = Callable[[Role], TestClient]  # fixture login_as de conftest.py


def salesperson(**overrides: Any) -> dict[str, Any]:
    data: dict[str, Any] = {
        "name": "Ana Gómez",
        "document_type": "Cédula de ciudadanía",
        "document_number": "1.020.304.050",
        "email": "Ana.Gomez@Empresa.co",
        "phone": "300 123 4567",
        "commission_rate": "5.5",
    }
    data.update(overrides)
    return data


def create(client: TestClient, **overrides: Any) -> dict[str, Any]:
    response = client.post(URL, json=salesperson(**overrides))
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
    assert client.request(method, path, json=salesperson()).status_code == 401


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
        response = client.request(method, path, json=salesperson())
        assert response.status_code == 403, (method, path)
        assert error_of(response)["code"] == "forbidden"


# ---------------------------------------------------------------- crear y validar


def test_crear_responde_201_normalizando_documento_correo_y_comision(login_as: LoginAs) -> None:
    body = create(login_as(Role.ADMIN))

    assert body["id"] > 0
    assert body["name"] == "Ana Gómez"
    assert body["document_number"] == "1020304050"
    assert body["email"] == "ana.gomez@empresa.co"
    assert body["phone"] == "300 123 4567"
    assert body["commission_rate"] == "5.50"  # texto exacto, nunca float
    assert body["is_active"] is True


@pytest.mark.parametrize("rate", ["0", "100", "12.25"])
def test_comision_en_los_limites_se_acepta(login_as: LoginAs, rate: str) -> None:
    assert (
        create(login_as(Role.ADMIN), commission_rate=rate)["commission_rate"]
        == f"{float(rate):.2f}"
    )


def test_documento_repetido_responde_409(login_as: LoginAs) -> None:
    client = login_as(Role.ADMIN)
    create(client)

    response = client.post(URL, json=salesperson(document_number="1020304050"))

    assert response.status_code == 409
    assert error_of(response) == {
        "field": "document_number",
        "code": "salesperson_document_taken",
        "message": "Ya existe un vendedor con ese tipo y número de documento",
    }


@pytest.mark.parametrize(
    ("field", "value"),
    [
        ("name", ""),
        ("name", "x" * 76),
        ("document_type", "NIT"),  # un vendedor es una persona
        ("document_type", "RUT"),
        ("document_number", "12AB"),
        ("email", ""),
        ("email", "no-es-correo"),
        ("phone", "123"),
        ("commission_rate", "-1"),
        ("commission_rate", "100.01"),
        ("commission_rate", "5.123"),
        ("commission_rate", "abc"),
        ("commission_rate", None),
    ],
)
def test_validacion_responde_422_con_el_campo(login_as: LoginAs, field: str, value: Any) -> None:
    response = login_as(Role.ADMIN).post(URL, json=salesperson(**{field: value}))

    assert response.status_code == 422
    assert error_of(response)["field"] == field


# ---------------------------------------------------------------- ver, editar, desactivar


def test_ver_y_404(login_as: LoginAs) -> None:
    client = login_as(Role.ADMIN)
    created = create(client)

    assert client.get(f"{URL}/{created['id']}").json() == created
    response = client.get(f"{URL}/999999")
    assert response.status_code == 404
    assert error_of(response)["code"] == "salesperson_not_found"


def test_editar_y_409_con_documento_de_otro(login_as: LoginAs) -> None:
    client = login_as(Role.ADMIN)
    create(client, document_number="1111111")
    other = create(client, document_number="2222222")

    updated = client.put(
        f"{URL}/{other['id']}",
        json=salesperson(document_number="2222222", commission_rate="7"),
    )
    assert updated.status_code == 200
    assert updated.json()["commission_rate"] == "7.00"

    conflict = client.put(f"{URL}/{other['id']}", json=salesperson(document_number="1111111"))
    assert conflict.status_code == 409
    assert client.put(f"{URL}/999999", json=salesperson()).status_code == 404


def test_admin_desactiva_y_reactiva(login_as: LoginAs) -> None:
    client = login_as(Role.ADMIN)
    created = create(client)

    assert client.post(f"{URL}/{created['id']}/deactivate").json()["is_active"] is False
    inactive = client.get(URL, params={"status": "inactive"}).json()
    assert [s["id"] for s in inactive["items"]] == [created["id"]]
    assert client.post(f"{URL}/{created['id']}/activate").json()["is_active"] is True
    assert client.post(f"{URL}/999999/activate").status_code == 404


# ---------------------------------------------------------------- listado


def test_listado_pagina_y_ordena_por_nombre(login_as: LoginAs) -> None:
    client = login_as(Role.ADMIN)
    for index, name in enumerate(["Carlos", "Andrea", "Beatriz"]):
        create(client, name=name, document_number=f"1000000{index}")

    first = client.get(URL, params={"page": 1, "size": 2}).json()
    second = client.get(URL, params={"page": 2, "size": 2}).json()

    assert first["total"] == 3
    assert [s["name"] for s in first["items"]] == ["Andrea", "Beatriz"]
    assert [s["name"] for s in second["items"]] == ["Carlos"]


@pytest.mark.parametrize(
    ("q", "expected"),
    [
        ("gómez", ["Ana Gómez"]),  # nombre
        ("2222", ["Luis Pérez"]),  # documento
        ("ventas.sur", ["Luis Pérez"]),  # correo
        ("%", []),  # comodín literal
    ],
)
def test_busqueda(login_as: LoginAs, q: str, expected: list[str]) -> None:
    client = login_as(Role.ADMIN)
    create(client, document_number="1111111")
    create(client, name="Luis Pérez", document_number="2222222", email="ventas.sur@empresa.co")

    body = client.get(URL, params={"q": q}).json()

    assert [s["name"] for s in body["items"]] == expected


def test_filtro_activos(login_as: LoginAs) -> None:
    client = login_as(Role.ADMIN)
    active = create(client, document_number="1111111")
    inactive = create(client, name="Otro", document_number="2222222")
    client.post(f"{URL}/{inactive['id']}/deactivate")

    items = client.get(URL, params={"status": "active"}).json()["items"]
    assert [s["id"] for s in items] == [active["id"]]
