"""Fechas y horas."""
import re

from .. import valores as v
from .base import SEGURA, Tipo


class Fecha(Tipo):
    clave, etiqueta, ejemplo = "fecha", "Fecha", "3-mar-25 → 03/03/2025"
    pista = r"fecha|date|^inicio|^fin\b|nacimiento|\bf\.? ?(nac|alta|baja)|caducidad|vencimiento"

    def reconoce(self, x):
        return v.partir_fecha(x) is not None

    def coincide(self, col):
        if self.tiene_pista(col):
            return col.fraccion(lambda x: self.reconoce(x) or v.fecha_de_serie(x) is not None) >= 0.5
        return col.fraccion(self.reconoce) >= 0.8

    def detectar(self, col, informe):
        formato = informe.opciones["fecha"]
        propios = v.evidencia_orden(col.conteo)
        preferido = None if informe.opciones["orden_fecha"] == "auto" else informe.opciones["orden_fecha"]
        admite_serie = self.tiene_pista(col) or col.nombre in informe.opciones["tipos"]
        mapa, malos, ambiguas, formas = {}, [], [], set()
        for x in col.conteo:
            partes, hora = v.partir_fecha(x), None
            if partes:
                orden = propios.get(partes["forma"]) or informe.orden_global.get(partes["forma"]) or preferido
                fecha = v.construir_fecha(partes, orden)
                if fecha is None:
                    (ambiguas if orden is None and v.es_ambigua(partes) else malos).append(x)
                    continue
                formas.add(partes["forma"])
                hora = partes["hora"]
            else:
                fecha = v.fecha_de_serie(x) if admite_serie else None
                if fecha is None:
                    malos.append(x)
                    continue
                formas.add("excel")
            texto = v.escribir_fecha(fecha, formato)
            mapa[x] = f"{texto} {hora}" if hora and hora.strip("0:") else texto
        mezcla = f" ({len(formas)} formas distintas)" if len(formas) > 1 else ""
        informe.proponer(self.clave, col.nombre, SEGURA, "Unificar formato de fecha" + mezcla, mapa, col.conteo)
        if ambiguas:
            informe.avisar(col.nombre, "Fechas ambiguas (¿día/mes o mes/día?). Elige el orden en los formatos.",
                           ambiguas, col.limpios)
        if malos:
            informe.avisar(col.nombre, "Valores que no son fechas válidas.", malos, col.limpios)


_HORA = re.compile(r"(\d{1,2})(?:\s*([:.h])\s*(\d{2})?(?::\d{2})?)?\s*(h\.?|hs\.?|hrs\.?)?"
                   r"\s*(?:([ap])\.?\s?m\.?)?", re.I)
_COMPACTA = re.compile(r"([01]\d|2[0-3])([0-5]\d)")


def leer_hora(x: str, flexible: bool = False) -> str | None:
    """"9h30", "9:30 pm" -> "HH:MM". `flexible` admite "9", "09.30" y "0930" (columnas de hora)."""
    m = _HORA.fullmatch(x)
    if m:
        horas, sep, minutos, sufijo, meridiano = m.groups()
        if not flexible and (sep in (None, ".")) and not (sufijo or meridiano):
            return None
        if sep == "." and minutos is None:
            return None
        h, mi = int(horas), int(minutos or 0)
        if meridiano:
            if not 1 <= h <= 12:
                return None
            h = h % 12 + (12 if meridiano.lower() == "p" else 0)
        return f"{h:02d}:{mi:02d}" if h <= 23 and mi <= 59 else None
    if flexible and (c := _COMPACTA.fullmatch(x)):
        return f"{c[1]}:{c[2]}"
    return None


class Hora(Tipo):
    clave, etiqueta, titulo, ejemplo = "hora", "Hora", "Unificar formato de hora", "9h30 → 09:30"
    pista = r"\bhora\b|horario|entrada$|salida$"
    excluye = r"horas|fecha"
    error = "Valores que no son una hora."

    def reconoce(self, x):
        return leer_hora(x) is not None

    def coincide(self, col):
        if re.search(self.excluye, col.pista):
            return False
        if self.tiene_pista(col):
            return col.fraccion(lambda x: self.reconoce(x) or bool(_COMPACTA.fullmatch(x))
                                or ("." in x and leer_hora(x, True) is not None)) >= 0.6
        return col.fraccion(self.reconoce) >= 0.9

    def normalizador(self, col, informe):
        return lambda x: leer_hora(x, flexible=True)
