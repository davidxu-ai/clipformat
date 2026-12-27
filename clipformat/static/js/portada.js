// Portada: elegir o arrastrar el archivo y tarjetas con lo que se puede ordenar.
import { $, $$, el } from "./util.js";

const TEXTO_BOTON = "Seleccionar archivo";

// Agrupa los tipos que publica el servidor. Uno nuevo sin grupo aparece en «Otros datos».
const GRUPOS = [
  { titulo: "Fechas y horas", icono: "fecha", color: "azul", tipos: ["fecha", "hora"] },
  { titulo: "Personas y documentos", icono: "persona", color: "violeta", tipos: ["nombre", "nif", "nuss", "sexo", "estado_civil", "matricula"] },
  { titulo: "Dinero y números", icono: "dinero", color: "verde", tipos: ["importe", "porcentaje", "numero", "iban"] },
  { titulo: "Direcciones", icono: "lugar", color: "naranja", tipos: ["direccion", "cp", "provincia", "pais"] },
  { titulo: "Contacto", icono: "contacto", color: "turquesa", tipos: ["telefono", "email", "web"] },
  { titulo: "Sí/No y listas", icono: "lista", color: "rosa", tipos: ["booleano", "categorica"] },
];
const FIJAS = [
  { titulo: "Duplicados y errores", icono: "duplicado", color: "rojo",
    texto: "Columnas y filas repetidas, erratas y el mismo dato escrito de varias formas.",
    ejemplo: "Sevilla, SEVILLA, Sevila → Sevilla" },
  { titulo: "Asistente de IA", icono: "ia", color: "ambar", pro: true,
    texto: "Pide cambios con tus palabras y revisa la propuesta antes de aplicarla.",
    ejemplo: "«Borra las filas sin DNI»" },
];

function tarjeta({ titulo, icono, color, texto, ejemplo, pro }) {
  const dibujo = document.createElementNS("http://www.w3.org/2000/svg", "svg");
  const uso = document.createElementNS("http://www.w3.org/2000/svg", "use");
  uso.setAttribute("href", `#i-${icono}`);
  dibujo.setAttribute("class", "icono");
  dibujo.setAttribute("aria-hidden", "true");
  dibujo.append(uso);
  return el("article", { className: `tarjeta ${color}` },
    el("span", { className: "ficha" }, dibujo),
    el("h3", {}, titulo, pro && el("span", { className: "sello", textContent: "Pro" })),
    el("p", { textContent: texto }),
    ejemplo && el("p", { className: "ejemplo", textContent: ejemplo }));
}

function pintarTarjetas(tipos) {
  const agrupados = new Set(GRUPOS.flatMap((g) => g.tipos));
  const resto = tipos.filter((t) => t.ejemplo && !agrupados.has(t.clave)).map((t) => t.clave);
  const grupos = resto.length
    ? [...GRUPOS, { titulo: "Otros datos", icono: "archivo", color: "azul", tipos: resto }] : GRUPOS;
  const dinamicas = grupos.map((g) => {
    const presentes = g.tipos.map((clave) => tipos.find((t) => t.clave === clave)).filter(Boolean);
    if (!presentes.length) return null;
    return { ...g, texto: `${presentes.map((t) => t.etiqueta).join(", ")}.`, ejemplo: presentes[0].ejemplo };
  });
  $("#lista-tipos").replaceChildren(...[...dinamicas.filter(Boolean), ...FIJAS].map(tarjeta));
}

export function ocupada(si) {
  const boton = $("#elegir");
  boton.classList.toggle("cargando", si);
  $("#nombre-elegido").textContent = si ? "Analizando tu archivo…" : TEXTO_BOTON;
  $$("#formulario button, [data-elegir]").forEach((b) => { b.disabled = si; });
}

function mostrarReceta() {
  const archivo = $("#formulario").elements.receta.files[0];
  $("#receta-elegida").hidden = !archivo;
  $("#elegir-receta").hidden = Boolean(archivo);
  $("#receta-elegida span").textContent = archivo ? `Receta: ${archivo.name}` : "";
}

export function reiniciarPortada() {
  $("#formulario").reset();
  mostrarReceta();
  ocupada(false);
}

const traeArchivos = (evento) => [...evento.dataTransfer.types].includes("Files");

export function prepararPortada({ config, alElegir }) {
  const formulario = $("#formulario");
  const { archivo, receta } = formulario.elements;
  const elegirArchivo = () => { archivo.value = ""; archivo.click(); };

  // El archivo se envía en cuanto se elige o se suelta: un paso menos.
  archivo.onchange = () => { if (archivo.files.length) formulario.requestSubmit(); };
  formulario.onsubmit = (e) => { e.preventDefault(); alElegir(new FormData(formulario)); };
  $("#elegir").onclick = elegirArchivo;
  $$("[data-elegir]").forEach((b) => { b.onclick = elegirArchivo; });
  $("#elegir-receta").onclick = () => receta.click();
  receta.onchange = mostrarReceta;
  $("#quitar-receta").onclick = () => { receta.value = ""; mostrarReceta(); };
  $("#probar").onclick = async () => {
    const datos = new FormData();
    datos.set("archivo", await (await fetch("/static/ejemplo.csv")).blob(), "ejemplo.csv");
    alElegir(datos);
  };

  // Se puede soltar en cualquier punto de la portada. Fuera de ella, soltar no abre el archivo.
  let finArrastre;
  window.addEventListener("dragover", (e) => {
    if (!traeArchivos(e)) return;
    e.preventDefault();
    $("#zona").classList.add("encima");
    clearTimeout(finArrastre);
    finArrastre = setTimeout(() => $("#zona").classList.remove("encima"), 150);
  });
  window.addEventListener("drop", (e) => {
    if (!traeArchivos(e)) return;
    e.preventDefault();
    if ($("#portada").hidden || $("#elegir").disabled || !e.dataTransfer.files.length) return;
    const uno = new DataTransfer();
    uno.items.add(e.dataTransfer.files[0]);
    archivo.files = uno.files;
    formulario.requestSubmit();
  });

  $("#limite").textContent = `CSV o Excel (.xlsx), hasta ${config.limites.mb} MB`;
  pintarTarjetas(config.tipos);
}
