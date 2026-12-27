# Clipformat: monetización

Salvo donde se cita una fuente, son hipótesis que hay que validar con usuarios.

## A quién
Personal administrativo y funcionarios que mantienen a mano hojas de cálculo compartidas:
secretarías, universidades, ayuntamientos, asesorías, clínicas, ONG y pymes.

## Planes

| | Gratis | Pro |
|---|---|---|
| Detección, corrección, cambios propios, recetas y descargas | Sí | Sí |
| Asistente de IA | No | Sí |

El precio está sin decidir. Se configura con `CLIPFORMAT_PRECIO_PRO`.

## Coste del asistente
Modelo por defecto: Claude Haiku 5.5, 0,10 $ por millón de tokens de entrada y 0,50 $ por millón de
salida para peticiones de hasta 100.000 tokens (consultado en diciembre de 2026:
https://platform.claude.com/docs/en/models/haiku-5-5/overview). Cada mensaje envía el catálogo de
operaciones y las columnas, unos pocos miles de tokens, así que cabe esperar un coste del orden de
0,001 $. Es una estimación: hay que medirla con la API real antes de fijar precio.
El límite por licencia (`CLIPFORMAT_IA_LIMITE_HORA`, 30) acota el gasto.

## Vender al sector público
- El Esquema Nacional de Seguridad (Real Decreto 311/2022) se aplica al sector público **y a sus
  proveedores tecnológicos privados**
  (https://digital.gob.es/comunicacion/notas-prensa/secretaria-digitalizacion-e-inteligencia-artificial/2022/05/220503_np-esquema).
  Hay que prever el coste y el plazo de la conformidad antes de ofrecerlo como servicio.
- Protección de datos: contrato de encargado del tratamiento, política de privacidad, alojamiento
  en la UE y revisión de las condiciones de Anthropic para el asistente.
- Alternativa a explorar: instalación en los servidores del propio organismo, sin asistente o con
  él autorizado expresamente.
- Probablemente pidan factura y contrato en lugar de pago con tarjeta. La clave de licencia sirve
  para ese circuito.

## Primer experimento
Ofrecer la limpieza a 5 oficinas con un archivo real y medir: horas ahorradas, correcciones
aceptadas frente a rechazadas, qué piden al asistente, si vuelven al mes siguiente y cuánto pagarían.
Automatizar cobros y cuentas solo si vuelven.
