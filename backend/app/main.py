"""Punto de entrada de la API de SIGEM (FastAPI).

Aquí se "arma" la aplicación: se crea el objeto FastAPI, se registran los manejadores de errores
y se conectan los routers de cada módulo. Uvicorn arranca este archivo:
    uv run python -m uvicorn app.main:app --port 8000
                               ^^^^^^^^ ^^^
                               archivo  variable `app` de abajo

Para agregar un módulo nuevo (ej. clientes): crear su router.py y sumarlo con include_router.
"""

from fastapi import FastAPI
from fastapi.exceptions import RequestValidationError

from app.core import health
from app.core.errors import AppError, app_error_handler, validation_error_handler
from app.modules.auth.router import router as auth_router
from app.modules.customers.router import router as customers_router
from app.modules.products.router import router as products_router
from app.modules.salespeople.router import router as salespeople_router
from app.modules.suppliers.router import router as suppliers_router

# Solo la API: las páginas las sirve Flask (web/app.py) y le reenvía /api (ADR-0004)
app = FastAPI(title="SIGEM API", version="0.1.0")

# --- Manejadores de errores ---
# Convierten cualquier error en el formato único {"errors": [...]} (AGENTS.md §4),
# así el frontend siempre sabe cómo leer un error.
app.add_exception_handler(AppError, app_error_handler)  # errores de negocio que lanzamos nosotros
app.add_exception_handler(RequestValidationError, validation_error_handler)  # datos mal enviados

# --- Rutas ---
# Todas cuelgan de /api/v1. Ej.: el router de auth define /auth/login → /api/v1/auth/login
app.include_router(health.router, prefix="/api/v1")
app.include_router(auth_router, prefix="/api/v1")
app.include_router(customers_router, prefix="/api/v1")  # /api/v1/customers (SIGEM-005)
app.include_router(suppliers_router, prefix="/api/v1")  # /api/v1/suppliers (SIGEM-008)
app.include_router(products_router, prefix="/api/v1")  # /api/v1/products (SIGEM-006)
app.include_router(salespeople_router, prefix="/api/v1")  # /api/v1/salespeople (SIGEM-007)
