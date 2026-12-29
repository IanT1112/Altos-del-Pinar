"""Reproduce el Caso 08 desde cero y guarda las salidas en outputs/.

Usa una base temporal: no toca los datos del servidor (var/pinar.db).
"""
import csv
import json
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from backend.core.config import Settings  # noqa: E402
from backend.database import repositories as repo  # noqa: E402
from backend.database.database import Database  # noqa: E402
from backend.services.booking_engine import cargar_agenda  # noqa: E402
from backend.services.dashboard import resumen  # noqa: E402
from backend.services.demo import ejecutar_reto  # noqa: E402
from backend.services.event_processor import importar_csv  # noqa: E402

SALIDA = ROOT / "outputs"
CAMPOS = ["numero", "programado_para", "responsable", "ruta", "material", "tipo_contenido", "etiqueta",
          "objetivo", "tipo_accion", "estado"]


def guardar(nombre: str, datos) -> None:
    (SALIDA / nombre).write_text(json.dumps(datos, ensure_ascii=False, indent=2, default=str), encoding="utf-8")


def main() -> int:
    SALIDA.mkdir(exist_ok=True)
    cfg = Settings()
    with tempfile.TemporaryDirectory() as tmp:
        db = Database(Path(tmp) / "caso.db")
        try:
            with db.write() as s:
                cargar_agenda(s, cfg.agenda_csv)
            importacion = importar_csv(db, cfg.events_csv.read_bytes())
            with db.read() as s:
                tablero, pasos = resumen(s), repo.list_steps(s)
                with open(SALIDA / "01_seguimientos_inicial.csv", "w", newline="", encoding="utf-8-sig") as f:
                    w = csv.writer(f)
                    w.writerow(["lead", *CAMPOS])
                    w.writerows([p.oportunidad.lead, *(getattr(p, c) for c in CAMPOS)] for p in pasos)
            guardar("01_salida_inicial.json", {"importacion": importacion, "tablero": tablero})
            reto = ejecutar_reto(db)
        finally:
            db.dispose()
    guardar("02_reservas_antes.json", reto["antes"])
    guardar("03_reservas_despues.json", reto["despues"])
    guardar("04_reto_paso_a_paso.json", reto["pasos"])

    i = tablero["indicadores"]
    ok = ((i["oportunidades_activas"], i["oportunidades_pagadas"], len(pasos), i["duplicados_descartados"])
          == (3, 1, 30, 1) and reto["cumple_esperado"])
    print("Importación:", importacion["resumen"])
    print("Indicadores:", i)
    for p in reto["pasos"]:
        r = p["resultado"]
        print(f"- {p['paso']}: {r['estado']} | confirmado: {r['horario_confirmado']} | alternativa: {r['alternativa']}")
    print("RESULTADO:", "CORRECTO" if ok else "NO COINCIDE")
    return 0 if ok else 1


if __name__ == "__main__":
    raise SystemExit(main())
