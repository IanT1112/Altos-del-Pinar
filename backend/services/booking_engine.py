"""Agenda y reservas.

La exclusividad la garantiza UNIQUE(bookings.slot_id): se intenta insertar y la base
de datos decide quién ganó. No existe un paso previo de «consultar si está libre».
"""
import csv
from datetime import datetime
from pathlib import Path

from sqlalchemy import select
from sqlalchemy.orm import Session

from backend.core.errors import ConflictError, NotFoundError
from backend.database import repositories as repo
from backend.database.models import AgendaSlot, Booking, BookingRequest, BookingSnapshot
from backend.services.idempotency import insert_once

CONFIRMADA = "CONFIRMADA"
ALTERNATIVA = "ALTERNATIVA_OFRECIDA"
SIN_CUPO = "SIN_DISPONIBILIDAD"
RECIBIDA = "RECIBIDA"


def cargar_agenda(session: Session, ruta: Path) -> None:
    with open(ruta, encoding="utf-8-sig", newline="") as f:
        for fila in csv.DictReader(f):
            insert_once(session, AgendaSlot, ["closer", "inicio"], closer=fila["closer"],
                        inicio=datetime.fromisoformat(fila["fecha_hora"]))


def _reservar(session: Session, slot_id: int, solicitud_id: int) -> bool:
    return insert_once(session, Booking, ["slot_id"], slot_id=slot_id, solicitud_id=solicitud_id)


def _ofrecer(session: Session, sol: BookingRequest) -> None:
    """Ofrece el siguiente horario libre del mismo closer; si no hay, el primero libre.

    PROVISIONAL: la oferta no bloquea el horario; se reserva al aceptar.
    """
    pedido = sol.slot_solicitado
    libres = repo.free_slots(session, pedido.closer)
    sol.slot_alternativo = next((x for x in libres if x.inicio > pedido.inicio), None) or (
        libres[0] if libres else None)
    sol.estado = ALTERNATIVA if sol.slot_alternativo else SIN_CUPO


def solicitar(session: Session, comprador: str, closer: str, inicio: datetime) -> tuple[BookingRequest, bool]:
    """Devuelve (solicitud, repetida)."""
    slot = session.scalar(select(AgendaSlot).where(AgendaSlot.closer == closer, AgendaSlot.inicio == inicio))
    if slot is None:
        raise NotFoundError(f"{closer} no tiene agenda el {inicio:%d/%m/%Y %H:%M}")

    nueva = insert_once(session, BookingRequest, ["comprador", "slot_solicitado_id"],
                        comprador=comprador, slot_solicitado_id=slot.id, estado=RECIBIDA)
    sol = session.scalar(select(BookingRequest).where(
        BookingRequest.comprador == comprador, BookingRequest.slot_solicitado_id == slot.id))
    if not nueva:
        repo.audit(session, "reserva", sol.id, sol.estado, sol.estado, comprador,
                   "Solicitud repetida; se devuelve el resultado existente")
        return sol, True

    if _reservar(session, slot.id, sol.id):
        sol.estado = CONFIRMADA
        detalle = f"Reserva {slot.inicio:%H:%M}"
    else:
        _ofrecer(session, sol)
        detalle = (f"{slot.inicio:%H:%M} ocupado; se ofrece {sol.slot_alternativo.inicio:%H:%M}"
                   if sol.slot_alternativo else f"{slot.inicio:%H:%M} ocupado; sin alternativas")
    repo.audit(session, "reserva", sol.id, None, sol.estado, comprador, detalle)
    session.flush()
    session.refresh(sol)
    return sol, False


def aceptar_alternativa(session: Session, solicitud_id: int) -> BookingRequest:
    sol = repo.get_or_404(session, BookingRequest, solicitud_id)
    if sol.estado == CONFIRMADA and sol.slot_alternativo_id:
        return sol  # aceptar dos veces no cambia nada
    if sol.estado != ALTERNATIVA:
        raise ConflictError(f"La solicitud está {sol.estado}: no hay alternativa por aceptar")

    session.add(BookingSnapshot(solicitud_id=sol.id, momento="ANTES", contenido=estado_agenda(session)))
    slot = sol.slot_alternativo
    if _reservar(session, slot.id, sol.id):
        sol.estado = CONFIRMADA
        detalle = f"Acepta y se confirma {slot.inicio:%H:%M}"
    else:  # otro comprador la tomó entre la oferta y la aceptación
        _ofrecer(session, sol)
        detalle = f"{slot.inicio:%H:%M} ya fue tomado; nuevo estado {sol.estado}"
    repo.audit(session, "reserva", sol.id, ALTERNATIVA, sol.estado, sol.comprador, detalle)
    session.flush()
    session.refresh(sol)
    session.add(BookingSnapshot(solicitud_id=sol.id, momento="DESPUES", contenido=estado_agenda(session)))
    return sol


def ver_solicitud(sol: BookingRequest) -> dict:
    return {
        "id": sol.id, "comprador": sol.comprador, "closer": sol.slot_solicitado.closer,
        "horario_solicitado": sol.slot_solicitado.inicio.isoformat(),
        "alternativa": sol.slot_alternativo.inicio.isoformat() if sol.slot_alternativo else None,
        "horario_confirmado": sol.reserva.slot.inicio.isoformat() if sol.reserva else None,
        "estado": sol.estado,
    }


def estado_agenda(session: Session) -> dict:
    ocupados = {b.slot_id: b.solicitud.comprador for b in session.scalars(select(Booking))}
    slots = session.scalars(select(AgendaSlot).order_by(AgendaSlot.closer, AgendaSlot.inicio))
    return {
        "agenda": [{"closer": x.closer, "inicio": x.inicio.isoformat(),
                    "reservado_por": ocupados.get(x.id)} for x in slots],
        "solicitudes": [ver_solicitud(r) for r in repo.list_requests(session)],
    }
