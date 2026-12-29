import pytest
from fastapi.testclient import TestClient

from backend.core.config import Settings
from backend.main import create_app


@pytest.fixture(autouse=True)
def sin_api_key(monkeypatch):
    monkeypatch.delenv("OPENAI_API_KEY", raising=False)


@pytest.fixture
def cfg(tmp_path):
    """Base y vectores temporales; sin LLM y sin descargar modelos."""
    return Settings(_env_file=None, database_path=tmp_path / "t.db", chroma_path=tmp_path / "chroma",
                    embedding_backend="hashing", llm_enabled=False, assistant_mode="rag", demo_mode=True)


@pytest.fixture
def client(cfg):
    with TestClient(create_app(cfg)) as c:
        yield c


@pytest.fixture
def cargado(client):
    r = client.post("/api/events/import")
    assert r.status_code == 200
    client.importacion = r.json()
    return client


@pytest.fixture
def opps(cargado):
    return {o["lead"]: o for o in cargado.get("/api/opportunities").json()}
