// Panel inferior: resumen en vivo de cómo quedará la tabla.
import { estado } from "./estado.js";
import { $, el, numero } from "./util.js";

export const preferencias = { modo: "tabla", pagina: 0, soloCambios: false, verAntes: false };

const celdaTitulo = (texto, clase = "") => el("th", { textContent: texto, className: clase, scope: "col" });

function cifra(etiqueta, valor) {
  return el("div", {}, el("dt", { textContent: etiqueta }), el("dd", { textContent: valor }));
}

const antesDespues = (a, b) => (a === b ? numero(b) : `${numero(a)} → ${numero(b)}`);

function tablaDeFilas(vista) {
  const cabecera = el("tr", {}, celdaTitulo("Fila", "n"),
    ...vista.columnas.map((c) => celdaTitulo(c.nombre, c.nueva ? "nueva" : "")));
  const filas = vista.filas.map((f) => el("tr", {}, el("td", { className: "n", textContent: f.n }),
    ...f.celdas.map((valor, j) => {
      const antes = f.antes[j];
      if (antes === undefined) return el("td", { textContent: valor, title: valor });
      const celda = el("td", { className: "cambiada", title: `Antes: ${antes}` });
      if (preferencias.verAntes) celda.append(el("del", { textContent: antes || "(vacía)" }));
      celda.append(valor || "(vacía)");
      return celda;
    })));
  if (!filas.length) {
    filas.push(el("tr", {}, el("td", { colSpan: vista.columnas.length + 1,
      textContent: preferencias.soloCambios ? "Ninguna fila tiene cambios." : "No quedan filas." })));
  }
  return [el("thead", {}, cabecera), el("tbody", {}, ...filas)];
}

function tablaDeColumnas(vista) {
  const etiqueta = (clave) => estado.config.tipos.find((t) => t.clave === clave)?.etiqueta ?? "Vacía";
  const filas = vista.columnas.map((c) => el("tr", {},
    el("td", { textContent: c.nueva ? `${c.nombre} (nueva)` : c.nombre }),
    el("td", { textContent: etiqueta(c.tipo) }),
    el("td", { textContent: c.distintos_antes === null ? numero(c.distintos) : antesDespues(c.distintos_antes, c.distintos) }),
    el("td", { textContent: numero(c.vacios) }),
    el("td", { textContent: numero(c.cambios), className: c.cambios ? "cambiada" : "" })));
  vista.resumen.columnas_eliminadas.forEach((nombre) => filas.push(el("tr", {},
    el("td", {}, el("del", { textContent: nombre })), el("td", { colSpan: 4, textContent: "Se eliminará" }))));
  return [el("thead", {}, el("tr", {}, ...["Columna", "Tipo", "Valores distintos", "Vacías", "Celdas cambiadas"]
    .map((t) => celdaTitulo(t)))), el("tbody", {}, ...filas)];
}

export function pintarResultado() {
  const vista = estado.vista;
  const r = vista.resumen;
  $("#cifras").replaceChildren(
    cifra("celdas modificadas", numero(r.celdas_modificadas)),
    cifra(r.filas_eliminadas ? `filas (${numero(r.filas_eliminadas)} menos)` : "filas", antesDespues(r.filas_antes, r.filas)),
    cifra("columnas", antesDespues(r.columnas_antes, r.columnas)),
    cifra("avisos por revisar", numero(estado.sesion.incidencias.length)));
  $("#reglas").replaceChildren(...r.por_regla.map(([regla, n]) => el("li", { textContent: `${regla}: ${numero(n)}` })));
  $("#vista").replaceChildren(...(preferencias.modo === "tabla" ? tablaDeFilas(vista) : tablaDeColumnas(vista)));
  preferencias.pagina = vista.pagina;
  $("#paginas").hidden = preferencias.modo !== "tabla" || vista.paginas < 2;
  $("#pagina").textContent = `Página ${numero(vista.pagina + 1)} de ${numero(vista.paginas)}`;
  $('[data-pagina="-1"]').disabled = vista.pagina === 0;
  $('[data-pagina="1"]').disabled = vista.pagina >= vista.paginas - 1;
  $("#resumen-barra").textContent = `${numero(r.filas)} filas, ${numero(r.columnas)} columnas y ${numero(r.celdas_modificadas)} celdas corregidas`;
}
