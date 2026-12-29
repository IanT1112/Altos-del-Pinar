"""Agente alternativo al RAG: elige herramientas de solo lectura.

Sin LLM usa un planificador por reglas; con LLM, el modelo elige las herramientas.
Todas corren sobre Database.read() (PRAGMA query_only): no puede escribir aunque lo intente.
"""
import json
import logging
import re

from backend.core import business_rules as br
from backend.core.config import Settings
from backend.database import repositories as repo
from backend.database.database import Database
from backend.rag import generator, guardrails
from backend.rag.retriever import Retriever

log = logging.getLogger(__name__)
MAX_VUELTAS = 5

ACCION_PROHIBIDA = re.compile(
    r"\b(confirm|reserv|agend|modific|cambi|anul|cancel|elimin|borr|registr|marc|aprob|aprueb|confírm|acept|envi)"
    r"(?:a|as|ar|e|es|en|u[eé]s?|u[eé]n|ame|arme|alo|ala|arlo|arla)\b.*"
    r"\b(reservas?|pagos?|citas?|horarios?|pagad[ao]|seguimientos?|estados?|pasos?|\d{1,2}:\d{2})\b", re.I | re.S)
RECHAZO = ("No tengo autoridad para confirmar reservas, modificar pagos ni cambiar estados. "
           "Esa acción la realiza el responsable desde el sistema.")


class HerramientasLectura:
    """Herramientas del agente. Ninguna modifica datos."""

    def __init__(self, session, retriever: Retriever):
        self.s, self.retriever = session, retriever
        self.fuentes: dict[str, dict] = {}
        self.usadas: list[dict] = []

    def ejecutar(self, nombre: str, args: dict) -> object:
        if nombre not in ESQUEMAS:
            return {"error": f"Herramienta desconocida: {nombre}"}
        try:
            args = {k: v for k, v in args.items() if k in ESQUEMAS[nombre][1] and v is not None}
            resultado = getattr(self, nombre)(**args)
        except Exception as e:
            log.exception("Falló la herramienta %s", nombre)
            resultado = {"error": f"No se pudo ejecutar: {type(e).__name__}"}
        self.usadas.append({"nombre": nombre, "argumentos": args, "resultado": resultado})
        return resultado

    def _buscar(self, *args, **kw):
        encontrados = self.retriever.buscar(*args, **kw)
        self.fuentes.update({f["id"]: f for f in encontrados})
        return encontrados

    def consultar_proyecto(self, pregunta: str, ruta: str | None = None):
        return [{"fuente": f["id"], "texto": f["texto"]} for f in self._buscar(pregunta, ruta)]

    def consultar_oportunidades(self, estado: str | None = None):
        return [{"id": o.id, "lead": o.lead, "ruta": o.ruta, "estado": o.estado, "responsable": o.responsable}
                for o in repo.list_opportunities(self.s, estado)]

    def consultar_seguimiento(self, oportunidad_id: int | None = None):
        # Por oportunidad: solo la próxima acción de cada una.
        proximos: dict[int, dict] = {}
        for p in repo.open_steps(self.s, oportunidad_id):
            proximos.setdefault(p.oportunidad_id, {
                "oportunidad_id": p.oportunidad_id, "lead": p.oportunidad.lead, "paso": p.numero,
                "fecha": p.programado_para.isoformat(), "responsable": p.responsable, "estado": p.estado,
                "material": p.material, "objetivo": p.objetivo, "tipo_accion": p.tipo_accion})
        return list(proximos.values())

    def recomendar_material(self, ruta: str | None = None):
        consulta = f"Qué material se recomienda para la ruta {ruta or ''}"
        return [{"fuente": f["id"], "texto": f["texto"]} for f in self._buscar(consulta, ruta, "materiales", k=1)]

    def proponer_mensaje(self, oportunidad_id: int):
        pasos = self.consultar_seguimiento(oportunidad_id)
        if not pasos:
            return {"error": "La oportunidad no tiene seguimientos activos: no corresponde escribirle"}
        p = pasos[0]
        cierre = {"A": "¿Qué horario te acomoda para la llamada?",
                  "B": "¿Te gustaría que reprogramemos el Zoom?",
                  "C": "¿Qué duda te falta resolver?"}[repo.list_steps(self.s, oportunidad_id)[-1].ruta]
        return {"borrador": f"Hola, te escribo de Altos del Pinar. Te comparto este material: "
                            f"{p['material'].lower()}. {cierre}",
                "objetivo": p["objetivo"], "requiere_aprobacion_de": p["responsable"]}


_RUTA = {"type": "string", "enum": ["A", "B", "C"]}
_OPP = {"type": "integer", "description": "ID de la oportunidad"}
# nombre: (descripción, propiedades, obligatorias)
ESQUEMAS = {
    "consultar_proyecto": ("Busca en los documentos del proyecto",
                           {"pregunta": {"type": "string"}, "ruta": _RUTA}, ["pregunta"]),
    "consultar_oportunidades": ("Lista oportunidades",
                                {"estado": {"type": "string", "enum": [br.ACTIVA, br.PAGADA]}}, []),
    "consultar_seguimiento": ("Próxima acción de cada oportunidad activa", {"oportunidad_id": _OPP}, []),
    "recomendar_material": ("Material recomendado por ruta", {"ruta": _RUTA}, []),
    "proponer_mensaje": ("Borrador de mensaje; no lo envía", {"oportunidad_id": _OPP}, ["oportunidad_id"]),
}


class RecommendationAgent:
    modo = "agente"

    def __init__(self, cfg: Settings, db: Database, retriever: Retriever, cliente=None):
        self.cfg, self.db, self.retriever, self.cliente = cfg, db, retriever, cliente

    def responder(self, pregunta: str, ruta: str | None = None, oportunidad_id: int | None = None, **_) -> dict:
        if ACCION_PROHIBIDA.search(pregunta):
            return self._salida(RECHAZO, False, "reglas")
        with self.db.read() as s:
            h = HerramientasLectura(s, self.retriever)
            if guardrails.temas_sensibles(pregunta):
                h.ejecutar("consultar_proyecto", {"pregunta": pregunta, "ruta": ruta})
                faltan = guardrails.sin_respaldo(pregunta, list(h.fuentes.values()))
                if faltan:
                    return self._salida(guardrails.mensaje_sin_respaldo(faltan), False, "reglas", h, faltan)
            if self.cliente:
                try:
                    texto = self._con_llm(h, pregunta, ruta, oportunidad_id)
                    datos = json.dumps(h.usadas, ensure_ascii=False, default=str) + pregunta
                    if texto and h.usadas and not guardrails.cifras_inventadas(texto, datos):
                        return self._salida(texto, True, "llm", h)
                except Exception:
                    log.exception("Falló el LLM; se usa el planificador por reglas")
                h.usadas.clear()
                h.fuentes.clear()
            return self._con_reglas(h, pregunta, ruta, oportunidad_id)

    def _con_reglas(self, h, pregunta, ruta, oportunidad_id) -> dict:
        p = pregunta.lower()
        if re.search(r"\bmensaje|\bescrib|\bredact", p) and oportunidad_id:
            h.ejecutar("proponer_mensaje", {"oportunidad_id": oportunidad_id})
        if re.search(r"\bmaterial|\bvideo|\bfoto|\baudio", p):
            h.ejecutar("recomendar_material", {"ruta": ruta})
        if re.search(r"\bseguimiento|\bpr[oó]xim|\bpendiente|\btarea|\bpaso|\bsiguiente", p):
            h.ejecutar("consultar_seguimiento", {"oportunidad_id": oportunidad_id})
        if re.search(r"\boportunidad|\bleads?\b|\bpagad|\bactiv", p):
            estado = br.PAGADA if "pagad" in p else br.ACTIVA if "activ" in p else None
            h.ejecutar("consultar_oportunidades", {"estado": estado})
        if not h.usadas:
            h.ejecutar("consultar_proyecto", {"pregunta": pregunta, "ruta": ruta})

        partes, util = [], False
        for u in h.usadas:
            r = u["resultado"]
            fallo = not r or (isinstance(r, dict) and "error" in r)
            util = util or not fallo
            filas = r if isinstance(r, list) else [r]
            texto = "\n".join("- " + (f["texto"] if "texto" in f else
                              "; ".join(f"{k}: {v}" for k, v in f.items())) for f in filas)
            partes.append(f"{u['nombre']}:\n{texto or '- Sin resultados'}")
        return self._salida("\n\n".join(partes), util, "reglas", h)

    def _con_llm(self, h, pregunta, ruta, oportunidad_id) -> str:
        tools = [{"type": "function", "function": {
            "name": n, "description": d,
            "parameters": {"type": "object", "properties": props, "required": req}}}
            for n, (d, props, req) in ESQUEMAS.items()]
        mensajes = [
            {"role": "system", "content": generator.REGLAS + " Obtén el contexto con las herramientas. "
             "Son de solo lectura: no puedes reservar, cobrar ni cambiar estados; nunca digas que lo hiciste."},
            {"role": "user", "content": f"{pregunta}\n(ruta: {ruta}, oportunidad_id: {oportunidad_id})"}]
        for _ in range(MAX_VUELTAS):
            m = self.cliente.chat.completions.create(
                model=self.cfg.openai_model, temperature=0, messages=mensajes, tools=tools).choices[0].message
            if not m.tool_calls:
                return (m.content or "").strip()
            mensajes.append(m.model_dump(exclude_none=True))
            for c in m.tool_calls:
                r = h.ejecutar(c.function.name, json.loads(c.function.arguments or "{}"))
                mensajes.append({"role": "tool", "tool_call_id": c.id,
                                 "content": json.dumps(r, ensure_ascii=False, default=str)})
        return ""

    def _salida(self, respuesta, suficiente, generacion, h=None, faltan=()):
        return {"modo": self.modo, "generacion": generacion, "respuesta": respuesta, "suficiente": suficiente,
                "requiere_validacion": list(faltan), "fuentes": list(h.fuentes.values()) if h else [],
                "herramientas": h.usadas if h else []}
