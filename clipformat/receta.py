"""Recetas: guardar las decisiones de una limpieza y repetirlas en el siguiente archivo.

Solo se guardan valores de las equivalencias de texto (variantes, erratas, nombres por entidad);
de correos, documentos, cuentas y teléfonos se guarda la regla, nunca los datos.
Las operaciones manuales se guardan tal como las escribió el usuario.
"""
from collections import Counter

from . import config
from .analisis import Informe
from .valores import limpiar_espacios

CON_MAPA = {"variante", "errata"}
VERSION = 2


def crear(informe: Informe, seleccion: dict, lista: list[dict]) -> dict:
    aceptadas, rechazadas = [], []
    for p in informe.propuestas:
        regla = {"tipo": p.tipo, "columna": p.columna}
        if p.id not in seleccion:
            rechazadas.append(regla)
            continue
        if p.tipo in CON_MAPA:
            regla["mapa"] = {c["de"]: (seleccion[p.id] or {}).get(c["de"], c["a"]) for c in p.cambios}
        aceptadas.append(regla)
    return {"version": VERSION, "opciones": informe.opciones, "aceptadas": aceptadas,
            "rechazadas": rechazadas, "operaciones": lista}


def validar(receta) -> dict:
    if not (isinstance(receta, dict) and receta.get("version") == VERSION
            and all(isinstance(receta.get(k), list) for k in ("aceptadas", "rechazadas", "operaciones"))
            and isinstance(receta.get("opciones"), dict)
            and len(receta["operaciones"]) <= config.MAX_OPERACIONES
            and all(isinstance(r, dict) and "tipo" in r and "columna" in r
                    for r in receta["aceptadas"] + receta["rechazadas"])):
        raise ValueError("La receta no es un archivo de Clipformat válido (o es de una versión anterior).")
    return receta


def cargar(informe: Informe, receta: dict) -> dict:
    """Devuelve el estado inicial de la revisión: {decisiones, ediciones, operaciones}."""
    aceptadas = {(r["tipo"], r["columna"]): r.get("mapa") or {} for r in receta["aceptadas"]}
    rechazadas = {(r["tipo"], r["columna"]) for r in receta["rechazadas"]}
    decisiones, ediciones = {}, {}
    for p in informe.propuestas:
        llave = (p.tipo, p.columna)
        if llave in aceptadas:
            decisiones[p.id] = True
            editados = {c["de"]: str(aceptadas[llave][c["de"]]) for c in p.cambios
                        if c["de"] in aceptadas[llave] and aceptadas[llave][c["de"]] != c["a"]}
            if editados:
                ediciones[p.id] = editados
        elif llave in rechazadas:
            decisiones[p.id] = False

    # Equivalencias aprendidas que el detector no habría visto en este archivo.
    for (tipo, columna), mapa in aceptadas.items():
        if tipo not in CON_MAPA or not mapa or columna not in informe.tabla.datos.columns:
            continue
        conteo = Counter(limpiar_espacios(x) for x in informe.tabla.datos[columna])
        ya = {c["de"] for p in informe.propuestas if p.columna == columna and p.tipo in CON_MAPA
              for c in p.cambios}
        resto = {de: str(a) for de, a in mapa.items() if de in conteo and de not in ya}
        antes = len(informe.propuestas)
        informe.proponer(tipo, columna, "segura", "Equivalencias guardadas en tu receta", resto, conteo)
        for p in informe.propuestas[antes:]:
            decisiones[p.id] = True

    return {"decisiones": decisiones, "ediciones": ediciones, "operaciones": receta["operaciones"]}
