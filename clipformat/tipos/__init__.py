"""Registro de tipos de dato. El orden es la prioridad al inferir el tipo de una columna."""
from .base import REVISAR, SEGURA, Columna, Tipo
from .basicos import Booleano, Importe, Numero, Porcentaje
from .contacto import Email, Telefono, Web
from .fechas import Fecha, Hora
from .identificadores import Iban, Matricula, Nif, Nuss
from .personas import EstadoCivil, NombrePersona, Sexo
from .territorio import CodigoPostal, Direccion, Pais, Provincia
from .texto import Categorica, Texto

TIPOS: list[Tipo] = [
    CodigoPostal(), Provincia(), Pais(), Sexo(), EstadoCivil(), Nuss(), Iban(), Telefono(), Matricula(),
    Hora(), Importe(), Porcentaje(), Booleano(), Fecha(), Email(), Nif(), Web(), Direccion(),
    NombrePersona(), Numero(), Categorica(), Texto(),
]
POR_CLAVE = {t.clave: t for t in TIPOS}


def inferir(col: Columna, forzado: str | None = None) -> Tipo | None:
    if forzado:
        return POR_CLAVE[forzado]
    if not col.total:
        return None
    for tipo in TIPOS:
        if tipo.coincide(col):
            return tipo
    return POR_CLAVE["categorica" if len(col.conteo) <= max(20, col.total * 0.6) else "texto"]
