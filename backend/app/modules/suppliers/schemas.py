"""Contratos de la API de proveedores (SIGEM-008).

La API habla en inglés y la tabla `proveedor` en español (ADR-0003):
    business_name → razon_social · contact_name → nombre_contacto · email → email
    document_type / document_number → tipo_documento / documento_id
    phone / address / city → telefono / direccion / ciudad · is_active → activo

Las reglas comunes (documento, teléfono, correo, textos) viven en core/validation.py.
"""

from datetime import datetime
from typing import Annotated

from pydantic import BaseModel, ConfigDict, Field

from app.core.validation import DocumentIn, Email, Phone, required_text


class SupplierIn(DocumentIn):
    """Lo que envía el formulario al crear (POST) o editar (PUT). Todo es obligatorio."""

    business_name: Annotated[str, required_text(45, "La razón social es obligatoria")]
    contact_name: Annotated[str, required_text(45, "El contacto es obligatorio")]
    email: Email
    phone: Phone
    address: Annotated[str, required_text(150, "La dirección es obligatoria")]
    city: Annotated[str, required_text(150, "La ciudad es obligatoria")]


class SupplierOut(BaseModel):
    """Un proveedor como lo ve el frontend. validation_alias = atributo del modelo de donde sale."""

    model_config = ConfigDict(from_attributes=True)

    id: int = Field(validation_alias="id_proveedor")
    business_name: str = Field(validation_alias="razon_social")
    document_type: str = Field(validation_alias="tipo_documento")
    document_number: str = Field(validation_alias="documento_id")
    contact_name: str = Field(validation_alias="nombre_contacto")
    email: str
    phone: str = Field(validation_alias="telefono")
    address: str = Field(validation_alias="direccion")
    city: str = Field(validation_alias="ciudad")
    is_active: bool = Field(validation_alias="activo")
    created_at: datetime = Field(validation_alias="fecha_creacion")
    updated_at: datetime = Field(validation_alias="ultima_actualizacion")
