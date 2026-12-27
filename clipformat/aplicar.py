"""Construye el resultado: propuestas aceptadas + operaciones del usuario, sobre una copia.

Orden: 1) valores, 2) estructura propuesta (columnas y filas repetidas), 3) operaciones en su orden.
"""
from . import operaciones, valores as v
from .analisis import Informe


class Trabajo:
    """Tabla en edición. Las filas conservan su índice original para poder trazar cada cambio."""

    def __init__(self, informe: Informe):
        datos = informe.tabla.datos
        self.opciones = informe.opciones
        self.primera_fila = informe.tabla.primera_fila
        self.columnas = list(datos.columns)
        self.datos = {c: datos[c].tolist() for c in self.columnas}
        self.total_filas = len(datos)
        self.filas = list(range(self.total_filas))
        self.tipos = {c["nombre"]: c["tipo"] for c in informe.columnas}
        self.origen = {c: c for c in self.columnas}       # nombre actual -> nombre en el archivo
        self.cambios: list[tuple] = []                     # (fila, columna, antes, después, regla)
        self.originales: dict[tuple, str] = {}             # (índice, columna) -> valor inicial
        self.eliminadas: list[str] = []
        self.filas_eliminadas = 0
        self.errores: list[dict] = []

    def registrar(self, i, columna, antes, despues, regla):
        fila = None if i is None else i + self.primera_fila
        self.cambios.append((fila, columna, antes, despues, regla))

    def poner(self, i, columna, nuevo, regla):
        antes = self.datos[columna][i]
        if nuevo != antes:
            self.originales.setdefault((i, columna), antes)
            self.datos[columna][i] = nuevo
            self.registrar(i, columna, antes, nuevo, regla)

    def transformar(self, columna, funcion, regla):
        for i in self.filas:
            self.poner(i, columna, funcion(self.datos[columna][i]), regla)

    def crear(self, nombre, funcion, tipo, despues_de, regla):
        """Añade una columna calculada con `funcion(índice)`."""
        valores = [""] * self.total_filas
        for i in self.filas:
            valores[i] = funcion(i)
        self.datos[nombre] = valores
        self.columnas.insert(self.columnas.index(despues_de) + 1, nombre)
        self.tipos[nombre] = tipo
        self.registrar(None, nombre, "", "(columna nueva)", regla)

    def quitar(self, columna, regla):
        self.columnas.remove(columna)
        del self.datos[columna]
        self.originales = {k: x for k, x in self.originales.items() if k[1] != columna}
        self.eliminadas.append(columna)
        self.registrar(None, columna, "(columna)", "(eliminada)", regla)

    def renombrar(self, columna, nuevo):
        self.columnas[self.columnas.index(columna)] = nuevo
        self.datos[nuevo] = self.datos.pop(columna)
        self.tipos[nuevo] = self.tipos.pop(columna, "texto")
        if columna in self.origen:
            self.origen[nuevo] = self.origen.pop(columna)
        self.originales = {(i, nuevo if c == columna else c): x for (i, c), x in self.originales.items()}
        self.registrar(None, nuevo, columna, nuevo, "renombrar_columna")

    def quitar_filas(self, indices, regla):
        fuera = set(indices) & set(self.filas)
        for i in self.filas:
            if i in fuera:
                self.registrar(i, "(fila)", "(fila)", "(eliminada)", regla)
        self.filas = [i for i in self.filas if i not in fuera]
        self.filas_eliminadas += len(fuera)

    def iterar_filas(self):
        for i in self.filas:
            yield [self.datos[c][i] for c in self.columnas]


def _aplicar_valores(t: Trabajo, elegidas: list, seleccion: dict):
    """Encadena por columna las propuestas elegidas: cada una actúa sobre el resultado de la anterior."""
    pasos: dict[str, list] = {}
    for p in elegidas:
        if p.tipo == "espacios":
            pasos.setdefault(p.columna, [])
        elif p.cambios:
            mapa = {c["de"]: c["a"] for c in p.cambios}
            for de, a in (seleccion[p.id] or {}).items():
                if de in mapa:
                    mapa[de] = str(a)
            pasos.setdefault(p.columna, []).append((p.tipo, mapa))
    con_espacios = {p.columna for p in elegidas if p.tipo == "espacios"}

    for columna, mapas in pasos.items():
        for i in t.filas:
            crudo = t.datos[columna][i]
            valor, regla = v.limpiar_espacios(crudo), None
            for tipo, mapa in mapas:
                nuevo = mapa.get(valor)
                if nuevo is not None and nuevo != valor:
                    valor, regla = nuevo, tipo
            if regla is None:
                if columna not in con_espacios:
                    continue
                regla = "espacios"
            t.poner(i, columna, valor, regla)


def _aplicar_estructura(t: Trabajo, elegidas: list):
    for p in elegidas:
        if p.tipo == "filas_duplicadas":
            t.quitar_filas(p.extra["indices"], p.tipo)
    for p in elegidas:
        if p.tipo == "fusion_columnas":
            destino = p.extra["destino"]
            for i in t.filas:
                if not t.datos[destino][i].strip() and t.datos[p.columna][i].strip():
                    t.poner(i, destino, t.datos[p.columna][i], p.tipo)
        if p.tipo in ("fusion_columnas", "columna_duplicada", "columna_vacia"):
            t.quitar(p.columna, p.tipo)


def aplicar(informe: Informe, seleccion: dict[str, dict | None] | None = None,
            lista: list[dict] | None = None) -> Trabajo:
    """`seleccion` = {id_propuesta: {de: a} editado o None}; None aplica las seguras.

    Una operación que falla se anota en `errores` y no detiene las demás.
    """
    if seleccion is None:
        seleccion = {p.id: None for p in informe.propuestas if p.confianza == "segura"}
    elegidas = [p for p in informe.propuestas if p.id in seleccion]
    t = Trabajo(informe)
    _aplicar_valores(t, elegidas, seleccion)
    _aplicar_estructura(t, elegidas)
    for indice, operacion in enumerate(lista or []):
        try:
            operaciones.ejecutar(t, operacion)
        except ValueError as error:
            t.errores.append({"indice": indice, "mensaje": str(error)})
    return t
