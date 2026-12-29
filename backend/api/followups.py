from datetime import datetime
from typing import Literal

from fastapi import APIRouter
from sqlalchemy import select

from backend.api.deps import DB
from backend.core.config import now_lima
from backend.database import repositories as repo
from backend.database.models import SimulatedMessage
from backend.schemas.api import StatusIn, StepOut
from backend.schemas.events import a_hora_lima
from backend.services.followup_engine import cambiar_estado, simular_vencidos

router = APIRouter(prefix="/api", tags=["Seguimientos"])


@router.get("/followups", response_model=list[StepOut])
def seguimientos(db: DB, oportunidad_id: int | None = None, ruta: Literal["A", "B", "C"] | None = None,
                 estado: Literal["PENDIENTE", "APROBADO", "ENVIADO", "DETENIDO"] | None = None,
                 responsable: str | None = None):
    with db.read() as s:
        return [StepOut.model_validate(p)
                for p in repo.list_steps(s, oportunidad_id, ruta, estado, responsable)]


@router.patch("/followups/{paso_id}/status", response_model=StepOut)
def actualizar_estado(paso_id: int, datos: StatusIn, db: DB):
    with db.write() as s:
        return StepOut.model_validate(cambiar_estado(s, paso_id, datos.estado, datos.actor))


@router.post("/followups/run-due", response_model=list[StepOut])
def simular_envios(db: DB, hasta: datetime | None = None):
    """Simula los envíos vencidos de A y C. `hasta` permite adelantar el reloj de la prueba."""
    with db.write() as s:
        return [StepOut.model_validate(p)
                for p in simular_vencidos(s, a_hora_lima(hasta) if hasta else now_lima())]


@router.get("/messages")
def mensajes_simulados(db: DB):
    with db.read() as s:
        return [{"id": m.id, "paso_id": m.paso_id, "lead": m.lead, "responsable": m.responsable,
                 "material": m.material, "creado_en": m.creado_en}
                for m in s.scalars(select(SimulatedMessage).order_by(SimulatedMessage.id))]
