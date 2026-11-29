"""GET /api/v1/health: dice si la API está viva y si llega a la base de datos.

Sirve para comprobar rápido que todo está arriba (y lo usarán Docker y el despliegue).
    200 {"status": "ok", "database": "ok"}   → todo bien
    503 {"errors": [...]}                    → la API corre pero MySQL no responde
"""

from typing import Annotated

from fastapi import APIRouter, Depends
from fastapi.responses import JSONResponse
from sqlalchemy import text
from sqlalchemy.exc import OperationalError
from sqlalchemy.orm import Session

from app.core.db import get_session

router = APIRouter(tags=["health"])  # tags agrupa los endpoints en la documentación /docs


@router.get("/health")
def health(session: Annotated[Session, Depends(get_session)]) -> JSONResponse:
    try:
        session.execute(text("SELECT 1"))  # la consulta más simple posible: solo prueba conexión
    except OperationalError:  # MySQL apagado, clave errada, red caída…
        return JSONResponse(
            status_code=503,  # 503 = servicio no disponible
            content={
                "errors": [
                    {
                        "field": None,
                        "code": "database_unavailable",
                        "message": "La base de datos no responde",
                    }
                ]
            },
        )
    return JSONResponse(content={"status": "ok", "database": "ok"})
