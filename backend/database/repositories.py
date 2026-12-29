"""Consultas reutilizables. No contienen decisiones de negocio."""
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from backend.core.business_rules import ACTIVA, ESTADOS_ABIERTOS
from backend.core.errors import NotFoundError
from backend.database.models import (
    AgendaSlot, AuditLog, Booking, BookingRequest, FollowUpStep, Opportunity,
)


def get_or_404(session: Session, model, pk: int):
    obj = session.get(model, pk)
    if obj is None:
        raise NotFoundError(f"{model.__name__} {pk} no existe")
    return obj


def audit(session, entidad, entidad_id, anterior, nuevo, actor, detalle=""):
    session.add(AuditLog(entidad=entidad, entidad_id=entidad_id, estado_anterior=anterior,
                         estado_nuevo=nuevo, actor=actor, detalle=detalle))


def opportunity_by_lead(session, lead) -> Opportunity | None:
    return session.scalar(select(Opportunity).where(Opportunity.lead == lead))


def list_opportunities(session, estado=None, ruta=None):
    q = select(Opportunity).order_by(Opportunity.id)
    if estado:
        q = q.where(Opportunity.estado == estado)
    if ruta:
        q = q.where(Opportunity.ruta == ruta)
    return list(session.scalars(q))


def list_steps(session, oportunidad_id=None, ruta=None, estado=None, responsable=None):
    q = select(FollowUpStep).order_by(FollowUpStep.programado_para, FollowUpStep.id)
    for col, val in ((FollowUpStep.oportunidad_id, oportunidad_id), (FollowUpStep.ruta, ruta),
                     (FollowUpStep.estado, estado), (FollowUpStep.responsable, responsable)):
        if val is not None:
            q = q.where(col == val)
    return list(session.scalars(q))


def open_steps(session, oportunidad_id=None):
    """Pasos pendientes o aprobados de oportunidades activas, en orden cronológico."""
    q = (select(FollowUpStep).join(Opportunity)
         .where(Opportunity.estado == ACTIVA, FollowUpStep.estado.in_(ESTADOS_ABIERTOS))
         .order_by(FollowUpStep.programado_para, FollowUpStep.id))
    if oportunidad_id is not None:
        q = q.where(FollowUpStep.oportunidad_id == oportunidad_id)
    return list(session.scalars(q))


def free_slots(session, closer=None):
    q = (select(AgendaSlot).outerjoin(Booking, Booking.slot_id == AgendaSlot.id)
         .where(Booking.id.is_(None)).order_by(AgendaSlot.inicio))
    if closer:
        q = q.where(AgendaSlot.closer == closer)
    return list(session.scalars(q))


def list_requests(session):
    return list(session.scalars(select(BookingRequest).order_by(BookingRequest.id)))


def count(session, model, *where) -> int:
    return session.scalar(select(func.count()).select_from(model).where(*where))
