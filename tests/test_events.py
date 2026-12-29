CAB = "evento_id,lead,ruta_o_evento,responsable,fecha_hora\n"


def subir(client, texto):
    return client.post("/api/events/import", files={"archivo": ("e.csv", texto.encode(), "text/csv")})


def test_importacion_y_duplicado(cargado):
    assert cargado.importacion["total"] == 5
    assert cargado.importacion["resumen"] == {"PROCESADO": 4, "DUPLICADO": 1}
    historial = cargado.get("/api/events/history").json()
    assert len(historial) == 5  # el duplicado queda registrado


def test_tres_activas_y_una_pagada(opps):
    assert {k: (o["ruta"], o["estado"]) for k, o in opps.items()} == {
        "E08-A": ("A", "ACTIVA"), "E08-B": ("B", "ACTIVA"),
        "E08-C": ("C", "ACTIVA"), "E08-D": (None, "PAGADA")}


def test_reimportar_no_cambia_nada(cargado):
    antes = cargado.get("/api/followups").json()
    r = cargado.post("/api/events/import").json()
    assert r["resumen"] == {"DUPLICADO": 5}
    assert cargado.get("/api/followups").json() == antes


def test_mismo_id_con_datos_distintos_es_conflicto(cargado):
    r = subir(cargado, CAB + "E08-01,OTRO,A,Setter-1,2026-12-29 09:00\n").json()
    assert r["resumen"] == {"CONFLICTO": 1}
    assert len(cargado.get("/api/opportunities").json()) == 4


def test_fila_invalida_no_detiene_las_demas(client):
    r = subir(client, CAB + "1,L1,Z,Setter-1,2026-12-29 09:00\n2,L2,A,Closer-1,2026-12-29 09:00\n"
                            "3,L3,A,Setter-1,ayer\n4,L4,A,Setter-1,2026-12-29 09:00\n").json()
    assert r["resumen"] == {"RECHAZADO": 3, "PROCESADO": 1}


def test_csv_sin_columnas(client):
    assert subir(client, "a,b\n1,2\n").status_code == 422


def test_pago_detiene_seguimientos(cargado, opps):
    o = opps["E08-C"]
    pago = {"evento_id": "P-1", "lead": "E08-C", "responsable": "Closer-2", "fecha_hora": "2026-12-29T12:00"}
    primero = cargado.get("/api/followups", params={"oportunidad_id": o["id"]}).json()[0]
    cargado.patch(f"/api/followups/{primero['id']}/status", json={"estado": "ENVIADO", "actor": "Closer-2"})

    assert cargado.post("/api/payments", json=pago).json()["resultado"] == "PROCESADO"
    d = cargado.get(f"/api/opportunities/{o['id']}").json()
    assert d["estado"] == "PAGADA"
    assert [p["estado"] for p in d["pasos"]] == ["ENVIADO"] + ["DETENIDO"] * 9  # conserva lo ya hecho

    assert cargado.post("/api/payments", json=pago).json()["resultado"] == "DUPLICADO"
    r = cargado.patch(f"/api/followups/{d['pasos'][1]['id']}/status", json={"estado": "ENVIADO", "actor": "Closer-2"})
    assert r.status_code == 409
    assert cargado.post(f"/api/opportunities/{o['id']}/followups").status_code == 409


def test_cambio_de_ruta_reemplaza_el_plan(cargado, opps):
    subir(cargado, CAB + "N-1,E08-A,B,Closer-1,2026-12-30 09:00\nN-2,E08-A,A,Setter-1,2026-12-28 09:00\n")
    d = cargado.get(f"/api/opportunities/{opps['E08-A']['id']}").json()
    assert (d["ruta"], d["responsable"]) == ("B", "Closer-1")  # el evento antiguo se ignora
    assert sum(p["estado"] == "DETENIDO" for p in d["pasos"]) == 10
    assert sum(p["estado"] == "PENDIENTE" for p in d["pasos"]) == 10
