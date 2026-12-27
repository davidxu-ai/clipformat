// Coordina la portada, la subida del archivo, la vista previa en vivo y las descargas.
import * as ajustes from "./ajustes.js";
import { prepararAsistente, reiniciarAsistente } from "./asistente.js";
import { activas, alCambiar, estado, peticion, reiniciar } from "./estado.js";
import { pintarResultado, preferencias } from "./resultado.js";
import { $, $$, avisar, el, json, pedir } from "./util.js";

let ultimoEnvio = null;    // para releer otra hoja del mismo libro
let espera, controlador, turno = 0;

// --- Vista previa en vivo -------------------------------------------------

function descargasListas(listas) {
  $$("[data-descarga]").forEach((a) => {
    if (listas) a.href = `/api/sesiones/${estado.sesion.id}/descargar/${a.dataset.descarga}`;
    else a.removeAttribute("href");
    a.setAttribute("aria-disabled", String(!listas));
  });
}

function actualizarVista(retardo = 200) {
  descargasListas(false);
  $("#taller").classList.add("actualizando");
  $("#estado-vista").textContent = "Actualizando…";
  clearTimeout(espera);
  controlador?.abort();
  const miTurno = ++turno;
  espera = setTimeout(async () => {
    controlador = new AbortController();
    const enviadas = activas();
    try {
      const cuerpo = { ...peticion(), pagina: preferencias.pagina, solo_cambios: preferencias.soloCambios };
      const vista = await pedir(`/api/sesiones/${estado.sesion.id}/vista`, json(cuerpo, { signal: controlador.signal }));
      if (miTurno !== turno) return;
      estado.vista = vista;
      const errores = new Map(vista.errores.map((e) => [enviadas[e.indice], e.mensaje]));
      estado.operaciones.forEach((o) => { o.error = errores.get(o) ?? ""; });
      pintarResultado();
      ajustes.pintarPropios();
      ajustes.refrescarCampos();
      descargasListas(true);
      $("#estado-vista").textContent = errores.size ? `${errores.size} de tus cambios no se han podido aplicar` : "Al día";
    } catch (error) {
      if (error.name === "AbortError" || miTurno !== turno) return;
      $("#estado-vista").textContent = "No se ha podido actualizar";
      avisar(error.message);
      if (error.estado === 404) volverAlInicio(false);
    }
    $("#taller").classList.remove("actualizando");
  }, retardo);
}

// --- Sesión ----------------------------------------------------------------

function pintarTodo() {
  const s = estado.sesion;
  $("#nombre-archivo").textContent = s.archivo;
  $("#datos-archivo").textContent = `${s.filas} filas y ${s.columnas.length} columnas`;
  $("#avisos-archivo").replaceChildren(...s.avisos.map((a) => el("li", { textContent: a })));
  $("#campo-hoja").hidden = s.hojas.length < 2;
  $("#hoja").replaceChildren(...s.hojas.map((h) => el("option", { value: h, textContent: h })));
  if (s.hoja) $("#hoja").value = s.hoja;
  pintarAjustes();
  ajustes.pintarCampos();
  ajustes.pintarPropios();
}

function pintarAjustes() {
  ajustes.pintarFormatos();
  ajustes.pintarCorrecciones();
  ajustes.pintarColumnas((columna, tipo) => reanalizar({ tipos: { ...estado.opciones.tipos, [columna]: tipo } }));
  ajustes.pintarAvisos();
}

async function reanalizar(cambios) {
  const id = estado.sesion.id;
  descargasListas(false);
  $("#estado-vista").textContent = "Recalculando…";
  try {
    const sesion = await pedir(`/api/sesiones/${id}/analizar`, json({ opciones: { ...estado.opciones, ...cambios } }));
    if (estado.sesion?.id !== id) return;
    Object.assign(estado, { sesion, opciones: sesion.opciones });
    pintarAjustes();
  } catch (error) {
    avisar(error.message);
  }
  actualizarVista(0);
}

const borrarSesion = (id, extra = {}) => fetch(`/api/sesiones/${id}`, { method: "DELETE", ...extra }).catch(() => {});

async function subir(datos) {
  const botones = $$("#formulario button");
  botones.forEach((b) => { b.disabled = true; });
  $("#formulario .grande").textContent = "Analizando…";
  avisar("");
  try {
    const sesion = await pedir("/api/sesiones", { method: "POST", body: datos });
    if (estado.sesion) borrarSesion(estado.sesion.id);
    ultimoEnvio = datos;
    reiniciar(sesion);
    Object.assign(preferencias, { pagina: 0, soloCambios: false, modo: "tabla" });
    $("#solo-cambios").checked = false;
    $("#filtro").value = "";
    $$("[data-vista]").forEach((b) => b.setAttribute("aria-pressed", String(b.dataset.vista === "tabla")));
    $("#portada").hidden = true;
    $("#taller").hidden = false;
    $(".barra nav").hidden = true;
    $("#t-correcciones").click();
    reiniciarAsistente();
    pintarTodo();
    window.scrollTo({ top: 0, behavior: "instant" });
    actualizarVista(0);
  } catch (error) {
    avisar(error.message);
  } finally {
    botones.forEach((b) => { b.disabled = false; });
    $("#formulario .grande").textContent = "Revisar mi archivo";
  }
}

function volverAlInicio(preguntar = true) {
  const hayTrabajo = estado.operaciones.length || Object.keys(estado.ediciones).length;
  if (preguntar && hayTrabajo && !confirm("Se perderán los cambios que has añadido a este archivo. ¿Continuar?")) return;
  if (estado.sesion) borrarSesion(estado.sesion.id);
  estado.sesion = null;
  ultimoEnvio = null;
  clearTimeout(espera);
  controlador?.abort();
  turno += 1;
  reiniciarAsistente();
  $("#formulario").reset();
  $("#nombre-elegido").textContent = "Arrastra aquí tu archivo o pulsa para elegirlo";
  $("#taller").hidden = true;
  $("#portada").hidden = false;
  $(".barra nav").hidden = false;
  window.scrollTo({ top: 0, behavior: "instant" });
}

// --- Eventos -----------------------------------------------------------------

function prepararPortada() {
  const zona = $("#zona");
  const entrada = $("#formulario").elements.archivo;
  entrada.onchange = () => {
    zona.classList.remove("encima");
    if (entrada.files.length) $("#nombre-elegido").textContent = entrada.files[0].name;
  };
  zona.ondragenter = () => zona.classList.add("encima");
  zona.ondragleave = (e) => { if (!zona.contains(e.relatedTarget)) zona.classList.remove("encima"); };
  zona.ondrop = () => zona.classList.remove("encima");
  $("#formulario").onsubmit = (e) => { e.preventDefault(); subir(new FormData(e.target)); };
  $("#probar").onclick = async () => {
    const datos = new FormData();
    datos.set("archivo", await (await fetch("/static/ejemplo.csv")).blob(), "ejemplo.csv");
    subir(datos);
  };
  $("#limite").textContent = `CSV o Excel (.xlsx), hasta ${estado.config.limites.mb} MB`;
  $("#lista-tipos").replaceChildren(...estado.config.tipos.filter((t) => t.ejemplo).map((t) =>
    el("div", {}, el("dt", { textContent: t.etiqueta }), el("dd", { textContent: t.ejemplo }))));
}

function prepararPestanas() {
  const pestanas = $$('[role="tab"]');
  pestanas.forEach((pestana, i) => {
    pestana.onclick = () => pestanas.forEach((otra) => {
      const elegida = otra === pestana;
      otra.setAttribute("aria-selected", String(elegida));
      otra.tabIndex = elegida ? 0 : -1;
      $(`#${otra.getAttribute("aria-controls")}`).hidden = !elegida;
    });
    pestana.onkeydown = (e) => {
      const paso = { ArrowRight: 1, ArrowLeft: -1 }[e.key];
      if (!paso) return;
      const siguiente = pestanas[(i + paso + pestanas.length) % pestanas.length];
      siguiente.click();
      siguiente.focus();
    };
  });
}

function prepararTaller() {
  prepararPestanas();
  ajustes.prepararFormulario();
  alCambiar(() => actualizarVista());
  $("#filtro").oninput = ajustes.pintarCorrecciones;
  const marcar = (valor) => {
    estado.sesion.propuestas.forEach((p) => { estado.decisiones[p.id] = valor(p); });
    ajustes.pintarCorrecciones();
    actualizarVista();
  };
  $("#marcar-seguras").onclick = () => marcar((p) => p.confianza === "segura");
  $("#desmarcar").onclick = () => marcar(() => false);
  $("#formatos").onsubmit = (e) => e.preventDefault();
  $("#formatos").onchange = (e) => reanalizar({ [e.target.name]: e.target.value });
  $$("[data-perfil]").forEach((b) => { b.onclick = () => reanalizar(ajustes.PERFILES[b.dataset.perfil]); });

  $$("[data-vista]").forEach((b) => {
    b.onclick = () => {
      preferencias.modo = b.dataset.vista;
      $$("[data-vista]").forEach((o) => o.setAttribute("aria-pressed", String(o === b)));
      if (estado.vista) pintarResultado();
    };
  });
  $("#solo-cambios").onchange = (e) => {
    Object.assign(preferencias, { soloCambios: e.target.checked, pagina: 0 });
    actualizarVista(0);
  };
  $("#ver-antes").onchange = (e) => {
    preferencias.verAntes = e.target.checked;
    if (estado.vista) pintarResultado();
  };
  $$("[data-pagina]").forEach((b) => {
    b.onclick = () => { preferencias.pagina += Number(b.dataset.pagina); actualizarVista(0); };
  });

  $("#hoja").onchange = (e) => { ultimoEnvio.set("hoja", e.target.value); subir(ultimoEnvio); };
  $("#cambiar-archivo").onclick = () => volverAlInicio();
  $("#ir-inicio").onclick = (e) => {
    if ($("#taller").hidden) return;
    e.preventDefault();
    volverAlInicio();
  };
  window.addEventListener("pagehide", (e) => {
    if (!e.persisted && estado.sesion) borrarSesion(estado.sesion.id, { keepalive: true });
  });
}

try {
  estado.config = await pedir("/api/config");
  prepararPortada();
  prepararTaller();
  await prepararAsistente();
  document.body.dataset.lista = "si";
} catch (error) {
  avisar(`No se ha podido cargar la aplicación: ${error.message}`);
}
