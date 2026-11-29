"""Paginación común de todos los listados (AGENTS.md §4: ?page=&size= desde el primer endpoint).

Uso en un router:
    def listar(pagination: Pagination) -> Page[ClienteOut]: ...
La respuesta siempre tiene la misma forma: {"items": [...], "total": 57, "page": 2, "size": 20}
"""

from dataclasses import dataclass
from typing import Annotated

from fastapi import Depends, Query
from pydantic import BaseModel

MAX_PAGE_SIZE = 100  # tope para que nadie pida un millón de filas de una vez


class Page[T](BaseModel):
    """Una página de resultados. T es el schema de cada fila (ej. CustomerOut)."""

    items: list[T]
    total: int  # cuántas filas hay en total con ese filtro (para "Mostrando 1–20 de 57")
    page: int
    size: int


@dataclass(frozen=True)
class PageParams:
    page: int
    size: int

    @property
    def offset(self) -> int:
        """Cuántas filas saltar: la página 3 de 20 empieza en la fila 40."""
        return (self.page - 1) * self.size


def _page_params(
    page: Annotated[int, Query(ge=1)] = 1,  # ge = mayor o igual: la primera página es la 1
    size: Annotated[int, Query(ge=1, le=MAX_PAGE_SIZE)] = 20,  # le = menor o igual
) -> PageParams:
    return PageParams(page=page, size=size)


# Atajo para los routers: FastAPI lee ?page y ?size y valida los límites (si no, 422)
Pagination = Annotated[PageParams, Depends(_page_params)]
