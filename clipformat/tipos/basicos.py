"""Sí/No, números, importes y porcentajes."""
import re
from collections import Counter

from .. import config, valores as v
from .base import REVISAR, SEGURA, Tipo

_MONEDA = re.compile(r"\s*(€|\beuros?\b|\beur\b)\s*", re.I)


def quitar_moneda(x: str) -> str:
    return _MONEDA.sub("", x)


def quitar_porcentaje(x: str) -> str:
    return x.replace("%", "").strip()


def separador_dominante(col, limpiar=lambda x: x) -> str | None:
    seps = Counter()
    for x, n in col.conteo.items():
        r = v.partir_numero(limpiar(x))
        if r and r[1]:
            seps[r[1]] += n
    return seps.most_common(1)[0][0] if seps else None


class Booleano(Tipo):
    clave, etiqueta, ejemplo = "booleano", "Sí / No", "1, True, si, S → Sí"

    def reconoce(self, x):
        return v.es_booleano(x) is not None

    def coincide(self, col):
        parte = col.fraccion(self.reconoce)
        solo_cifras = all(v.es_booleano(x) in (None, "1/0") for x in col.conteo)
        otros_numeros = any(v.partir_numero(x) and not v.es_booleano(x) for x in col.conteo)
        return parte >= 0.8 and not (solo_cifras and (otros_numeros or parte < 1))

    def detectar(self, col, informe):
        estilos = sorted({v.es_booleano(x) for x in col.conteo} - {None})
        si, no = config.FORMATOS_BOOLEANO[informe.opciones["booleano"]]
        mapa = {x: si if v.valor_booleano(x) else no for x in col.conteo if v.es_booleano(x)}
        # Una columna solo con 1 y 0 puede ser un recuento (p. ej. número de hijos): se confirma.
        informe.proponer(self.clave, col.nombre, REVISAR if estilos == ["1/0"] else SEGURA,
                         f"Escribir las respuestas ({', '.join(estilos)}) como {si}/{no}", mapa, col.conteo)
        malos = [x for x in col.conteo if not v.es_booleano(x)]
        if malos:
            informe.avisar(col.nombre, "Respuestas que no son sí/no.", malos, col.limpios)


class Numero(Tipo):
    clave, etiqueta, titulo, ejemplo = "numero", "Número", "Unificar formato numérico", "1,250.50 → 1250,50"
    error = "Texto o número ambiguo en una columna numérica."

    def reconoce(self, x):
        return v.partir_numero(x, ".") is not None

    def normalizador(self, col, informe):
        dominante = separador_dominante(col)
        salida = informe.opciones["decimal"]
        salida = (dominante or ",") if salida == "auto" else salida
        partes = {x: v.partir_numero(x, dominante) for x in col.conteo}
        sobra_cero = all(r and re.fullmatch(r"-?\d+(\.0+)?", r[0]) for r in partes.values())

        def normalizar(x):
            r = v.partir_numero(x, dominante)
            if not r:
                return None
            numero = r[0].split(".")[0] if sobra_cero else r[0]
            return numero.replace(".", salida)

        return normalizar


def escribir_importe(numero: str, estilo: str, decimal: str) -> str:
    signo = "-" if numero.startswith("-") else ""
    entero, _, fraccion = numero.lstrip("-").partition(".")
    if estilo != "simple":
        miles = "." if decimal == "," else ","
        entero = f"{int(entero):,}".replace(",", miles)
    texto = f"{signo}{entero}{decimal}{fraccion.ljust(2, '0')}"
    return f"{texto} €" if estilo == "euros" else texto


class Importe(Tipo):
    clave, etiqueta, titulo, ejemplo = "importe", "Importe (€)", "Unificar importes", "1.250€ → 1250,00"
    error = "Importes que no se pueden interpretar."
    pista = (r"importe|precio|salario|sueldo|bolsa|cuota|coste|euros|€|presupuesto|retribu|beca|dotacion"
             r"|\bpago|abono|subvencion|\btasas?\b")
    excluye = r"fecha|concepto|forma|modo|tipo|motivo|numero|num\."

    def reconoce(self, x):
        return v.partir_numero(quitar_moneda(x), ",") is not None

    def coincide(self, col):
        if re.search(self.excluye, col.pista):
            return False
        if self.tiene_pista(col):
            return col.fraccion(self.reconoce) >= 0.8
        return col.fraccion(lambda x: bool(_MONEDA.search(x)) and self.reconoce(x)) >= 0.8

    def normalizador(self, col, informe):
        dominante = separador_dominante(col, quitar_moneda) or ","
        estilo, decimal = informe.opciones["importe"], informe.opciones["decimal"]
        decimal = "," if decimal == "auto" else decimal

        def normalizar(x):
            r = v.partir_numero(quitar_moneda(x), dominante)
            return escribir_importe(r[0], estilo, decimal) if r else None

        return normalizar


class Porcentaje(Tipo):
    clave, etiqueta, titulo, ejemplo = "porcentaje", "Porcentaje", "Unificar porcentajes", "50% → 50 %"
    pista = r"porcentaje|%|\bpct\b"
    error = "No está claro si es una fracción o un porcentaje."

    def reconoce(self, x):
        return v.partir_numero(quitar_porcentaje(x), ",") is not None

    def coincide(self, col):
        if self.tiene_pista(col):
            return col.fraccion(self.reconoce) >= 0.8
        return col.fraccion(lambda x: x.endswith("%") and self.reconoce(x)) >= 0.8

    def normalizador(self, col, informe):
        dominante = separador_dominante(col, quitar_porcentaje) or ","
        salida = informe.opciones["decimal"]
        salida = dominante if salida == "auto" else salida

        def leer(x):
            return v.partir_numero(quitar_porcentaje(x), dominante)

        hay_porcentajes = any("%" in x or ((r := leer(x)) and abs(float(r[0])) > 1) for x in col.conteo)

        def normalizar(x):
            r = leer(x)
            if not r:
                return None
            if "%" not in x and abs(float(r[0])) <= 1:
                return None if hay_porcentajes else x
            return f"{r[0].replace('.', salida)} %"

        return normalizar
