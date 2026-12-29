import threading

import chromadb
from chromadb.config import Settings as ChromaSettings

from backend.core.config import Settings
from backend.rag.embeddings import create_embedder
from backend.rag.ingestion import cargar_documentos


class Retriever:
    """Recupera fragmentos de ChromaDB. No redacta respuestas."""

    def __init__(self, cfg: Settings):
        self.cfg = cfg
        self._lock = threading.RLock()
        self._embedder = None
        self._col = None
        self._sincronizado = False

    def _abrir(self):
        with self._lock:  # carga diferida: la API arranca sin esperar al modelo
            if self._col is None:
                embedder = create_embedder(self.cfg)
                cliente = chromadb.PersistentClient(
                    path=str(self.cfg.chroma_path), settings=ChromaSettings(anonymized_telemetry=False))
                # Una colección por backend: los vectores de distintos modelos no son comparables.
                self._col = cliente.get_or_create_collection(
                    f"pinar-{embedder.name}", metadata={"hnsw:space": "cosine"}, embedding_function=None)
                self._embedder = embedder
        return self._embedder, self._col

    @property
    def embedding_backend(self) -> str:
        return self._abrir()[0].name

    def ingestar(self) -> dict:
        """Sincroniza la colección con la carpeta. Repetirla no duplica fragmentos."""
        embedder, col = self._abrir()
        chunks = cargar_documentos(self.cfg.documents_dir)
        with self._lock:
            sobrantes = set(col.get(include=[])["ids"]) - {c.id for c in chunks}
            if sobrantes:
                col.delete(ids=list(sobrantes))
            if chunks:
                col.upsert(
                    ids=[c.id for c in chunks], documents=[c.texto for c in chunks],
                    metadatas=[c.metadata for c in chunks],
                    embeddings=embedder.encode([f"{c.metadata['seccion']}. {c.texto}" for c in chunks]))
        self._sincronizado = True
        return {"documentos": len({c.metadata["documento"] for c in chunks}), "fragmentos": len(chunks),
                "eliminados": len(sobrantes), "embedding": embedder.name}

    def buscar(self, pregunta: str, ruta: str | None = None, tema: str | None = None,
               k: int | None = None) -> list[dict]:
        """Top-K semántico; solo devuelve fragmentos sobre el umbral de similitud."""
        embedder, col = self._abrir()
        if not self._sincronizado:  # primera consulta tras arrancar: evita documentos desactualizados
            self.ingestar()
        filtros = ([{f"ruta_{ruta}": True}] if ruta else []) + ([{"tema": tema}] if tema else [])
        where = {"$and": filtros} if len(filtros) > 1 else (filtros[0] if filtros else None)
        r = col.query(query_embeddings=embedder.encode([pregunta]), n_results=k or self.cfg.top_k,
                      where=where, include=["documents", "metadatas", "distances"])
        return [
            {"id": id_, "texto": texto, "puntaje": round(1 - dist, 3),
             **{c: meta[c] for c in ("documento", "titulo", "seccion", "tema", "respalda")}}
            for id_, texto, meta, dist in zip(r["ids"][0], r["documents"][0], r["metadatas"][0],
                                              r["distances"][0])
            if 1 - dist >= embedder.min_score
        ]
