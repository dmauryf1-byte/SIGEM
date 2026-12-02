"""API de productos e inventario (SIGEM-006) contra MySQL real (sigem_test)."""

import threading
from collections.abc import Callable
from typing import Any

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.errors import AppError
from app.modules.inventory.models import MovimientoInventario
from app.modules.products import service as products_service
from app.modules.products.models import Producto
from app.modules.users import service as users_service
from app.modules.users.models import Role
from tests.conftest import TestSession

URL = "/api/v1/products"
LoginAs = Callable[[Role], TestClient]  # fixture login_as de conftest.py


def make_supplier(client: TestClient, number: str = "900111222", **overrides: Any) -> int:
    data = {
        "business_name": "Distribuidora Andina",
        "document_type": "NIT",
        "document_number": number,
        "contact_name": "Laura",
        "email": "ventas@andina.co",
        "phone": "6013456789",
        "address": "Calle 1",
        "city": "Bogotá",
    }
    data.update(overrides)
    response = client.post("/api/v1/suppliers", json=data)
    assert response.status_code == 201, response.text
    supplier_id: int = response.json()["id"]
    return supplier_id


@pytest.fixture
def admin(login_as: LoginAs) -> TestClient:
    return login_as(Role.ADMIN)


@pytest.fixture
def supplier_id(admin: TestClient) -> int:
    return make_supplier(admin)


def product(supplier_id: int, **overrides: Any) -> dict[str, Any]:
    data: dict[str, Any] = {
        "name": "Resma papel carta",
        "supplier_id": supplier_id,
        "purchase_price": "20000.50",
        "sale_price": "28500",
        "vat_rate": 19,
        "stock": 10,
    }
    data.update(overrides)
    return data


def create(client: TestClient, supplier_id: int, **overrides: Any) -> dict[str, Any]:
    response = client.post(URL, json=product(supplier_id, **overrides))
    assert response.status_code == 201, response.text
    body: dict[str, Any] = response.json()
    return body


def error_of(response: Any) -> dict[str, Any]:
    first: dict[str, Any] = response.json()["errors"][0]
    return first


def movements(client: TestClient, product_id: int) -> list[dict[str, Any]]:
    response = client.get(f"{URL}/{product_id}/stock-movements")
    assert response.status_code == 200
    items: list[dict[str, Any]] = response.json()["items"]
    return items


# ---------------------------------------------------------------- permisos


@pytest.mark.parametrize(
    ("method", "path"),
    [
        ("GET", URL),
        ("POST", URL),
        ("GET", f"{URL}/1"),
        ("PUT", f"{URL}/1"),
        ("POST", f"{URL}/1/deactivate"),
        ("POST", f"{URL}/1/activate"),
        ("POST", f"{URL}/1/stock-adjustments"),
        ("GET", f"{URL}/1/stock-movements"),
    ],
)
def test_sin_sesion_responde_401(client: TestClient, method: str, path: str) -> None:
    assert client.request(method, path, json={}).status_code == 401


def test_vendedor_solo_lista_y_ve(admin: TestClient, supplier_id: int, login_as: LoginAs) -> None:
    created = create(admin, supplier_id)
    seller = login_as(Role.SELLER)
    pid = created["id"]

    assert seller.get(URL).status_code == 200
    assert seller.get(f"{URL}/{pid}").status_code == 200
    assert seller.get(f"{URL}/{pid}/stock-movements").status_code == 200
    for method, path, body in [
        ("POST", URL, product(supplier_id)),
        ("PUT", f"{URL}/{pid}", product(supplier_id)),
        ("POST", f"{URL}/{pid}/deactivate", {}),
        ("POST", f"{URL}/{pid}/activate", {}),
        ("POST", f"{URL}/{pid}/stock-adjustments", {"quantity": 1, "reason": "x"}),
    ]:
        response = seller.request(method, path, json=body)
        assert response.status_code == 403, (method, path)


# ---------------------------------------------------------------- crear y validar


def test_crear_responde_201_con_montos_exactos_y_movimiento_inicial(
    admin: TestClient, supplier_id: int
) -> None:
    body = create(admin, supplier_id)

    assert body["name"] == "Resma papel carta"
    assert body["supplier_id"] == supplier_id
    assert body["supplier_name"] == "Distribuidora Andina"
    assert body["purchase_price"] == "20000.50"
    assert body["sale_price"] == "28500.00"
    assert body["vat_rate"] == 19
    assert body["stock"] == 10
    assert body["is_active"] is True

    [initial] = movements(admin, body["id"])
    assert initial["type"] == "Inicial"
    assert initial["quantity"] == 10
    assert initial["resulting_stock"] == 10
    assert initial["reason"] == "Stock inicial"
    assert initial["user_name"] == "Ana Gómez"


def test_crear_con_stock_cero_no_registra_movimiento(admin: TestClient, supplier_id: int) -> None:
    body = create(admin, supplier_id, stock=0)

    assert movements(admin, body["id"]) == []


@pytest.mark.parametrize(
    ("field", "value"),
    [
        ("name", ""),
        ("name", "x" * 46),
        ("purchase_price", "-1"),
        ("purchase_price", "10.555"),  # 3 decimales: no se redondea en silencio
        ("purchase_price", "1000000000000"),  # 13 dígitos enteros: no cabe en DECIMAL(14,2)
        ("sale_price", "0"),
        ("sale_price", "abc"),
        ("vat_rate", 7),
        ("stock", -1),
        ("stock", 1_000_001),
        ("stock", 2.5),
        ("supplier_id", "x"),
    ],
)
def test_validacion_responde_422_con_el_campo(
    admin: TestClient, supplier_id: int, field: str, value: Any
) -> None:
    body = product(supplier_id)
    body[field] = value
    response = admin.post(URL, json=body)

    assert response.status_code == 422, response.text
    assert error_of(response)["field"] == field


def test_proveedor_inexistente_responde_422(admin: TestClient) -> None:
    response = admin.post(URL, json=product(999999))

    assert response.status_code == 422
    assert error_of(response) == {
        "field": "supplier_id",
        "code": "supplier_not_found",
        "message": "El proveedor no existe",
    }


def test_proveedor_inactivo_no_se_puede_asignar(admin: TestClient, supplier_id: int) -> None:
    admin.post(f"/api/v1/suppliers/{supplier_id}/deactivate")

    response = admin.post(URL, json=product(supplier_id))

    assert response.status_code == 422
    assert error_of(response)["code"] == "supplier_inactive"


# ---------------------------------------------------------------- editar


def test_editar_cambia_datos_pero_no_el_stock(admin: TestClient, supplier_id: int) -> None:
    created = create(admin, supplier_id)
    other = make_supplier(admin, "900333444", business_name="Papelería Central")

    response = admin.put(
        f"{URL}/{created['id']}",
        json=product(other, name="Resma oficio", sale_price="30000", vat_rate=5, stock=999),
    )

    assert response.status_code == 200
    body = response.json()
    assert body["name"] == "Resma oficio"
    assert body["supplier_name"] == "Papelería Central"
    assert body["sale_price"] == "30000.00"
    assert body["vat_rate"] == 5
    assert body["stock"] == 10  # el stock solo cambia con un ajuste
    assert len(movements(admin, created["id"])) == 1


def test_editar_conservando_un_proveedor_ya_inactivo_si_se_permite(
    admin: TestClient, supplier_id: int
) -> None:
    created = create(admin, supplier_id)
    admin.post(f"/api/v1/suppliers/{supplier_id}/deactivate")

    response = admin.put(f"{URL}/{created['id']}", json=product(supplier_id, name="Nuevo"))

    assert response.status_code == 200


def test_editar_y_ver_inexistente_responden_404(admin: TestClient, supplier_id: int) -> None:
    assert admin.put(f"{URL}/999999", json=product(supplier_id)).status_code == 404
    response = admin.get(f"{URL}/999999")
    assert response.status_code == 404
    assert error_of(response)["code"] == "product_not_found"
    assert admin.get(f"{URL}/999999/stock-movements").status_code == 404


# ---------------------------------------------------------------- ajustes de stock


def test_ajuste_suma_y_resta_y_registra_quien_y_por_que(
    admin: TestClient, supplier_id: int
) -> None:
    created = create(admin, supplier_id)

    up = admin.post(
        f"{URL}/{created['id']}/stock-adjustments",
        json={"quantity": 5, "reason": "Conteo físico"},
    )
    down = admin.post(
        f"{URL}/{created['id']}/stock-adjustments",
        json={"quantity": -3, "reason": "  Producto dañado  "},
    )

    assert up.status_code == 201
    assert up.json()["stock"] == 15
    assert down.json()["stock"] == 12
    latest, previous, initial = movements(admin, created["id"])  # más reciente primero
    assert (latest["quantity"], latest["resulting_stock"]) == (-3, 12)
    assert latest["reason"] == "Producto dañado"
    assert latest["type"] == "Ajuste"
    assert (previous["quantity"], previous["resulting_stock"]) == (5, 15)
    assert initial["type"] == "Inicial"


def test_ajuste_que_deja_stock_negativo_responde_409_sin_cambios(
    admin: TestClient, supplier_id: int
) -> None:
    created = create(admin, supplier_id, stock=2)

    response = admin.post(
        f"{URL}/{created['id']}/stock-adjustments", json={"quantity": -3, "reason": "Pérdida"}
    )

    assert response.status_code == 409
    assert error_of(response) == {
        "field": "quantity",
        "code": "insufficient_stock",
        "message": "No hay stock suficiente: hay 2 unidades",
    }
    assert admin.get(f"{URL}/{created['id']}").json()["stock"] == 2
    assert len(movements(admin, created["id"])) == 1


@pytest.mark.parametrize(
    ("body", "field"),
    [
        ({"quantity": 0, "reason": "x"}, "quantity"),
        ({"quantity": 1_000_001, "reason": "x"}, "quantity"),
        ({"quantity": 1.5, "reason": "x"}, "quantity"),
        ({"quantity": 1, "reason": "   "}, "reason"),
        ({"quantity": 1, "reason": "x" * 256}, "reason"),
        ({"reason": "x"}, "quantity"),
    ],
)
def test_ajuste_invalido_responde_422(
    admin: TestClient, supplier_id: int, body: dict[str, Any], field: str
) -> None:
    created = create(admin, supplier_id)

    response = admin.post(f"{URL}/{created['id']}/stock-adjustments", json=body)

    assert response.status_code == 422
    assert error_of(response)["field"] == field


def test_ajuste_de_producto_inexistente_responde_404(admin: TestClient) -> None:
    response = admin.post(
        f"{URL}/999999/stock-adjustments", json={"quantity": 1, "reason": "Conteo"}
    )
    assert response.status_code == 404


# ---------------------------------------------------------------- concurrencia (AGENTS.md §3.2)


def _adjust_in_parallel(product_id: int, user_id: int, workers: int) -> list[str]:
    """Lanza `workers` ajustes de −1 a la vez, cada uno con su propia conexión."""
    barrier = threading.Barrier(workers)
    results: list[str] = []
    lock = threading.Lock()

    def worker() -> None:
        with TestSession() as session:
            barrier.wait()  # todos salen juntos para forzar la carrera
            try:
                products_service.adjust_stock(
                    session, product_id, quantity=-1, reason="Venta de mostrador", user_id=user_id
                )
                outcome = "ok"
            except AppError as exc:
                outcome = exc.code
        with lock:
            results.append(outcome)

    threads = [threading.Thread(target=worker) for _ in range(workers)]
    for thread in threads:
        thread.start()
    for thread in threads:
        thread.join(timeout=30)
    return results


@pytest.mark.parametrize(("stock", "workers"), [(1, 2), (5, 10)])
def test_ajustes_simultaneos_nunca_dejan_stock_negativo(
    admin: TestClient, supplier_id: int, db: Session, stock: int, workers: int
) -> None:
    created = create(admin, supplier_id, stock=stock)
    user = users_service.get_by_username(db, "admin")
    assert user is not None

    results = _adjust_in_parallel(created["id"], user.id, workers)

    assert results.count("ok") == stock
    assert results.count("insufficient_stock") == workers - stock
    # La sesión del test abrió su transacción antes que los hilos: con REPEATABLE READ (el
    # aislamiento de MySQL) seguiría viendo la foto vieja. rollback abre una nueva.
    db.rollback()
    stored = db.get(Producto, created["id"])
    assert stored is not None
    assert stored.stock == 0
    adjustments = db.scalars(
        select(MovimientoInventario).where(
            MovimientoInventario.id_producto == created["id"], MovimientoInventario.tipo == "Ajuste"
        )
    ).all()
    assert sorted(m.stock_resultante for m in adjustments) == list(range(stock))


# ---------------------------------------------------------------- desactivar y listado


def test_admin_desactiva_y_reactiva(admin: TestClient, supplier_id: int) -> None:
    created = create(admin, supplier_id)

    assert admin.post(f"{URL}/{created['id']}/deactivate").json()["is_active"] is False
    assert admin.get(URL, params={"status": "inactive"}).json()["total"] == 1
    assert admin.post(f"{URL}/{created['id']}/activate").json()["is_active"] is True


def test_listado_busca_por_producto_y_por_proveedor(admin: TestClient, supplier_id: int) -> None:
    other = make_supplier(admin, "900333444", business_name="Tecnología Andes")
    create(admin, supplier_id, name="Resma papel carta")
    create(admin, other, name="Mouse inalámbrico")

    def names(q: str) -> list[str]:
        return [p["name"] for p in admin.get(URL, params={"q": q}).json()["items"]]

    assert names("resma") == ["Resma papel carta"]
    assert names("andes") == ["Mouse inalámbrico"]  # por proveedor
    assert names("%") == []
    assert names("") == ["Mouse inalámbrico", "Resma papel carta"]  # por nombre


def test_listado_pagina(admin: TestClient, supplier_id: int) -> None:
    for name in ["C", "A", "B"]:
        create(admin, supplier_id, name=name)

    page = admin.get(URL, params={"page": 2, "size": 2}).json()

    assert page["total"] == 3
    assert [p["name"] for p in page["items"]] == ["C"]


def test_movimientos_paginados(admin: TestClient, supplier_id: int) -> None:
    created = create(admin, supplier_id)
    for _ in range(3):
        admin.post(
            f"{URL}/{created['id']}/stock-adjustments", json={"quantity": 1, "reason": "Conteo"}
        )

    page = admin.get(f"{URL}/{created['id']}/stock-movements", params={"size": 2}).json()

    assert page["total"] == 4
    assert [m["resulting_stock"] for m in page["items"]] == [13, 12]
