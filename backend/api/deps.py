from typing import Annotated

from fastapi import Depends, Request

from backend.core.config import Settings
from backend.database.database import Database
from backend.services.assistant import Assistant


def _db(request: Request) -> Database:
    return request.app.state.db


def _cfg(request: Request) -> Settings:
    return request.app.state.cfg


def _assistant(request: Request) -> Assistant:
    return request.app.state.assistant


DB = Annotated[Database, Depends(_db)]
Cfg = Annotated[Settings, Depends(_cfg)]
Asistente = Annotated[Assistant, Depends(_assistant)]
