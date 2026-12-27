# Clipformat

Aplicación web para personal administrativo que ordena hojas de cálculo (CSV y Excel).
Subir el archivo → decidir los cambios (arriba) → ver cómo queda (abajo) → descargar.

## Arrancar (Windows)

```powershell
python -m venv .venv
.venv\Scripts\activate
pip install -r requirements.txt
python -m clipformat          # http://127.0.0.1:8000
```

En Linux o macOS se activa con `source .venv/bin/activate`. La API se documenta en `/docs`
(la interfaz de Swagger se descarga de Internet). En la portada, «Probar con un ejemplo» carga
un archivo inventado (`clipformat/static/ejemplo.csv`).

Con Docker (sin probar): `docker build -t clipformat .` y
`docker run -p 8000:8000 --env-file .env clipformat`.

## Plan Pro y asistente de IA

El asistente traduce peticiones («junta nombre y apellidos», «borra las filas sin DNI») en cambios
que el usuario revisa antes de añadirlos. Solo lo puede usar quien tenga una licencia Pro; el
servidor la comprueba en cada mensaje.

1. Copia `.env.example` como `.env` en la carpeta desde la que arrancas y rellena:
   `CLIPFORMAT_SECRETO` (firma las licencias) y `ANTHROPIC_API_KEY` (clave de la API de Claude).
2. Genera el secreto: `python -c "import secrets; print(secrets.token_urlsafe(32))"`.
3. Crea una licencia: `python -m clipformat.licencias "Nombre del cliente" --dias 30`.
4. En la web, botón «Activar Pro», pega la clave.

Para cobrar, pon en `CLIPFORMAT_URL_PAGO` un enlace de pago (por ejemplo, un Payment Link de
Stripe) y en `CLIPFORMAT_PRECIO_PRO` el texto del precio. La aplicación **no procesa pagos ni
entrega claves sola**: tras cobrar, se genera la licencia a mano. Las licencias no se pueden
revocar una a una antes de que caduquen; cambiar el secreto invalida todas.

### Qué se envía a la IA

Los nombres y tipos de las columnas, el número de filas y lo que escriba el usuario. No se envían
filas. Si el usuario marca la casilla, también las listas de valores de columnas cortas que, por su
nombre, no parecen personales. Ese filtro es una heurística sobre el nombre, así que conviene usar
«Ver qué se envía». Si un archivo no tiene fila de cabecera, la primera fila se toma como nombres
de columna y sí se enviaría.

## Qué corrige

- **Tipos de dato:** fechas, horas, sí/no, números, importes, porcentajes, DNI/NIE/CIF, IBAN
  (también desde el número de cuenta antiguo), nº de la Seguridad Social, teléfonos, correos, webs,
  códigos postales, provincias, países, direcciones, nombres de persona, sexo, estado civil y
  matrículas.
- **Coherencia:** el mismo valor escrito de varias formas, erratas, espacios y marcadores de dato
  ausente, columnas duplicadas, complementarias o vacías, filas repetidas, y avisos entre columnas
  (código postal y provincia, mismo documento con nombres distintos...).
- **Cambios propios:** reemplazar, reemplazar con condición, mayúsculas, rellenar vacíos, renombrar,
  eliminar, dividir y unir columnas, «Apellidos, Nombre», extraer año o mes, provincia desde el
  código postal, eliminar filas, quitar duplicados y ordenar.

Por defecto las fechas quedan como `31/12/2026` y las respuestas como `Sí`/`No`; arriba se puede
cambiar. Lo dudoso se propone sin marcar. Lo que no se entiende se avisa y no se toca. Cada celda
cambiada figura en el informe con su fila original.

## Tests

```powershell
pip install -r requirements-dev.txt
python -m pytest
```

El asistente se prueba con el SDK de Anthropic contra un servidor local que imita la API:
no gasta dinero ni necesita clave, y no sustituye a una prueba con la API real.

## Estructura

```
clipformat/
  lectura.py      CSV/XLSX -> tabla de texto
  valores.py      interpretación de un valor (fechas, booleanos, DNI...)
  tipos/          un tipo de dato por clase; registro en __init__.py
  analisis.py     perfilado, propuestas y avisos
  operaciones.py  catálogo de cambios propios (web, IA y recetas salen de aquí)
  aplicar.py      aplicación y registro de cambios
  resumen.py      vista previa
  receta.py       repetir las decisiones en otro archivo
  exportar.py     CSV, XLSX e informe
  asistente.py    asistente de IA
  licencias.py    claves del plan Pro
  api.py          FastAPI
  static/         web (HTML, CSS y módulos JS sin compilación)
```

### Ampliar

- **Un tipo de dato:** subclase de `Tipo` (`tipos/base.py`) con `reconoce` y `normalizador`, y
  alta en la lista `TIPOS`. El orden de la lista es la prioridad de detección.
- **Un cambio propio:** una función con `@operacion(...)` en `operaciones.py`. El formulario de la
  web, la herramienta del asistente y las recetas se generan solos.

## Antes de publicarlo en Internet

Es un MVP para uso local o una demostración controlada. Faltan:

- HTTPS y un proxy inverso (Caddy o nginx) que limite tamaño y frecuencia de peticiones.
- Cuentas de usuario, pasarela de pago con alta automática y revocación de licencias.
- RGPD y ENS (ver `docs/NEGOCIO.md`).
- Para varios procesos o servidores: sesiones y límites de uso en un almacén compartido (Redis).

Límites configurables en `.env.example`. No se conservan las fórmulas ni el formato del Excel
original y se procesa una hoja cada vez. En los CSV exportados, los textos que Excel ejecutaría como
fórmula llevan un apóstrofo delante. La tipografía Public Sans se distribuye con su licencia OFL.
