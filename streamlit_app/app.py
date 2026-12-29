"""Tablero en Streamlit. Usa los mismos servicios que la API; no duplica reglas de negocio.

Cada visitante trabaja con su propia base temporal, así que nadie altera la prueba de otro.
"""
import json
import sys
import tempfile
from datetime import datetime, time
from pathlib import Path

import streamlit as st

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from sqlalchemy import select  # noqa: E402

from backend.core import business_rules as br  # noqa: E402
from backend.core.config import Settings, now_lima  # noqa: E402
from backend.core.errors import DomainError  # noqa: E402
from backend.database import repositories as repo  # noqa: E402
from backend.database.database import Database  # noqa: E402
from backend.database.models import AuditLog, BookingSnapshot, ProcessingLog  # noqa: E402
from backend.rag.retriever import Retriever  # noqa: E402
from backend.schemas.events import EventIn  # noqa: E402
from backend.services import booking_engine as be  # noqa: E402
from backend.services.assistant import Assistant  # noqa: E402
from backend.services.dashboard import resumen  # noqa: E402
from backend.services.demo import CLOSER, DIEZ, reiniciar  # noqa: E402
from backend.services.event_processor import importar_csv, procesar_evento  # noqa: E402
from backend.services.followup_engine import cambiar_estado, simular_vencidos  # noqa: E402

st.set_page_config(page_title="Altos del Pinar · Caso 08", layout="wide")


@st.cache_resource
def recursos():
    # App pública: el LLM queda desactivado para que los visitantes no generen costos.
    cfg = Settings(llm_enabled=False, chroma_path=Path(tempfile.mkdtemp()) / "chroma")
    return cfg, Retriever(cfg)


cfg, retriever = recursos()
if "db" not in st.session_state:
    db = Database(Path(tempfile.mkdtemp()) / "sesion.db")
    reiniciar(db, cfg)
    importar_csv(db, cfg.events_csv.read_bytes())
    st.session_state.db = db
db: Database = st.session_state.db


def hacer(accion, mensaje="Actualizado"):
    """Ejecuta una acción, guarda el aviso y vuelve a dibujar con los datos nuevos."""
    try:
        st.session_state.aviso = (True, accion() or mensaje)
    except (DomainError, ValueError) as e:
        st.session_state.aviso = (False, str(e))
    st.rerun()


def fecha(v):
    return str(v).replace("T", " ")[:16] if v else "—"


def tabla(filas):
    if filas:
        st.dataframe(filas, hide_index=True, width="stretch")
    else:
        st.caption("Sin datos")


st.title("Altos del Pinar · Caso 08")
st.caption("Datos ficticios y envíos simulados. Hora de Lima. Los cambios duran mientras esta página siga abierta.")
if aviso := st.session_state.pop("aviso", None):
    (st.success if aviso[0] else st.error)(aviso[1])

with db.read() as s:
    datos = resumen(s)
    pasos = [{"id": p.id, "Lead": p.oportunidad.lead, "Ruta": p.ruta, "Paso": p.numero,
              "Fecha": fecha(p.programado_para), "Responsable": p.responsable, "Material": p.material,
              "Objetivo": p.objetivo, "Tipo": p.tipo_accion, "Estado": p.estado,
              "abierto": p.oportunidad.estado == br.ACTIVA and p.estado in br.ESTADOS_ABIERTOS}
             for p in repo.list_steps(s)]
    eventos = [{"Registrado": fecha(e.creado_en), "Evento": e.evento_id, "Resultado": e.resultado,
                "Detalle": e.detalle} for e in s.scalars(select(ProcessingLog).order_by(ProcessingLog.id.desc()))]
    cambios = [{"Registrado": fecha(a.creado_en), "Entidad": f"{a.entidad} {a.entidad_id}",
                "Antes": a.estado_anterior or "—", "Después": a.estado_nuevo, "Actor": a.actor, "Detalle": a.detalle}
               for a in s.scalars(select(AuditLog).order_by(AuditLog.id.desc()).limit(300))]
    capturas = [(c.momento, c.contenido) for c in s.scalars(select(BookingSnapshot).order_by(BookingSnapshot.id))]

t_tablero, t_pasos, t_reservas, t_historial, t_asistente = st.tabs(
    ["Tablero", "Seguimientos", "Reto X01/X02", "Historial", "Asistente"])

with t_tablero:
    i = datos["indicadores"]
    for col, (nombre, clave) in zip(st.columns(5), (
            ("Oportunidades activas", "oportunidades_activas"), ("Oportunidades pagadas", "oportunidades_pagadas"),
            ("Acciones pendientes", "acciones_pendientes"), ("Envíos simulados", "envios_simulados"),
            ("Duplicados descartados", "duplicados_descartados"))):
        col.metric(nombre, i[clave])
    st.subheader("Próxima tarea por responsable")
    tabla([{"Responsable": r, "Lead": p["lead"], "Paso": p["numero"], "Fecha": fecha(p["fecha"]),
            "Material": p["material"], "Objetivo": p["objetivo"], "Tipo": p["tipo_accion"], "Estado": p["estado"]}
           for r, p in datos["proxima_tarea_por_responsable"].items()])
    st.subheader("Oportunidades")
    tabla([{"Lead": o["lead"], "Ruta": o["ruta"] or "—", "Estado": o["estado"], "Responsable": o["responsable"],
            "Pasos": ", ".join(f"{k}: {v}" for k, v in o["pasos"].items()) or "Sin seguimiento"}
           for o in datos["oportunidades"]])

    st.subheader("Cambiar los datos")
    c1, c2, c3 = st.columns(3)
    with c1:
        archivo = st.file_uploader("Importar otro CSV", type="csv")
        if st.button("Importar", disabled=archivo is None):
            hacer(lambda: "Importación: " + str(importar_csv(db, archivo.getvalue())["resumen"]))
        if st.button("Volver a importar el CSV del caso"):
            hacer(lambda: "Importación: " + str(importar_csv(db, cfg.events_csv.read_bytes())["resumen"]))
    with c2:
        activas = [o for o in datos["oportunidades"] if o["estado"] == br.ACTIVA]
        lead = st.selectbox("Registrar pago inicial de", [o["lead"] for o in activas])
        if st.button("Registrar pago", disabled=not activas):
            resp = next(o["responsable"] for o in activas if o["lead"] == lead)
            hacer(lambda: procesar_evento(db, EventIn(
                evento_id=f"PAGO-{lead}", lead=lead, ruta_o_evento=br.PAGO_INICIAL,
                responsable=resp, fecha_hora=now_lima()))["detalle"])
    with c3:
        dia = st.date_input("Simular envíos de A y C hasta el", value=now_lima().date())
        if st.button("Simular envíos"):
            def enviar():
                with db.write() as s:
                    return f"Envíos simulados: {len(simular_vencidos(s, datetime.combine(dia, time.max)))}"
            hacer(enviar)
        if st.button("Reiniciar demostración"):
            def reinicio():
                reiniciar(db, cfg)
                importar_csv(db, cfg.events_csv.read_bytes())
            hacer(reinicio, "Demostración reiniciada")

with t_pasos:
    filtro = st.selectbox("Oportunidad", ["Todas", *dict.fromkeys(p["Lead"] for p in pasos)])
    visibles = [p for p in pasos if filtro in ("Todas", p["Lead"])]
    tabla([{k: v for k, v in p.items() if k not in ("id", "abierto")} for p in visibles])
    abiertos = [p for p in visibles if p["abierto"]]
    if abiertos:
        paso = st.selectbox("Paso por atender", abiertos,
                            format_func=lambda p: f"{p['Lead']} · paso {p['Paso']} · {p['Material']} · {p['Estado']}")
        nuevo = br.APROBADO if paso["Tipo"] == br.TAREA_MANUAL and paso["Estado"] == br.PENDIENTE else br.ENVIADO
        if st.button(f"{'Aprobar material' if nuevo == br.APROBADO else 'Simular envío'} como {paso['Responsable']}"):
            def actualizar():
                with db.write() as s:
                    cambiar_estado(s, paso["id"], nuevo, paso["Responsable"])
                return f"{paso['Lead']}, paso {paso['Paso']}: {nuevo}"
            hacer(actualizar)
    st.caption("En la ruta B el closer aprueba el material antes de enviarlo.")

with t_reservas:
    st.write("Pulsa los botones en orden. Para repetir la prueba, usa **Reiniciar demostración** en el tablero.")

    def pedir(comprador):
        with db.write() as s:
            sol, repetida = be.solicitar(s, comprador, CLOSER, DIEZ)
            r = be.ver_solicitud(sol)
        extra = " · solicitud repetida, no se creó otra" if repetida else ""
        alternativa = f" · alternativa {fecha(r['alternativa'])}" if r["estado"] == be.ALTERNATIVA else ""
        return f"{comprador}: {r['estado']}{alternativa}{extra}"

    def aceptar(sid):
        with db.write() as s:
            r = be.ver_solicitud(be.aceptar_alternativa(s, sid))
        return f"{r['comprador']}: {r['estado']} · {fecha(r['horario_confirmado'])}"

    x02 = next((x for x in datos["solicitudes"] if x["comprador"] == "X02"), None)
    b1, b2, b3 = st.columns(3)
    if b1.button("1. X01 pide las 10:00"):
        hacer(lambda: pedir("X01"))
    if b2.button("2. X02 pide las 10:00 (púlsalo otra vez para repetir)"):
        hacer(lambda: pedir("X02"))
    if b3.button("3. X02 acepta la alternativa", disabled=not x02 or x02["estado"] != be.ALTERNATIVA):
        hacer(lambda: aceptar(x02["id"]))
    st.subheader("Agenda")
    tabla([{"Closer": a["closer"], "Horario": fecha(a["inicio"]), "Reservado por": a["reservado_por"] or "Libre"}
           for a in datos["agenda"]])
    st.subheader("Solicitudes")
    tabla([{"Comprador": x["comprador"], "Solicitó": fecha(x["horario_solicitado"]),
            "Alternativa": fecha(x["alternativa"]), "Confirmado": fecha(x["horario_confirmado"]),
            "Estado": x["estado"]} for x in datos["solicitudes"]])
    if capturas:
        st.subheader("Antes y después de aceptar")
        for n, (momento, contenido) in enumerate(capturas):
            st.markdown(f"**{momento}** · " + " | ".join(
                f"{fecha(a['inicio'])}: {a['reservado_por'] or 'libre'}" for a in contenido["agenda"]))
            st.download_button(f"Descargar {momento}", json.dumps(contenido, ensure_ascii=False, indent=2),
                               f"reservas_{momento.lower()}.json", key=f"captura{n}")

with t_historial:
    st.subheader("Eventos procesados")
    tabla(eventos)
    st.subheader("Cambios de estado")
    tabla(cambios)

with t_asistente:
    with st.form("consulta"):
        pregunta = st.text_input("Pregunta", "¿Qué material uso si no asistió al Zoom?", max_chars=1000)
        modo = st.radio("Modo", ["rag", "agente"], horizontal=True)
        opp = st.selectbox("Oportunidad", [None, *datos["oportunidades"]],
                           format_func=lambda o: o["lead"] if o else "Sin oportunidad")
        enviada = st.form_submit_button("Consultar")
    if enviada and len(pregunta.strip()) >= 3:
        with st.spinner("Consultando…"):
            r = Assistant(cfg, db, retriever).responder(
                pregunta.strip(), modo=modo, oportunidad_id=opp["id"] if opp else None)
        (st.info if r["suficiente"] else st.warning)(r["respuesta"])
        if r["fuentes"]:
            st.write("**Fuentes**")
            tabla([{"Fuente": f["id"], "Título": f["titulo"], "Similitud": f["puntaje"]} for f in r["fuentes"]])
        if r["herramientas"]:
            st.write("**Herramientas:** " + ", ".join(h["nombre"] for h in r["herramientas"]))
        st.caption(f"Embeddings: {retriever.embedding_backend}. «hashing» compara palabras; "
                   "«sentence-transformers» compara significado.")
