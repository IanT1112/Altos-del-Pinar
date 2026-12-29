import logging

from backend.core.config import Settings
from backend.rag import generator, guardrails
from backend.rag.retriever import Retriever

log = logging.getLogger(__name__)
SIN_INFO = "No hay información suficiente en los documentos para responder. Consulta al equipo comercial."


class RagRecommender:
    """Recuperar → comprobar respaldo → construir contexto → redactar (opcional)."""

    modo = "rag"

    def __init__(self, cfg: Settings, retriever: Retriever, cliente=None):
        self.cfg, self.retriever, self.cliente = cfg, retriever, cliente

    def _guia(self, pregunta: str, tema: str, ruta: str | None) -> dict | None:
        """Mejor fragmento de un tema concreto, para material y objetivo."""
        consulta = f"{pregunta} ruta {ruta}" if ruta else pregunta
        return next(iter(self.retriever.buscar(consulta, ruta, tema, k=1)), None)

    def responder(self, pregunta: str, ruta: str | None = None, tema: str | None = None, **_) -> dict:
        fragmentos = self.retriever.buscar(pregunta, ruta, tema)
        faltantes = guardrails.sin_respaldo(pregunta, fragmentos)
        generacion = "recuperacion"

        if faltantes:
            respuesta = guardrails.mensaje_sin_respaldo(faltantes)
        elif not fragmentos:
            respuesta = SIN_INFO
        else:
            contexto = generator.construir_contexto(fragmentos)
            respuesta = "Fragmentos relevantes:\n\n" + contexto
            if self.cliente:
                try:
                    texto = generator.redactar(self.cliente, self.cfg.openai_model, pregunta, contexto)
                    if texto and not guardrails.cifras_inventadas(texto, contexto):
                        respuesta, generacion = texto, "llm"
                    else:
                        generacion = "recuperacion (respuesta del LLM descartada: cifras sin respaldo)"
                except Exception:
                    log.exception("Falló el LLM; se devuelven los fragmentos")
                    generacion = "recuperacion (LLM no disponible)"

        material = self._guia("Qué material se recomienda", "materiales", ruta)
        objetivo = self._guia("Objetivo del siguiente contacto", "seguimiento", ruta)
        fuentes = {f["id"]: f for f in [*fragmentos, material, objetivo] if f}
        return {
            "modo": self.modo, "generacion": generacion, "respuesta": respuesta,
            "suficiente": bool(fragmentos) and not faltantes,
            "recomendacion": {
                "material": material and material["texto"],
                "objetivo": objetivo and objetivo["texto"],
                "informacion_para_el_lead": [f["texto"] for f in fragmentos] if not faltantes else [],
            },
            "requiere_validacion": faltantes, "fuentes": list(fuentes.values()),
            "embedding": self.retriever.embedding_backend, "herramientas": [],
        }
