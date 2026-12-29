"""Configuración técnica. Las reglas comerciales están en business_rules.py."""
from datetime import datetime
from pathlib import Path
from typing import Literal
from zoneinfo import ZoneInfo

from pydantic import Field, SecretStr
from pydantic_settings import BaseSettings, SettingsConfigDict

BASE_DIR = Path(__file__).resolve().parents[2]
LIMA = ZoneInfo("America/Lima")


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_prefix="PINAR_", env_file=BASE_DIR / ".env", extra="ignore", populate_by_name=True
    )

    database_path: Path = BASE_DIR / "var" / "pinar.db"
    chroma_path: Path = BASE_DIR / "var" / "chroma"
    events_csv: Path = BASE_DIR / "data" / "events.csv"
    agenda_csv: Path = BASE_DIR / "data" / "agenda.csv"
    documents_dir: Path = BASE_DIR / "data" / "documents"

    embedding_backend: Literal["auto", "sentence-transformers", "hashing"] = "auto"
    embedding_model: str = "sentence-transformers/paraphrase-multilingual-MiniLM-L12-v2"
    top_k: int = 4

    # Una API key en el entorno no basta: el gasto debe activarse explícitamente.
    llm_enabled: bool = False
    openai_api_key: SecretStr | None = Field(default=None, validation_alias="OPENAI_API_KEY")
    openai_model: str = "gpt-4o-mini"

    assistant_mode: Literal["rag", "agente"] = "rag"
    demo_mode: bool = True  # habilita /api/demo/*

    @property
    def llm_available(self) -> bool:
        return self.llm_enabled and bool(self.openai_api_key and self.openai_api_key.get_secret_value())


def now_lima() -> datetime:
    """Hora de Lima sin tzinfo: todas las fechas del sistema son hora local de Lima."""
    return datetime.now(LIMA).replace(tzinfo=None, microsecond=0)
