import io

import pytest
from openpyxl import Workbook

from clipformat.lectura import leer_tabla


def test_todo_se_lee_como_texto():
    t = leer_tabla(b"cp;n\n08001;1.0\n46022;2\n", "t.csv")
    assert t.datos["cp"].tolist() == ["08001", "46022"]
    assert t.datos["n"].tolist() == ["1.0", "2"]


@pytest.mark.parametrize("separador", [";", ",", "\t", "|"])
def test_detecta_separador_y_cp1252(separador):
    t = leer_tabla(f"año{separador}b\n1{separador}ñ\n".encode("cp1252"), "t.csv")
    assert list(t.datos.columns) == ["año", "b"] and t.datos.iloc[0, 1] == "ñ"


def test_excel():
    libro = Workbook()
    libro.active.append(["n", "f"])
    libro.active.append([True, 2.0])
    salida = io.BytesIO()
    libro.save(salida)
    assert leer_tabla(salida.getvalue(), "t.xlsx").datos.iloc[0].tolist() == ["True", "2"]


@pytest.mark.parametrize("contenido,nombre", [(b"", "a.csv"), (b"a;b\n", "a.csv"), (b"x", "a.pdf"), (b"x", "a.xlsx")])
def test_archivos_no_validos(contenido, nombre):
    with pytest.raises(ValueError):
        leer_tabla(contenido, nombre)
