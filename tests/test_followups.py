from datetime import datetime, timedelta

from backend.core.business_rules import INTERVALOS_DIAS


def pasos(client, opp):
    return client.get("/api/followups", params={"oportunidad_id": opp["id"]}).json()


def test_diez_pasos_completos(cargado, opps):
    for lead in ("E08-A", "E08-B", "E08-C"):
        ps, o = pasos(cargado, opps[lead]), opps[lead]
        inicio = datetime.fromisoformat(o["fecha_evento"])
        assert [p["numero"] for p in ps] == list(range(1, 11))
        assert [datetime.fromisoformat(p["programado_para"]) for p in ps] == [
            inicio + timedelta(days=d) for d in INTERVALOS_DIAS]
        assert [p["tipo_contenido"] for p in ps] == (["video", "foto", "audio"] * 4)[:10]
        assert all(p["responsable"] == o["responsable"] and p["objetivo"] and p["etiqueta"]
                   and p["estado"] == "PENDIENTE" for p in ps)
    assert pasos(cargado, opps["E08-D"]) == []


def test_primer_paso_a_la_hora_del_evento(cargado, opps):
    primeros = {lead: pasos(cargado, opps[lead])[0]["programado_para"] for lead in ("E08-A", "E08-B", "E08-C")}
    assert primeros == {"E08-A": "2026-12-29T09:00:00", "E08-B": "2026-12-29T09:15:00",
                        "E08-C": "2026-12-29T09:30:00"}


def test_ruta_b_manual_y_con_aprobacion(cargado, opps):
    ps = pasos(cargado, opps["E08-B"])
    assert {p["tipo_accion"] for p in ps} == {"TAREA_MANUAL"}
    for lead in ("E08-A", "E08-C"):
        assert {p["tipo_accion"] for p in pasos(cargado, opps[lead])} == {"ENVIO_SIMULADO"}

    url = f"/api/followups/{ps[0]['id']}/status"
    cambiar = lambda estado, actor: cargado.patch(url, json={"estado": estado, "actor": actor})
    assert cambiar("ENVIADO", "Closer-1").status_code == 409   # sin aprobar
    assert cambiar("APROBADO", "Closer-2").status_code == 422  # otro closer
    assert cambiar("APROBADO", "Closer-1").json()["aprobado_por"] == "Closer-1"
    assert cambiar("ENVIADO", "Closer-1").json()["estado"] == "ENVIADO"
    assert cambiar("ENVIADO", "Closer-1").status_code == 200   # repetir no duplica
    assert len(cargado.get("/api/messages").json()) == 1


def test_envios_vencidos_solo_a_y_c(cargado):
    url = "/api/followups/run-due?hasta=2026-12-29T10:00"
    assert {p["ruta"] for p in cargado.post(url).json()} == {"A", "C"}
    assert cargado.post(url).json() == []
    assert len(cargado.get("/api/messages").json()) == 2


def test_generar_de_nuevo_no_duplica(cargado, opps):
    r = cargado.post(f"/api/opportunities/{opps['E08-A']['id']}/followups")
    assert r.status_code == 200 and len(r.json()["pasos"]) == 10


def test_paso_inexistente(client):
    r = client.patch("/api/followups/999/status", json={"estado": "ENVIADO", "actor": "Setter-1"})
    assert r.status_code == 404


def test_dashboard_refleja_la_base(cargado):
    d = cargado.get("/api/dashboard").json()
    i = d["indicadores"]
    assert (i["oportunidades_activas"], i["oportunidades_pagadas"], i["acciones_pendientes"]) == (3, 1, 30)
    assert {k: v["lead"] for k, v in d["proxima_tarea_por_responsable"].items()} == {
        "Setter-1": "E08-A", "Closer-1": "E08-B", "Closer-2": "E08-C"}
    cargado.post("/api/followups/run-due?hasta=2026-12-29T10:00")
    d = cargado.get("/api/dashboard").json()
    assert d["indicadores"]["acciones_pendientes"] == 28
    assert d["proxima_tarea_por_responsable"]["Setter-1"]["numero"] == 2
