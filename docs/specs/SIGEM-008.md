# SIGEM-008 — Proveedores

- **Estado:** aprobada por delegación del humano (2026-11-29: "realiza todo… paso a paso")
- **Rama:** `feat/SIGEM-008-proveedores`
- **Depende de:** SIGEM-005 (patrón de lista, paginación, piezas compartidas), SIGEM-018 (tabla `proveedor`)
- **Va antes de SIGEM-006:** desde SIGEM-018 todo producto exige `id_proveedor`; sin proveedores no se puede crear ni probar un producto.
- **Revisión:** `/codex:review`

## Objetivo

Pantalla Proveedores con datos reales: crear, ver, editar, desactivar y reactivar, con listado paginado, búsqueda y filtro por estado. Sin migraciones nuevas. No existe en el prototipo: reutiliza el patrón de la lista de Clientes (DESIGN.md §4).

### Fuera de alcance
- Compras a proveedores y entradas de inventario (fuera de v1, PLAN.md).
- Borrar proveedores (AGENTS.md §3.9).

## Decisiones

| Decisión | Elegido | Por qué |
|---|---|---|
| Permisos | **Administrador** crea, edita, desactiva y reactiva; **Vendedor** solo lista y ve | Los proveedores fijan costos de compra; es información administrativa. El vendedor puede consultarlos |
| Validaciones comunes | Tipo y número de documento, teléfono y textos se mueven de `customers/schemas.py` a `core/validation.py` | Las mismas reglas para clientes, proveedores y vendedores, en un solo lugar |
| Tipos de documento | Los mismos 4 de clientes; el formulario agrega "Pasaporte" | Un proveedor extranjero puede identificarse con pasaporte |
| Correo | Obligatorio, validado con `email-validator` (ya instalado con Pydantic) y guardado en minúsculas | Columna obligatoria en la tabla del humano |
| Frontend | Lo común de Clientes pasa a `js/shared/crud.js`; Clientes y Proveedores lo usan | Evita copiar ~200 líneas en cada pantalla de lista (005–008) |

## Validación

| Campo API | Columna | Regla |
|---|---|---|
| `business_name` | `razon_social` | Obligatorio, ≤ 45 |
| `document_type` | `tipo_documento` | NIT, Cédula de ciudadanía, Cédula de extranjería, Pasaporte |
| `document_number` | `documento_id` | Igual que clientes (normalizado, formato por tipo), ≤ 20 |
| `contact_name` | `nombre_contacto` | Obligatorio, ≤ 45 |
| `email` | `email` | Obligatorio, correo válido, ≤ 150 |
| `phone` | `telefono` | Igual que clientes |
| `address` | `direccion` | Obligatorio, ≤ 150 |
| `city` | `ciudad` | Obligatorio, ≤ 150 |

## API

| Método y ruta | Quién | Respuesta |
|---|---|---|
| `GET /api/v1/suppliers?page&size&q&status` | Ambos roles | 200 `{items, total, page, size}`; `q` busca en razón social, contacto, documento y ciudad |
| `GET /api/v1/suppliers/{id}` | Ambos roles | 200 · 404 `supplier_not_found` |
| `POST /api/v1/suppliers` | Administrador | 201 · 403 · 422 · 409 `supplier_document_taken` |
| `PUT /api/v1/suppliers/{id}` | Administrador | 200 · 403 · 404 · 422 · 409 |
| `POST /api/v1/suppliers/{id}/deactivate` · `/activate` | Administrador | 200 · 403 · 404 |

## Pantalla

Columnas: Razón social · Documento · Contacto · Correo · Teléfono · Ciudad · Estado · Acciones. El Vendedor no ve "Nuevo proveedor", Editar ni Desactivar (solo Ver); el backend lo valida igual.

## Criterios de aceptación

1. Crear, editar, ver, desactivar y reactivar funcionan para el Administrador (tests de integración + E2E).
2. Un Vendedor recibe 403 al crear, editar, desactivar y activar, y sí puede listar y ver.
3. Cada regla de validación tiene su test 422; documento repetido → 409 al crear y al editar.
4. Listado paginado, búsqueda (comodines literales) y filtro por estado.
5. Clientes sigue funcionando igual tras pasar a `crud.js` (sus E2E en verde).
6. Cobertura ≥ 80 % en `suppliers/service.py`; comandos de AGENTS.md §7 en verde.
