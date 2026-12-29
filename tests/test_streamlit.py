from pathlib import Path

import pytest

pytest.importorskip("streamlit")
from streamlit.testing.v1 import AppTest  # noqa: E402

APP = Path(__file__).resolve().parents[1] / "streamlit_app" / "app.py"


@pytest.fixture
def app(monkeypatch):
    monkeypatch.setenv("PINAR_EMBEDDING_BACKEND", "hashing")
    at = AppTest.from_file(str(APP), default_timeout=30).run()
    assert not at.exception
    return at


def pulsar(at, texto):
    next(b for b in at.button if b.label.startswith(texto)).click().run()
    assert not at.exception
    return [x.value for x in (*at.success, *at.error)]


def metricas(at):
    return {m.label: m.value for m in at.metric}


def test_tablero_y_reto(app):
    m = metricas(app)
    assert (m["Oportunidades activas"], m["Oportunidades pagadas"], m["Acciones pendientes"]) == ("3", "1", "30")
    assert "X01: CONFIRMADA" in pulsar(app, "1.")[0]
    assert "ALTERNATIVA_OFRECIDA · alternativa 2026-12-30 11:00" in pulsar(app, "2.")[0]
    assert "repetida" in pulsar(app, "2.")[0]
    assert pulsar(app, "3.") == ["X02: CONFIRMADA · 2026-12-30 11:00"]


def test_acciones_del_tablero(app):
    assert "DUPLICADO" in pulsar(app, "Volver a importar")[0]
    pulsar(app, "Registrar pago")
    m = metricas(app)
    assert (m["Oportunidades activas"], m["Oportunidades pagadas"], m["Acciones pendientes"]) == ("2", "2", "20")
    pulsar(app, "Reiniciar")
    assert metricas(app)["Acciones pendientes"] == "30"
    pulsar(app, "Consultar")
    assert any("inasistencia al Zoom" in x.value for x in app.info)
