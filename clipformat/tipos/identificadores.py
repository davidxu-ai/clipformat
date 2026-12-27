"""Identificadores españoles: NIF/NIE/CIF, IBAN, nº de Seguridad Social y matrícula."""
import re

from .. import valores as v
from .base import REVISAR, SEGURA, Tipo


def normalizar_nif(x: str) -> str | None:
    """NIF, NIE o CIF en formato canónico si es válido (incluido el control); si no, None."""
    s = v.normalizar_documento(x)
    if s.startswith("ES") and len(s) == 11:      # NIF-IVA
        s = s[2:]
    if re.fullmatch(r"\d{7}[A-Z]", s):           # DNI que perdió el cero inicial
        s = "0" + s
    if re.fullmatch(r"(\d{8}|[XYZ]\d{7})[A-Z]", s):
        return s if v.dni_valido(s) else None
    if re.fullmatch(r"[KLM]\d{7}[A-Z]", s):
        return s
    return s if v.cif_valido(s) else None


class Nif(Tipo):
    clave, etiqueta, titulo, ejemplo = "nif", "DNI / NIE / CIF", "Unificar DNI/NIE/CIF", "12.345.678-z → 12345678Z"
    pista = r"\b(dni|nie|nif|cif)\b|documento"
    error = "DNI/NIE/CIF no válidos (la letra o dígito de control no coincide, o faltan caracteres)."

    def reconoce(self, x):
        s = v.normalizar_documento(x)
        return bool(re.fullmatch(r"(ES)?(\d{7,8}[A-Z]|[XYZ]\d{7}[A-Z]|[A-HJNP-SUVWKLM]\d{7}[0-9A-J])", s))

    def normalizador(self, col, informe):
        return normalizar_nif


def iban_valido(s: str) -> bool:
    if not re.fullmatch(r"[A-Z]{2}\d{2}[A-Z0-9]{11,30}", s) or (s.startswith("ES") and len(s) != 24):
        return False
    return int("".join(str(int(c, 36)) for c in s[4:] + s[:4])) % 97 == 1


def ccc_a_iban(ccc: str) -> str | None:
    """Convierte una cuenta antigua de 20 dígitos, solo si sus dígitos de control son correctos."""
    if not re.fullmatch(r"\d{20}", ccc):
        return None

    def control(cifras):
        resto = 11 - sum(int(c) * p for c, p in zip(cifras, (1, 2, 4, 8, 5, 10, 9, 7, 3, 6))) % 11
        return {11: 0, 10: 1}.get(resto, resto)

    if ccc[8:10] != f"{control('00' + ccc[:8])}{control(ccc[10:])}":
        return None
    return f"ES{98 - int(ccc + '142800') % 97:02d}{ccc}"


class Iban(Tipo):
    clave, etiqueta, titulo, ejemplo = "iban", "IBAN", "Unificar IBAN", "es91-2100… → ES91 2100 0418 …"
    pista = r"iban|cuenta|\bccc\b|banc"
    excluye = r"mail|correo|contable"
    error = "IBAN no válidos (no cuadran los dígitos de control)."

    def reconoce(self, x):
        s = v.normalizar_documento(x)
        return iban_valido(s) or bool(re.fullmatch(r"ES\d{2}\d{16,22}", s))

    def coincide(self, col):
        if re.search(self.excluye, col.pista):
            return False
        if self.tiene_pista(col):
            return col.fraccion(lambda x: self.reconoce(x) or ccc_a_iban(v.normalizar_documento(x)) is not None) >= 0.6
        return col.fraccion(self.reconoce) >= 0.8

    def detectar(self, col, informe):
        grupos = informe.opciones["iban"] == "grupos"

        def escribir(s):
            return " ".join(s[i:i + 4] for i in range(0, len(s), 4)) if grupos else s

        mapa, cuentas, malos = {}, {}, []
        for x in col.conteo:
            s = v.normalizar_documento(x)
            if iban_valido(s):
                mapa[x] = escribir(s)
            elif iban := ccc_a_iban(s):
                cuentas[x] = escribir(iban)
            else:
                malos.append(x)
        informe.proponer(self.clave, col.nombre, SEGURA, self.titulo, mapa, col.conteo)
        informe.proponer("ccc_iban", col.nombre, REVISAR, "Convertir cuentas de 20 dígitos a IBAN",
                         cuentas, col.conteo)
        if malos:
            informe.avisar(col.nombre, self.error, malos, col.limpios)


def normalizar_nuss(x: str) -> str | None:
    s = re.sub(r"[ /\-.]", "", x)
    if len(s) == 11:
        s = "0" + s
    if not re.fullmatch(r"\d{12}", s):
        return None
    provincia, numero = int(s[:2]), int(s[2:10])
    base = numero + provincia * 10_000_000 if numero < 10_000_000 else int(s[:10])
    return f"{s[:2]}/{s[2:10]}/{s[10:]}" if base % 97 == int(s[10:]) else None


class Nuss(Tipo):
    clave, etiqueta, titulo = "nuss", "Nº Seguridad Social", "Unificar nº de Seguridad Social"
    ejemplo = "281234567840 → 28/12345678/40"
    pista = r"seguridad social|\bnuss\b|\bnaf\b|\bn\.? ?s\.? ?s\b|afiliacion"
    solo_pista, umbral_pista = True, 0.5
    error = "Números de Seguridad Social no válidos."

    def reconoce(self, x):
        return bool(re.fullmatch(r"\d{11,12}", re.sub(r"[ /\-.]", "", x)))

    def normalizador(self, col, informe):
        return normalizar_nuss


def normalizar_matricula(x: str) -> str | None:
    s = x.upper().strip()
    if m := re.fullmatch(r"(\d{4})[ -]?([BCDFGHJKLMNPRSTVWXYZ]{3})", s):
        return f"{m[1]} {m[2]}"
    if m := re.fullmatch(r"([A-Z]{1,2})[ -]?(\d{4})[ -]?([A-Z]{1,2})", s):
        return f"{m[1]}-{m[2]}-{m[3]}"
    return None


class Matricula(Tipo):
    clave, etiqueta, titulo, ejemplo = "matricula", "Matrícula de vehículo", "Unificar matrículas", "1234bcd → 1234 BCD"
    pista = r"matricula|vehiculo"
    excluye = r"fecha"
    solo_pista, umbral_pista = True, 0.6
    error = "Matrículas con formato no reconocido."

    def reconoce(self, x):
        return normalizar_matricula(x) is not None

    def normalizador(self, col, informe):
        return normalizar_matricula
