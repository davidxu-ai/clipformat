// Estado de la revisión y reglas derivadas. No toca la pantalla.
export const estado = {
  config: null, sesion: null, opciones: {}, vista: null,
  decisiones: {},   // id de propuesta -> true/false (solo lo que el usuario ha cambiado)
  ediciones: {},    // id de propuesta -> {valor original: valor final}
  operaciones: [],  // {id, tipo, params, activa, origen}
};

let contador = 0;
let oyente = () => {};
export const alCambiar = (funcion) => { oyente = funcion; };
export const cambio = () => oyente();

export const marcada = (p) => estado.decisiones[p.id] ?? p.confianza === "segura";

export function reiniciar(sesion) {
  const inicial = sesion.estado_inicial;
  Object.assign(estado, {
    sesion, vista: null, opciones: sesion.opciones,
    decisiones: { ...inicial.decisiones }, ediciones: { ...inicial.ediciones }, operaciones: [],
  });
  inicial.operaciones.forEach((o) => anadirOperacion(o.tipo, o.params, "receta"));
}

export function anadirOperacion(tipo, params, origen) {
  contador += 1;
  estado.operaciones.push({ id: contador, tipo, params, origen, activa: true, error: "" });
}

export const activas = () => estado.operaciones.filter((o) => o.activa);

// Lo que se envía al servidor para calcular el resultado.
export function peticion() {
  const seleccion = Object.fromEntries(
    estado.sesion.propuestas.filter(marcada).map((p) => [p.id, estado.ediciones[p.id] ?? null]));
  return { seleccion, operaciones: activas().map(({ tipo, params }) => ({ tipo, params })) };
}

export const columnasActuales = () => (estado.vista ?? estado.sesion).columnas.map((c) => c.nombre);

export function describir({ tipo, params }) {
  const spec = estado.config.operaciones.find((o) => o.clave === tipo);
  if (!spec) return tipo;
  return spec.plantilla.replace(/\{(\w+)\}/g, (_, nombre) => {
    const p = spec.parametros.find((x) => x.nombre === nombre);
    const valor = params[nombre] ?? p?.defecto ?? "";
    if (Array.isArray(valor)) return valor.map((v) => `«${v}»`).join(", ");
    if (p?.clase === "opcion") return p.opciones.find(([v]) => v === valor)?.[1] ?? valor;
    return valor;
  }).replace(/ «»/g, "");
}
