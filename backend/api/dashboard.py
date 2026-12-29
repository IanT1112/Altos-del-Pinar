from fastapi import APIRouter, Query
from sqlalchemy import select

from backend.api.deps import DB
from backend.database.models import AuditLog
from backend.services.dashboard import resumen

router = APIRouter(prefix="/api", tags=["Dashboard e historial"])


@router.get("/dashboard")
def dashboard(db: DB):
    with db.read() as s:
        return resumen(s)


@router.get("/history")
def historial(db: DB, entidad: str | None = None, entidad_id: int | None = None,
              limite: int = Query(200, ge=1, le=1000)):
    """Cambios de estado de oportunidades, pasos y reservas (más recientes primero)."""
    q = select(AuditLog).order_by(AuditLog.id.desc()).limit(limite)
    if entidad:
        q = q.where(AuditLog.entidad == entidad)
    if entidad_id is not None:
        q = q.where(AuditLog.entidad_id == entidad_id)
    with db.read() as s:
        return [{"entidad": a.entidad, "entidad_id": a.entidad_id, "anterior": a.estado_anterior,
                 "nuevo": a.estado_nuevo, "actor": a.actor, "detalle": a.detalle, "creado_en": a.creado_en}
                for a in s.scalars(q)]
