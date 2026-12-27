import pytest
from fastapi.testclient import TestClient

from clipformat import api, asistente, config, licencias

SECRETO = "secreto-solo-para-pruebas"
cliente = TestClient(api.app)


@pytest.fixture
def sesion(ejemplo):
    r = cliente.post("/api/sesiones", files={"archivo": ("ejemplo.csv", ejemplo)})
    assert r.status_code == 200, r.text
    return r.json()


def estado(sesion, **extra):
    seleccion = {p["id"]: None for p in sesion["propuestas"] if p["confianza"] == "segura"}
    return {"seleccion": seleccion, "operaciones": [], **extra}


def test_web_y_configuracion():
    assert "Clipformat" in cliente.get("/").text
    for ruta in ("/static/styles.css", "/static/js/app.js", "/static/ejemplo.csv"):
        assert cliente.get(ruta).status_code == 200
    configuracion = cliente.get("/api/config").json()
    assert configuracion["operaciones"] and configuracion["tipos"]
    assert "default-src 'self'" in cliente.get("/").headers["content-security-policy"]


def test_vista_previa_y_descargas(sesion):
    base = f"/api/sesiones/{sesion['id']}"
    assert cliente.get(f"{base}/descargar/csv").status_code == 409
    vista = cliente.post(f"{base}/vista", json=estado(sesion)).json()
    assert vista["resumen"]["celdas_modificadas"] > 0

    operacion = {"tipo": "eliminar_columna", "params": {"columna": "Domicilio"}}
    otra = cliente.post(f"{base}/vista", json=estado(sesion, operaciones=[operacion])).json()
    assert otra["resumen"]["columnas"] == vista["resumen"]["columnas"] - 1

    assert "Domicilio" not in cliente.get(f"{base}/descargar/csv").content.decode("utf-8-sig")
    for que in ("xlsx", "informe", "receta"):
        assert cliente.get(f"{base}/descargar/{que}").status_code == 200
    guardada = cliente.get(f"{base}/descargar/receta").content
    r = cliente.post("/api/sesiones", files={"archivo": ("e.csv", b"Domicilio\nx\n"), "receta": ("r.json", guardada)})
    assert r.json()["estado_inicial"]["operaciones"] == [operacion]

    assert cliente.delete(base).status_code == 204
    assert cliente.get(f"{base}/descargar/csv").status_code == 404


def test_cambiar_opciones(sesion):
    base = f"/api/sesiones/{sesion['id']}"
    r = cliente.post(f"{base}/analizar", json={"opciones": {"fecha": "iso"}})
    assert r.status_code == 200 and r.json()["opciones"]["fecha"] == "iso"
    assert cliente.post(f"{base}/analizar", json={"opciones": {"fecha": "xx"}}).status_code == 400


def test_errores_de_entrada():
    assert cliente.post("/api/sesiones", files={"archivo": ("a.pdf", b"x")}).status_code == 400
    assert cliente.post("/api/sesiones", files={"archivo": ("a.csv", b"a\n1\n"),
                                                "receta": ("r.json", b"{}")}).status_code == 400


def test_el_asistente_solo_es_para_pro(sesion, monkeypatch):
    monkeypatch.setattr(config, "SECRETO", SECRETO)
    monkeypatch.setattr(config, "IA_LIMITE_HORA", 1)
    monkeypatch.setattr(asistente, "conversar", lambda *a: {"respuesta": "ok", "operaciones": []})
    monkeypatch.setattr(api.app.state, "cliente_ia", object(), raising=False)
    monkeypatch.setattr(api, "limitador", api.Limitador())
    ruta = f"/api/sesiones/{sesion['id']}/asistente"
    cuerpo = estado(sesion, mensajes=[{"rol": "usuario", "texto": "hola"}])

    assert cliente.post(ruta, json=cuerpo).status_code == 402
    falsa = {"Authorization": "Bearer CF1.a.b"}
    assert cliente.post(ruta, json=cuerpo, headers=falsa).status_code == 402
    assert cliente.get("/api/plan", headers=falsa).json() == {"plan": "gratis"}

    pro = {"Authorization": f"Bearer {licencias.crear('Oficina', 1, SECRETO)}"}
    assert cliente.get("/api/plan", headers=pro).json()["plan"] == "pro"
    assert cliente.post(ruta, json=cuerpo, headers=pro).json()["respuesta"] == "ok"
    assert cliente.post(ruta, json=cuerpo, headers=pro).status_code == 429
