"""Reglas compartidas por RAG y agente. Se aplican en código, no solo en el prompt."""
import re

from backend.core.business_rules import TEMAS_SENSIBLES


def temas_sensibles(texto: str) -> list[str]:
    return [t for t, patron in TEMAS_SENSIBLES.items() if re.search(patron, texto, re.I)]


def sin_respaldo(pregunta: str, fragmentos: list[dict]) -> list[str]:
    """Temas sensibles de la pregunta que ningún fragmento declara respaldar."""
    respaldados = {t.strip() for f in fragmentos for t in f["respalda"].split(",")}
    return [t for t in temas_sensibles(pregunta) if t not in respaldados]


def cifras_inventadas(respuesta: str, contexto: str) -> set[str]:
    """Cifras de la respuesta que no aparecen en el contexto (ignora citas [n])."""
    cifras = lambda t: {c.rstrip(".,") for c in re.findall(r"\d[\d.,:/]*", t)}
    return cifras(re.sub(r"\[\d+\]", "", respuesta)) - cifras(contexto)


def mensaje_sin_respaldo(temas: list[str]) -> str:
    return ("No hay información suficiente y aprobada sobre: " + ", ".join(temas) +
            ". El equipo comercial debe validarla antes de responder al lead.")
