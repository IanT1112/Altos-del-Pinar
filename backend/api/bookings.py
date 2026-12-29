from fastapi import APIRouter, Response
from sqlalchemy import select

from backend.api.deps import DB, Cfg
from backend.core.errors import ConflictError
from backend.database import repositories as repo
from backend.database.models import AuditLog, BookingSnapshot
from backend.schemas.api import BookingIn
from backend.services import booking_engine as be
from backend.services.demo import ejecutar_reto, reiniciar

router = APIRouter(prefix="/api", tags=["Reservas"])


@router.get("/availability")
def disponibilidad(db: DB, closer: str | None = None):
    with db.read() as s:
        return [{"closer": x.closer, "inicio": x.inicio} for x in repo.free_slots(s, closer)]


@router.get("/bookings")
def reservas(db: DB):
    with db.read() as s:
        return be.estado_agenda(s)


@router.post("/bookings", status_code=201)
def crear_reserva(datos: BookingIn, db: DB, response: Response):
    """201 si la solicitud es nueva; 200 si es una repetición. Revisa `estado` para el resultado."""
    with db.write() as s:
        sol, repetida = be.solicitar(s, datos.comprador, datos.closer, datos.fecha_hora)
        r = be.ver_solicitud(sol)
    if repetida:
        response.status_code = 200
    return {**r, "repetida": repetida}


@router.post("/bookings/{solicitud_id}/accept")
def aceptar(solicitud_id: int, db: DB):
    with db.write() as s:
        return be.ver_solicitud(be.aceptar_alternativa(s, solicitud_id))


@router.get("/bookings/history")
def historial_reservas(db: DB):
    with db.read() as s:
        return {
            "cambios": [{"solicitud_id": a.entidad_id, "anterior": a.estado_anterior, "nuevo": a.estado_nuevo,
                         "actor": a.actor, "detalle": a.detalle, "creado_en": a.creado_en}
                        for a in s.scalars(select(AuditLog).where(AuditLog.entidad == "reserva")
                                           .order_by(AuditLog.id))],
            "capturas": [{"solicitud_id": c.solicitud_id, "momento": c.momento, "contenido": c.contenido,
                          "creado_en": c.creado_en}
                         for c in s.scalars(select(BookingSnapshot).order_by(BookingSnapshot.id))],
        }


def _solo_demo(cfg):
    if not cfg.demo_mode:
        raise ConflictError("El modo demostración está desactivado")


@router.post("/demo/bookings", tags=["Demostración"])
def demo_reservas(db: DB, cfg: Cfg):
    _solo_demo(cfg)
    return ejecutar_reto(db)


@router.post("/demo/reset", tags=["Demostración"])
def demo_reset(db: DB, cfg: Cfg):
    """Borra todos los datos y recarga la agenda inicial."""
    _solo_demo(cfg)
    reiniciar(db, cfg)
    return {"reiniciado": True}
