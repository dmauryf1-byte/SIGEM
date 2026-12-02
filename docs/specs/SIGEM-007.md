# SIGEM-007 — Vendedores

- **Estado:** aprobada por el humano (2026-12-01: permisos, documento único y sin cuenta de usuario)
- **Rama:** `feat/SIGEM-007-vendedores`
- **Depende de:** SIGEM-004 (roles), SIGEM-008 (patrón de lista: `core/validation.py`, `shared/crud.js`), SIGEM-018 (tabla `vendedor`)
- **Revisión:** `/codex:review`

## Objetivo

Pantalla Vendedores con datos reales: crear, ver, editar, desactivar y reactivar vendedores con su porcentaje de comisión, con listado paginado, búsqueda y filtro por estado. Base para facturas (009), que eligen el vendedor de esta lista.

### Fuera de alcance
- Ligar un vendedor a una cuenta de usuario (decisión del humano: "no, por ahora").
- Cálculo y reporte de comisiones (SIGEM-013, reportes).
- Borrar vendedores (AGENTS.md §3.9).

## Decisiones

| Decisión | Elegido | Por qué |
|---|---|---|
| Permisos | **Administrador** crea, edita, desactiva y reactiva; **Vendedor** lista y ve | La comisión es información administrativa (decisión del humano) |
| Documento único | Migración `0004`: `UNIQUE (tipo_documento, documento_id)` → 409 `salesperson_document_taken` | Igual que clientes y proveedores (decisión del humano) |
| Tipos de documento | Cédula de ciudadanía, Cédula de extranjería, Pasaporte; **NIT → 422** | Un vendedor es una persona; el prototipo no ofrece NIT |
| Comisión | `Decimal` entre 0 y 100 con máximo 2 decimales; viaja como texto | Igual que el `CHECK` de la tabla y AGENTS.md §3.5 (sin `float`) |

## Validación

| Campo API | Columna | Regla |
|---|---|---|
| `name` | `nombre` | Obligatorio, ≤ 75 |
| `document_type` | `tipo_documento` | Uno de los 3 tipos de persona |
| `document_number` | `documento_id` | Igual que clientes (normalizado, formato por tipo) |
| `email` | `email` | Obligatorio, correo válido, ≤ 150, en minúsculas |
| `phone` | `telefono` | Igual que clientes |
| `commission_rate` | `porcentaje_comision` | 0 ≤ x ≤ 100, máximo 2 decimales |

## API

| Método y ruta | Quién | Respuesta |
|---|---|---|
| `GET /api/v1/salespeople?page&size&q&status` | Ambos roles | 200 `{items, total, page, size}`; `q` busca en nombre, documento y correo |
| `GET /api/v1/salespeople/{id}` | Ambos roles | 200 · 404 `salesperson_not_found` |
| `POST /api/v1/salespeople` | Administrador | 201 · 403 · 422 · 409 `salesperson_document_taken` |
| `PUT /api/v1/salespeople/{id}` | Administrador | 200 · 403 · 404 · 422 · 409 |
| `POST /api/v1/salespeople/{id}/deactivate` · `/activate` | Administrador | 200 · 403 · 404 |

## Pantalla

Columnas (prototipo): Nombre · Documento · Correo · Teléfono · Comisión (`5 %`) · Estado · Acciones. El Vendedor solo ve "Ver"; el backend lo valida igual.

## Criterios de aceptación

1. Crear, editar, ver, desactivar y reactivar funcionan para el Administrador (integración + E2E).
2. Un Vendedor recibe 403 al crear, editar, desactivar y activar, y sí puede listar y ver.
3. Cada regla de validación tiene su test 422 (incluye NIT, comisión > 100, negativa y con 3 decimales); documento repetido → 409 al crear y al editar.
4. Listado paginado, búsqueda (comodines literales) y filtro por estado.
5. Migración 0004 sube y baja limpia.
6. Cobertura ≥ 80 % en `salespeople/service.py`; comandos de AGENTS.md §7 en verde.
