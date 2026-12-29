from datetime import datetime
from typing import Annotated, Literal

from pydantic import BaseModel, StringConstraints, field_validator, model_validator

from backend.core.business_rules import PAGO_INICIAL, RUTAS
from backend.core.config import LIMA

Texto = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=80)]
Responsable = Annotated[str, StringConstraints(strip_whitespace=True, pattern=r"^(Setter|Closer)-\d+$")]


def a_hora_lima(v: datetime) -> datetime:
    """Si llega con zona horaria se convierte a Lima; internamente no se guarda tzinfo."""
    return v.astimezone(LIMA).replace(tzinfo=None) if v.tzinfo else v


class EventIn(BaseModel):
    evento_id: Texto
    lead: Texto
    ruta_o_evento: Literal["A", "B", "C", "PAGO_INICIAL"]
    responsable: Responsable
    fecha_hora: datetime

    _lima = field_validator("fecha_hora")(a_hora_lima)

    @model_validator(mode="after")
    def _rol(self):
        if self.ruta_o_evento != PAGO_INICIAL:
            rol = RUTAS[self.ruta_o_evento].rol
            if not self.responsable.startswith(rol):
                raise ValueError(f"La ruta {self.ruta_o_evento} corresponde a un {rol}")
        return self


class PaymentIn(BaseModel):
    evento_id: Texto
    lead: Texto
    responsable: Responsable
    fecha_hora: datetime
