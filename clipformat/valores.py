"""Funciones puras que interpretan un único valor. No saben nada de columnas ni de la web."""
import re
import unicodedata
from collections import defaultdict
from datetime import date, timedelta

VERDADEROS = {"1": "1/0", "true": "true/false", "verdadero": "verdadero/falso",
              "si": "si/no", "sí": "si/no", "s": "s/n", "yes": "yes/no", "y": "y/n"}
FALSOS = {"0": "1/0", "false": "true/false", "falso": "verdadero/falso",
          "no": "si/no", "n": "s/n"}
VACIOS_SEGUROS = {"null", "none", "nan", "nat", "n/a", "#n/a"}
VACIOS_DUDOSOS = {"-", "--", "?", "na", "s/d", "sin dato", "sin datos"}

MESES_ES = ["enero", "febrero", "marzo", "abril", "mayo", "junio", "julio",
            "agosto", "septiembre", "octubre", "noviembre", "diciembre"]
_ALIAS_MESES = [
    "ene enero gener gen january jan", "feb febrero febrer february",
    "mar marzo marc march", "abr abril april apr", "may mayo maig",
    "jun junio juny june", "jul julio juliol july", "ago agosto agost august aug",
    "sep sept septiembre setiembre setembre set september", "oct octubre october",
    "nov noviembre novembre november", "dic diciembre desembre des december dec",
]
MESES = {alias: n for n, grupo in enumerate(_ALIAS_MESES, 1) for alias in grupo.split()}

_FECHA = re.compile(r"(\d{1,4})([-/.])(\d{1,2})\2(\d{1,4})(?:[ T](\d{1,2}:\d{2}(?::\d{2})?))?")
_FECHA_DIA_MES = re.compile(r"(\d{1,2})º?(?:\s+de\s+|\s*[-/. ]\s*)([^\W\d_]{3,12})\.?"
                            r"(?:\s+(?:de|del)\s+|\s*[-/., ]\s*)(\d{4}|\d{2})", re.I)
_FECHA_MES_DIA = re.compile(r"([^\W\d_]{3,12})\.?\s+(\d{1,2}),?\s+(\d{4})", re.I)
_EMAIL = re.compile(r"[^@\s;,<>()]+@[^@\s;,<>()]+\.[A-Za-z]{2,}")
_LETRAS_DNI = "TRWAGMYFPDXBNJZSQVHLCKE"
_PARTICULAS = {"de", "del", "la", "las", "los", "y", "i", "e", "da", "das", "do", "dos", "van", "von", "der"}


# --- Texto ----------------------------------------------------------------

def limpiar_espacios(valor: str) -> str:
    """Recorta y colapsa espacios (incluidos los duros, \\xa0). Respeta los saltos de línea."""
    valor = valor.replace("_x000D_", "").replace("\xa0", " ").replace("\u200b", "")
    return re.sub(r"[ \t]{2,}|\t", " ", valor).strip()


def sin_acentos(valor: str) -> str:
    # La ñ es una letra distinta: "Peña" no es una variante de "Pena".
    valor = valor.replace("ñ", "\0").replace("Ñ", "\0")
    plano = unicodedata.normalize("NFD", valor)
    return "".join(c for c in plano if not unicodedata.combining(c)).replace("\0", "ñ")


def clave(valor: str) -> str:
    """Huella para agrupar variantes: ignora mayúsculas, acentos, espacios y puntuación.

    La puntuación entre dígitos se conserva ("4.5" no es "45") y también + y # ("C++", "C#").
    """
    plano = sin_acentos(valor).casefold()
    plano = re.sub(r"(?<!\d)[^\w+#]|[^\w+#](?!\d)|_", "", plano)
    return plano or valor


def capitalizar_nombre(valor: str) -> str:
    """"GARCÍA DE LA TORRE, ANA" -> "García de la Torre, Ana". Respeta las mezclas como "McCoy"."""
    def palabra(texto: str, primera: bool) -> str:
        if not (texto.islower() or texto.isupper()):
            return texto
        bajo = texto.lower()
        if not primera and bajo in _PARTICULAS:
            return bajo
        return re.sub(r"(^|[-'’])([^\W\d_])", lambda m: m[1] + m[2].upper(), bajo)

    partes = []
    for parte in valor.split(","):
        palabras = parte.split()
        partes.append(" ".join(palabra(p, i == 0) for i, p in enumerate(palabras)))
    return ", ".join(partes)


# --- Sí / No --------------------------------------------------------------

def es_booleano(valor: str) -> str | None:
    """Devuelve el estilo de codificación ('1/0', 's/n'...) o None."""
    v = valor.casefold()
    if v in ("1.0", "0.0"):
        v = v[0]
    return VERDADEROS.get(v) or FALSOS.get(v)


def valor_booleano(valor: str) -> bool:
    v = valor.casefold()
    return v in VERDADEROS or v == "1.0"


# --- Fechas ---------------------------------------------------------------

def partir_fecha(valor: str) -> dict | None:
    """Separa una fecha en sus piezas sin decidir todavía el orden día/mes."""
    m = _FECHA.fullmatch(valor)
    if m:
        a, sep, b, c, hora = m.groups()
        if len(a) == 4 and len(c) <= 2:
            return {"forma": "amd", "a": int(a), "b": int(b), "c": int(c), "hora": hora}
        if len(a) <= 2 and len(c) in (2, 4):
            return {"forma": f"{sep}{len(c)}", "a": int(a), "b": int(b), "c": _anio(c), "hora": hora}
        return None
    m = _FECHA_DIA_MES.fullmatch(valor)
    if m:
        dia, mes, anio = m.groups()
    else:
        m = _FECHA_MES_DIA.fullmatch(valor)
        if not m:
            return None
        mes, dia, anio = m.groups()
    numero = MESES.get(sin_acentos(mes).casefold())
    if not numero:
        return None
    return {"forma": "texto", "a": int(dia), "b": numero, "c": _anio(anio), "hora": None}


def _anio(texto: str) -> int:
    anio = int(texto)
    if len(texto) == 2:
        anio += 2000 if anio < 70 else 1900
    return anio


def es_ambigua(partes: dict) -> bool:
    a, b = partes["a"], partes["b"]
    return partes["forma"] not in ("amd", "texto") and a <= 12 and b <= 12 and a != b


def construir_fecha(partes: dict, orden: str | None) -> date | None:
    a, b, c = partes["a"], partes["b"], partes["c"]
    if partes["forma"] == "amd":
        anio, mes, dia = a, b, c
    elif partes["forma"] == "texto":
        anio, mes, dia = c, b, a
    else:
        if a > 12:
            orden = "dmy"
        elif b > 12:
            orden = "mdy"
        elif a == b:
            orden = "dmy"
        if orden is None:
            return None
        anio, dia, mes = (c, a, b) if orden == "dmy" else (c, b, a)
    try:
        return date(anio, mes, dia)
    except ValueError:
        return None


def fecha_de_serie(valor: str) -> date | None:
    """Número de serie de Excel (45901 -> 01/09/2025). Solo tiene sentido en columnas de fecha."""
    m = re.fullmatch(r"(\d{5})(\.0+)?", valor)
    if not m or not 20000 <= int(m[1]) <= 60000:
        return None
    return date(1899, 12, 30) + timedelta(days=int(m[1]))


def escribir_fecha(fecha: date, formato: str) -> str:
    if formato == "largo":
        return f"{fecha.day} de {MESES_ES[fecha.month - 1]} de {fecha.year}"
    return fecha.strftime({"es": "%d/%m/%Y", "iso": "%Y-%m-%d", "usa": "%m/%d/%Y"}[formato])


def evidencia_orden(valores) -> dict[str, str | None]:
    """Orden día/mes por forma de escritura, deducido de los valores que no admiten duda."""
    vistos = defaultdict(set)
    for x in valores:
        p = partir_fecha(x)
        if p and p["forma"] not in ("amd", "texto"):
            vistos[p["forma"]]
            if p["a"] > 12:
                vistos[p["forma"]].add("dmy")
            if p["b"] > 12:
                vistos[p["forma"]].add("mdy")
    return {f: (next(iter(o)) if len(o) == 1 else None) for f, o in vistos.items()}


# --- Números y documentos -------------------------------------------------

def partir_numero(valor: str, decimal: str | None = None) -> tuple[str, str | None] | None:
    """Devuelve (número con punto decimal, separador decimal detectado) o None.

    Los códigos con ceros a la izquierda y los casos ambiguos ("1.234") devuelven None
    salvo que `decimal` resuelva la duda.
    """
    v = valor.replace("€", "").replace("$", "").replace(" ", "")
    if not re.fullmatch(r"[+-]?\d[\d.,]*", v):
        return None
    signo = "-" if v[0] == "-" else ""
    v = v.lstrip("+-")
    if re.match(r"0\d", v):
        return None
    puntos, comas = v.count("."), v.count(",")
    if puntos and comas:
        dec = "." if v.rfind(".") > v.rfind(",") else ","
        miles = "," if dec == "." else "."
        entero, _, fraccion = v.rpartition(dec)
        if miles in fraccion or not re.fullmatch(rf"\d{{1,3}}(\{miles}\d{{3}})+", entero):
            return None
        return f"{signo}{entero.replace(miles, '')}.{fraccion}", dec
    if puntos + comas == 0:
        return signo + v, None
    sep = "." if puntos else ","
    trozos = v.split(sep)
    if len(trozos) > 2:  # 1.234.567 -> miles
        if all(len(t) == 3 for t in trozos[1:]):
            return signo + "".join(trozos), None
        return None
    entero, fraccion = trozos
    if not fraccion:
        return None
    if len(fraccion) == 3 and entero != "0":  # ambiguo: ¿miles o decimales?
        if decimal is None:
            return None
        if decimal != sep:
            return signo + entero + fraccion, None
    return f"{signo}{entero}.{fraccion}", sep


def es_email(valor: str) -> bool:
    return bool(_EMAIL.fullmatch(valor))


def normalizar_documento(valor: str) -> str:
    return re.sub(r"[ .\-/]", "", valor).upper()


def dni_valido(valor: str) -> bool:
    v = normalizar_documento(valor)
    if not re.fullmatch(r"(\d{8}|[XYZ]\d{7})[A-Z]", v):
        return False
    numero = v[:-1].translate(str.maketrans("XYZ", "012"))
    return _LETRAS_DNI[int(numero) % 23] == v[-1]


def cif_valido(valor: str) -> bool:
    v = normalizar_documento(valor)
    if not re.fullmatch(r"[ABCDEFGHJNPQRSUVW]\d{7}[0-9A-J]", v):
        return False
    cifras = [int(c) for c in v[1:8]]
    suma = sum(cifras[1::2]) + sum(sum(divmod(2 * c, 10)) for c in cifras[0::2])
    control = (10 - suma % 10) % 10
    validos = {str(control), "JABCDEFGHI"[control]}
    if v[0] in "PQRSWN":
        validos = {"JABCDEFGHI"[control]}
    elif v[0] in "ABEH":
        validos = {str(control)}
    return v[-1] in validos
