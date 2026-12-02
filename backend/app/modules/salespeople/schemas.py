"""Contratos de la API de vendedores (SIGEM-007).

La API habla en inglés y la tabla `vendedor` en español (ADR-0003):
    name → nombre · document_type / document_number → tipo_documento / documento_id
    email → email · phone → telefono · commission_rate → porcentaje_comision · is_active → activo

Las reglas comunes (documento, teléfono, correo, textos) viven en core/validation.py.
"""

from datetime import datetime
from decimal import Decimal
from typing import Annotated

from pydantic import BaseModel, ConfigDict, Field, field_validator
from pydantic_core import PydanticCustomError

from app.core.validation import DocumentIn, DocumentType, Email, Phone, required_text

# Igual que el CHECK de la tabla: entre 0 y 100, con 2 decimales como máximo (NUMERIC(5,2))
CommissionRate = Annotated[Decimal, Field(ge=0, le=100, max_digits=5, decimal_places=2)]


class SalespersonIn(DocumentIn):
    """Lo que envía el formulario al crear (POST) o editar (PUT). Todo es obligatorio."""

    name: Annotated[str, required_text(75, "El nombre es obligatorio")]
    email: Email
    phone: Phone
    commission_rate: CommissionRate

    @field_validator("document_type")
    @classmethod
    def _person_document(cls, value: DocumentType) -> DocumentType:
        """Un vendedor es una persona: el NIT (de empresas) no aplica."""
        if value is DocumentType.NIT:
            raise PydanticCustomError(
                "invalid_document_type", "Un vendedor se identifica con cédula o pasaporte"
            )
        return value


class SalespersonOut(BaseModel):
    """Un vendedor como lo ve el frontend. validation_alias = atributo del modelo de donde sale."""

    model_config = ConfigDict(from_attributes=True)

    id: int = Field(validation_alias="id_vendedor")
    name: str = Field(validation_alias="nombre")
    document_type: str = Field(validation_alias="tipo_documento")
    document_number: str = Field(validation_alias="documento_id")
    email: str
    phone: str = Field(validation_alias="telefono")
    commission_rate: Decimal = Field(validation_alias="porcentaje_comision")  # sale como "5.50"
    is_active: bool = Field(validation_alias="activo")
    created_at: datetime = Field(validation_alias="fecha_creacion")
    updated_at: datetime = Field(validation_alias="fecha_actualizacion")
