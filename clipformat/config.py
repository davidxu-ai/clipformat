"""Configuración. Se lee de variables de entorno (o de un archivo .env en la carpeta de arranque)."""
import os
from pathlib import Path


def _cargar_env(ruta: Path) -> None:
    if not ruta.is_file():
        return
    for linea in ruta.read_text(encoding="utf-8-sig").splitlines():
        if "=" in linea and not linea.lstrip().startswith("#"):
            clave, valor = linea.split("=", 1)
            os.environ.setdefault(clave.strip(), valor.strip().strip('"'))


_cargar_env(Path(".env"))

MAX_BYTES = int(os.getenv("CLIPFORMAT_MAX_MB", "10")) * 1024 * 1024
MAX_FILAS = int(os.getenv("CLIPFORMAT_MAX_FILAS", "100000"))
MAX_COLUMNAS = int(os.getenv("CLIPFORMAT_MAX_COLUMNAS", "200"))
MAX_DESCOMPRIMIDO = 100 * 1024 * 1024  # protección frente a "zip bombs" en .xlsx
MAX_OPERACIONES = 100
TTL_SESION = int(os.getenv("CLIPFORMAT_TTL_SEGUNDOS", "3600"))
MAX_SESIONES = int(os.getenv("CLIPFORMAT_MAX_SESIONES", "20"))

# Plan Pro y asistente de IA (la clave de la API la lee el SDK de ANTHROPIC_API_KEY).
SECRETO = os.getenv("CLIPFORMAT_SECRETO", "")
PRECIO_PRO = os.getenv("CLIPFORMAT_PRECIO_PRO", "")
URL_PAGO = os.getenv("CLIPFORMAT_URL_PAGO", "")
IA_MODELO = os.getenv("CLIPFORMAT_IA_MODELO", "claude-haiku-5-5")
IA_LIMITE_HORA = int(os.getenv("CLIPFORMAT_IA_LIMITE_HORA", "30"))

FORMATOS_BOOLEANO = {
    "Sí/No": ("Sí", "No"),
    "S/N": ("S", "N"),
    "1/0": ("1", "0"),
    "True/False": ("True", "False"),
}
OPCIONES_VALIDAS = {
    "fecha": ("es", "iso", "usa", "largo"),
    "orden_fecha": ("auto", "dmy", "mdy"),
    "booleano": tuple(FORMATOS_BOOLEANO),
    "decimal": ("auto", ",", "."),
    "importe": ("simple", "miles", "euros"),
    "telefono": ("seguido", "espaciado"),
    "iban": ("grupos", "seguido"),
    "sexo": ("Hombre/Mujer", "H/M", "Masculino/Femenino"),
}
OPCIONES_POR_DEFECTO = {nombre: valores[0] for nombre, valores in OPCIONES_VALIDAS.items()}
