"""Correo electrónico, teléfono y direcciones web."""
import re

from .. import valores as v
from .base import REVISAR, SEGURA, Tipo

_ANGULOS = re.compile(r"[^<>]*<\s*([^<>\s]+@[^<>\s]+)\s*>")
DOMINIOS_MAL_ESCRITOS = {
    "gmail.con": "gmail.com", "gmial.com": "gmail.com", "gmai.com": "gmail.com", "gmail.co": "gmail.com",
    "hotmail.con": "hotmail.com", "hotmial.com": "hotmail.com", "hotmai.com": "hotmail.com",
    "outlok.com": "outlook.com", "outlook.con": "outlook.com", "yahooo.es": "yahoo.es",
}


def extraer_email(x: str) -> str:
    """Quita adornos: "Ana <ana@x.es>", "mailto:", punto y coma final."""
    m = _ANGULOS.fullmatch(x)
    x = m[1] if m else x
    return re.sub(r"^mailto:", "", x, flags=re.I).rstrip(";, ")


class Email(Tipo):
    clave, etiqueta, ejemplo = "email", "Correo electrónico", "ANA@X.ES → ana@x.es"
    pista = r"mail|correo"

    def reconoce(self, x):
        return v.es_email(extraer_email(x))

    def coincide(self, col):
        return col.fraccion(self.reconoce) >= 0.8 or (
            self.tiene_pista(col) and col.fraccion(lambda x: "@" in x) >= 0.8)

    def detectar(self, col, informe):
        mapa = {x: extraer_email(x).lower() for x in col.conteo if self.reconoce(x)}
        informe.proponer(self.clave, col.nombre, SEGURA, "Correos en minúsculas y sin adornos", mapa, col.conteo)

        dominios = {}
        for x in [*col.conteo, *mapa.values()]:
            usuario, arroba, dominio = x.rpartition("@")
            if arroba and dominio.lower() in DOMINIOS_MAL_ESCRITOS:
                dominios[x] = f"{usuario}@{DOMINIOS_MAL_ESCRITOS[dominio.lower()]}".lower()
        informe.proponer("email_dominio", col.nombre, REVISAR, "Corregir dominios mal escritos",
                         dominios, col.conteo)

        # Direcciones cortadas ("ana@empresa."): completar solo si hay una única candidata.
        malos = [x for x in col.conteo if not self.reconoce(x)]
        completos, truncados = set(mapa.values()), {}
        for x in malos:
            if x.count("@") == 1 and x.endswith("."):
                candidatas = [y for y in completos if y.startswith(x.lower())]
                if len(candidatas) == 1:
                    truncados[x] = candidatas[0]
        informe.proponer("email_truncado", col.nombre, REVISAR, "Completar correos cortados", truncados, col.conteo)
        malos = [x for x in malos if x not in truncados]
        if malos:
            informe.avisar(col.nombre, "Correos no válidos o varios en una celda.", malos, col.limpios)


class Telefono(Tipo):
    clave, etiqueta, titulo, ejemplo = "telefono", "Teléfono", "Unificar teléfonos", "+34 600-11-22-33 → 600112233"
    pista = r"telefono|\btlf|\btfno|\btel\b|movil|phone|\bfax\b"
    excluye = r"mail|correo|fecha"
    solo_pista, umbral_pista = True, 0.0
    error = "Valores que no parecen un teléfono."

    def normalizador(self, col, informe):
        espaciado = informe.opciones["telefono"] == "espaciado"

        def normalizar(x):
            numero = leer_telefono(x)
            if numero and espaciado and len(numero) == 9:
                return f"{numero[:3]} {numero[3:6]} {numero[6:]}"
            return numero

        return normalizar


def leer_telefono(x: str) -> str | None:
    n = re.sub(r"\.0$", "", x)          # resto de haber pasado por una celda numérica
    n = re.sub(r"[ .\-()]", "", n)
    n = re.sub(r"^(\+34|0034)", "", n)
    if re.fullmatch(r"[6789]\d{8}", n) or re.fullmatch(r"\+(?!34)\d{8,15}", n):
        return n
    return None


_WEB = re.compile(r"(https?://)?([^\s/@:]+\.[a-z]{2,})(:\d+)?([/?#]\S*)?", re.I)


class Web(Tipo):
    clave, etiqueta, titulo, ejemplo = "web", "Dirección web", "Unificar direcciones web", "WWW.X.ES → https://www.x.es"
    pista = r"\bweb\b|url|enlace|\blink\b|pagina"
    error = "Direcciones web no válidas."

    def reconoce(self, x):
        return x.lower().startswith(("http://", "https://", "www.")) and bool(_WEB.fullmatch(x))

    def normalizador(self, col, informe):
        def normalizar(x):
            m = _WEB.fullmatch(x)
            if not m:
                return None
            esquema, host, puerto, resto = m.groups()
            return f"{(esquema or 'https://').lower()}{host.lower()}{puerto or ''}{resto or ''}"

        return normalizar
