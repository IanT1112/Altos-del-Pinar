from typing import Literal

from fastapi import APIRouter, UploadFile
from sqlalchemy import select

from backend.api.deps import DB, Cfg
from backend.core.business_rules import PAGO_INICIAL
from backend.core.errors import InvalidDataError
from backend.database import repositories as repo
from backend.database.models import Opportunity, ProcessingLog
from backend.schemas.api import OpportunityDetail, OpportunityOut
from backend.schemas.events import EventIn, PaymentIn
from backend.services.event_processor import importar_csv, procesar_evento
from backend.services.followup_engine import generar_plan

router = APIRouter(prefix="/api", tags=["Eventos y oportunidades"])
MAX_CSV = 2_000_000


@router.post("/events/import")
def importar(db: DB, cfg: Cfg, archivo: UploadFile | None = None):
    """Importa el CSV enviado; sin archivo usa data/events.csv."""
    contenido = archivo.file.read(MAX_CSV + 1) if archivo else cfg.events_csv.read_bytes()
    if len(contenido) > MAX_CSV:
        raise InvalidDataError("El CSV supera 2 MB")
    return importar_csv(db, contenido)


@router.post("/events")
def registrar_evento(ev: EventIn, db: DB):
    return procesar_evento(db, ev)


@router.get("/events/history")
def historial_eventos(db: DB):
    with db.read() as s:
        return [{"id": x.id, "evento_id": x.evento_id, "resultado": x.resultado, "detalle": x.detalle,
                 "datos": x.datos, "creado_en": x.creado_en}
                for x in s.scalars(select(ProcessingLog).order_by(ProcessingLog.id.desc()).limit(500))]


@router.get("/opportunities", response_model=list[OpportunityOut])
def oportunidades(db: DB, estado: Literal["ACTIVA", "PAGADA"] | None = None,
                  ruta: Literal["A", "B", "C"] | None = None):
    with db.read() as s:
        return [OpportunityOut.model_validate(o) for o in repo.list_opportunities(s, estado, ruta)]


@router.get("/opportunities/{oportunidad_id}", response_model=OpportunityDetail)
def oportunidad(oportunidad_id: int, db: DB):
    with db.read() as s:
        return OpportunityDetail.model_validate(repo.get_or_404(s, Opportunity, oportunidad_id))


@router.post("/opportunities/{oportunidad_id}/followups", response_model=OpportunityDetail)
def generar_seguimientos(oportunidad_id: int, db: DB):
    """Genera los diez pasos. Si el plan ya existe, lo devuelve sin duplicarlo."""
    with db.write() as s:
        opp = repo.get_or_404(s, Opportunity, oportunidad_id)
        generar_plan(s, opp)
        return OpportunityDetail.model_validate(opp)


@router.post("/payments")
def registrar_pago(pago: PaymentIn, db: DB):
    return procesar_evento(db, EventIn(ruta_o_evento=PAGO_INICIAL, **pago.model_dump()))
