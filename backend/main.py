from contextlib import asynccontextmanager

from fastapi import FastAPI, Request
from fastapi.responses import JSONResponse
from fastapi.staticfiles import StaticFiles

from backend.api import assistant, bookings, dashboard, followups, leads
from backend.core.config import BASE_DIR, Settings
from backend.core.errors import DomainError
from backend.database.database import Database
from backend.services.assistant import Assistant
from backend.services.booking_engine import cargar_agenda


def create_app(cfg: Settings | None = None) -> FastAPI:
    cfg = cfg or Settings()

    @asynccontextmanager
    async def lifespan(app: FastAPI):
        db = Database(cfg.database_path)
        with db.write() as s:
            cargar_agenda(s, cfg.agenda_csv)
        app.state.cfg, app.state.db, app.state.assistant = cfg, db, Assistant(cfg, db)
        yield
        db.dispose()

    app = FastAPI(title="Altos del Pinar — Caso 08", version="1.0.0", lifespan=lifespan)

    @app.exception_handler(DomainError)
    async def _domain_error(_: Request, exc: DomainError):
        return JSONResponse({"detail": str(exc)}, status_code=exc.status)

    for modulo in (leads, followups, bookings, dashboard, assistant):
        app.include_router(modulo.router)
    app.mount("/", StaticFiles(directory=BASE_DIR / "frontend", html=True), name="frontend")
    return app


app = create_app()
