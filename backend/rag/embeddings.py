"""Embeddings multilingües con respaldo léxico local.

El respaldo («hashing») solo compara palabras, no significado. Se usa si el modelo no
está disponible (p. ej. sin internet la primera vez) y siempre se informa en la respuesta.
"""
import hashlib
import logging
import math
import re
import unicodedata
from typing import Protocol

from backend.core.config import Settings

log = logging.getLogger(__name__)


class Embedder(Protocol):
    name: str
    min_score: float  # similitud mínima para considerar relevante un fragmento

    def encode(self, textos: list[str]) -> list[list[float]]: ...


class SentenceTransformerEmbedder:
    name = "sentence-transformers"
    min_score = 0.35

    def __init__(self, modelo: str):
        from sentence_transformers import SentenceTransformer
        try:  # si ya está descargado, no depende de la red
            self._model = SentenceTransformer(modelo, local_files_only=True)
        except Exception:
            self._model = SentenceTransformer(modelo)

    def encode(self, textos):
        return self._model.encode(textos, normalize_embeddings=True).tolist()


STOPWORDS = set("a al como con cual cuando de del donde el ella en es esta este la las le lo los me mi "
                "no o para pero por que qué se si sin su sus un una y ya hay son ser debe".split())


class HashingEmbedder:
    name = "hashing"
    min_score = 0.12
    dim = 4096

    def encode(self, textos):
        return [self._uno(t) for t in textos]

    def _uno(self, texto):
        texto = unicodedata.normalize("NFKD", texto.lower()).encode("ascii", "ignore").decode()
        v = [0.0] * self.dim
        for palabra in re.findall(r"[a-z0-9]+", texto):
            if palabra in STOPWORDS:
                continue
            h = int(hashlib.md5(palabra[:6].encode()).hexdigest(), 16)  # prefijo ≈ raíz
            v[h % self.dim] += 1.0
        norma = math.sqrt(sum(x * x for x in v))
        if not norma:
            v[0], norma = 1.0, 1.0
        return [x / norma for x in v]


def create_embedder(cfg: Settings) -> Embedder:
    if cfg.embedding_backend == "hashing":
        return HashingEmbedder()
    try:
        return SentenceTransformerEmbedder(cfg.embedding_model)
    except Exception:
        if cfg.embedding_backend == "sentence-transformers":
            raise
        log.warning("Modelo de embeddings no disponible; se usa respaldo léxico", exc_info=True)
        return HashingEmbedder()
