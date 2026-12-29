from concurrent.futures import ThreadPoolExecutor
from threading import Barrier

import pytest

DIEZ, ONCE = "2026-12-30T10:00:00", "2026-12-30T11:00:00"


def pedir(client, comprador, hora=DIEZ):
    return client.post("/api/bookings", json={"comprador": comprador, "closer": "Closer-1", "fecha_hora": hora})


def test_reto_x01_x02(client):
    x01 = pedir(client, "X01")
    assert (x01.status_code, x01.json()["estado"], x01.json()["horario_confirmado"]) == (201, "CONFIRMADA", DIEZ)

    x02 = pedir(client, "X02")
    assert (x02.json()["estado"], x02.json()["alternativa"], x02.json()["horario_confirmado"]) == (
        "ALTERNATIVA_OFRECIDA", ONCE, None)

    rep = pedir(client, "X02")
    assert (rep.status_code, rep.json()["repetida"], rep.json()["id"]) == (200, True, x02.json()["id"])
    assert len(client.get("/api/bookings").json()["solicitudes"]) == 2

    url = f"/api/bookings/{x02.json()['id']}/accept"
    for _ in range(2):  # aceptar dos veces da el mismo resultado
        r = client.post(url).json()
        assert (r["estado"], r["horario_confirmado"]) == ("CONFIRMADA", ONCE)
    assert client.get("/api/availability").json() == []

    antes, despues = client.get("/api/bookings/history").json()["capturas"]
    assert [a["reservado_por"] for a in antes["contenido"]["agenda"]] == ["X01", None]
    assert [a["reservado_por"] for a in despues["contenido"]["agenda"]] == ["X01", "X02"]


def test_repetir_x02_tras_confirmar(client):
    client.post("/api/demo/bookings")
    r = pedir(client, "X02").json()
    assert r["repetida"] and r["horario_confirmado"] == ONCE
    assert len(client.get("/api/bookings").json()["solicitudes"]) == 2


@pytest.mark.parametrize("compradores", [[f"C{i}" for i in range(12)], ["X02"] * 12])
def test_concurrencia(client, compradores):
    """12 hilos a la vez: un solo dueño por horario y una sola solicitud por comprador."""
    barrera = Barrier(len(compradores))

    def tarea(c):
        barrera.wait()
        return pedir(client, c)

    with ThreadPoolExecutor(len(compradores)) as ex:
        rs = list(ex.map(tarea, compradores))
    assert all(r.status_code in (200, 201) for r in rs)
    sols = client.get("/api/bookings").json()["solicitudes"]
    assert len(sols) == len(set(compradores))
    assert sum(s["estado"] == "CONFIRMADA" for s in sols) == 1


def test_alternativa_tomada_por_otro(client):
    pedir(client, "X01")
    x02, x03 = pedir(client, "X02").json(), pedir(client, "X03").json()
    assert x02["alternativa"] == x03["alternativa"] == ONCE
    with ThreadPoolExecutor(2) as ex:
        rs = list(ex.map(lambda x: client.post(f"/api/bookings/{x['id']}/accept").json(), (x02, x03)))
    assert sorted(r["estado"] for r in rs) == ["CONFIRMADA", "SIN_DISPONIBILIDAD"]


def test_errores(client):
    assert pedir(client, "X01", "2026-12-30T15:00").status_code == 404
    x01 = pedir(client, "X01").json()
    assert client.post(f"/api/bookings/{x01['id']}/accept").status_code == 409
    assert client.post("/api/bookings/999/accept").status_code == 404
    assert client.post("/api/bookings", json={"comprador": ""}).status_code == 422


def test_demo_repetible(client):
    for _ in range(2):
        client.post("/api/demo/reset")
        assert client.post("/api/demo/bookings").json()["cumple_esperado"] is True
