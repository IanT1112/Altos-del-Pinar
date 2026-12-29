import csv
import io

from pydantic import ValidationError
from sqlalchemy import select

from backend.core import business_rules as br
from backend.core.errors import InvalidDataError
from backend.database import repositories as repo
from backend.database.database import Database
from backend.database.models import Event, Opportunity, ProcessingLog
from backend.schemas.events import EventIn
from backend.services.followup_engine import detener_pendientes, generar_plan
from backend.services.idempotency import insert_once

COLUMNAS = {"evento_id", "lead", "ruta_o_evento", "responsable", "fecha_hora"}


def _log(session, evento_id, resultado, detalle, datos) -> dict:
    session.add(ProcessingLog(evento_id=evento_id, resultado=resultado, detalle=detalle, datos=datos))
    return {"evento_id": evento_id, "resultado": resultado, "detalle": detalle}


def procesar_evento(db: Database, ev: EventIn) -> dict:
    """Procesa un evento en una sola transacción: o se aplica completo o no se aplica."""
    datos = ev.model_dump(mode="json")
    with db.write() as s:
        if not insert_once(s, Event, ["evento_id"], **ev.model_dump()):
            previo = s.scalar(select(Event).where(Event.evento_id == ev.evento_id))
            if all(getattr(previo, k) == v for k, v in ev.model_dump().items()):
                return _log(s, ev.evento_id, "DUPLICADO", "Ya procesado; sin efectos", datos)
            return _log(s, ev.evento_id, "CONFLICTO",
                        "evento_id ya usado con datos distintos; requiere revisión", datos)
        resultado, detalle = _aplicar(s, ev)
        return _log(s, ev.evento_id, resultado, detalle, datos)


def _aplicar(s, ev: EventIn) -> tuple[str, str]:
    opp = repo.opportunity_by_lead(s, ev.lead)
    es_pago = ev.ruta_o_evento == br.PAGO_INICIAL

    if opp and opp.estado == br.PAGADA:
        return "IGNORADO", "La oportunidad ya está pagada"

    if es_pago:
        if opp is None:
            opp = Opportunity(lead=ev.lead, ruta=None, responsable=ev.responsable, estado=br.PAGADA,
                              evento_id=ev.evento_id, fecha_evento=ev.fecha_hora, pagada_en=ev.fecha_hora)
            s.add(opp)
            s.flush()
            repo.audit(s, "oportunidad", opp.id, None, br.PAGADA, ev.responsable, ev.evento_id)
            return "PROCESADO", "Oportunidad pagada, sin seguimientos"
        n = detener_pendientes(s, opp, ev.responsable, f"Pago {ev.evento_id}")
        repo.audit(s, "oportunidad", opp.id, opp.estado, br.PAGADA, ev.responsable, ev.evento_id)
        opp.estado, opp.pagada_en = br.PAGADA, ev.fecha_hora
        return "PROCESADO", f"Oportunidad pagada; {n} pasos detenidos"

    if opp is None:
        opp = Opportunity(lead=ev.lead, ruta=ev.ruta_o_evento, responsable=ev.responsable,
                          estado=br.ACTIVA, evento_id=ev.evento_id, fecha_evento=ev.fecha_hora)
        s.add(opp)
        s.flush()
        repo.audit(s, "oportunidad", opp.id, None, br.ACTIVA, ev.responsable, f"Ruta {opp.ruta}")
        generar_plan(s, opp)
        return "PROCESADO", f"Oportunidad creada en ruta {opp.ruta} con 10 pasos"

    # El lead avanzó de etapa (p. ej. A → B). PROVISIONAL: el plan nuevo reemplaza al anterior.
    if ev.fecha_hora < opp.fecha_evento:
        return "IGNORADO", "Evento anterior a la etapa vigente"
    n = detener_pendientes(s, opp, ev.responsable, f"Cambio de ruta por {ev.evento_id}")
    repo.audit(s, "oportunidad", opp.id, opp.estado, br.ACTIVA, ev.responsable,
               f"Ruta {opp.ruta} → {ev.ruta_o_evento}")
    opp.ruta, opp.responsable = ev.ruta_o_evento, ev.responsable
    opp.evento_id, opp.fecha_evento = ev.evento_id, ev.fecha_hora
    generar_plan(s, opp)
    return "PROCESADO", f"Cambio a ruta {opp.ruta}; {n} pasos anteriores detenidos"


def importar_csv(db: Database, contenido: bytes) -> dict:
    try:
        lector = csv.DictReader(io.StringIO(contenido.decode("utf-8-sig")))
    except UnicodeDecodeError as e:
        raise InvalidDataError("El CSV debe estar en UTF-8") from e
    faltan = COLUMNAS - set(lector.fieldnames or [])
    if faltan:
        raise InvalidDataError(f"Faltan columnas: {', '.join(sorted(faltan))}")

    filas = []
    for fila in lector:
        datos = {k: (fila[k] or "").strip() for k in COLUMNAS}
        try:
            resultado = procesar_evento(db, EventIn(**datos))
        except ValidationError as e:
            motivo = "; ".join(err["msg"] for err in e.errors())
            with db.write() as s:
                resultado = _log(s, datos["evento_id"] or None, "RECHAZADO", motivo, datos)
        filas.append({"linea": lector.line_num, **resultado})

    resumen: dict[str, int] = {}
    for f in filas:
        resumen[f["resultado"]] = resumen.get(f["resultado"], 0) + 1
    return {"total": len(filas), "resumen": resumen, "filas": filas}
