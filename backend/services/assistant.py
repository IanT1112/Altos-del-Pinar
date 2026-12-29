"""Selector RAG / agente. Ambos cumplen el mismo contrato: responder(pregunta, ...)."""
from backend.agents.recommendation_agent import RecommendationAgent
from backend.core.config import Settings
from backend.database import repositories as repo
from backend.database.database import Database
from backend.database.models import AssistantQuery, Opportunity
from backend.rag.generator import crear_cliente
from backend.rag.recommender import RagRecommender
from backend.rag.retriever import Retriever


class Assistant:
    def __init__(self, cfg: Settings, db: Database, retriever: Retriever | None = None):
        self.cfg, self.db = cfg, db
        self.retriever = retriever or Retriever(cfg)
        cliente = crear_cliente(cfg)
        self.modos = {
            "rag": RagRecommender(cfg, self.retriever, cliente),
            "agente": RecommendationAgent(cfg, db, self.retriever, cliente),
        }

    def responder(self, pregunta, ruta=None, tema=None, oportunidad_id=None, modo=None) -> dict:
        if oportunidad_id is not None:
            with self.db.read() as s:
                ruta = ruta or repo.get_or_404(s, Opportunity, oportunidad_id).ruta
        r = self.modos[modo or self.cfg.assistant_mode].responder(
            pregunta=pregunta, ruta=ruta, tema=tema, oportunidad_id=oportunidad_id)
        with self.db.write() as s:
            s.add(AssistantQuery(modo=r["modo"], pregunta=pregunta, respuesta=r["respuesta"],
                                 suficiente=r["suficiente"], fuentes=[f["id"] for f in r["fuentes"]]))
        return r
