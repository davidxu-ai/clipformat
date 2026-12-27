"""Utilidades comunes. Todos los datos de las pruebas son inventados."""
from pathlib import Path

import pytest

from clipformat.analisis import analizar
from clipformat.aplicar import aplicar
from clipformat.lectura import leer_tabla

EJEMPLO = Path(__file__).parent.parent / "clipformat" / "static" / "ejemplo.csv"


def analiza(texto: str, **opciones):
    return analizar(leer_tabla(texto.encode(), "t.csv"), opciones or None)


def una_columna(nombre: str, valores: list[str], **opciones):
    """Aplica las correcciones seguras a una columna y devuelve (resultado, informe)."""
    informe = analiza(nombre + ";x\n" + "".join(f"{v};1\n" for v in valores), **opciones)
    return aplicar(informe).datos[nombre], informe


@pytest.fixture
def ejemplo():
    return EJEMPLO.read_bytes()
