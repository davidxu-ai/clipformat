// Utilidades de interfaz. El contenido del usuario se inserta siempre como texto, nunca como HTML.
export const $ = (selector, raiz = document) => raiz.querySelector(selector);
export const $$ = (selector, raiz = document) => [...raiz.querySelectorAll(selector)];

export function el(etiqueta, atributos = {}, ...hijos) {
  const nodo = Object.assign(document.createElement(etiqueta), atributos);
  nodo.append(...hijos.filter((h) => h !== null && h !== undefined && h !== false));
  return nodo;
}

export const numero = (n) => n.toLocaleString("es-ES");

let temporizador;
export function avisar(texto) {
  const caja = $("#mensaje");
  caja.textContent = texto;
  caja.hidden = !texto;
  clearTimeout(temporizador);
  if (texto) temporizador = setTimeout(() => { caja.hidden = true; }, 7000);
}

export async function pedir(url, opciones = {}) {
  const respuesta = await fetch(url, opciones);
  if (respuesta.status === 204) return null;
  const cuerpo = await respuesta.json().catch(() => ({}));
  if (!respuesta.ok) {
    const error = new Error(typeof cuerpo.detail === "string" ? cuerpo.detail : "No se ha podido completar la petición.");
    error.estado = respuesta.status;
    throw error;
  }
  return cuerpo;
}

export const json = (cuerpo, { headers = {}, signal } = {}) => ({
  method: "POST", signal, body: JSON.stringify(cuerpo), headers: { "Content-Type": "application/json", ...headers },
});
