"""Lectura de CSV/XLSX. Todo se lee como texto: no se pierden ceros a la izquierda ni tipos mixtos."""
import csv
import io
import zipfile
from dataclasses import dataclass, field
from datetime import date, datetime
from pathlib import Path

import pandas as pd

from . import config


SIN_DELIMITADOR = "\x1f"  # archivos de una sola columna: no partir por comas


@dataclass
class Tabla:
    datos: pd.DataFrame                  # todas las celdas son str ("" = vacío)
    nombre: str
    delimitador: str = ";"
    hojas: list[str] = field(default_factory=list)
    hoja: str | None = None
    primera_fila: int = 2                # nº de fila del primer registro en el archivo
    avisos: list[str] = field(default_factory=list)


def _texto(valor) -> str:
    if valor is None:
        return ""
    if isinstance(valor, bool):
        return "True" if valor else "False"
    if isinstance(valor, datetime):
        if (valor.hour, valor.minute, valor.second) == (0, 0, 0):
            return valor.strftime("%Y-%m-%d")
        return valor.strftime("%Y-%m-%d %H:%M:%S")
    if isinstance(valor, date):
        return valor.isoformat()
    if isinstance(valor, float) and valor.is_integer():
        return str(int(valor))
    return str(valor)


def _decodificar(contenido: bytes) -> str:
    if contenido.startswith((b"\xff\xfe", b"\xfe\xff")):
        return contenido.decode("utf-16")
    try:
        return contenido.decode("utf-8-sig")
    except UnicodeDecodeError:
        return contenido.decode("cp1252", errors="replace")


def _delimitador(texto: str) -> str:
    """Elige el separador que produce filas más regulares."""
    mejor, mejor_puntos = SIN_DELIMITADOR, (0.0, 0)
    for sep in (";", ",", "\t", "|"):
        filas = []
        for fila in csv.reader(io.StringIO(texto[:65536]), delimiter=sep):
            filas.append(len(fila))
            if len(filas) == 50:
                break
        if not filas or filas[0] < 2:
            continue
        puntos = (sum(n == filas[0] for n in filas) / len(filas), filas[0])
        if puntos > mejor_puntos:
            mejor, mejor_puntos = sep, puntos
    return mejor


def _limitar(filas):
    salida = []
    for fila in filas:
        if len(salida) > config.MAX_FILAS:
            raise ValueError(f"El archivo supera el máximo de {config.MAX_FILAS} filas.")
        if len(fila) > config.MAX_COLUMNAS * 2:
            raise ValueError(f"El archivo supera el máximo de {config.MAX_COLUMNAS} columnas.")
        salida.append(fila)
    return salida


def _construir(filas: list[list[str]], tabla: Tabla) -> Tabla:
    inicio = 0
    while inicio < len(filas) and not any(c.strip() for c in filas[inicio]):
        inicio += 1
    if len(filas) - inicio < 2:
        raise ValueError("El archivo está vacío o solo contiene la cabecera.")

    cabecera, cuerpo = filas[inicio], filas[inicio + 1:]
    while cuerpo and not any(c.strip() for c in cuerpo[-1]):
        cuerpo.pop()

    ancho = max(len(f) for f in [cabecera, *cuerpo])
    cabecera = cabecera + [""] * (ancho - len(cabecera))
    cuerpo = [f + [""] * (ancho - len(f)) for f in cuerpo]
    # Columnas sin nombre y sin datos: relleno típico de Excel.
    utiles = [i for i in range(ancho) if cabecera[i].strip() or any(f[i].strip() for f in cuerpo)]
    if len(utiles) > config.MAX_COLUMNAS:
        raise ValueError(f"El archivo supera el máximo de {config.MAX_COLUMNAS} columnas.")

    nombres: list[str] = []
    for i in utiles:
        base = " ".join(cabecera[i].split()) or f"Columna {i + 1}"
        nombre, n = base, 2
        while nombre in nombres:
            nombre, n = f"{base} ({n})", n + 1
        if nombre != base:
            tabla.avisos.append(f"Había dos columnas llamadas '{base}'; la segunda es '{nombre}'.")
        nombres.append(nombre)

    tabla.datos = pd.DataFrame([[f[i] for i in utiles] for f in cuerpo], columns=nombres, dtype=object)
    tabla.primera_fila = inicio + 2
    return tabla


def leer_tabla(origen: bytes | str | Path, nombre: str | None = None, hoja: str | None = None) -> Tabla:
    """Carga un CSV o XLSX desde bytes o desde una ruta."""
    if isinstance(origen, (str, Path)):
        ruta = Path(origen)
        nombre, origen = nombre or ruta.name, ruta.read_bytes()
    nombre = nombre or "datos.csv"
    if len(origen) > config.MAX_BYTES:
        raise ValueError(f"El archivo supera los {config.MAX_BYTES // 1024 // 1024} MB.")

    extension = Path(nombre).suffix.lower()
    tabla = Tabla(pd.DataFrame(), nombre)

    if extension in (".csv", ".tsv", ".txt"):
        texto = _decodificar(origen)
        tabla.delimitador = _delimitador(texto)
        try:
            filas = _limitar(csv.reader(io.StringIO(texto, newline=""), delimiter=tabla.delimitador))
        except csv.Error as error:
            raise ValueError(f"CSV mal formado: {error}") from error
    elif extension in (".xlsx", ".xlsm"):
        from openpyxl import load_workbook

        try:
            with zipfile.ZipFile(io.BytesIO(origen)) as z:
                if sum(i.file_size for i in z.infolist()) > config.MAX_DESCOMPRIMIDO:
                    raise ValueError("El libro es demasiado grande al descomprimirlo.")
            libro = load_workbook(io.BytesIO(origen), read_only=True, data_only=True)
        except (zipfile.BadZipFile, KeyError, OSError) as error:
            raise ValueError("El archivo no es un Excel válido.") from error
        tabla.hojas = libro.sheetnames
        tabla.hoja = hoja or libro.sheetnames[0]
        if tabla.hoja not in libro.sheetnames:
            raise ValueError(f"La hoja '{hoja}' no existe.")
        filas = _limitar([_texto(c) for c in f] for f in libro[tabla.hoja].iter_rows(values_only=True))
        libro.close()
        tabla.avisos.append("De Excel se leen los valores: fórmulas y formato visual no se conservan.")
    else:
        raise ValueError("Formato no compatible. Usa CSV, TSV o XLSX (los .xls antiguos, guárdalos como .xlsx).")

    return _construir(filas, tabla)
