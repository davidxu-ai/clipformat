"""Contrato común de los tipos de dato.

Para añadir uno: subclase de `Tipo` con `reconoce` y `normalizador`, y registro en `tipos/__init__.py`.
"""
import re
from collections import Counter

from .. import valores as v

SEGURA, REVISAR = "segura", "revisar"


class Columna:
    def __init__(self, nombre: str, crudos: list[str]):
        self.nombre = nombre
        self.pista = v.sin_acentos(nombre).casefold()
        self.crudos = crudos
        self.limpios = [v.limpiar_espacios(x) for x in crudos]
        ausentes = v.VACIOS_SEGUROS | v.VACIOS_DUDOSOS
        self.conteo = Counter(x for x in self.limpios if x and x.casefold() not in ausentes)
        self.total = sum(self.conteo.values())
        self.tipo: "Tipo | None" = None

    def fraccion(self, condicion) -> float:
        if not self.total:
            return 0.0
        return sum(n for x, n in self.conteo.items() if condicion(x)) / self.total


class Tipo:
    clave = etiqueta = titulo = ejemplo = ""
    error = "Valores que no encajan con el tipo de la columna (se dejan como están)."
    confianza = SEGURA
    pista = ""      # expresión sobre el nombre de la columna (minúsculas, sin acentos)
    excluye = ""    # nombres de columna que nunca son de este tipo
    umbral = 0.8    # proporción de valores reconocidos sin pista en el nombre
    umbral_pista = 0.6
    solo_pista = False

    def tiene_pista(self, col: Columna) -> bool:
        return bool(self.pista and re.search(self.pista, col.pista))

    def coincide(self, col: Columna) -> bool:
        if self.excluye and re.search(self.excluye, col.pista):
            return False
        pista = self.tiene_pista(col)
        if self.solo_pista and not pista:
            return False
        return col.fraccion(self.reconoce) >= (self.umbral_pista if pista else self.umbral)

    def reconoce(self, valor: str) -> bool:
        return False

    def normalizador(self, col: Columna, informe):
        """Devuelve una función valor -> forma canónica, o None si el valor no es válido."""
        return lambda x: x

    def detectar(self, col: Columna, informe) -> None:
        normalizar = self.normalizador(col, informe)
        mapa, malos = {}, []
        for x in col.conteo:
            nuevo = normalizar(x)
            if nuevo is None:
                malos.append(x)
            else:
                mapa[x] = nuevo
        informe.proponer(self.clave, col.nombre, self.confianza, self.titulo, mapa, col.conteo)
        if malos:
            informe.avisar(col.nombre, self.error, malos, col.limpios)
