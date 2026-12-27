"""Códigos postales, provincias, países y direcciones."""
import re

from .. import valores as v
from .base import Tipo

# Los dos primeros dígitos del código postal identifican la provincia.
PROVINCIAS = dict(zip((f"{n:02d}" for n in range(1, 53)), [
    "Álava", "Albacete", "Alicante", "Almería", "Ávila", "Badajoz", "Illes Balears", "Barcelona", "Burgos",
    "Cáceres", "Cádiz", "Castellón", "Ciudad Real", "Córdoba", "A Coruña", "Cuenca", "Girona", "Granada",
    "Guadalajara", "Gipuzkoa", "Huelva", "Huesca", "Jaén", "León", "Lleida", "La Rioja", "Lugo", "Madrid",
    "Málaga", "Murcia", "Navarra", "Ourense", "Asturias", "Palencia", "Las Palmas", "Pontevedra", "Salamanca",
    "Santa Cruz de Tenerife", "Cantabria", "Segovia", "Sevilla", "Soria", "Tarragona", "Teruel", "Toledo",
    "Valencia", "Valladolid", "Bizkaia", "Zamora", "Zaragoza", "Ceuta", "Melilla"]))

_ALIAS = {
    "Álava": "Araba;Araba/Álava", "Alicante": "Alacant;Alicante/Alacant", "Illes Balears": "Baleares;Islas Baleares",
    "Castellón": "Castelló;Castellón/Castelló;Castellón de la Plana", "A Coruña": "La Coruña;Coruña",
    "Girona": "Gerona", "Gipuzkoa": "Guipúzcoa", "Lleida": "Lérida", "Ourense": "Orense",
    "Asturias": "Principado de Asturias;Oviedo", "Santa Cruz de Tenerife": "Tenerife;S.C. Tenerife",
    "Las Palmas": "Palmas;Las Palmas de Gran Canaria", "Valencia": "València;Valencia/València",
    "Bizkaia": "Vizcaya", "La Rioja": "Rioja", "Navarra": "Nafarroa", "Murcia": "Región de Murcia",
    "Madrid": "Comunidad de Madrid", "Cantabria": "Santander",
}
BUSCAR_PROVINCIA = {v.clave(a): nombre for nombre in PROVINCIAS.values()
                    for a in [nombre, *filter(None, _ALIAS.get(nombre, "").split(";"))]}

_PAISES = {
    "España": "es;esp;spain;espanya;reino de españa", "Francia": "france;fr;fra", "Alemania": "germany;deutschland;de;deu",
    "Italia": "italy;it;ita", "Portugal": "pt;prt", "Reino Unido": "uk;gb;united kingdom;gran bretaña",
    "Estados Unidos": "usa;us;eeuu;ee.uu.;united states", "Países Bajos": "holanda;netherlands",
    "Bélgica": "belgium", "Suiza": "switzerland", "Marruecos": "morocco", "Rumanía": "romania",
    "Colombia": "", "Ecuador": "", "Argentina": "", "Venezuela": "", "Perú": "", "China": "", "México": "mejico;mexico",
}
BUSCAR_PAIS = {v.clave(a): nombre for nombre, alias in _PAISES.items() for a in [nombre, *filter(None, alias.split(";"))]}


def normalizar_cp(x: str) -> str | None:
    s = re.sub(r"^c\.?\s?p\.?\s*", "", x, flags=re.I)
    s = re.sub(r"\.0$", "", s).replace(" ", "")
    if not re.fullmatch(r"\d{4,5}", s):
        return None
    s = s.zfill(5)               # Excel elimina el cero inicial (08001 -> 8001)
    return s if s[:2] in PROVINCIAS else None


class CodigoPostal(Tipo):
    clave, etiqueta, titulo, ejemplo = "cp", "Código postal", "Unificar códigos postales", "8001 → 08001"
    pista = r"\bc\.? ?p\b|postal|codpos|^cp"
    excluye = r"mail|correo(?!s)"
    solo_pista, umbral_pista = True, 0.6
    error = "Códigos postales no válidos."

    def coincide(self, col):
        return self.tiene_pista(col) and col.fraccion(self.reconoce) >= self.umbral_pista

    def reconoce(self, x):
        return normalizar_cp(x) is not None

    def normalizador(self, col, informe):
        return normalizar_cp


class Provincia(Tipo):
    clave, etiqueta, titulo, ejemplo = "provincia", "Provincia", "Unificar nombres de provincia", "Alacant → Alicante"
    pista = r"provincia"
    solo_pista, umbral_pista = True, 0.5
    error = "Provincias no reconocidas."

    def reconoce(self, x):
        return v.clave(x) in BUSCAR_PROVINCIA

    def normalizador(self, col, informe):
        return lambda x: BUSCAR_PROVINCIA.get(v.clave(x))


class Pais(Tipo):
    clave, etiqueta, titulo, ejemplo = "pais", "País", "Unificar nombres de país", "ES, Spain → España"
    pista = r"\bpais(es)?\b|country"
    solo_pista, umbral_pista = True, 0.5

    def reconoce(self, x):
        return not any(c.isdigit() for c in x)

    def normalizador(self, col, informe):
        return lambda x: BUSCAR_PAIS.get(v.clave(x), x)   # la lista es parcial: lo desconocido se respeta


_VIAS = [
    (r"c/|c\.|cl\.|cl\b", "Calle"), (r"avda\.?|avd\.|av\.|av\b", "Avenida"), (r"pza\.?|plz\.|pl\.", "Plaza"),
    (r"pº|pso\.?", "Paseo"), (r"ctra\.?", "Carretera"), (r"urb\.", "Urbanización"), (r"pol\.", "Polígono"),
    (r"calle\b", "Calle"), (r"avenida\b", "Avenida"), (r"plaza\b", "Plaza"), (r"paseo\b", "Paseo"),
]


def normalizar_direccion(x: str) -> str:
    for patron, via in _VIAS:
        if m := re.match(rf"(?:{patron})\s*(?=\S)", x, re.I):
            x = f"{via} {x[m.end():]}"
            break
    return re.sub(r"\b(n[º°]|n[uú]m\.?)\s*(?=\d)", "n.º ", x, flags=re.I)


class Direccion(Tipo):
    clave, etiqueta, titulo, ejemplo = "direccion", "Dirección postal", "Unificar abreviaturas de direcciones", "C/ Mayor → Calle Mayor"
    pista = r"direccion|domicilio|\bcalle\b|\baddress\b"
    excluye = r"mail|correo|\bip\b|web"
    solo_pista, umbral_pista = True, 0.0

    def reconoce(self, x):
        return True

    def normalizador(self, col, informe):
        return normalizar_direccion
