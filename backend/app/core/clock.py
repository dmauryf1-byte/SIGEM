"""Reloj único del backend.

Todo el código pide la hora a esta función en vez de llamar datetime.now() por su cuenta.
Ventajas: la hora siempre tiene el mismo formato y en los tests se puede pasar una hora fija.
"""

from datetime import UTC, datetime


def utcnow() -> datetime:
    """Hora UTC sin zona y sin microsegundos: así la guarda DATETIME de MySQL.

    MySQL redondea las fracciones de segundo al guardar; truncar aquí evita que un vencimiento
    calculado en Python difiera en un segundo del guardado.
    """
    # UTC = hora universal (Colombia es UTC-5). Se guarda en UTC y se convierte al mostrar.
    return datetime.now(UTC).replace(tzinfo=None, microsecond=0)
