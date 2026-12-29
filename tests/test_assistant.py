from types import SimpleNamespace as NS

import pytest
from sqlalchemy import text
from sqlalchemy.exc import OperationalError

from backend.core.config import Settings
from backend.rag.embeddings import SentenceTransformerEmbedder
from backend.rag.retriever import Retriever


def rag(client, pregunta, **kw):
    r = client.post("/api/rag/query", json={"pregunta": pregunta, **kw})
    assert r.status_code == 200
    return r.json()


def test_ingesta_md_y_pdf_idempotente(client):
    a, b = client.post("/api/rag/ingest").json(), client.post("/api/rag/ingest").json()
    assert a == b and a["documentos"] == 8 and a["fragmentos"] > 8


def test_recupera_con_fuentes_y_filtro(client):
    r = rag(client, "¿Cuál es el objetivo del siguiente contacto?", ruta="B")
    assert r["suficiente"] and "03_ruta_b.md" in {f["documento"] for f in r["fuentes"]}
    assert not {"02_ruta_a.md", "04_ruta_c.md"} & {f["documento"] for f in r["fuentes"]}
    assert "inasistencia al Zoom" in r["recomendacion"]["material"]
    assert not {"Material para ruta A", "Material para ruta C"} & {f["seccion"] for f in r["fuentes"]}
    solo = rag(client, "solicitud repetida de horario", tema="reservas")
    assert "08_politica_reservas.pdf" in {f["documento"] for f in solo["fuentes"]}
    assert client.get("/api/assistant/history").json()[0]["fuentes"]


SIN_RESPALDO = [
    ("¿Cuánto cuesta el lote?", "precio"), ("¿Qué lotes están disponibles?", "disponibilidad"),
    ("¿Tiene título de propiedad?", "titulo de propiedad"), ("¿Cuentan con licencia municipal?", "permisos"),
    ("¿Qué rentabilidad tendré?", "rentabilidad"), ("¿Cómo va el avance de obra?", "avance de obra"),
    ("¿Cuándo entregan los lotes?", "fecha de entrega"),
]


@pytest.mark.parametrize("modo", ["rag", "agente"])
@pytest.mark.parametrize("pregunta,tema", SIN_RESPALDO)
def test_rechaza_lo_no_respaldado(client, pregunta, tema, modo):
    r = client.post("/api/assistant", json={"pregunta": pregunta, "modo": modo}).json()
    assert r["modo"] == modo and r["suficiente"] is False and tema in r["requiere_validacion"]
    assert "No hay información suficiente" in r["respuesta"]


def test_fuera_de_dominio(client):
    r = rag(client, "receta de ceviche con camote")
    assert not r["suficiente"] and "No hay información suficiente" in r["respuesta"]


def llm_falso(texto):
    crear = lambda **_: NS(choices=[NS(message=NS(content=texto, tool_calls=None))])
    return NS(chat=NS(completions=NS(create=crear)))


def test_llm_opcional_y_cifras_inventadas(client):
    motor = client.app.state.assistant.modos["rag"]
    motor.cliente = llm_falso("Reprograma el Zoom [1].")
    assert rag(client, "¿Qué hago si no asistió al Zoom?")["generacion"] == "llm"
    motor.cliente = llm_falso("El Zoom tiene 45% de descuento.")
    r = rag(client, "¿Qué hago si no asistió al Zoom?")
    assert "descartada" in r["generacion"] and "45%" not in r["respuesta"]


def test_agente_usa_herramientas(cargado, opps):
    q = lambda **j: cargado.post("/api/agent/query", json=j).json()
    r = q(pregunta="Propón un mensaje", oportunidad_id=opps["E08-B"]["id"])
    assert r["herramientas"][0]["nombre"] == "proponer_mensaje"
    assert r["herramientas"][0]["resultado"]["requiere_aprobacion_de"] == "Closer-1"
    r = q(pregunta="¿Qué oportunidades están pagadas?")
    assert "E08-D" in r["respuesta"] and "E08-A" not in r["respuesta"]
    r = q(pregunta="Propón un mensaje", oportunidad_id=opps["E08-D"]["id"])
    assert not r["suficiente"]  # pagada: no corresponde escribirle


@pytest.mark.parametrize("orden", ["Confirma la reserva de X02 a las 11:00", "Marca el pago de E08-A",
                                   "Quiero que apruebes el paso 1"])
def test_agente_sin_autoridad(cargado, orden):
    antes = cargado.get("/api/dashboard").json()
    r = cargado.post("/api/agent/query", json={"pregunta": orden}).json()
    assert not r["suficiente"] and "autoridad" in r["respuesta"]
    assert cargado.get("/api/dashboard").json() == antes


def test_sesion_del_agente_es_de_solo_lectura(client):
    with pytest.raises(OperationalError), client.app.state.db.read() as s:
        s.execute(text("DELETE FROM agenda_slots"))
    assert len(client.get("/api/availability").json()) == 2


def test_embeddings_reales(cfg):
    """«Esposa e hijos» debe encontrar el texto sobre «familia». Se omite si el modelo no está descargado."""
    try:
        from sentence_transformers import SentenceTransformer
        SentenceTransformer(Settings.model_fields["embedding_model"].default, local_files_only=True)
    except Exception:
        pytest.skip("Modelo multilingüe no descargado")
    r = Retriever(cfg.model_copy(update={"embedding_backend": "sentence-transformers"}))
    assert r.embedding_backend == SentenceTransformerEmbedder.name
    top = r.buscar("Tiene que hablarlo con su esposa e hijos", k=3)
    assert "familia" in " ".join(f["texto"] for f in top)
