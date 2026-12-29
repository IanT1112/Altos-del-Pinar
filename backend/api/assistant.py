from fastapi import APIRouter
from sqlalchemy import select

from backend.api.deps import DB, Asistente
from backend.database.models import AssistantQuery
from backend.schemas.api import AssistantIn, QueryIn

router = APIRouter(prefix="/api", tags=["RAG y agente"])


@router.post("/rag/ingest")
def ingestar(asistente: Asistente):
    return asistente.retriever.ingestar()


@router.post("/rag/query")
def consultar_rag(q: QueryIn, asistente: Asistente):
    return asistente.responder(**q.model_dump(), modo="rag")


@router.post("/agent/query")
def consultar_agente(q: QueryIn, asistente: Asistente):
    return asistente.responder(**q.model_dump(), modo="agente")


@router.post("/assistant")
def consultar(q: AssistantIn, asistente: Asistente):
    """Usa el modo indicado o, si se omite, PINAR_ASSISTANT_MODE."""
    return asistente.responder(**q.model_dump())


@router.get("/assistant/history")
def historial_consultas(db: DB):
    with db.read() as s:
        return [{"id": q.id, "modo": q.modo, "pregunta": q.pregunta, "suficiente": q.suficiente,
                 "fuentes": q.fuentes, "creado_en": q.creado_en}
                for q in s.scalars(select(AssistantQuery).order_by(AssistantQuery.id.desc()).limit(200))]
