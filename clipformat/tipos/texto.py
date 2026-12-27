"""Texto y categorías: variantes de escritura y erratas."""
import re
from collections import Counter, defaultdict
from difflib import SequenceMatcher

from .. import valores as v
from .base import REVISAR, SEGURA, Tipo


def agrupar_variantes(col):
    """Devuelve (valor -> forma preferida, frecuencia por forma preferida, grupos por huella)."""
    def preferencia(x):   # la más frecuente; a igualdad, con acentos y sin estar toda en mayúsculas
        return (col.conteo[x], x != v.sin_acentos(x), not x.isupper(), len(x))

    grupos = defaultdict(list)
    for x in col.conteo:
        grupos[v.clave(x)].append(x)
    mapa, canonicos = {}, Counter()
    for grupo in grupos.values():
        canonico = max(grupo, key=preferencia)
        canonicos[canonico] = sum(col.conteo[x] for x in grupo)
        mapa.update({x: canonico for x in grupo})
    return mapa, canonicos, grupos


def proponer_variantes(col, informe):
    mapa, canonicos, grupos = agrupar_variantes(col)
    informe.proponer("variante", col.nombre, SEGURA, "Mismo dato escrito de varias formas", mapa, col.conteo)

    # Erratas: un valor muy raro casi idéntico a otro muy frecuente.
    frecuentes = [x for x, n in canonicos.items() if n >= 10]
    erratas = {}
    for raro, n in canonicos.items():
        if n > 2 or len(raro) < 6:
            continue
        for bueno in frecuentes:
            if (canonicos[bueno] >= 10 * n and re.findall(r"\d+", raro) == re.findall(r"\d+", bueno)
                    and SequenceMatcher(None, v.clave(raro), v.clave(bueno)).ratio() >= 0.9):
                erratas.update({x: bueno for x in grupos[v.clave(raro)]})
                break
    informe.proponer("errata", col.nombre, REVISAR, "Posibles erratas", erratas, col.conteo)
    return mapa


class Categorica(Tipo):
    clave, etiqueta, ejemplo = "categorica", "Lista de valores", "Sevilla / SEVILLA → Sevilla"

    def coincide(self, col):
        return False   # es el tipo por defecto, se asigna al final de la inferencia

    def detectar(self, col, informe):
        if sum(len(x) * n for x, n in col.conteo.items()) / max(col.total, 1) <= 80:
            proponer_variantes(col, informe)


class Texto(Categorica):
    clave, etiqueta, ejemplo = "texto", "Texto libre", ""
