"""Licencias del plan Pro: claves firmadas y con caducidad, sin base de datos.

    python -m clipformat.licencias "Ayuntamiento de Ejemplo" --dias 30
"""
import argparse
import base64
import hashlib
import hmac
import json
import sys
import time

from . import config

PREFIJO = "CF1"


def _b64(datos: bytes) -> str:
    return base64.urlsafe_b64encode(datos).rstrip(b"=").decode()


def _firma(cuerpo: str, secreto: str) -> str:
    return _b64(hmac.new(secreto.encode(), cuerpo.encode(), hashlib.sha256).digest())


def crear(cliente: str, dias: int, secreto: str) -> str:
    if len(secreto) < 16:
        raise ValueError("Define CLIPFORMAT_SECRETO con al menos 16 caracteres.")
    datos = {"cliente": cliente, "plan": "pro", "exp": int(time.time()) + dias * 86400}
    cuerpo = _b64(json.dumps(datos, ensure_ascii=False).encode())
    return f"{PREFIJO}.{cuerpo}.{_firma(cuerpo, secreto)}"


def verificar(licencia: str, secreto: str) -> dict | None:
    """Datos de la licencia si la firma es correcta y no ha caducado; si no, None."""
    partes = licencia.strip().split(".") if len(licencia) <= 2000 else []
    if len(secreto) < 16 or len(partes) != 3 or partes[0] != PREFIJO:
        return None
    _, cuerpo, firma = partes
    if not hmac.compare_digest(firma.encode(), _firma(cuerpo, secreto).encode()):
        return None
    datos = json.loads(base64.urlsafe_b64decode(cuerpo + "=" * (-len(cuerpo) % 4)))
    return datos if datos.get("plan") == "pro" and datos.get("exp", 0) > time.time() else None


def main() -> None:
    parser = argparse.ArgumentParser(description="Crea una licencia Pro de Clipformat.")
    parser.add_argument("cliente")
    parser.add_argument("--dias", type=int, default=30)
    args = parser.parse_args()
    try:
        print(crear(args.cliente, args.dias, config.SECRETO))
    except ValueError as error:
        sys.exit(str(error))


if __name__ == "__main__":
    main()
