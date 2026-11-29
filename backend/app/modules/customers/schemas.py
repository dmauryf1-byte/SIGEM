"""Contratos de la API de clientes (SIGEM-005).

La API habla en inglés y la tabla en español (ADR-0003): aquí se traduce.
    JSON (entrada/salida)   →   columna en MySQL
    name                    →   nombre
    document_type           →   tipo_documento
    document_number         →   documento_id
    business_name           →   razon_social
    address / phone / city  →   direccion / telefono / ciudad
    is_active               →   activo

Las reglas de cada campo están en docs/specs/SIGEM-005.md; las comunes (documento, teléfono,
textos) viven en core/validation.py.
"""

from datetime import datetime
from typing import Annotated

from pydantic import BaseModel, ConfigDict, Field

from app.core.validation import DocumentIn, Phone, optional_text, required_text

# ---------------------------------------------------------------- entrada


class CustomerIn(DocumentIn):
    """Lo que envía el formulario al crear (POST) o editar (PUT) un cliente.

    document_type y document_number vienen de DocumentIn (core/validation.py).
    """

    name: Annotated[str, required_text(255, "El nombre es obligatorio")]
    business_name: Annotated[str | None, optional_text(150)] = None
    address: Annotated[str, required_text(100, "La dirección es obligatoria")]
    phone: Phone
    city: Annotated[str | None, optional_text(45)] = None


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
