"""Nombres de persona, sexo y estado civil."""
import re

from .. import valores as v
from .base import REVISAR, SEGURA, Tipo
from .texto import proponer_variantes


class NombrePersona(Tipo):
    clave, etiqueta, ejemplo = "nombre", "Nombre de persona", "ana DE LA torre → Ana de la Torre"
    pista = (r"nombre|apellido|estudiante|alumn|cliente|solicitante|interesad|titular|tutor|receptor|"
             r"trabajador|emplead|responsable|paciente|contacto")
    excluye = (r"mail|correo|empresa|razon|archivo|fichero|curso|producto|proyecto|usuario|comunicacion|"
               r"observ|motivo|fecha|numero|num\.|telefono|\bid\b|oferta|servicio")
    solo_pista, umbral_pista = True, 0.8

    def reconoce(self, x):
        return bool(re.fullmatch(r"[^\d@_/()\[\]:;]{2,60}", x)) and len(x.split()) <= 7

    def detectar(self, col, informe):
        variantes = proponer_variantes(col, informe)
        # Se calcula sobre el original y sobre la forma preferida para poder encadenar ambas propuestas.
        mapa = {x: v.capitalizar_nombre(x) for x in [*col.conteo, *variantes.values()]}
        informe.proponer("mayusculas_nombre", col.nombre, REVISAR, "Nombres con mayúscula inicial",
                         mapa, col.conteo)


class Sexo(Tipo):
    clave, etiqueta, titulo, ejemplo = "sexo", "Sexo", "Unificar la codificación del sexo", "H, varón, masculino → Hombre"
    pista = r"\bsexo\b|\bgenero\b"
    solo_pista, umbral_pista = True, 0.8
    error = "«M» puede significar Mujer o Masculino y la columna no permite saber cuál."
    _HOMBRE = {"h", "v", "hombre", "varon", "masculino", "male"}
    _MUJER = {"f", "mujer", "femenino", "female"}

    def reconoce(self, x):
        return v.sin_acentos(x).casefold() in self._HOMBRE | self._MUJER | {"m"}

    def normalizador(self, col, informe):
        hombre, mujer = {"Hombre/Mujer": ("Hombre", "Mujer"), "H/M": ("H", "M"),
                         "Masculino/Femenino": ("Masculino", "Femenino")}[informe.opciones["sexo"]]
        vistos = {v.sin_acentos(x).casefold() for x in col.conteo}
        sistema_hm = bool(vistos & {"h", "v", "hombre", "varon"})      # "M" = Mujer
        sistema_mf = bool(vistos & {"f", "femenino", "female"})        # "M" = Masculino
        valor_m = mujer if sistema_hm and not sistema_mf else hombre if sistema_mf and not sistema_hm else None

        def normalizar(x):
            k = v.sin_acentos(x).casefold()
            if k == "m":
                return valor_m
            return hombre if k in self._HOMBRE else mujer if k in self._MUJER else x

        return normalizar


class EstadoCivil(Tipo):
    clave, etiqueta, titulo, ejemplo = "estado_civil", "Estado civil", "Unificar estado civil", "casada → Casado/a"
    pista = r"estado.?civil|\be\.? ?civil"
    confianza = REVISAR      # unificar el género es una decisión del usuario
    solo_pista, umbral_pista = True, 0.6
    error = "Estados civiles no reconocidos."
    _FORMAS = {"solter": "Soltero/a", "casad": "Casado/a", "divorciad": "Divorciado/a",
               "viud": "Viudo/a", "separad": "Separado/a"}

    def _leer(self, x):
        k = v.clave(x)
        if k in ("parejadehecho", "pareja"):
            return "Pareja de hecho"
        for raiz, forma in self._FORMAS.items():
            if k in (raiz + "o", raiz + "a", raiz + "oa", raiz):
                return forma
        return None

    def reconoce(self, x):
        return self._leer(x) is not None

    def normalizador(self, col, informe):
        return self._leer
