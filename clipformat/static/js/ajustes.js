// Panel superior: formatos, correcciones propuestas, columnas, cambios propios y avisos.
import { anadirOperacion, cambio, columnasActuales, describir, estado, marcada } from "./estado.js";
import { $, $$, el, numero } from "./util.js";

// [opción, etiqueta, [[valor, ejemplo]], tipos de columna a los que afecta]
const FORMATOS = [
  ["fecha", "Fechas", [["es", "31/12/2026"], ["iso", "2026-12-31"], ["usa", "12/31/2026"], ["largo", "31 de diciembre de 2026"]], ["fecha"]],
  ["orden_fecha", "Fechas dudosas", [["auto", "No tocarlas"], ["dmy", "Son día/mes"], ["mdy", "Son mes/día"]], ["fecha"]],
  ["booleano", "Sí / No", [["Sí/No", "Sí / No"], ["S/N", "S / N"], ["1/0", "1 / 0"], ["True/False", "True / False"]], ["booleano"]],
  ["decimal", "Decimales", [["auto", "La habitual"], [",", "Coma (1,5)"], [".", "Punto (1.5)"]], ["numero", "importe", "porcentaje"]],
  ["importe", "Importes", [["simple", "1250,00"], ["miles", "1.250,00"], ["euros", "1.250,00 €"]], ["importe"]],
  ["telefono", "Teléfonos", [["seguido", "600123456"], ["espaciado", "600 123 456"]], ["telefono"]],
  ["iban", "IBAN", [["grupos", "En grupos de 4"], ["seguido", "Sin espacios"]], ["iban"]],
  ["sexo", "Sexo", [["Hombre/Mujer", "Hombre/Mujer"], ["H/M", "H/M"], ["Masculino/Femenino", "Masc./Femenino"]], ["sexo"]],
];

export const PERFILES = {
  oficina: { fecha: "es", booleano: "Sí/No", decimal: ",", importe: "simple", telefono: "seguido", iban: "grupos", sexo: "Hombre/Mujer" },
  datos: { fecha: "iso", booleano: "1/0", decimal: ".", importe: "simple", telefono: "seguido", iban: "seguido", sexo: "H/M" },
};

const opcion = (valor, texto) => el("option", { value: valor, textContent: texto });

export function pintarFormatos() {
  const presentes = new Set(estado.sesion.columnas.map((c) => c.tipo));
  const controles = FORMATOS.filter(([, , , tipos]) => tipos.some((t) => presentes.has(t))).map(([nombre, etiqueta, valores]) => {
    const selector = el("select", { name: nombre }, ...valores.map(([v, t]) => opcion(v, t)));
    selector.value = estado.opciones[nombre];
    return el("label", {}, etiqueta, selector);
  });
  $("#formatos").replaceChildren(...(controles.length ? controles : [el("span", { className: "nota", textContent: "Este archivo no tiene datos con formato configurable." })]));
}

// --- Correcciones propuestas ------------------------------------------------

function tablaDeCambios(p) {
  const cuerpo = el("tbody");
  const visibles = p.cambios.filter((c) => c.n > 0);
  const pintar = (desde, hasta) => visibles.slice(desde, hasta).forEach((c) => {
    const entrada = el("input", { value: estado.ediciones[p.id]?.[c.de] ?? c.a, ariaLabel: `Valor final para ${c.de}` });
    entrada.onchange = () => {
      const editados = { ...estado.ediciones[p.id] };
      if (entrada.value === c.a) delete editados[c.de];
      else editados[c.de] = entrada.value;
      if (Object.keys(editados).length) estado.ediciones[p.id] = editados;
      else delete estado.ediciones[p.id];
      cambio();
    };
    cuerpo.append(el("tr", {}, el("td", { className: "texto", textContent: c.de }), el("td", {}, entrada),
      el("td", { textContent: numero(c.n) })));
  });
  pintar(0, 50);
  const caja = el("div", { className: "detalle" }, el("table", { className: "compacta" },
    el("thead", {}, el("tr", {}, ...["Ahora", "Quedará", "Veces"].map((t) => el("th", { textContent: t })))), cuerpo));
  if (visibles.length > 50) {
    const mas = el("button", { type: "button", className: "boton enlace", textContent: `Ver los ${numero(visibles.length)} valores` });
    mas.onclick = () => { pintar(50); mas.remove(); };
    caja.append(mas);
  }
  return caja;
}

function filaPropuesta(p) {
  const casilla = el("input", { type: "checkbox", checked: marcada(p) });
  casilla.onchange = () => {
    estado.decisiones[p.id] = casilla.checked;
    contarCorrecciones();
    cambio();
  };
  const celdas = p.cambios.reduce((suma, c) => suma + c.n, 0);
  const fila = el("div", { className: "fila" }, el("label", { className: "casilla" }, casilla, p.titulo),
    p.confianza === "revisar" && el("span", { className: "revisar", textContent: "revisar" }),
    celdas > 0 && el("span", { className: "nota", textContent: celdas === 1 ? "1 celda" : `${numero(celdas)} celdas` }));
  const nodo = el("div", { className: "propuesta" }, fila);
  if (celdas > 0 && p.tipo !== "espacios") {
    const boton = el("button", { type: "button", className: "boton enlace", textContent: "Ver y editar" });
    boton.setAttribute("aria-expanded", "false");
    let detalle;
    boton.onclick = () => {
      if (!detalle) { detalle = tablaDeCambios(p); nodo.append(detalle); detalle.hidden = true; }
      detalle.hidden = !detalle.hidden;
      boton.textContent = detalle.hidden ? "Ver y editar" : "Ocultar";
      boton.setAttribute("aria-expanded", String(!detalle.hidden));
    };
    fila.append(boton);
  }
  return nodo;
}

function contarCorrecciones() {
  const propuestas = estado.sesion.propuestas;
  $("#n-correcciones").textContent = `${propuestas.filter(marcada).length} de ${propuestas.length}`;
}

export function pintarCorrecciones() {
  const filtro = $("#filtro").value.trim().toLocaleLowerCase("es");
  const grupos = new Map();
  estado.sesion.propuestas.forEach((p) => {
    const nombre = p.columna ?? "Toda la tabla";
    if (!nombre.toLocaleLowerCase("es").includes(filtro)) return;
    if (!grupos.has(nombre)) {
      const tipo = estado.sesion.columnas.find((c) => c.nombre === p.columna)?.etiqueta;
      grupos.set(nombre, el("div", { className: "grupo" },
        el("h3", {}, nombre, tipo && el("small", { textContent: tipo })), el("div")));
    }
    grupos.get(nombre).lastChild.append(filaPropuesta(p));
  });
  $("#correcciones").replaceChildren(...(grupos.size ? grupos.values()
    : [el("p", { className: "nota", textContent: filtro ? "Ninguna columna coincide con la búsqueda." : "No se han detectado incoherencias que corregir." })]));
  contarCorrecciones();
}

// --- Columnas -------------------------------------------------------------

export function pintarColumnas(alCambiarTipo) {
  const filas = estado.sesion.columnas.map((c) => {
    const tipo = el("select", { ariaLabel: `Tipo de dato de ${c.nombre}` },
      ...estado.config.tipos.map((t) => opcion(t.clave, t.etiqueta)));
    if (c.tipo === "vacia") { tipo.prepend(opcion("vacia", "Vacía")); tipo.disabled = true; }
    tipo.value = c.tipo;
    tipo.onchange = () => alCambiarTipo(c.nombre, tipo.value);
    const accion = (texto, ejecutar) => {
      const boton = el("button", { type: "button", className: "boton enlace", textContent: texto });
      boton.onclick = ejecutar;
      return boton;
    };
    return el("tr", {}, el("td", { className: "texto", textContent: c.nombre }), el("td", {}, tipo),
      el("td", { textContent: numero(c.distintos) }), el("td", { textContent: numero(c.vacios) }),
      el("td", {}, accion("Renombrar", () => abrirFormulario("renombrar_columna", { columna: c.nombre })),
        accion("Eliminar", () => { anadirOperacion("eliminar_columna", { columna: c.nombre }, "manual"); pintarPropios(); cambio(); })));
  });
  $("#p-columnas").replaceChildren(
    el("p", { className: "nota", textContent: "Si el tipo detectado no es el correcto, cámbialo y las propuestas se recalculan." }),
    el("table", { className: "compacta" }, el("thead", {}, el("tr", {},
      ...["Columna", "Tipo de dato", "Valores distintos", "Vacías", ""].map((t) => el("th", { textContent: t })))),
      el("tbody", {}, ...filas)));
  $("#n-columnas").textContent = String(estado.sesion.columnas.length);
}

// --- Cambios propios --------------------------------------------------------

let elegidas = [];   // columnas marcadas, en el orden en que se marcan

function campo(p) {
  if (p.clase === "columnas") {
    const casillas = columnasActuales().map((c) => {
      const marca = el("input", { type: "checkbox", value: c, checked: elegidas.includes(c) });
      marca.onchange = () => { elegidas = marca.checked ? [...elegidas, c] : elegidas.filter((x) => x !== c); };
      return el("label", { className: "casilla" }, marca, c);
    });
    return el("fieldset", {}, el("legend", { textContent: p.etiqueta }), ...casillas);
  }
  let control;
  if (p.clase === "columna") control = el("select", { name: p.nombre }, ...columnasActuales().map((c) => opcion(c, c)));
  else if (p.clase === "opcion") {
    control = el("select", { name: p.nombre }, ...p.opciones.map(([v, t]) => opcion(v, t)));
    control.value = p.defecto;
  } else {
    control = el("input", { name: p.nombre, value: p.defecto, maxLength: 200, required: p.obligatorio && p.nombre !== "separador" });
  }
  return el("label", {}, p.etiqueta, control);
}

export function pintarCampos(valores = {}) {
  const spec = estado.config.operaciones.find((o) => o.clave === $("#tipo-cambio").value);
  elegidas = [...(valores.columnas ?? [])];
  $("#ayuda-cambio").textContent = spec.descripcion;
  $("#campos-cambio").replaceChildren(...spec.parametros.map(campo));
  Object.entries(valores).forEach(([nombre, valor]) => {
    const control = $(`#campos-cambio [name="${nombre}"]`);
    if (control) control.value = valor;
  });
}

// Al cambiar las columnas del resultado, actualiza los desplegables sin perder lo escrito.
export function refrescarCampos() {
  const columnas = columnasActuales();
  const actuales = $$("#campos-cambio fieldset input").map((i) => i.value);
  const desplegables = estado.config.operaciones.find((o) => o.clave === $("#tipo-cambio").value)
    .parametros.filter((p) => p.clase === "columna").map((p) => $(`#campos-cambio select[name="${p.nombre}"]`));
  const distintas = (lista) => lista.join("\u0000") !== columnas.join("\u0000");
  const obsoleto = desplegables.some((s) => distintas([...s.options].map((o) => o.value)))
    || (actuales.length > 0 && distintas(actuales));
  if (!obsoleto) return;
  const valores = Object.fromEntries($$("#campos-cambio [name]").map((c) => [c.name, c.value])
    .filter(([nombre, v]) => !desplegables.some((s) => s.name === nombre) || columnas.includes(v)));
  pintarCampos({ ...valores, columnas: elegidas.filter((c) => columnas.includes(c)) });
}

export function prepararFormulario() {
  $("#tipo-cambio").replaceChildren(...estado.config.operaciones.map((o) => opcion(o.clave, o.etiqueta)));
  $("#tipo-cambio").onchange = () => pintarCampos();
  $("#nuevo-cambio").onsubmit = (evento) => {
    evento.preventDefault();
    const tipo = $("#tipo-cambio").value;
    const params = Object.fromEntries($$("#campos-cambio [name]").map((c) => [c.name, c.value]));
    const multiple = estado.config.operaciones.find((o) => o.clave === tipo).parametros.find((p) => p.clase === "columnas");
    if (multiple) {
      if (!elegidas.length) { $("#campos-cambio fieldset input")?.focus(); return; }
      params[multiple.nombre] = [...elegidas];
    }
    anadirOperacion(tipo, params, "manual");
    pintarCampos();
    pintarPropios();
    cambio();
  };
}

export function pintarPropios() {
  const origen = { ia: "propuesto por la IA", receta: "de tu receta", manual: "" };
  const filas = estado.operaciones.map((o) => {
    const casilla = el("input", { type: "checkbox", checked: o.activa, ariaLabel: "Aplicar este cambio" });
    casilla.onchange = () => { o.activa = casilla.checked; o.error = ""; pintarPropios(); cambio(); };
    const quitar = el("button", { type: "button", className: "boton enlace", textContent: "Quitar" });
    quitar.onclick = () => { estado.operaciones = estado.operaciones.filter((x) => x !== o); pintarPropios(); cambio(); };
    return el("li", {}, casilla, el("div", {}, describir(o),
      origen[o.origen] && el("span", { className: "origen", textContent: origen[o.origen] }),
      o.error && el("div", { className: "error", textContent: o.error })), quitar);
  });
  $("#mis-cambios").replaceChildren(...(filas.length ? filas
    : [el("li", { className: "nota", textContent: "Todavía no has añadido ningún cambio propio." })]));
  $("#n-propios").textContent = String(estado.operaciones.filter((o) => o.activa).length);
}

export function abrirFormulario(tipo, valores) {
  $("#t-propios").click();
  $("#tipo-cambio").value = tipo;
  pintarCampos(valores);
  $("#campos-cambio input, #campos-cambio select:not([name=columna])")?.focus();
}

// --- Avisos ---------------------------------------------------------------

export function pintarAvisos() {
  const avisos = estado.sesion.incidencias.map((i) => el("div", { className: "aviso" },
    el("strong", { textContent: i.columna ?? "Toda la tabla" }),
    el("div", { textContent: i.total ? `${i.mensaje} (${i.total === 1 ? "1 fila" : `${numero(i.total)} filas`})` : i.mensaje }),
    i.ejemplos.length > 0 && el("div", { className: "nota", textContent: `Ejemplos: ${i.ejemplos.join("  |  ")}` }),
    i.filas.length > 0 && el("details", {}, el("summary", { className: "nota", textContent: "Ver números de fila" }),
      el("div", { className: "nota", textContent: i.filas.join(", ") }))));
  $("#p-avisos").replaceChildren(...(avisos.length
    ? [el("p", { className: "nota", textContent: "Estos datos no se cambian solos. Revísalos o corrígelos con «Mis cambios»." }), ...avisos]
    : [el("p", { className: "nota", textContent: "No hay avisos." })]));
  $("#n-avisos").textContent = String(estado.sesion.incidencias.length);
}
