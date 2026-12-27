"""Vista previa: cómo quedaría la tabla con las decisiones actuales."""
from collections import Counter

from . import operaciones, tipos

ETIQUETAS = {
    "espacios": "Espacios", "vacios": "Datos ausentes", "vacios_dudosos": "Datos ausentes",
    "email_dominio": "Dominios de correo", "email_truncado": "Correos completados", "ccc_iban": "Cuentas a IBAN",
    "variante": "Variantes unificadas", "errata": "Erratas", "entidad": "Nombres por DNI/CIF",
    "mayusculas_nombre": "Mayúsculas en nombres", "fusion_columnas": "Columnas juntadas",
    "columna_duplicada": "Columnas repetidas", "columna_vacia": "Columnas vacías",
    "filas_duplicadas": "Filas repetidas",
}


def etiqueta_regla(regla: str) -> str:
    if regla in ETIQUETAS:
        return ETIQUETAS[regla]
    if regla in operaciones.OPERACIONES:
        return operaciones.OPERACIONES[regla].etiqueta
    return tipos.POR_CLAVE[regla].etiqueta if regla in tipos.POR_CLAVE else regla


def vista(trabajo, informe, pagina: int = 0, solo_cambios: bool = False, tamano: int = 25) -> dict:
    cambiadas = {i for i, _ in trabajo.originales}
    visibles = [i for i in trabajo.filas if i in cambiadas] if solo_cambios else trabajo.filas
    paginas = max(1, -(-len(visibles) // tamano))
    pagina = max(0, min(pagina, paginas - 1))

    filas = []
    for i in visibles[pagina * tamano:(pagina + 1) * tamano]:
        antes = {j: trabajo.originales[(i, c)] for j, c in enumerate(trabajo.columnas)
                 if (i, c) in trabajo.originales and trabajo.originales[(i, c)] != trabajo.datos[c][i]}
        filas.append({"n": i + trabajo.primera_fila, "celdas": [trabajo.datos[c][i] for c in trabajo.columnas],
                      "antes": antes})

    vivas = set(trabajo.filas)
    por_columna = Counter(c for i, c in trabajo.originales if i in vivas)
    originales = informe.tabla.datos
    columnas = []
    for c in trabajo.columnas:
        valores = [trabajo.datos[c][i].strip() for i in trabajo.filas]
        origen = trabajo.origen.get(c)
        columnas.append({
            "nombre": c, "nueva": origen is None, "cambios": por_columna[c],
            "tipo": trabajo.tipos.get(c, "texto"),
            "distintos_antes": None if origen is None else len({x.strip() for x in originales[origen]} - {""}),
            "distintos": len(set(valores) - {""}), "vacios": valores.count(""),
        })

    reglas = Counter(etiqueta_regla(c[4]) for c in trabajo.cambios if c[0] is not None and c[1] != "(fila)")
    return {
        "columnas": columnas, "filas": filas, "pagina": pagina, "paginas": paginas,
        "filas_visibles": len(visibles), "errores": trabajo.errores,
        "resumen": {
            "filas_antes": trabajo.total_filas, "filas": len(trabajo.filas),
            "columnas_antes": len(originales.columns), "columnas": len(trabajo.columnas),
            "celdas_modificadas": sum(por_columna.values()), "filas_modificadas": len(cambiadas & vivas),
            "filas_eliminadas": trabajo.filas_eliminadas, "columnas_eliminadas": trabajo.eliminadas,
            "columnas_nuevas": [c["nombre"] for c in columnas if c["nueva"]],
            "por_regla": reglas.most_common(),
        },
    }
