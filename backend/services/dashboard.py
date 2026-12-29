from sqlalchemy.orm import Session

from backend.core import business_rules as br
from backend.database import repositories as repo
from backend.database.models import FollowUpStep, Opportunity, ProcessingLog, SimulatedMessage
from backend.services.booking_engine import estado_agenda


def _paso(p: FollowUpStep) -> dict:
    return {"id": p.id, "lead": p.oportunidad.lead, "numero": p.numero, "fecha": p.programado_para,
            "material": p.material, "objetivo": p.objetivo, "estado": p.estado, "tipo_accion": p.tipo_accion}


def resumen(s: Session) -> dict:
    abiertos = repo.open_steps(s)  # ya vienen por fecha: el primero de cada grupo es el próximo
    por_responsable: dict[str, dict] = {}
    por_oportunidad: dict[int, dict] = {}
    for p in abiertos:
        por_responsable.setdefault(p.responsable, _paso(p))
        por_oportunidad.setdefault(p.oportunidad_id, _paso(p))

    oportunidades = []
    for o in repo.list_opportunities(s):
        conteo: dict[str, int] = {}
        for p in o.pasos:
            conteo[p.estado] = conteo.get(p.estado, 0) + 1
        oportunidades.append({"id": o.id, "lead": o.lead, "ruta": o.ruta, "estado": o.estado,
                              "responsable": o.responsable, "pasos": conteo,
                              "proximo": por_oportunidad.get(o.id)})
    agenda = estado_agenda(s)
    return {
        "indicadores": {
            "oportunidades_activas": repo.count(s, Opportunity, Opportunity.estado == br.ACTIVA),
            "oportunidades_pagadas": repo.count(s, Opportunity, Opportunity.estado == br.PAGADA),
            "acciones_pendientes": len(abiertos),
            "envios_simulados": repo.count(s, SimulatedMessage),
            "duplicados_descartados": repo.count(s, ProcessingLog, ProcessingLog.resultado == "DUPLICADO"),
        },
        "proxima_tarea_por_responsable": por_responsable,
        "oportunidades": oportunidades,
        "agenda": agenda["agenda"], "solicitudes": agenda["solicitudes"],
    }
