"""El asistente se prueba con el SDK real contra un servidor local que imita la API."""
import json
import threading
from http.server import BaseHTTPRequestHandler, HTTPServer

import anthropic
import pytest
from conftest import analiza

from clipformat import asistente
from clipformat.aplicar import aplicar

TABLA = "Nombre;Provincia;Departamento\nAna Soler;Valencia;Archivo\nLuis Roca;Alicante;Registro\n"


def respuesta(contenido, fin):
    return {"id": "msg_1", "type": "message", "role": "assistant", "model": "prueba", "content": contenido,
            "stop_reason": fin, "stop_sequence": None, "usage": {"input_tokens": 1, "output_tokens": 1}}


def uso(i, nombre, datos):
    return {"type": "tool_use", "id": f"toolu_{i}", "name": nombre, "input": datos}


@pytest.fixture
def api():
    guion, recibidas = [], []

    class Simulada(BaseHTTPRequestHandler):
        def do_POST(self):
            recibidas.append(json.loads(self.rfile.read(int(self.headers["content-length"]))))
            estado, cuerpo = guion.pop(0)
            salida = json.dumps(cuerpo).encode()
            self.send_response(estado)
            self.send_header("content-type", "application/json")
            self.send_header("content-length", str(len(salida)))
            self.end_headers()
            self.wfile.write(salida)

        def log_message(self, *a):
            pass

    servidor = HTTPServer(("127.0.0.1", 0), Simulada)
    threading.Thread(target=servidor.serve_forever, daemon=True).start()
    cliente = anthropic.Anthropic(api_key="prueba", base_url=f"http://127.0.0.1:{servidor.server_port}",
                                  max_retries=0, http_client=anthropic.DefaultHttpxClient(trust_env=False))
    yield cliente, guion, recibidas
    servidor.shutdown()


def pedir(api, texto="ordena por nombre", **kw):
    return asistente.conversar(api[0], [{"rol": "usuario", "texto": texto}], aplicar(analiza(TABLA)), **kw)


def test_propone_operaciones_y_corrige_las_invalidas(api):
    _, guion, recibidas = api
    guion += [(200, respuesta([uso(1, "ordenar", {"columna": "Nombre", "sentido": "asc"}),
                               uso(2, "eliminar_columna", {"columna": "inventada"})], "tool_use")),
              (200, respuesta([{"type": "text", "text": "Revisa el cambio."}], "end_turn"))]
    salida = pedir(api)
    assert salida["respuesta"] == "Revisa el cambio."
    assert [o["tipo"] for o in salida["operaciones"]] == ["ordenar"]
    resultados = recibidas[1]["messages"][-1]["content"]
    assert [r.get("is_error", False) for r in resultados] == [False, True]


def test_no_se_envian_filas(api):
    _, guion, recibidas = api
    guion.append((200, respuesta([{"type": "text", "text": "¿Qué columna?"}], "end_turn")))
    pedir(api)
    enviado = json.dumps(recibidas[0], ensure_ascii=False)
    for dato in ("Ana Soler", "Luis Roca", "Valencia", "Archivo"):
        assert dato not in enviado


def test_compartir_valores_excluye_columnas_personales():
    contexto = asistente.contexto(aplicar(analiza(TABLA)), compartir_valores=True)
    valores = {c["nombre"]: c.get("valores") for c in contexto["columnas"]}
    assert valores["Nombre"] is None
    assert valores["Provincia"] == ["Alicante", "Valencia"]


@pytest.mark.parametrize("estado,esperado", [(401, 503), (429, 429), (500, 502)])
def test_errores_de_la_api(api, estado, esperado):
    api[1].append((estado, {"type": "error", "error": {"type": "x", "message": "x"}}))
    with pytest.raises(asistente.ErrorIA) as error:
        pedir(api)
    assert error.value.codigo == esperado


def test_negativa_y_respuesta_cortada(api):
    api[1].extend([(200, respuesta([], "refusal")), (200, respuesta([], "max_tokens"))])
    assert pedir(api)["operaciones"] == []
    assert "pasos más pequeños" in pedir(api)["respuesta"]


def test_columnas_de_categoria_especial_no_se_comparten():
    datos = aplicar(analiza("Diagnóstico;Baja médica\nAsma;Sí\nDiabetes;No\n"))
    assert all("valores" not in c for c in asistente.contexto(datos, compartir_valores=True)["columnas"])


def test_cada_operacion_es_una_herramienta():
    nombres = {h["name"] for h in asistente.herramientas()}
    assert {"unir_columnas", "eliminar_filas", "ordenar"} <= nombres
