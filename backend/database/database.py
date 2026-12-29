from contextlib import contextmanager
from pathlib import Path

from sqlalchemy import create_engine, event, text
from sqlalchemy.orm import Session, sessionmaker

from backend.database.models import Base


class Database:
    """Acceso a SQLite con control explícito de transacciones.

    - write(): BEGIN IMMEDIATE. SQLite toma el bloqueo de escritura desde el inicio,
      así que dos escrituras nunca deciden a partir de la misma lectura.
    - read(): conexión con PRAGMA query_only; cualquier escritura falla.
    """

    def __init__(self, path: Path):
        path = Path(path)
        path.parent.mkdir(parents=True, exist_ok=True)
        self.engine = create_engine(
            f"sqlite:///{path}", connect_args={"timeout": 30, "check_same_thread": False}
        )

        @event.listens_for(self.engine, "connect")
        def _connect(dbapi_conn, _):
            dbapi_conn.isolation_level = None  # SQLAlchemy emite los BEGIN
            dbapi_conn.execute("PRAGMA journal_mode=WAL")
            dbapi_conn.execute("PRAGMA foreign_keys=ON")

        @event.listens_for(self.engine, "begin")
        def _begin(conn):
            modo = conn.get_execution_options().get("sqlite_begin", "DEFERRED")
            conn.exec_driver_sql(f"BEGIN {modo}")

        self._write = sessionmaker(
            self.engine.execution_options(sqlite_begin="IMMEDIATE"), expire_on_commit=False
        )
        self._read = sessionmaker(self.engine, expire_on_commit=False)
        Base.metadata.create_all(self.engine)

    @contextmanager
    def write(self):
        with self._write.begin() as session:
            yield session

    @contextmanager
    def read(self):
        session: Session = self._read()
        session.execute(text("PRAGMA query_only=ON"))
        try:
            yield session
        finally:
            session.rollback()
            session.execute(text("PRAGMA query_only=OFF"))
            session.close()

    def dispose(self):
        self.engine.dispose()
