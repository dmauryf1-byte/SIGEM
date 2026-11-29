"""Contratos de la API de clientes (SIGEM-005).

La API habla en inglés y la tabla en español (ADR-0003): aquí se traduce.
    JSON (entrada/salida)   →   columna en MySQL
    name                    →   nombre
    document_type           →   tipo_documento
    document_number         →   documento_id
    business_name           →   razon_social
    address / phone / city  →   direccion / telefono / ciudad
    is_active               →   activo

Las reglas de cada campo están en docs/specs/SIGEM-005.md. Los mensajes de error van en español
porque el frontend los muestra tal cual debajo del campo.
"""

import re
from datetime import datetime
from enum import StrEnum
from typing import Annotated

from pydantic import AfterValidator, BaseModel, ConfigDict, Field, ValidationInfo, field_validator
from pydantic_core import PydanticCustomError


class DocumentType(StrEnum):
    """Tipos de documento que acepta SIGEM (los mismos del formulario)."""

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


# ---------------------------------------------------------------- validadores de texto


def _required(max_length: int, message: str) -> AfterValidator:
    """Texto obligatorio: se quitan los espacios de los lados y no puede quedar vacío."""

    def check(value: str) -> str:
        value = value.strip()
        if not value:
            raise PydanticCustomError("required", message)
        if len(value) > max_length:
            raise PydanticCustomError("too_long", f"Máximo {max_length} caracteres")
        return value

    return AfterValidator(check)


def _optional(max_length: int) -> AfterValidator:
    """Texto opcional: vacío se guarda como None (NULL en MySQL)."""

    def check(value: str | None) -> str | None:
        value = (value or "").strip()
        if len(value) > max_length:
            raise PydanticCustomError("too_long", f"Máximo {max_length} caracteres")
        return value or None

    return AfterValidator(check)


def normalize_document(value: str) -> str:
    """'900.123.456-1 ' → '900123456-1': así dos formas de escribirlo chocan con el único."""
    return re.sub(r"[\s.]", "", value).upper()


# ---------------------------------------------------------------- entrada


class CustomerIn(BaseModel):
    """Lo que envía el formulario al crear (POST) o editar (PUT) un cliente."""

    name: Annotated[str, _required(255, "El nombre es obligatorio")]
    document_type: DocumentType  # si no es uno de los 4 tipos, Pydantic responde 422
    document_number: Annotated[str, _required(20, "El documento es obligatorio")]
    business_name: Annotated[str | None, _optional(150)] = None
    address: Annotated[str, _required(100, "La dirección es obligatoria")]
    phone: Annotated[str, _required(20, "El teléfono es obligatorio")]
    city: Annotated[str | None, _optional(45)] = None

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

    @field_validator("phone")
    @classmethod
    def _valid_phone(cls, value: str) -> str:
        digits = sum(char.isdigit() for char in value)
        if not PHONE_PATTERN.fullmatch(value) or digits < MIN_PHONE_DIGITS:
            raise PydanticCustomError("invalid_phone", "El teléfono no es válido")
        return value


# ---------------------------------------------------------------- salida


class CustomerOut(BaseModel):
    """Un cliente como lo ve el frontend. validation_alias = de qué atributo del modelo sale."""

    model_config = ConfigDict(from_attributes=True)  # se arma desde un objeto Cliente

    id: int = Field(validation_alias="id_cliente")
    name: str = Field(validation_alias="nombre")
    document_type: str = Field(validation_alias="tipo_documento")
    document_number: str = Field(validation_alias="documento_id")
    business_name: str | None = Field(validation_alias="razon_social")
    address: str = Field(validation_alias="direccion")
    phone: str = Field(validation_alias="telefono")
    city: str | None = Field(validation_alias="ciudad")
    is_active: bool = Field(validation_alias="activo")
    created_at: datetime = Field(validation_alias="fecha_creacion")
    updated_at: datetime = Field(validation_alias="ultima_actualizacion")
