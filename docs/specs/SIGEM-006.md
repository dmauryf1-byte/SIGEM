# SIGEM-006 — Productos e inventario

- **Estado:** aprobada por delegación del humano (2026-11-29: "realiza todo… paso a paso")
- **Rama:** `feat/SIGEM-006-productos`
- **Depende de:** SIGEM-008 (proveedores: todo producto exige uno), SIGEM-005 (patrón de lista)
- **Módulo crítico (inventory):** `/codex:review` + `/codex:adversarial-review` + `/claude-security` (scan changes, esfuerzo high)

## Objetivo

Pantalla Productos con datos reales: crear, ver, editar, desactivar y reactivar productos, con IVA por producto, y **ajustar el stock a mano con un motivo** que queda registrado. Base para facturas (009), que descontarán stock con el mismo bloqueo.

### Fuera de alcance
- Descuento de stock por venta y su reversión al anular (SIGEM-009).
- Categorías: la tabla del humano no las tiene (DESIGN.md §4).
- Compras y entradas de mercancía por proveedor (fuera de v1).

## Decisiones

| Decisión | Elegido | Por qué |
|---|---|---|
| Permisos | **Administrador** crea, edita, desactiva, reactiva y ajusta stock; **Vendedor** lista y ve | El inventario y los costos son administrativos; el vendedor necesita consultar productos para facturar |
| Cómo cambia el stock | Al crear (stock inicial) y **solo** con "Ajustar stock" (cantidad + o −, motivo obligatorio). Editar un producto **no** cambia el stock | Todo cambio de stock queda con quién, cuándo, cuánto y por qué |
| Historial | Tabla nueva `movimiento_inventario` (migración `0003`): producto, usuario, tipo (`Inicial` / `Ajuste`), cantidad (≠ 0), stock resultante (≥ 0), motivo, fecha. 009 agrega `Venta` y `Anulación` con su propia migración | Auditoría del inventario; nombres en español (ADR-0003) |
| Concurrencia | El ajuste lee el producto con `SELECT … FOR UPDATE`, valida `stock + cantidad ≥ 0` y además está el `CHECK (stock >= 0)` | AGENTS.md §3.2 y §3.3 |
| Módulos | `products` (producto) usa `inventory.service` para registrar movimientos y `suppliers.service` para validar y nombrar proveedores; nunca sus repositorios | AGENTS.md §2 |
| Dinero | `Decimal` con máximo 14 dígitos y 2 decimales; más decimales → 422 (no se redondea en silencio). La API devuelve los montos como texto (`"28500.00"`) | AGENTS.md §3.5; `core/money.py` concentra el redondeo para 009 |
| Proveedor | Debe existir (si no, 422 `supplier_id`). Al crear o al cambiar de proveedor, debe estar activo | AGENTS.md §4: toda FK se valida y responde un error claro |
| Lista de proveedores en el formulario | Los activos, ordenados, de `/api/v1/suppliers?status=active&size=100` | Una microempresa no pasa de 100 proveedores activos; si ocurre, se agrega búsqueda |

## Validación

| Campo API | Columna | Regla |
|---|---|---|
| `name` | `nombre` | Obligatorio, ≤ 45 |
| `supplier_id` | `id_proveedor` | Entero de un proveedor que existe (activo al crear o al cambiarlo) |
| `purchase_price` | `precio_compra` | ≥ 0, máx. 14 dígitos y 2 decimales |
| `sale_price` | `precio_venta` | > 0, máx. 14 dígitos y 2 decimales |
| `vat_rate` | `porcentaje_iva` | 0, 5 o 19 |
| `stock` (solo al crear) | `stock` | Entero ≥ 0, ≤ 1.000.000 |
| ajuste `quantity` | — | Entero ≠ 0, entre −1.000.000 y 1.000.000 |
| ajuste `reason` | `motivo` | Obligatorio, ≤ 255 |

## API

| Método y ruta | Quién | Respuesta |
|---|---|---|
| `GET /api/v1/products?page&size&q&status` | Ambos | 200 página; `q` busca en el nombre del producto y del proveedor |
| `GET /api/v1/products/{id}` | Ambos | 200 · 404 `product_not_found` |
| `POST /api/v1/products` | Admin | 201 (registra movimiento `Inicial` si stock > 0) · 403 · 422 |
| `PUT /api/v1/products/{id}` | Admin | 200 (sin `stock`) · 403 · 404 · 422 |
| `POST /api/v1/products/{id}/deactivate` · `/activate` | Admin | 200 · 403 · 404 |
| `POST /api/v1/products/{id}/stock-adjustments` `{quantity, reason}` | Admin | 201 producto actualizado · 409 `insufficient_stock` si quedaría negativo · 403 · 404 · 422 |
| `GET /api/v1/products/{id}/stock-movements?page&size` | Ambos | 200 página de movimientos, del más reciente al más antiguo |

Cada producto en la respuesta trae `supplier_name` para la tabla.

## Pantalla

Columnas: Nombre · Proveedor · Precio de venta (`$28.500`) · IVA (`19 %`) · Stock (rojo y "Sin stock" en 0, ámbar y "bajo" hasta 5, verde si no) · Estado · Acciones (Ver; el Administrador además Editar, Ajustar stock y Desactivar/Activar). El campo "Stock inicial" solo aparece al crear. El detalle muestra los últimos 5 movimientos.

## Criterios de aceptación

1. CRUD con permisos: el Vendedor recibe 403 en crear, editar, desactivar, activar y ajustar.
2. Validaciones con su test 422 (incluye 3 decimales, IVA 7 %, precio de venta 0, proveedor inexistente o inactivo).
3. Editar no cambia el stock aunque se envíe `stock`.
4. Ajuste: suma y resta, registra el movimiento con usuario, motivo y stock resultante; si quedaría negativo responde 409 y no cambia nada.
5. **Concurrencia:** dos ajustes simultáneos de −1 sobre stock 1 → uno responde 201 y el otro 409; el stock final es 0 (test con dos hilos y MySQL real).
6. El listado busca por nombre de producto y de proveedor, pagina y filtra por estado.
7. E2E: el Administrador crea un producto, lo edita, ajusta el stock y ve el movimiento; el Vendedor solo consulta.
8. Cobertura ≥ 80 % en `products/service.py` e `inventory/service.py`; comandos de AGENTS.md §7 en verde.
