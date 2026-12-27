"""API web. Las sesiones viven en memoria, con caducidad, y no se registran sus datos."""
import json
import logging
import secrets
import threading
import time
from collections import defaultdict, deque
from dataclasses import dataclass, field
from pathlib import Path
from urllib.parse import quote

from fastapi import FastAPI, File, Form, HTTPException, Request, UploadFile
from fastapi.responses import FileResponse, JSONResponse, Response
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field

from . import __version__, asistente, config, exportar, licencias, operaciones, receta as recetas, tipos
from .analisis import Informe, a_dict, analizar
from .aplicar import Trabajo, aplicar
from .lectura import SIN_DELIMITADOR, Tabla, leer_tabla
from .resumen import vista

ESTATICOS = Path(__file__).parent / "static"
log = logging.getLogger("clipformat")


@dataclass
class Sesion:
    tabla: Tabla
    informe: Informe
    receta: dict | None = None
    trabajo: Trabajo | None = None
    estado: dict | None = None
    usada: float = field(default_factory=time.monotonic)


class Almacen:
    """Sesiones en memoria. Para varias instancias, sustituir por un almacén compartido (Redis)."""

    def __init__(self):
        self._datos: dict[str, Sesion] = {}
        self._cerrojo = threading.Lock()
        threading.Thread(target=self._vigilar, daemon=True).start()

    def _vigilar(self):
        """Borra las sesiones caducadas aunque no llegue ninguna petición."""
        while True:
            time.sleep(60)
            with self._cerrojo:
                self._purgar()

    def _purgar(self):
        limite = time.monotonic() - config.TTL_SESION
        for k in [k for k, s in self._datos.items() if s.usada < limite]:
            del self._datos[k]

    def crear(self, sesion: Sesion) -> str:
        with self._cerrojo:
            self._purgar()
            if len(self._datos) >= config.MAX_SESIONES:
                raise HTTPException(503, "El servidor está ocupado. Prueba en unos minutos.")
            clave = secrets.token_urlsafe(24)
            self._datos[clave] = sesion
            return clave

    def obtener(self, clave: str) -> Sesion:
        with self._cerrojo:
            self._purgar()
            sesion = self._datos.get(clave)
            if not sesion:
                raise HTTPException(404, "La sesión ha caducado. Vuelve a subir el archivo.")
            sesion.usada = time.monotonic()
            return sesion

    def borrar(self, clave: str):
        with self._cerrojo:
            self._datos.pop(clave, None)


class Limitador:
    """Máximo de mensajes a la IA por licencia y hora."""

    def __init__(self):
        self._usos = defaultdict(deque)
        self._cerrojo = threading.Lock()

    def gastar(self, quien: str) -> int:
        with self._cerrojo:
            usos, ahora = self._usos[quien], time.monotonic()
            while usos and usos[0] < ahora - 3600:
                usos.popleft()
            if len(usos) >= config.IA_LIMITE_HORA:
                raise HTTPException(429, "Has llegado al límite de mensajes por hora.")
            usos.append(ahora)
            return config.IA_LIMITE_HORA - len(usos)


class Operacion(BaseModel):
    tipo: str
    params: dict = Field(default_factory=dict)


class Estado(BaseModel):
    seleccion: dict[str, dict[str, str] | None] = Field(default_factory=dict)
    operaciones: list[Operacion] = Field(default_factory=list, max_length=config.MAX_OPERACIONES)


class PeticionVista(Estado):
    pagina: int = 0
    solo_cambios: bool = False


class Mensaje(BaseModel):
    rol: str
    texto: str = Field(max_length=8000)


class PeticionChat(Estado):
    mensajes: list[Mensaje] = Field(min_length=1, max_length=50)
    compartir_valores: bool = False


class PeticionContexto(Estado):
    compartir_valores: bool = False


class PeticionAnalisis(BaseModel):
    opciones: dict = Field(default_factory=dict)


app = FastAPI(title="Clipformat", version=__version__)
almacen, limitador = Almacen(), Limitador()


@app.middleware("http")
async def seguridad(request: Request, call_next):
    tamano = request.headers.get("content-length", "")
    if tamano.isdigit() and int(tamano) > config.MAX_BYTES + 1024 * 1024:
        return JSONResponse({"detail": "Archivo demasiado grande."}, status_code=413)
    respuesta = await call_next(request)
    respuesta.headers["X-Content-Type-Options"] = "nosniff"
    respuesta.headers["Referrer-Policy"] = "no-referrer"
    respuesta.headers["Cache-Control"] = "no-store"
    if not request.url.path.startswith(("/docs", "/redoc")):
        respuesta.headers["Content-Security-Policy"] = (
            "default-src 'self'; img-src 'self' data:; base-uri 'none'; frame-ancestors 'none'")
    return respuesta


@app.exception_handler(ValueError)
async def error_de_datos(_: Request, error: ValueError):
    return JSONResponse({"detail": str(error)}, status_code=400)


def licencia_de(request: Request) -> dict | None:
    cabecera = request.headers.get("authorization", "")
    if not cabecera.lower().startswith("bearer "):
        return None
    return licencias.verificar(cabecera[7:], config.SECRETO)


@app.get("/api/config")
def configuracion():
    url = config.URL_PAGO if config.URL_PAGO.startswith(("https://", "http://")) else ""
    return {
        "version": __version__,
        "tipos": [{"clave": t.clave, "etiqueta": t.etiqueta, "ejemplo": t.ejemplo} for t in tipos.TIPOS],
        "operaciones": operaciones.catalogo(),
        "limites": {"mb": config.MAX_BYTES // 1024 // 1024, "filas": config.MAX_FILAS},
        "pro": {"precio": config.PRECIO_PRO, "url_pago": url},
        "ia": {"disponible": asistente.disponible()},
    }


@app.get("/api/plan")
def plan(request: Request):
    datos = licencia_de(request)
    if not datos:
        return {"plan": "gratis"}
    return {"plan": "pro", "cliente": datos["cliente"], "caduca": datos["exp"]}


def _analizar(tabla: Tabla, receta: dict | None, opciones: dict | None = None) -> tuple[Informe, dict]:
    if receta and opciones is None:
        opciones = receta["opciones"]
    informe = analizar(tabla, opciones)
    inicial = recetas.cargar(informe, receta) if receta else {"decisiones": {}, "ediciones": {}, "operaciones": []}
    return informe, inicial


def _analisis(clave: str, s: Sesion, inicial: dict) -> dict:
    return {
        "id": clave, "archivo": s.tabla.nombre, "filas": len(s.tabla.datos), "hojas": s.tabla.hojas,
        "hoja": s.tabla.hoja, "avisos": s.tabla.avisos, "opciones": s.informe.opciones,
        "estado_inicial": inicial, **a_dict(s.informe),
    }


# Funciones síncronas: FastAPI las ejecuta en un hilo y no bloquean el servidor.
@app.post("/api/sesiones")
def subir(archivo: UploadFile = File(...), receta: UploadFile | None = File(None),
          hoja: str | None = Form(None)):
    contenido = archivo.file.read(config.MAX_BYTES + 1)
    tabla = leer_tabla(contenido, Path(archivo.filename or "datos.csv").name, hoja)
    reglas = None
    if receta and receta.filename:
        try:
            reglas = json.loads(receta.file.read(1024 * 1024))
        except ValueError as error:
            raise ValueError("La receta no es un archivo JSON válido.") from error
        recetas.validar(reglas)
    informe, inicial = _analizar(tabla, reglas)
    sesion = Sesion(tabla, informe, reglas)
    clave = almacen.crear(sesion)
    log.info("sesión nueva: %d filas, %d columnas", *tabla.datos.shape)
    return _analisis(clave, sesion, inicial)


@app.post("/api/sesiones/{clave}/analizar")
def reanalizar(clave: str, peticion: PeticionAnalisis):
    s = almacen.obtener(clave)
    s.informe, inicial = _analizar(s.tabla, s.receta, peticion.opciones)
    s.trabajo = s.estado = None
    return _analisis(clave, s, inicial)


def _trabajo(s: Sesion, estado: Estado) -> Trabajo:
    """Recalcula solo si las decisiones han cambiado (así pasar de página es inmediato)."""
    nuevo = {"seleccion": estado.seleccion, "operaciones": [o.model_dump() for o in estado.operaciones]}
    if s.trabajo is None or s.estado != nuevo:
        s.trabajo = aplicar(s.informe, nuevo["seleccion"], nuevo["operaciones"])
        s.estado = nuevo
    return s.trabajo


@app.post("/api/sesiones/{clave}/vista")
def previsualizar(clave: str, peticion: PeticionVista):
    s = almacen.obtener(clave)
    return vista(_trabajo(s, peticion), s.informe, peticion.pagina, peticion.solo_cambios)


@app.get("/api/sesiones/{clave}/descargar/{que}")
def descargar(clave: str, que: str):
    s = almacen.obtener(clave)
    trabajo, estado = s.trabajo, s.estado
    if not trabajo:
        raise HTTPException(409, "Espera a que termine la vista previa antes de descargar.")
    base = Path(s.tabla.nombre).stem
    xlsx = "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"
    if que == "csv":
        separador = s.tabla.delimitador.replace(SIN_DELIMITADOR, ";")
        datos = exportar.exportar_csv(trabajo.columnas, trabajo.iterar_filas(), separador)
        nombre, tipo = f"{base}_corregido.csv", "text/csv"
    elif que == "xlsx":
        datos, nombre, tipo = exportar.exportar_xlsx(trabajo), f"{base}_corregido.xlsx", xlsx
    elif que == "informe":
        datos = exportar.exportar_informe(trabajo.cambios, s.informe.incidencias)
        nombre, tipo = f"{base}_informe.xlsx", xlsx
    elif que == "receta":
        contenido = recetas.crear(s.informe, estado["seleccion"], estado["operaciones"])
        datos = json.dumps(contenido, ensure_ascii=False, indent=2).encode()
        nombre, tipo = f"{base}_receta.json", "application/json"
    else:
        raise HTTPException(404, "Descarga desconocida.")
    return Response(datos, media_type=tipo, headers={
        "Content-Disposition": f"attachment; filename*=UTF-8''{quote(nombre)}"})


@app.post("/api/sesiones/{clave}/asistente/contexto")
def contexto_ia(clave: str, peticion: PeticionContexto):
    s = almacen.obtener(clave)
    return asistente.contexto(_trabajo(s, peticion), peticion.compartir_valores)


@app.post("/api/sesiones/{clave}/asistente")
def chat(clave: str, peticion: PeticionChat, request: Request):
    datos = licencia_de(request)
    if not datos:            # la comprobación del plan se hace siempre en el servidor
        raise HTTPException(402, "El asistente de IA forma parte del plan Pro.")
    s = almacen.obtener(clave)
    cliente = getattr(app.state, "cliente_ia", None)
    if cliente is None:
        if not asistente.disponible():
            raise HTTPException(503, "El asistente no está configurado en este servidor.")
        cliente = app.state.cliente_ia = asistente.crear_cliente()
    trabajo = _trabajo(s, peticion)
    restantes = limitador.gastar(datos["cliente"])
    try:
        salida = asistente.conversar(cliente, [m.model_dump() for m in peticion.mensajes], trabajo,
                                     peticion.compartir_valores)
    except asistente.ErrorIA as error:
        raise HTTPException(error.codigo, str(error)) from error
    return {**salida, "restantes": restantes}


@app.delete("/api/sesiones/{clave}", status_code=204)
def borrar(clave: str):
    almacen.borrar(clave)


@app.get("/api/salud")
def salud():
    return {"estado": "ok", "version": __version__}


@app.get("/")
def inicio():
    return FileResponse(ESTATICOS / "index.html")


app.mount("/static", StaticFiles(directory=ESTATICOS), name="static")
