import pytest
from conftest import analiza

from clipformat import operaciones
from clipformat.aplicar import aplicar

TABLA = "nombre;apellidos;horas;alta\nAna;Soler;9;15/03/2025\nLuis;Roca;100;01/04/2025\nLuis;Roca;100;01/04/2025\n"


def hacer(*lista, texto=TABLA):
    return aplicar(analiza(texto), {}, [{"tipo": t, "params": p} for t, p in lista])


def test_unir_y_dividir_columnas():
    r = hacer(("unir_columnas", {"columnas": ["nombre", "apellidos"], "nombre": "persona", "conservar": "no"}),
              ("dividir_columna", {"columna": "persona", "separador": " ", "nombre_1": "n", "nombre_2": "a"}))
    assert r.columnas == ["n", "a", "horas", "alta"]
    assert r.datos["a"][:2] == ["Soler", "Roca"]


def test_condiciones_numericas_y_no_alfabeticas():
    r = hacer(("eliminar_filas", {"columna": "horas", "operador": "mayor", "valor": "20"}))
    assert [r.datos["nombre"][i] for i in r.filas] == ["Ana"] and r.filas_eliminadas == 2


def test_fecha_duplicados_y_orden():
    r = hacer(("extraer_de_fecha", {"columna": "alta", "parte": "anio", "nombre": "año"}),
              ("quitar_duplicados", {"columnas": ["nombre", "apellidos"]}),
              ("ordenar", {"columna": "nombre", "sentido": "desc"}))
    assert [r.datos["nombre"][i] for i in r.filas] == ["Luis", "Ana"]
    assert r.datos["año"][0] == "2025"


def test_un_cambio_imposible_se_informa_y_no_rompe_los_demas():
    r = hacer(("eliminar_columna", {"columna": "no existe"}), ("renombrar_columna", {"columna": "horas", "nuevo_nombre": "h"}))
    assert [e["indice"] for e in r.errores] == [0]
    assert "h" in r.columnas


@pytest.mark.parametrize("op", [
    {"tipo": "borrar_todo", "params": {}},
    {"tipo": "renombrar_columna", "params": {"columna": "a", "nuevo_nombre": "b"}},
    {"tipo": "unir_columnas", "params": {"columnas": ["a"], "nombre": "c"}},
    {"tipo": "cambiar_mayusculas", "params": {"columna": "a", "modo": "inventado"}},
])
def test_validacion(op):
    with pytest.raises(ValueError):
        operaciones.validar(op, ["a", "b"])


def test_el_registro_usa_la_fila_original():
    r = aplicar(analiza("x;y\n a ;1\n"))
    assert r.cambios == [(2, "x", " a ", "a", "espacios")]


def test_cada_operacion_del_catalogo_tiene_lo_que_necesita_la_web():
    for spec in operaciones.catalogo():
        assert spec["etiqueta"] and spec["plantilla"]
        for p in spec["parametros"]:
            assert "{" + p["nombre"] + "}" in spec["plantilla"] or p["clase"] in {"opcion", "texto", "columnas", "nombre"}
