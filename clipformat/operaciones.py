"""Operaciones que el usuario (a mano o mediante el asistente) puede añadir.

Cada una se declara una sola vez: de aquí salen el formulario web, las herramientas de la IA,
las recetas y la ejecución. Para crear otra basta con una función decorada con `@operacion`.
"""
import re
from dataclasses import dataclass

from . import valores as v
from .tipos.territorio import PROVINCIAS, normalizar_cp

MAX_TEXTO = 200


@dataclass(frozen=True)
class P:
    """Parámetro. clase: columna | columnas | texto | nombre (de columna nueva) | opcion."""
    nombre: str
    etiqueta: str
    clase: str = "texto"
    opciones: tuple = ()          # ((valor, etiqueta), ...)
    obligatorio: bool = True
    defecto: str = ""


@dataclass(frozen=True)
class Operacion:
    clave: str
    etiqueta: str
    descripcion: str
    plantilla: str
    parametros: tuple
    funcion: object = None


OPERACIONES: dict[str, Operacion] = {}


def operacion(clave, etiqueta, descripcion, plantilla, *parametros):
    def registrar(funcion):
        OPERACIONES[clave] = Operacion(clave, etiqueta, descripcion, plantilla, parametros, funcion)
        return funcion

    return registrar


OPERADORES = (
    ("igual", "es igual a"), ("distinto", "es distinto de"), ("contiene", "contiene"),
    ("empieza_por", "empieza por"), ("termina_en", "termina en"), ("vacio", "está vacío"),
    ("no_vacio", "no está vacío"), ("mayor", "es mayor que"), ("menor", "es menor que"),
    ("mayor_igual", "es mayor o igual que"), ("menor_igual", "es menor o igual que"),
)


def validar(operacion_: dict, columnas: list[str]) -> tuple[Operacion, dict, list[str]]:
    """Comprueba una operación y devuelve (definición, parámetros limpios, columnas resultantes)."""
    if not isinstance(operacion_, dict) or operacion_.get("tipo") not in OPERACIONES:
        raise ValueError("Operación desconocida.")
    spec = OPERACIONES[operacion_["tipo"]]
    recibidos = operacion_.get("params") or {}
    if not isinstance(recibidos, dict):
        raise ValueError("Parámetros no válidos.")
    limpios, resultantes = {}, list(columnas)
    for p in spec.parametros:
        valor = recibidos.get(p.nombre)
        valor = p.defecto if valor is None else valor
        if p.clase == "columnas":
            if not isinstance(valor, list) or not valor or not all(c in columnas for c in valor):
                raise ValueError(f"{spec.etiqueta}: elige columnas que existan.")
            limpios[p.nombre] = list(dict.fromkeys(valor))
            continue
        if not isinstance(valor, (str, int, float)):
            raise ValueError(f"{spec.etiqueta}: valor no válido en «{p.etiqueta}».")
        valor = str(valor)
        if p.clase == "columna" and valor not in columnas:
            raise ValueError(f"{spec.etiqueta}: la columna «{valor}» no existe.")
        if p.clase == "opcion" and valor not in [o for o, _ in p.opciones]:
            raise ValueError(f"{spec.etiqueta}: opción no válida en «{p.etiqueta}».")
        if p.clase == "nombre":
            valor = " ".join(valor.split())
        if len(valor) > MAX_TEXTO or (p.obligatorio and valor == ""):
            raise ValueError(f"{spec.etiqueta}: rellena «{p.etiqueta}» (máximo {MAX_TEXTO} caracteres).")
        if p.clase == "nombre":
            anterior = limpios.get("columna") if spec.clave == "renombrar_columna" else None
            if valor in resultantes and valor != anterior:
                raise ValueError(f"{spec.etiqueta}: ya hay una columna llamada «{valor}».")
            resultantes.append(valor)
        limpios[p.nombre] = valor

    if spec.clave == "eliminar_columna":
        resultantes.remove(limpios["columna"])
    elif spec.clave == "renombrar_columna":
        resultantes.remove(limpios["nuevo_nombre"])
        resultantes[resultantes.index(limpios["columna"])] = limpios["nuevo_nombre"]
    elif spec.clave == "dividir_columna" and limpios["conservar"] == "no":
        resultantes.remove(limpios["columna"])
    elif spec.clave == "unir_columnas":
        if len(limpios["columnas"]) < 2:
            raise ValueError("Unir columnas: elige al menos dos.")
        if limpios["conservar"] == "no":
            resultantes = [c for c in resultantes if c not in limpios["columnas"]]
    return spec, limpios, resultantes


def ejecutar(trabajo, operacion_: dict) -> None:
    spec, params, _ = validar(operacion_, trabajo.columnas)
    spec.funcion(trabajo, params)


def _comparable(texto: str, opciones: dict):
    """Número o fecha; None si el texto no se puede ordenar."""
    decimal = "." if opciones.get("decimal") == "." else ","
    n = v.partir_numero(texto.replace("%", "").strip(), decimal)
    if n:
        return ("n", float(n[0]))
    partes = v.partir_fecha(texto.strip())
    fecha = v.construir_fecha(partes, "mdy" if opciones.get("fecha") == "usa" else "dmy") if partes else None
    return ("f", fecha.toordinal()) if fecha else None


def condicion(operador: str, valor: str, opciones: dict):
    """Devuelve un predicado sobre el texto de una celda."""
    buscado = valor.strip().casefold()
    simples = {
        "igual": lambda x: x.strip().casefold() == buscado,
        "distinto": lambda x: x.strip().casefold() != buscado,
        "contiene": lambda x: buscado in x.casefold(),
        "empieza_por": lambda x: x.strip().casefold().startswith(buscado),
        "termina_en": lambda x: x.strip().casefold().endswith(buscado),
        "vacio": lambda x: not x.strip(),
        "no_vacio": lambda x: bool(x.strip()),
    }
    if operador in simples:
        if operador in ("contiene", "empieza_por", "termina_en") and not buscado:
            raise ValueError("Escribe el valor de la condición.")
        return simples[operador]
    limite = _comparable(valor, opciones)
    if limite is None:
        raise ValueError("Para comparar «mayor/menor» hace falta un número o una fecha.")
    comparar = {"mayor": "__gt__", "menor": "__lt__", "mayor_igual": "__ge__", "menor_igual": "__le__"}[operador]

    def cumple(x):
        c = _comparable(x, opciones)
        return bool(c and c[0] == limite[0] and getattr(c[1], comparar)(limite[1]))

    return cumple


_COLUMNA = P("columna", "Columna", "columna")
_CONDICION = P("operador", "Condición", "opcion", OPERADORES, defecto="igual")
_VALOR = P("valor", "Valor", obligatorio=False)
_SI_NO = (("no", "No"), ("si", "Sí"))


@operacion("reemplazar_valor", "Buscar y reemplazar", "Cambia un dato por otro en una columna.",
           "En «{columna}», cambiar «{buscar}» por «{nuevo}» ({modo})",
           _COLUMNA, P("buscar", "Buscar"), P("nuevo", "Cambiar por", obligatorio=False),
           P("modo", "Coincidencia", "opcion", (("celda", "celda completa"), ("parte", "parte del texto")),
             defecto="celda"))
def reemplazar_valor(t, p):
    if p["modo"] == "celda":
        buscado = p["buscar"].strip().casefold()
        funcion = lambda x: p["nuevo"] if x.strip().casefold() == buscado else x
    else:
        patron = re.compile(re.escape(p["buscar"]), re.I)
        funcion = lambda x: patron.sub(lambda _: p["nuevo"], x)
    t.transformar(p["columna"], funcion, "reemplazar_valor")


@operacion("reemplazo_condicional", "Rellenar según una condición",
           "Si una columna cumple una condición, escribe un valor en otra (o en la misma).",
           "Si «{si_columna}» {operador} «{valor}», poner «{nuevo}» en «{en_columna}»",
           P("si_columna", "Si la columna", "columna"), _CONDICION, _VALOR,
           P("en_columna", "Escribir en", "columna"), P("nuevo", "Nuevo valor", obligatorio=False))
def reemplazo_condicional(t, p):
    cumple = condicion(p["operador"], p["valor"], t.opciones)
    origen = t.datos[p["si_columna"]]
    for i in [i for i in t.filas if cumple(origen[i])]:
        t.poner(i, p["en_columna"], p["nuevo"], "reemplazo_condicional")


@operacion("cambiar_mayusculas", "Mayúsculas y minúsculas", "Cambia las mayúsculas de una columna.",
           "Poner «{columna}» en {modo}", _COLUMNA,
           P("modo", "Estilo", "opcion", (("mayusculas", "MAYÚSCULAS"), ("minusculas", "minúsculas"),
                                          ("nombre", "Nombre Propio"), ("frase", "Tipo frase")), defecto="nombre"))
def cambiar_mayusculas(t, p):
    funciones = {"mayusculas": str.upper, "minusculas": str.lower,
                 "nombre": lambda x: v.capitalizar_nombre(x.lower()),
                 "frase": lambda x: x[:1].upper() + x[1:].lower()}
    t.transformar(p["columna"], funciones[p["modo"]], "cambiar_mayusculas")


@operacion("rellenar_vacios", "Rellenar celdas vacías", "Escribe un valor en las celdas vacías de una columna.",
           "Rellenar los vacíos de «{columna}» con «{valor}»", _COLUMNA, P("valor", "Valor"))
def rellenar_vacios(t, p):
    t.transformar(p["columna"], lambda x: x if x.strip() else p["valor"], "rellenar_vacios")


@operacion("renombrar_columna", "Cambiar el nombre de una columna", "Renombra una columna.",
           "Renombrar «{columna}» como «{nuevo_nombre}»", _COLUMNA, P("nuevo_nombre", "Nuevo nombre", "nombre"))
def renombrar_columna(t, p):
    if p["nuevo_nombre"] != p["columna"]:
        t.renombrar(p["columna"], p["nuevo_nombre"])


@operacion("eliminar_columna", "Eliminar una columna", "Quita una columna entera.",
           "Eliminar la columna «{columna}»", _COLUMNA)
def eliminar_columna(t, p):
    t.quitar(p["columna"], "eliminar_columna")


@operacion("dividir_columna", "Dividir una columna",
           "Parte cada celda en dos por el primer separador (p. ej. «Apellidos, Nombre»).",
           "Dividir «{columna}» por «{separador}» en «{nombre_1}» y «{nombre_2}»",
           _COLUMNA, P("separador", "Separador", defecto=", "), P("nombre_1", "Primera columna", "nombre"),
           P("nombre_2", "Segunda columna", "nombre"),
           P("conservar", "Conservar la original", "opcion", _SI_NO, defecto="no"))
def dividir_columna(t, p):
    partes = {i: t.datos[p["columna"]][i].partition(p["separador"]) for i in t.filas}
    t.crear(p["nombre_1"], lambda i: partes[i][0].strip(), "texto", p["columna"], "dividir_columna")
    t.crear(p["nombre_2"], lambda i: partes[i][2].strip(), "texto", p["nombre_1"], "dividir_columna")
    if p["conservar"] == "no":
        t.quitar(p["columna"], "dividir_columna")


@operacion("unir_columnas", "Unir columnas", "Junta el texto de varias columnas en una nueva.",
           "Unir {columnas} en «{nombre}»",
           P("columnas", "Columnas (en orden)", "columnas"), P("separador", "Separador", obligatorio=False, defecto=" "),
           P("nombre", "Nombre de la nueva", "nombre"),
           P("conservar", "Conservar las originales", "opcion", _SI_NO, defecto="si"))
def unir_columnas(t, p):
    origen = [t.datos[c] for c in p["columnas"]]
    t.crear(p["nombre"], lambda i: p["separador"].join(c[i].strip() for c in origen if c[i].strip()),
            "texto", p["columnas"][-1], "unir_columnas")
    if p["conservar"] == "no":
        for columna in p["columnas"]:
            t.quitar(columna, "unir_columnas")


@operacion("reordenar_nombre", "«Apellidos, Nombre» → «Nombre Apellidos»",
           "Da la vuelta a los nombres escritos con coma.",
           "Escribir «{columna}» como Nombre Apellidos", _COLUMNA)
def reordenar_nombre(t, p):
    def invertir(x):
        apellidos, coma, nombre = x.partition(",")
        return f"{nombre.strip()} {apellidos.strip()}" if coma and nombre.strip() else x

    t.transformar(p["columna"], invertir, "reordenar_nombre")


@operacion("extraer_de_fecha", "Sacar año o mes de una fecha", "Crea una columna con parte de una fecha.",
           "Sacar {parte} de «{columna}» en «{nombre}»", _COLUMNA,
           P("parte", "Parte", "opcion", (("anio", "el año"), ("mes", "el número de mes"),
                                          ("nombre_mes", "el nombre del mes"), ("trimestre", "el trimestre")),
             defecto="anio"), P("nombre", "Nombre de la nueva", "nombre"))
def extraer_de_fecha(t, p):
    orden = "mdy" if t.opciones.get("fecha") == "usa" else "dmy"

    def parte(i):
        texto = t.datos[p["columna"]][i].strip()
        partes = v.partir_fecha(texto.split(" ")[0] if re.match(r"\d\S* \d{1,2}:", texto) else texto)
        fecha = v.construir_fecha(partes, orden) if partes else None
        if not fecha:
            return ""
        return {"anio": str(fecha.year), "mes": str(fecha.month), "nombre_mes": v.MESES_ES[fecha.month - 1],
                "trimestre": f"T{(fecha.month - 1) // 3 + 1}"}[p["parte"]]

    t.crear(p["nombre"], parte, "numero" if p["parte"] in ("anio", "mes") else "texto",
            p["columna"], "extraer_de_fecha")


@operacion("provincia_desde_cp", "Obtener la provincia del código postal",
           "Crea una columna con la provincia que corresponde a cada código postal español.",
           "Sacar la provincia de «{columna}» en «{nombre}»",
           P("columna", "Columna con el código postal", "columna"), P("nombre", "Nombre de la nueva", "nombre",
                                                                     defecto="Provincia"))
def provincia_desde_cp(t, p):
    def provincia(i):
        cp = normalizar_cp(t.datos[p["columna"]][i].strip())
        return PROVINCIAS[cp[:2]] if cp else ""

    t.crear(p["nombre"], provincia, "provincia", p["columna"], "provincia_desde_cp")


@operacion("eliminar_filas", "Eliminar filas según una condición", "Quita las filas que cumplan la condición.",
           "Eliminar las filas donde «{columna}» {operador} «{valor}»", _COLUMNA, _CONDICION, _VALOR)
def eliminar_filas(t, p):
    cumple = condicion(p["operador"], p["valor"], t.opciones)
    t.quitar_filas([i for i in t.filas if cumple(t.datos[p["columna"]][i])], "eliminar_filas")


@operacion("quitar_duplicados", "Quitar filas repetidas",
           "Conserva la primera fila de cada combinación de las columnas elegidas.",
           "Quitar filas que repitan {columnas}", P("columnas", "Columnas que identifican la fila", "columnas"))
def quitar_duplicados(t, p):
    vistas, repetidas = set(), []
    for i in t.filas:
        huella = tuple(t.datos[c][i].strip().casefold() for c in p["columnas"])
        if not any(huella):
            continue                 # sin datos en esas columnas no se puede afirmar que se repita
        if huella in vistas:
            repetidas.append(i)
        vistas.add(huella)
    t.quitar_filas(repetidas, "quitar_duplicados")


@operacion("ordenar", "Ordenar las filas", "Ordena la tabla por una columna (los vacíos quedan al final).",
           "Ordenar por «{columna}» ({sentido})", _COLUMNA,
           P("sentido", "Sentido", "opcion", (("asc", "de menor a mayor"), ("desc", "de mayor a menor")),
             defecto="asc"))
def ordenar(t, p):
    columna = t.datos[p["columna"]]

    def llave(i):
        c = _comparable(columna[i], t.opciones)
        return (0, c[1], "") if c else (1, 0, v.sin_acentos(columna[i]).casefold())

    llenas = sorted((i for i in t.filas if columna[i].strip()), key=llave, reverse=p["sentido"] == "desc")
    t.filas = llenas + [i for i in t.filas if not columna[i].strip()]
    t.registrar(None, p["columna"], "", f"(tabla ordenada: {p['sentido']})", "ordenar")


def catalogo() -> list[dict]:
    return [{"clave": o.clave, "etiqueta": o.etiqueta, "descripcion": o.descripcion, "plantilla": o.plantilla,
             "parametros": [{"nombre": p.nombre, "etiqueta": p.etiqueta, "clase": p.clase,
                             "opciones": p.opciones, "obligatorio": p.obligatorio, "defecto": p.defecto}
                            for p in o.parametros]}
            for o in OPERACIONES.values()]
