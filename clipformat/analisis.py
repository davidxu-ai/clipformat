"""Perfila cada columna, genera propuestas de corrección e incidencias. Nunca modifica los datos."""
import re
from collections import Counter, defaultdict
from dataclasses import asdict, dataclass, field
from difflib import SequenceMatcher

from . import config, tipos, valores as v
from .lectura import Tabla
from .tipos import REVISAR, SEGURA, Columna
from .tipos.identificadores import normalizar_nif
from .tipos.territorio import BUSCAR_PROVINCIA, PROVINCIAS, normalizar_cp
from .tipos.texto import agrupar_variantes


@dataclass
class Propuesta:
    id: str                 # estable entre reanálisis: "tipo:columna"
    tipo: str
    columna: str | None
    confianza: str
    titulo: str
    cambios: list[dict] = field(default_factory=list)  # [{"de", "a", "n"}]
    extra: dict = field(default_factory=dict)


@dataclass
class Incidencia:
    columna: str | None
    mensaje: str
    ejemplos: list[str] = field(default_factory=list)
    filas: list[int] = field(default_factory=list)
    total: int = 0


class Informe:
    def __init__(self, tabla: Tabla, opciones: dict):
        self.tabla, self.opciones = tabla, opciones
        self.propuestas: list[Propuesta] = []
        self.incidencias: list[Incidencia] = []
        self.columnas: list[dict] = []
        self.orden_global: dict[str, str | None] = {}
        self._ids: set[str] = set()

    def proponer(self, tipo, columna, confianza, titulo, mapa=None, conteo=None, **extra):
        cambios = [{"de": de, "a": a, "n": conteo.get(de, 0) if conteo else 1}
                   for de, a in (mapa or {}).items() if de != a]
        if mapa is not None and not any(c["n"] for c in cambios):
            return
        cambios.sort(key=lambda c: -c["n"])
        base = identificador = f"{tipo}:{columna or ''}"
        n = 2
        while identificador in self._ids:
            identificador, n = f"{base}#{n}", n + 1
        self._ids.add(identificador)
        self.propuestas.append(Propuesta(identificador, tipo, columna, confianza, titulo, cambios, extra))

    def avisar(self, columna, mensaje, malos=(), serie=None):
        malos = set(malos)
        filas = []
        if serie is not None:
            filas = [i + self.tabla.primera_fila for i, x in enumerate(serie) if x in malos]
        self.incidencias.append(Incidencia(columna, mensaje, sorted(malos)[:5], filas[:200], len(filas)))


def normalizar_opciones(opciones: dict | None, columnas) -> dict:
    resultado = {**config.OPCIONES_POR_DEFECTO, "tipos": {}}
    for nombre, valor in (opciones or {}).items():
        if nombre == "tipos":
            if not isinstance(valor, dict) or not all(t in tipos.POR_CLAVE for t in valor.values()):
                raise ValueError("Tipo de columna no válido.")
            resultado["tipos"] = {c: t for c, t in valor.items() if c in columnas}
        elif nombre in config.OPCIONES_VALIDAS:
            if valor not in config.OPCIONES_VALIDAS[nombre]:
                raise ValueError(f"Opción '{nombre}' no válida.")
            resultado[nombre] = valor
        else:
            raise ValueError(f"Opción desconocida: '{nombre}'.")
    return resultado


def _espacios_y_ausentes(c: Columna, informe: Informe):
    cambiados = {a: b for a, b in zip(c.crudos, c.limpios) if a != b}
    if cambiados:
        informe.proponer("espacios", c.nombre, SEGURA, "Quitar espacios sobrantes", cambiados,
                         Counter(c.crudos))
    todos = Counter(x for x in c.limpios if x)
    for conjunto, confianza, tipo in ((v.VACIOS_SEGUROS, SEGURA, "vacios"),
                                      (v.VACIOS_DUDOSOS, REVISAR, "vacios_dudosos")):
        informe.proponer(tipo, c.nombre, confianza, "Marcas de dato ausente → celda vacía",
                         {x: "" for x in todos if x.casefold() in conjunto}, todos)


def _base_nombre(nombre: str) -> str:
    return v.clave(re.sub(r"\s*(\(\d+\)|[._]\d+|_(x|y)|\s+bis|\s+copia)$", "", nombre.casefold()))


_NUMERICOS = ("numero", "importe", "porcentaje", "booleano")
_CATEGORIAS = ("categorica", "texto")


def _estructura(informe: Informe, cols: list[Columna]):
    for c in cols:
        if not c.total:
            informe.proponer("columna_vacia", c.nombre, REVISAR, "Columna sin datos: eliminarla")
            continue
        clave = c.tipo.clave
        if re.search(r"porcentaje|horas|importe|precio|edad|cantidad", c.pista) and clave not in _NUMERICOS:
            informe.avisar(c.nombre, "El nombre sugiere un número, pero el contenido no lo es. "
                                     "¿Datos en la columna equivocada?", list(c.conteo)[:5], c.limpios)
        if re.search(r"fecha", c.pista) and clave != "fecha":
            informe.avisar(c.nombre, "El nombre sugiere una fecha, pero el contenido no lo es.",
                           list(c.conteo)[:5], c.limpios)

    utiles, eliminadas = [c for c in cols if c.total], set()
    huellas = {c.nombre: [v.clave(x) for x in c.limpios] for c in utiles}
    conjuntos = {c.nombre: {v.clave(x) for x in c.conteo} for c in utiles}
    for i, a in enumerate(utiles):
        for b in utiles[i + 1:]:
            if a.nombre in eliminadas or b.nombre in eliminadas:
                continue
            mismo_nombre = _base_nombre(a.nombre) == _base_nombre(b.nombre)
            x, y = huellas[a.nombre], huellas[b.nombre]
            if x == y:
                informe.proponer("columna_duplicada", b.nombre, SEGURA if mismo_nombre else REVISAR,
                                 f"Repite la columna «{a.nombre}»: eliminarla", origen=a.nombre)
                eliminadas.add(b.nombre)
            elif mismo_nombre:
                conflictos = sum(1 for p, q in zip(x, y) if p and q and p != q)
                if conflictos:
                    informe.avisar(b.nombre, f"Parece la misma variable que «{a.nombre}», "
                                             f"pero difieren en {conflictos} filas.")
                else:
                    informe.proponer("fusion_columnas", b.nombre, REVISAR,
                                     f"Juntarla con «{a.nombre}» (se completan sin conflictos)", destino=a.nombre)
                    eliminadas.add(b.nombre)
            elif a.tipo.clave in _CATEGORIAS and b.tipo.clave in _CATEGORIAS:
                p, q = conjuntos[a.nombre], conjuntos[b.nombre]
                menor = min(len(p), len(q))
                if menor >= 3 and len(p & q) / menor >= 0.6:
                    informe.avisar(b.nombre, f"Comparte la mayoría de valores con «{a.nombre}»: "
                                             "quizá sean el mismo dato.")


def _entidades(informe: Informe, cols: list[Columna]):
    """Un mismo identificador debería ir siempre con el mismo nombre."""
    for ident in (c for c in cols if c.tipo and c.tipo.clave == "nif"):
        if re.search(r"\bcif\b|empresa|proveedor", ident.pista):
            quien, patron, tipos_nombre = "CIF", r"empresa|razon|proveedor|entidad", _CATEGORIAS
        elif re.search(r"\b(dni|nie|nif)\b", ident.pista):
            quien, patron, tipos_nombre = "DNI", r"estudiante|alumn|nombre|cliente|persona|solicitante", ("nombre",)
        else:
            continue
        nombres = next((c for c in cols if c.tipo and c.tipo.clave in tipos_nombre
                        and re.search(patron, c.pista) and not re.search(r"mail|correo", c.pista)), None)
        if not nombres:
            continue
        canon = agrupar_variantes(nombres)[0]
        grupos, originales = defaultdict(Counter), defaultdict(set)
        claves_ident = [normalizar_nif(x) if x else None for x in ident.limpios]
        for k, nombre in zip(claves_ident, nombres.limpios):
            if k and nombre:
                grupos[k][canon.get(nombre, nombre)] += 1
                originales[canon.get(nombre, nombre)].add(nombre)
        mapa, conflictivos = {}, set()
        for k, vistos in grupos.items():
            principal = vistos.most_common(1)[0][0]
            for otro in vistos:
                if otro == principal:
                    continue
                if SequenceMatcher(None, v.clave(otro), v.clave(principal)).ratio() >= 0.85:
                    mapa.update({x: principal for x in {otro, *originales[otro]}})
                elif quien == "DNI":
                    conflictivos.add(k)
        informe.proponer("entidad", nombres.nombre, REVISAR, f"Nombres parecidos con el mismo {quien}",
                         mapa, nombres.conteo)
        if conflictivos:
            informe.avisar(ident.nombre, f"El mismo DNI aparece con nombres distintos en «{nombres.nombre}».",
                           conflictivos, claves_ident)


def _territorio(informe: Informe, cols: list[Columna]):
    postal = next((c for c in cols if c.tipo and c.tipo.clave == "cp"), None)
    provincia = next((c for c in cols if c.tipo and c.tipo.clave == "provincia"), None)
    if not postal or not provincia:
        return
    filas = []
    for i, (cp, nombre) in enumerate(zip(postal.limpios, provincia.limpios)):
        cp, nombre = normalizar_cp(cp), BUSCAR_PROVINCIA.get(v.clave(nombre))
        if cp and nombre and PROVINCIAS[cp[:2]] != nombre:
            filas.append(i + informe.tabla.primera_fila)
    if filas:
        informe.incidencias.append(Incidencia(provincia.nombre, f"La provincia no cuadra con «{postal.nombre}».",
                                              [], filas[:200], len(filas)))


def _filas_duplicadas(informe: Informe, cols: list[Columna]):
    vistas, repetidas = set(), []
    for i, fila in enumerate(zip(*(c.limpios for c in cols))):
        huella = tuple(x.casefold() for x in fila)
        if huella in vistas:
            repetidas.append(i)
        vistas.add(huella)
    if repetidas:
        informe.proponer("filas_duplicadas", None, REVISAR, f"Eliminar {len(repetidas)} filas repetidas",
                         indices=repetidas)


def analizar(tabla: Tabla, opciones: dict | None = None) -> Informe:
    informe = Informe(tabla, normalizar_opciones(opciones, set(tabla.datos.columns)))
    cols = [Columna(nombre, tabla.datos[nombre].tolist()) for nombre in tabla.datos.columns]
    for c in cols:
        c.tipo = tipos.inferir(c, informe.opciones["tipos"].get(c.nombre))
    informe.orden_global = v.evidencia_orden(
        x for c in cols if c.tipo and c.tipo.clave == "fecha" for x in c.conteo)

    for c in cols:
        informe.columnas.append({
            "nombre": c.nombre, "tipo": c.tipo.clave if c.tipo else "vacia",
            "etiqueta": c.tipo.etiqueta if c.tipo else "Vacía",
            "distintos": len(c.conteo), "vacios": len(c.crudos) - c.total,
        })
        _espacios_y_ausentes(c, informe)
        if c.tipo:
            c.tipo.detectar(c, informe)
    _estructura(informe, cols)
    _entidades(informe, cols)
    _territorio(informe, cols)
    _filas_duplicadas(informe, cols)
    return informe


def a_dict(informe: Informe) -> dict:
    propuestas = []
    for p in informe.propuestas:
        d = asdict(p)
        d["extra"].pop("indices", None)
        propuestas.append(d)
    return {"columnas": informe.columnas, "propuestas": propuestas,
            "incidencias": [asdict(i) for i in informe.incidencias]}
