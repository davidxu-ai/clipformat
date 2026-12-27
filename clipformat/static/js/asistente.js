// Plan Pro y asistente de IA. El servidor vuelve a comprobar la licencia en cada mensaje.
import { anadirOperacion, cambio, describir, estado, peticion } from "./estado.js";
import { pintarPropios } from "./ajustes.js";
import { $, $$, el, json, pedir } from "./util.js";

const CLAVE_ALMACEN = "clipformat.licencia";
const SUGERENCIAS = [
  "Junta el nombre y los apellidos en una columna",
  "Elimina las filas que no tengan DNI",
  "Crea una columna con el año de la fecha de alta",
  "Quita las personas repetidas según el DNI",
];
let licencia = "";
let plan = { plan: "gratis" };
let historial = [];

const cabeceras = () => (licencia ? { Authorization: `Bearer ${licencia}` } : {});

function guardar(valor) {
  licencia = valor;
  try {
    if (valor) localStorage.setItem(CLAVE_ALMACEN, valor);
    else localStorage.removeItem(CLAVE_ALMACEN);
  } catch { /* sin almacenamiento: la clave dura lo que la pestaña */ }
}

async function comprobarPlan() {
  plan = await pedir("/api/plan", { headers: cabeceras() });
  pintarPlan();
}

function pintarPlan() {
  const pro = plan.plan === "pro";
  $("#boton-plan").textContent = pro ? "Plan Pro activo" : "Activar Pro";
  $("#asistente-bloqueado").hidden = pro;
  $("#asistente-activo").hidden = !pro;
  $("#quitar-clave").hidden = !licencia;
  $("#estado-plan").textContent = pro
    ? `Licencia de ${plan.cliente}, válida hasta el ${new Date(plan.caduca * 1000).toLocaleDateString("es-ES")}.`
    : "Escribe la clave que recibiste al contratar el plan.";
  const disponible = estado.config.ia.disponible;
  $$("#chat textarea, #enviar").forEach((c) => { c.disabled = !disponible; });
  if (pro && !disponible && !$("#conversacion").childElementCount) {
    burbuja("El asistente todavía no está configurado en este servidor.");
  }
}

function burbuja(texto, mia = false) {
  const nodo = el("div", { className: mia ? "burbuja mia" : "burbuja", textContent: texto });
  $("#conversacion").append(nodo);
  nodo.scrollIntoView({ block: "end" });
  return nodo;
}

function mostrarPropuestas(operaciones) {
  const botones = operaciones.map((operacion) => {
    const boton = el("button", { type: "button", className: "boton secundario", textContent: "Añadir" });
    boton.onclick = () => {
      anadirOperacion(operacion.tipo, operacion.params, "ia");
      boton.disabled = true;
      boton.textContent = "Añadido";
      pintarPropios();
      cambio();
    };
    $("#conversacion").append(el("div", { className: "propuesta-ia" }, el("p", { textContent: describir(operacion) }), boton));
    return boton;
  });
  if (botones.length > 1) {
    const todos = el("button", { type: "button", className: "boton", textContent: "Añadir todos" });
    todos.onclick = () => { botones.forEach((b) => b.click()); todos.remove(); };
    $("#conversacion").append(todos);
  }
  $("#conversacion").lastElementChild?.scrollIntoView({ block: "end" });
}

async function enviar(texto) {
  const sesion = estado.sesion.id;
  burbuja(texto, true);
  $("#sugerencias").hidden = true;
  historial.push({ rol: "usuario", texto });
  const espera = burbuja("Preparando los cambios…");
  $("#enviar").disabled = true;
  try {
    const cuerpo = { ...peticion(), mensajes: historial.slice(-12), compartir_valores: $("#compartir").checked };
    const r = await pedir(`/api/sesiones/${sesion}/asistente`, json(cuerpo, { headers: cabeceras() }));
    if (estado.sesion?.id !== sesion) return;      // cambió de archivo mientras tanto
    espera.textContent = r.respuesta;
    const propuestas = r.operaciones.map(describir);
    historial.push({ rol: "asistente", texto: propuestas.length ? `${r.respuesta}\n(Propuse: ${propuestas.join("; ")})` : r.respuesta });
    mostrarPropuestas(r.operaciones);
  } catch (error) {
    espera.textContent = error.message;
    historial.pop();
    $("#peticion").value = texto;
    if (error.estado === 402) await comprobarPlan();
  } finally {
    $("#enviar").disabled = !estado.config.ia.disponible;
  }
}

function abrir(visible) {
  $("#asistente").hidden = !visible;
  document.body.classList.toggle("con-asistente", visible);
  $("#abrir-asistente").setAttribute("aria-expanded", String(visible));
  if (visible) (plan.plan === "pro" ? $("#peticion") : $("#asistente-bloqueado button")).focus();
}

export function reiniciarAsistente() {
  historial = [];
  $("#conversacion").replaceChildren();
  $("#enviado").hidden = true;
  $("#sugerencias").hidden = false;
  $("#compartir").checked = false;
  abrir(false);
  pintarPlan();
}

export async function prepararAsistente() {
  const { precio, url_pago: url } = estado.config.pro;
  if (precio) $("#precio-pro").textContent = precio;
  ["#contratar", "#contratar-asistente"].forEach((id) => {
    if (url) Object.assign($(id), { href: url, hidden: false });
  });

  $("#abrir-asistente").onclick = () => abrir($("#asistente").hidden);
  $("#cerrar-asistente").onclick = () => { abrir(false); $("#abrir-asistente").focus(); };
  $("#sugerencias").replaceChildren(...SUGERENCIAS.map((texto) => {
    const boton = el("button", { type: "button", textContent: texto });
    boton.onclick = () => { $("#peticion").value = texto; $("#peticion").focus(); };
    return boton;
  }));
  $("#chat").onsubmit = (evento) => {
    evento.preventDefault();
    const texto = $("#peticion").value.trim();
    if (!texto) return;
    $("#peticion").value = "";
    enviar(texto);
  };
  $("#peticion").onkeydown = (evento) => {
    if (evento.key === "Enter" && !evento.shiftKey) { evento.preventDefault(); $("#chat").requestSubmit(); }
  };
  $("#que-se-envia").onclick = async () => {
    const caja = $("#enviado");
    if (!caja.hidden) { caja.hidden = true; return; }
    const contexto = await pedir(`/api/sesiones/${estado.sesion.id}/asistente/contexto`,
      json({ ...peticion(), compartir_valores: $("#compartir").checked }));
    caja.textContent = `Junto con tu mensaje:\n${contexto.filas} filas\n` + contexto.columnas
      .map((c) => `${c.nombre} (${c.tipo})${c.valores ? `: ${c.valores.join(", ")}` : ""}`).join("\n");
    caja.hidden = false;
  };

  const dialogo = $("#dialogo-pro");
  const abrirDialogo = () => { $("#error-clave").hidden = true; pintarPlan(); dialogo.showModal(); };
  $("#boton-plan").onclick = abrirDialogo;
  $$("[data-abrir-pro]").forEach((b) => { b.onclick = abrirDialogo; });
  $("#cerrar-pro").onclick = () => dialogo.close();
  $("#quitar-clave").onclick = async () => { guardar(""); await comprobarPlan(); };
  $("#formulario-pro").onsubmit = async (evento) => {
    evento.preventDefault();
    const anterior = licencia;
    licencia = $("#clave").value.trim();
    await comprobarPlan();
    if (plan.plan === "pro") {
      guardar(licencia);
      $("#clave").value = "";
      dialogo.close();
    } else {
      licencia = anterior;
      await comprobarPlan();
      $("#error-clave").textContent = "Esa clave no es válida o ha caducado. Revisa que esté completa.";
      $("#error-clave").hidden = false;
    }
  };

  try { licencia = localStorage.getItem(CLAVE_ALMACEN) ?? ""; } catch { licencia = ""; }
  await comprobarPlan();
}
