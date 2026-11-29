# SIGEM-005 — Clientes

- **Estado:** aprobada por delegación del humano (2026-11-29: "realiza todo… paso a paso")
- **Rama:** `feat/SIGEM-005-clientes`
- **Depende de:** SIGEM-004 (auth), SIGEM-018 (tabla `clientes`), SIGEM-019 (pantalla)
- **Revisión:** `/codex:review` (no es módulo crítico)

## Objetivo

Que la pantalla Clientes guarde y muestre clientes reales: crear, ver, editar, desactivar y reactivar, con listado paginado, búsqueda y filtro por estado. Sobre la tabla `clientes` de SIGEM-018, sin migraciones nuevas.

### Fuera de alcance
- Borrar clientes: no existe (AGENTS.md §3.9). El "Eliminar" del prototipo pasa a **Desactivar / Activar**.
- Correo del cliente: el prototipo lo pide, pero la tabla del humano no lo tiene (DESIGN.md §4: mandan los campos reales).
- Historial de facturas del cliente (llega con SIGEM-009).

## Decisiones

| Decisión | Elegido | Por qué |
|---|---|---|
| Nombres en la API | Inglés (`name`, `document_type`, `document_number`, `business_name`, `address`, `phone`, `city`, `is_active`) | ADR-0003: la API va en inglés y los schemas traducen |
| Permisos | Administrador y Vendedor listan, ven, crean y editan; **solo el Administrador** desactiva y reactiva | El vendedor necesita registrar clientes para facturar; sacar a un cliente del uso es una decisión administrativa |
| Desactivar | `POST /customers/{id}/deactivate` y `/activate` | Acción explícita, distinta de editar |
| Documento | Se guarda normalizado: sin espacios ni puntos y en mayúsculas (`900.123.456-1` → `900123456-1`) | Que `900.123.456-1` y `900123456-1` choquen con el único (`tipo_documento`, `documento_id`) |
| Paginación | `?page=1&size=20` (máx. 100), orden por nombre; respuesta `{items, total, page, size}` | AGENTS.md §4 |
| Búsqueda | `?q=` sobre nombre, razón social, documento y ciudad (contiene, sin distinguir mayúsculas) | La pantalla dice "Buscar por nombre, documento o ciudad" |

## Validación (backend, el frontend solo ayuda)

| Campo | Regla |
|---|---|
| `name` | Obligatorio, 1–255 |
| `document_type` | Uno de: `NIT`, `Cédula de ciudadanía`, `Cédula de extranjería`, `Pasaporte` |
| `document_number` | Obligatorio. Tras normalizar: NIT `^\d{6,15}(-\d)?$`; cédula de ciudadanía `^\d{5,15}$`; cédula de extranjería y pasaporte `^[0-9A-Z]{3,20}$` |
| `business_name` | Opcional, ≤ 150 |
| `address` | Obligatorio, 1–100 |
| `phone` | Obligatorio, ≤ 20, solo dígitos, espacios, `+`, `-`, `(`, `)` y al menos 7 dígitos |
| `city` | Opcional, ≤ 45 |

Los textos se guardan sin espacios a los lados; un opcional vacío se guarda como `NULL`.

## API

| Método y ruta | Quién | Respuesta |
|---|---|---|
| `GET /api/v1/customers?page&size&q&status=active\|inactive` | Ambos roles | 200 `{items, total, page, size}` |
| `GET /api/v1/customers/{id}` | Ambos roles | 200 cliente · 404 `customer_not_found` |
| `POST /api/v1/customers` | Ambos roles | 201 cliente · 422 validación · 409 `customer_document_taken` (campo `document_number`) |
| `PUT /api/v1/customers/{id}` | Ambos roles | 200 · 404 · 422 · 409 |
| `POST /api/v1/customers/{id}/deactivate` · `/activate` | Administrador | 200 cliente · 403 Vendedor · 404 |

Sin sesión → 401 en todas. Errores con el formato único de AGENTS.md §4.

## Pantalla (`clientes.html`, igual al prototipo con las diferencias de arriba)

- Subtítulo de la barra superior: "N clientes registrados" (total de la base).
- Tabla: Nombre · Documento (tipo abreviado + número) · Teléfono · Dirección · Ciudad · Estado (badge verde Activo / gris Inactivo) · Acciones (Ver, Editar y, solo para el Administrador, Desactivar o Activar).
- Buscador con espera de 300 ms; chips Todos / Activo / Inactivo; pie de tabla con "Mostrando X–Y de N" y botones Anterior / Siguiente.
- Modal "Nuevo cliente" / "Editar cliente" con los mismos campos; los errores del backend se pintan bajo su campo.
- Modal "Detalle del cliente" y confirmación de 400 px (ámbar) antes de desactivar.
- Todo dato del servidor se pinta con `textContent` (AGENTS.md §5.7).

## Criterios de aceptación

1. Crear un cliente válido responde 201 y aparece en el listado; el documento queda normalizado.
2. Repetir tipo + documento (aunque cambien puntos o espacios) responde 409 `customer_document_taken`, al crear y al editar.
3. Cada regla de la tabla de validación tiene un test que la rechaza con 422 y el campo correcto.
4. El listado pagina (`total`, `page`, `size`), busca por nombre, razón social, documento y ciudad, filtra por estado y ordena por nombre; un `%` o `_` en la búsqueda se busca literal.
5. Un Vendedor recibe 403 al desactivar; el Administrador desactiva y reactiva, y el cliente desactivado sigue saliendo en el listado como Inactivo.
6. Sin sesión, todas las rutas responden 401.
7. E2E: un usuario crea, busca, edita y ve un cliente; un Administrador lo desactiva y lo reactiva.
8. Cobertura ≥ 80 % en `customers/service.py`; comandos de AGENTS.md §7 en verde.

## Archivos

```
backend/app/modules/customers/{schemas,repository,service,router}.py
backend/app/core/pagination.py            # Page[T] y parámetros page/size reutilizables (005–010)
backend/app/main.py                        # registra el router
backend/tests/integration/test_customers_api.py
frontend/html/clientes.html                # tabla, pie con paginación, modales de detalle y confirmación
frontend/js/clientes.js
frontend/js/shared/{ui,icons}.js           # tabla de datos, confirmación, errores de campo, iconos eye/edit/slash/check
frontend/css/sigem.css                     # confirmación, detalle y paginación (tokens de DESIGN.md)
frontend/tests/unit/*.test.js · frontend/tests/e2e/clientes.spec.js
```

## Subtareas (un commit cada una)

1. Backend: paginación común + schemas + repository + service + router de clientes, con tests de integración (TDD).
2. Frontend: piezas compartidas (tabla, confirmación, errores del backend en los campos, iconos) con tests de Vitest.
3. Frontend: pantalla Clientes conectada a la API + E2E con Playwright.
4. Verificación completa, revisión de Codex, AGENTS.md §8 y PLAN.md.
