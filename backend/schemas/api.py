from datetime import datetime
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, field_validator

from backend.schemas.events import Responsable, Texto, a_hora_lima


class ORM(BaseModel):
    model_config = ConfigDict(from_attributes=True)


class StepOut(ORM):
    id: int
    oportunidad_id: int
    evento_id: str
    ruta: str
    numero: int
    programado_para: datetime
    responsable: str
    material: str
    tipo_contenido: str
    etiqueta: str
    objetivo: str
    tipo_accion: str
    estado: str
    aprobado_por: str | None


class OpportunityOut(ORM):
    id: int
    lead: str
    ruta: str | None
    responsable: str
    estado: str
    evento_id: str
    fecha_evento: datetime
    pagada_en: datetime | None


class OpportunityDetail(OpportunityOut):
    pasos: list[StepOut]


class StatusIn(BaseModel):
    estado: Literal["PENDIENTE", "APROBADO", "ENVIADO"]
    actor: Responsable


class BookingIn(BaseModel):
    comprador: Texto
    closer: Responsable
    fecha_hora: datetime
    _lima = field_validator("fecha_hora")(a_hora_lima)


class QueryIn(BaseModel):
    pregunta: str = Field(min_length=3, max_length=1000)
    ruta: Literal["A", "B", "C"] | None = None
    tema: str | None = Field(default=None, max_length=60)
    oportunidad_id: int | None = None


class AssistantIn(QueryIn):
    modo: Literal["rag", "agente"] | None = None
