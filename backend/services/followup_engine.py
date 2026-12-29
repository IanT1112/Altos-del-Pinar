from datetime import datetime, timedelta

from sqlalchemy.orm import Session

from backend.core import business_rules as br
from backend.core.errors import ConflictError, InvalidDataError
from backend.database import repositories as repo
from backend.database.models import FollowUpStep, Opportunity, SimulatedMessage


def construir_plan(ruta: str, inicio: datetime) -> list[dict]:
    """Plan de diez pasos. Función pura: el paso 1 coincide con el evento inicial."""
    cfg = br.RUTAS[ruta]
    plan = []
    for i, (dias, (etiqueta, objetivo)) in enumerate(zip(br.INTERVALOS_DIAS, cfg.pasos, strict=True)):
        tipo = br.TIPOS_CONTENIDO[i % len(br.TIPOS_CONTENIDO)]
        plan.append(dict(
            numero=i + 1, programado_para=inicio + timedelta(days=dias), ruta=ruta,
            material=f"{tipo.capitalize()}: {etiqueta}", tipo_contenido=tipo, etiqueta=etiqueta,
            objetivo=objetivo, tipo_accion=cfg.tipo_accion, estado=br.PENDIENTE,
        ))
    return plan


def generar_plan(session: Session, opp: Opportunity) -> bool:
    """Genera el plan del evento vigente. Devuelve False si ya existía."""
    if opp.estado == br.PAGADA:
        raise ConflictError("La oportunidad está pagada: no admite seguimientos")
    if any(p.evento_id == opp.evento_id for p in opp.pasos):
        return False
    for datos in construir_plan(opp.ruta, opp.fecha_evento):
        opp.pasos.append(FollowUpStep(evento_id=opp.evento_id, responsable=opp.responsable, **datos))
    session.flush()
    return True


def detener_pendientes(session: Session, opp: Opportunity, actor: str, motivo: str) -> int:
    pasos = [p for p in opp.pasos if p.estado in br.ESTADOS_ABIERTOS]
    for paso in pasos:
        repo.audit(session, "paso", paso.id, paso.estado, br.DETENIDO, actor, motivo)
        paso.estado = br.DETENIDO
    return len(pasos)


def cambiar_estado(session: Session, paso_id: int, nuevo: str, actor: str) -> FollowUpStep:
    paso = repo.get_or_404(session, FollowUpStep, paso_id)
    if paso.estado == nuevo:
        return paso  # repetir la misma orden no tiene efectos
    if paso.oportunidad.estado != br.ACTIVA:
        raise ConflictError("La oportunidad ya no está activa")
    if nuevo not in br.TRANSICIONES[paso.tipo_accion].get(paso.estado, set()):
        raise ConflictError(f"Transición no permitida: {paso.estado} → {nuevo} ({paso.tipo_accion})")
    if paso.tipo_accion == br.TAREA_MANUAL and actor != paso.responsable:
        raise InvalidDataError(f"Solo {paso.responsable} puede revisar y enviar este material")

    if nuevo == br.APROBADO:
        paso.aprobado_por = actor
    elif nuevo == br.PENDIENTE:
        paso.aprobado_por = None
    elif nuevo == br.ENVIADO:
        session.add(SimulatedMessage(paso_id=paso.id, lead=paso.oportunidad.lead,
                                     responsable=paso.responsable, material=paso.material))
    repo.audit(session, "paso", paso.id, paso.estado, nuevo, actor)
    paso.estado = nuevo
    session.flush()
    return paso


def simular_vencidos(session: Session, hasta: datetime) -> list[FollowUpStep]:
    """Simula los envíos automáticos (A y C) vencidos. Las tareas de B nunca se tocan."""
    vencidos = [p for p in repo.open_steps(session)
                if p.tipo_accion == br.ENVIO_SIMULADO and p.programado_para <= hasta]
    return [cambiar_estado(session, p.id, br.ENVIADO, "Sistema") for p in vencidos]
