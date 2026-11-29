"""Validaciones comunes de los formularios: textos, documento, teléfono y correo.

Las usan los schemas de clientes, proveedores y vendedores, así cada regla vive en un solo lugar.
Los mensajes van en español porque el frontend los muestra tal cual debajo de cada campo.

Uso en un schema:
    class ProveedorIn(DocumentIn):
        business_name: Annotated[str, required_text(45, "La razón social es obligatoria")]
        phone: Phone
        email: Email
"""

import re
from enum import StrEnum
from typing import Annotated

from email_validator import EmailNotValidError, validate_email
from pydantic import AfterValidator, BaseModel, ValidationInfo, field_validator
from pydantic_core import PydanticCustomError


class DocumentType(StrEnum):
    """Tipos de documento que acepta SIGEM (los mismos de los formularios)."""

    NIT = "NIT"
    CC = "Cédula de ciudadanía"
    CE = "Cédula de extranjería"
    PASSPORT = "Pasaporte"


# Formato del número de documento según su tipo, ya normalizado (sin puntos ni espacios)
DOCUMENT_PATTERNS = {
    DocumentType.NIT: re.compile(r"\d{6,15}(-\d)?"),  # 900123456 o 900123456-1
    DocumentType.CC: re.compile(r"\d{5,15}"),
    DocumentType.CE: re.compile(r"[0-9A-Z]{3,20}"),
    DocumentType.PASSPORT: re.compile(r"[0-9A-Z]{3,20}"),
}
PHONE_PATTERN = re.compile(r"[0-9 +()\-]+")  # dígitos, espacios, +, -, ( y )
MIN_PHONE_DIGITS = 7


# ---------------------------------------------------------------- textos


def required_text(max_length: int, message: str) -> AfterValidator:
    """Texto obligatorio: se quitan los espacios de los lados y no puede quedar vacío."""

    def check(value: str) -> str:
        value = value.strip()
        if not value:
            raise PydanticCustomError("required", message)
        if len(value) > max_length:
            raise PydanticCustomError("too_long", f"Máximo {max_length} caracteres")
        return value

    return AfterValidator(check)


def optional_text(max_length: int) -> AfterValidator:
    """Texto opcional: vacío se guarda como None (NULL en MySQL)."""

    def check(value: str | None) -> str | None:
        value = (value or "").strip()
        if len(value) > max_length:
            raise PydanticCustomError("too_long", f"Máximo {max_length} caracteres")
        return value or None

    return AfterValidator(check)


# ---------------------------------------------------------------- teléfono y correo


def _check_phone(value: str) -> str:
    digits = sum(char.isdigit() for char in value)
    if not PHONE_PATTERN.fullmatch(value) or digits < MIN_PHONE_DIGITS:
        raise PydanticCustomError("invalid_phone", "El teléfono no es válido")
    return value


def _check_email(value: str) -> str:
    try:
        # check_deliverability=False: no consulta DNS (funciona sin internet y es rápido)
        result = validate_email(value, check_deliverability=False)
    except EmailNotValidError as exc:
        raise PydanticCustomError("invalid_email", "El correo no es válido") from exc
    return result.normalized.lower()


# Tipos listos para usar en un schema: primero obligatorio y largo máximo, luego el formato
Phone = Annotated[
    str, required_text(20, "El teléfono es obligatorio"), AfterValidator(_check_phone)
]
Email = Annotated[str, required_text(150, "El correo es obligatorio"), AfterValidator(_check_email)]


# ---------------------------------------------------------------- documento


def normalize_document(value: str) -> str:
    """'900.123.456-1 ' → '900123456-1': así dos formas de escribirlo chocan con el único."""
    return re.sub(r"[\s.]", "", value).upper()


class DocumentIn(BaseModel):
    """Tipo y número de documento, con el formato del número según el tipo.

    Los schemas de entrada que tienen documento heredan de esta clase.
    """

    document_type: DocumentType  # si no es uno de los 4 tipos, Pydantic responde 422
    # 30 antes de normalizar (puede traer puntos y espacios); el patrón de cada tipo limita
    # el valor normalizado a 20 como máximo, que es lo que cabe en la columna documento_id
    document_number: Annotated[str, required_text(30, "El documento es obligatorio")]

    @field_validator("document_number")
    @classmethod
    def _document_matches_type(cls, value: str, info: ValidationInfo) -> str:
        value = normalize_document(value)
        document_type = info.data.get("document_type")  # ya validado (se declara antes)
        pattern = DOCUMENT_PATTERNS.get(document_type) if document_type else None
        if pattern and not pattern.fullmatch(value):
            raise PydanticCustomError(
                "invalid_document", "El número no es válido para ese tipo de documento"
            )
        return value
