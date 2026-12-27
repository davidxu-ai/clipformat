"""Exportación a CSV, Excel (con fechas y números de verdad) e informe de cambios."""
import csv
import io
import re
from datetime import date

from openpyxl import Workbook
from openpyxl.cell import WriteOnlyCell
from openpyxl.cell.cell import ILLEGAL_CHARACTERS_RE
from openpyxl.styles import Alignment, Font, PatternFill
from openpyxl.utils import get_column_letter

from . import valores as v
from .resumen import etiqueta_regla

_PELIGROSO = re.compile(r"^([=@\t\r]|[+-](?![\d .,€%]*$))")
_CABECERA = {"font": Font(bold=True, color="FFFFFF"), "fill": PatternFill("solid", fgColor="1F4E46"),
             "alignment": Alignment(vertical="center")}


def _seguro_csv(valor: str) -> str:
    """Evita que Excel ejecute como fórmula un texto del archivo (inyección CSV)."""
    return "'" + valor if _PELIGROSO.match(valor) else valor


def exportar_csv(columnas, filas, separador: str = ";") -> bytes:
    salida = io.StringIO(newline="")
    escritor = csv.writer(salida, delimiter=separador)
    escritor.writerow(_seguro_csv(c) for c in columnas)
    for fila in filas:
        escritor.writerow(_seguro_csv(x) for x in fila)
    return salida.getvalue().encode("utf-8-sig")


# --- Conversión de texto ya normalizado a tipos de Excel --------------------

def _numero(texto, decimal):
    limpio = re.sub(r"[€% ]", "", texto)
    r = v.partir_numero(limpio, "." if decimal == "," else ",")
    if not r or len(r[0].lstrip("-").replace(".", "")) > 15:    # Excel pierde precisión a partir de 15 cifras
        return None
    return float(r[0]) if "." in r[0] else int(r[0])


def _conversor(tipo: str, opciones: dict, muestra: list[str]):
    """Devuelve f(texto) -> (valor, formato) | None para las columnas que Excel puede calcular."""
    decimal = opciones["decimal"]
    if decimal == "auto":
        comas = sum(bool(re.search(r",\d{1,2}\b", x)) for x in muestra)
        puntos = sum(bool(re.search(r"\.\d{1,2}\b", x)) for x in muestra)
        decimal = "." if puntos > comas else ","

    if tipo == "fecha":
        def fecha(x):
            partes = v.partir_fecha(x)
            valor = v.construir_fecha(partes, "mdy" if opciones["fecha"] == "usa" else "dmy") if partes else None
            if not valor or valor < date(1900, 3, 1) or v.escribir_fecha(valor, opciones["fecha"]) != x:
                return None        # solo lo que ya está normalizado: lo demás se deja como texto
            return valor, 'd" de "mmmm" de "yyyy' if opciones["fecha"] == "largo" else "dd/mm/yyyy"
        return fecha
    if tipo in ("numero", "importe"):
        def numero(x):
            n = _numero(x, decimal)
            if n is None:
                return None
            if tipo == "importe":
                return n, "#,##0.00 €"
            return n, "General"
        return numero
    if tipo == "porcentaje":
        def porcentaje(x):
            n = _numero(x, decimal) if "%" in x else None
            return None if n is None else (n / 100, "0%" if float(n).is_integer() else "0.00%")
        return porcentaje
    return None


def _celda(hoja, valor, formato=None):
    if isinstance(valor, str):
        celda = WriteOnlyCell(hoja, value=ILLEGAL_CHARACTERS_RE.sub("", valor))
        celda.data_type = "s"              # nunca fórmulas
    else:
        celda = WriteOnlyCell(hoja, value=valor)
        celda.number_format = formato
    return celda


def _hoja(libro, nombre, cabecera, filas, conversores=None):
    hoja = libro.create_sheet(nombre)
    filas = list(filas)
    for j, titulo in enumerate(cabecera):
        ancho = max([len(str(titulo)), *(len(str(f[j])) for f in filas[:200])])
        hoja.column_dimensions[get_column_letter(j + 1)].width = min(max(ancho + 3, 10), 60)
    hoja.freeze_panes = "A2"
    if cabecera:
        hoja.auto_filter.ref = f"A1:{get_column_letter(len(cabecera))}{len(filas) + 1}"
    celdas = []
    for titulo in cabecera:
        celda = _celda(hoja, str(titulo))
        for atributo, estilo in _CABECERA.items():
            setattr(celda, atributo, estilo)
        celdas.append(celda)
    hoja.append(celdas)
    for fila in filas:
        celdas = []
        for j, x in enumerate(fila):
            convertido = conversores[j](x) if conversores and conversores[j] and x else None
            celdas.append(_celda(hoja, *convertido) if convertido else _celda(hoja, str(x)))
        hoja.append(celdas)


def _guardar(libro) -> bytes:
    salida = io.BytesIO()
    libro.save(salida)
    return salida.getvalue()


def exportar_xlsx(trabajo) -> bytes:
    conversores = [
        _conversor(trabajo.tipos.get(c), trabajo.opciones, [trabajo.datos[c][i] for i in trabajo.filas[:200]])
        for c in trabajo.columnas
    ]
    libro = Workbook(write_only=True)
    _hoja(libro, "Datos", trabajo.columnas, trabajo.iterar_filas(), conversores)
    return _guardar(libro)


def exportar_informe(cambios: list[tuple], incidencias: list) -> bytes:
    libro = Workbook(write_only=True)
    _hoja(libro, "Cambios", ["Fila original", "Columna", "Antes", "Después", "Tipo de cambio"],
          [["—" if f is None else f, c, a, d, etiqueta_regla(r)] for f, c, a, d, r in cambios])
    _hoja(libro, "Incidencias", ["Columna", "Problema", "Ejemplos", "Nº de filas", "Filas"],
          [[i.columna or "", i.mensaje, " | ".join(i.ejemplos), i.total or "", ", ".join(map(str, i.filas))]
           for i in incidencias])
    return _guardar(libro)
