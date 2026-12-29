"""Prueba reproducible del reto X01/X02."""
from datetime import datetime

from backend.core.config import Settings
from backend.database.database import Database
from backend.database.models import Base
from backend.services import booking_engine as be

CLOSER = "Closer-1"
DIEZ, ONCE = datetime(2026, 12, 30, 10), datetime(2026, 12, 30, 11)


def reiniciar(db: Database, cfg: Settings) -> None:
    with db.write() as s:
        for tabla in reversed(Base.metadata.sorted_tables):
            s.execute(tabla.delete())
        be.cargar_agenda(s, cfg.agenda_csv)


def ejecutar_reto(db: Database) -> dict:
    """Cada paso es una transacción independiente, como peticiones reales."""
    def pedir(comprador):
        with db.write() as s:
            sol, repetida = be.solicitar(s, comprador, CLOSER, DIEZ)
            return {**be.ver_solicitud(sol), "repetida": repetida}

    def foto():
        with db.read() as s:
            return be.estado_agenda(s)

    x01, x02, x02_rep = pedir("X01"), pedir("X02"), pedir("X02")
    antes = foto()
    with db.write() as s:
        aceptada = be.ver_solicitud(be.aceptar_alternativa(s, x02["id"]))
    despues = foto()

    dueños = {a["inicio"]: a["reservado_por"] for a in despues["agenda"] if a["closer"] == CLOSER}
    return {
        "pasos": [
            {"paso": "X01 solicita 10:00", "resultado": x01},
            {"paso": "X02 solicita 10:00", "resultado": x02},
            {"paso": "X02 repite la solicitud", "resultado": x02_rep},
            {"paso": "X02 acepta 11:00", "resultado": aceptada},
        ],
        "antes": antes, "despues": despues,
        "cumple_esperado": (
            dueños.get(DIEZ.isoformat()) == "X01" and dueños.get(ONCE.isoformat()) == "X02"
            and x02_rep["repetida"] and x02_rep["id"] == x02["id"]),
    }
