"use strict";

/* ---------- Datos y estado ---------- */
const HORA = 3600e3;
const TIPOS = {
  caudal_cero: "Caudal en cero",
  combustible: "Combustible no cuadra",
  peso: "Peso no coincide",
};
const estado = {
  vuelta: null,       // cambia cuando se vacía la base
  ultimaHora: 0,      // id de la última hora recibida: solo se piden las nuevas
  horas: {},          // horas ya revisadas, agrupadas por camión
  ultimas: {},        // última lectura de cada camión
  avisos: [],
  inicio: 0, fin: 0,  // extremos del mes
  reloj: 0,           // hora de la simulación
  corriendo: false,
  equipo: null, aviso: null,   // aviso guarda el id
  seguir: true,       // mostrar cada aviso nuevo, hasta que alguien elija otro
  filtro: "todos",
};

const $ = (id) => document.getElementById(id);
const aMs = (texto) => Date.parse(texto.replace(" ", "T") + "Z");   // las horas se muestran como vienen
const MESES = ["ene", "feb", "mar", "abr", "may", "jun", "jul", "ago", "set", "oct", "nov", "dic"];
const dos = (n) => String(n).padStart(2, "0");
const dia = (ms) => { const f = new Date(ms); return `${f.getUTCDate()} ${MESES[f.getUTCMonth()]}`; };
const diaHora = (ms) => { const f = new Date(ms); return `${dia(ms)}, ${dos(f.getUTCHours())}:${dos(f.getUTCMinutes())}`; };
const numero = (n, d = 0) => n.toLocaleString("es-PE", { minimumFractionDigits: d, maximumFractionDigits: d });
const promedio = (v) => { const x = v.filter((n) => n !== null); return x.length ? x.reduce((a, b) => a + b, 0) / x.length : null; };

/* Crea un elemento. El texto entra como texto, nunca como HTML. */
function nodo(etiqueta, atributos = {}, ...hijos) {
  const esSvg = ["svg", "g", "rect", "line", "path", "circle", "text"].includes(etiqueta);
  const e = esSvg ? document.createElementNS("http://www.w3.org/2000/svg", etiqueta) : document.createElement(etiqueta);
  for (const [clave, valor] of Object.entries(atributos)) {
    if (clave.startsWith("on")) e.addEventListener(clave.slice(2), valor);
    else if (valor !== null && valor !== undefined && valor !== false) e.setAttribute(clave, valor === true ? "" : valor);
  }
  e.append(...hijos.filter((h) => h !== null && h !== undefined));
  return e;
}
const color = (nombre) => `var(--${nombre})`;
const etiquetaTipo = (tipo) => nodo("span", { class: "tipo" }, nodo("i", { style: `background:${color(tipo)}` }), TIPOS[tipo]);

const avisoElegido = () => estado.avisos.find((a) => a.id === estado.aviso) ?? null;

/* ---------- Cinta del mes ---------- */
const FILA = 25, MARGEN = 64;
let cinta = null;

/* Dibuja el marco vacío. Las horas se agregan después, a medida que llegan. */
function armarCinta() {
  const ancho = $("cinta").clientWidth, camiones = Object.keys(estado.horas);
  const columnas = ancho < 760 ? [] : [["velocidad", "Vel. [L/T]"], ["caudal", "Caudal [L³/T]"], ["combustible", "Contador [L³]"]];
  const derecha = columnas.length * 78, util = ancho - MARGEN - derecha - (derecha ? 12 : 0);
  const filas = [...camiones, "Palas"], alto = filas.length * FILA + 42;
  const x = (ms) => MARGEN + (ms - estado.inicio) / (estado.fin - estado.inicio) * util;
  const svg = nodo("svg", { viewBox: `0 0 ${ancho} ${alto}`, height: alto, role: "img",
    "aria-label": "Actividad por hora de cada camión durante el mes, con los avisos encima" });
  const horas = nodo("g"), avisos = nodo("g"), valores = {};

  filas.forEach((nombre, i) => {
    const y = 20 + i * FILA;
    svg.append(nodo("text", { x: 0, y: y + 16, style: "fill:var(--tinta);font-size:14px" }, nombre));
    svg.append(nodo("rect", { x: MARGEN, y: y + 2, width: util, height: FILA - 5, fill: "#f1f4f5" }));
    if (i < camiones.length) {
      valores[nombre] = columnas.map(([campo], k) => [campo, svg.appendChild(
        nodo("text", { x: ancho - derecha + (k + 1) * 78 - 2, y: y + 17, "text-anchor": "end", class: "valor" }))]);
    }
  });
  columnas.forEach(([, titulo], k) => svg.append(nodo("text", { x: ancho - derecha + (k + 1) * 78 - 2, y: 12, "text-anchor": "end" }, titulo)));
  if (derecha) svg.append(nodo("text", { x: MARGEN, y: 12 }, "Actividad por hora. A la derecha, la última lectura de cada camión"));
  for (let ms = estado.inicio; ms < estado.fin; ms += 24 * HORA * (util < 640 ? 5 : 2)) {
    svg.append(nodo("text", { x: x(ms) + 1, y: alto - 4 }, dia(ms)));
  }
  const aguja = nodo("line", { y1: 18, y2: 20 + filas.length * FILA, stroke: "#14272c", "stroke-width": 2 });
  svg.append(horas, avisos, aguja);

  svg.addEventListener("click", (evento) => {
    const caja = svg.getBoundingClientRect(), i = Math.floor((evento.clientY - caja.top - 20) / FILA);
    const ms = estado.inicio + (evento.clientX - caja.left - MARGEN) / util * (estado.fin - estado.inicio);
    const cerca = 5 * (estado.fin - estado.inicio) / util;
    const tocado = estado.avisos.findLast((a) => (a.tipo === "peso" ? i === filas.length - 1 : a.equipo === filas[i])
      && ms >= a.desde - cerca && ms <= a.hasta + cerca);
    if (tocado) elegirAviso(tocado);
    else if (camiones[i] && estado.horas[camiones[i]].length) elegirCamion(camiones[i]);
  });

  $("cinta").replaceChildren(svg);
  cinta = { x, horas, avisos, aguja, valores, camiones, paso: util / ((estado.fin - estado.inicio) / HORA) };
  pintarHoras(Object.values(estado.horas).flat());
  actualizarCinta();
}

function pintarHoras(nuevas) {
  cinta.horas.append(...nuevas.map((h) => nodo("rect", {
    x: cinta.x(h.ms).toFixed(1), y: 22 + cinta.camiones.indexOf(h.camion) * FILA, width: (cinta.paso + .4).toFixed(2), height: FILA - 5,
    fill: "#0d4a57", opacity: (.07 + Math.min(h.velocidad / 25, 1) * .36).toFixed(2) })));
}

function actualizarCinta() {
  const { x, avisos, aguja, valores, camiones } = cinta;
  avisos.replaceChildren(...estado.avisos.map((a) => nodo("rect", {
    x: x(a.desde), y: 28 + (a.tipo === "peso" ? camiones.length : camiones.indexOf(a.equipo)) * FILA,
    width: Math.max(x(a.hasta) - x(a.desde), 4), height: 10, rx: 2, fill: color(a.tipo), stroke: "#fff", "stroke-width": 1.5 })));
  aguja.setAttribute("x1", x(estado.reloj));
  aguja.setAttribute("x2", x(estado.reloj));

  for (const camion of camiones) {
    const ultima = estado.ultimas[camion];
    const vieja = !ultima || estado.reloj - aMs(ultima.fecha_hora) > HORA;
    const malos = estado.avisos.filter((a) => a.equipo === camion && !a.fin).map((a) => a.tipo);
    for (const [campo, texto] of valores[camion]) {
      const mal = (campo === "caudal" && malos.includes("caudal_cero")) || (campo === "combustible" && malos.includes("combustible"));
      texto.textContent = vieja ? (campo === "velocidad" ? "sin señal" : "") : ultima[campo] === null ? "vacío" : numero(ultima[campo]);
      texto.setAttribute("class", `valor${vieja ? " viejo" : mal ? " mal" : ""}`);
    }
  }
}

/* ---------- Gráficos ---------- */
function globo(evento, titulo, filas) {
  const g = $("globo");
  if (!evento) { g.hidden = true; return; }
  g.replaceChildren(nodo("div", {}, titulo), ...filas.map(([nombre, valor, tono]) =>
    nodo("div", {}, nodo("i", { style: `background:${tono}` }), nodo("b", {}, valor), nombre)));
  g.hidden = false;
  const ancho = g.offsetWidth;
  g.style.left = `${Math.min(evento.clientX + 14, innerWidth - ancho - 8)}px`;
  g.style.top = `${evento.clientY + 16}px`;
}

function marco(titulo, claves, svg, nota) {
  return nodo("div", { class: "grafico" },
    nodo("div", { class: "titulo" }, nodo("h3", {}, titulo),
      nodo("div", { class: "claves" }, ...claves.map(([nombre, tono, clase]) =>
        nodo("span", {}, nodo("i", { class: clase, style: `background:${tono};border-color:${tono}` }), nombre)))),
    svg, nota ? nodo("p", { class: "nota" }, nota) : null);
}

/* Líneas en el tiempo. Cada serie trae sus puntos {ms, v} y el máximo de su eje. */
function graficoTiempo({ series, marcas = [], ejeDerecho = false, alto = 190 }) {
  const ancho = Math.max($("evidencia").clientWidth - 36, 280);
  const izq = 46, der = ejeDerecho ? 40 : 10, arriba = 10, abajo = 24;
  const x = (ms) => izq + (ms - estado.inicio) / (estado.fin - estado.inicio) * (ancho - izq - der);
  const y = (v, max) => alto - abajo - Math.min(Math.max(v, 0), max) / max * (alto - arriba - abajo);
  const svg = nodo("svg", { viewBox: `0 0 ${ancho} ${alto}`, height: alto, role: "img",
    "aria-label": series.map((s) => s.nombre).join(" y ") + " durante el mes" });

  for (const m of marcas) {
    svg.append(nodo("rect", { x: x(m.desde), y: arriba, width: Math.max(x(Math.min(m.hasta, estado.reloj)) - x(m.desde), 2),
      height: alto - arriba - abajo, fill: color(m.tipo), opacity: .13 }));
  }
  for (const parte of [0, .5, 1]) {
    const yy = y(parte, 1);
    svg.append(nodo("line", { x1: izq, x2: ancho - der, y1: yy, y2: yy, stroke: "var(--linea)" }));
    svg.append(nodo("text", { x: izq - 7, y: yy + 4, "text-anchor": "end" }, numero(series[0].max * parte)));
    if (ejeDerecho) svg.append(nodo("text", { x: ancho - der + 7, y: yy + 4 }, numero(series[1].max * parte)));
  }
  for (let ms = estado.inicio; ms < estado.fin; ms += 24 * HORA * (ancho < 520 ? 10 : 5)) {
    svg.append(nodo("text", { x: x(ms), y: alto - 6 }, dia(ms)));
  }
  for (const s of series) {
    let trazo = "", anterior = null;
    for (const p of s.puntos) {
      if (p.ms > estado.reloj) break;
      if (p.v === null) { anterior = null; continue; }
      trazo += `${anterior === null ? "M" : "L"}${x(p.ms).toFixed(1)} ${y(p.v, s.max).toFixed(1)}`;
      anterior = p;
    }
    svg.append(nodo("path", { d: trazo, fill: "none", stroke: s.color, "stroke-width": 2, "stroke-linejoin": "round", "stroke-linecap": "round" }));
  }

  const guia = nodo("line", { y1: arriba, y2: alto - abajo, stroke: "var(--tinta-2)", visibility: "hidden" });
  svg.append(guia);
  svg.addEventListener("pointermove", (evento) => {
    const px = (evento.clientX - svg.getBoundingClientRect().left) * ancho / svg.clientWidth;
    const ms = estado.inicio + (px - izq) / (ancho - izq - der) * (estado.fin - estado.inicio);
    const base = series[0].puntos.filter((p) => p.ms <= estado.reloj);
    if (!base.length) return;
    const i = base.reduce((m, p, k) => Math.abs(p.ms - ms) < Math.abs(base[m].ms - ms) ? k : m, 0);
    guia.setAttribute("x1", x(base[i].ms)); guia.setAttribute("x2", x(base[i].ms)); guia.setAttribute("visibility", "visible");
    globo(evento, series[0].etiqueta(base[i].ms), series.map((s) =>
      [s.nombre, s.puntos[i].v === null ? "sin datos" : numero(s.puntos[i].v, 1), s.color]));
  });
  svg.addEventListener("pointerleave", () => { guia.setAttribute("visibility", "hidden"); globo(null); });
  return svg;
}

/* Promedia las horas en bloques. Un bloque sin lecturas queda en null y corta la línea. */
function bloques(horas, tamano, valor) {
  const puntos = [];
  for (let ms = estado.inicio; ms < estado.fin; ms += tamano * HORA) {
    const dentro = horas.filter((h) => h.ms >= ms && h.ms < ms + tamano * HORA);
    puntos.push({ ms: ms + tamano * HORA / 2, v: promedio(dentro.map(valor)) });
  }
  return puntos;
}

function graficosCamion(camion) {
  const horas = estado.horas[camion];
  const marcas = estado.avisos.filter((a) => a.equipo === camion);
  const seisHoras = (ms) => `${dia(ms)}, ${dos(new Date(ms - 3 * HORA).getUTCHours())}:00 a ${dos(new Date(ms + 3 * HORA).getUTCHours())}:00`;
  const movimiento = graficoTiempo({
    ejeDerecho: true, marcas: marcas.filter((m) => m.tipo === "caudal_cero"),
    series: [
      { nombre: "Caudal [L³/T]", color: color("caudal"), max: 100, puntos: bloques(horas, 6, (h) => h.caudal), etiqueta: seisHoras },
      { nombre: "Velocidad [L/T]", color: color("velocidad"), max: 30, puntos: bloques(horas, 6, (h) => h.velocidad) },
    ],
  });

  // Los saltos de golpe del contador taparían todo: se quitan de la línea y se cuentan en la nota.
  const salto = (h) => Math.abs(h.contador) > 5000;
  const saltos = horas.filter((h) => salto(h) && h.ms <= estado.reloj).length;
  const contador = bloques(horas, 24, (h) => salto(h) ? null : h.contador);
  const caudal = bloques(horas, 24, (h) => salto(h) ? null : h.calculado);
  const tope = Math.max(...[...contador, ...caudal].map((p) => p.v ?? 0));
  const max = [50, 100, 200, 400, 800, 1600].find((m) => m >= tope) ?? tope;
  const consumo = graficoTiempo({
    alto: 170, marcas: marcas.filter((m) => m.tipo === "combustible"),
    series: [
      { nombre: "Contador de combustible [L³/T]", color: color("contador"), max, puntos: contador, etiqueta: dia },
      { nombre: "Caudal integrado [L³/T]", color: color("caudal"), max, puntos: caudal },
    ],
  });
  return [
    marco("Caudal y velocidad, promedio cada 6 horas", [["Caudal [L³/T] (eje izquierdo)", color("caudal")], ["Velocidad [L/T] (eje derecho)", color("velocidad")]],
      movimiento, "Promedio cada 6 horas. Donde la línea se corta, el camión no mandó datos."),
    marco("Consumo diario: contador de combustible frente a caudal integrado", [["Contador de combustible", color("contador")], ["Caudal integrado", color("caudal")]],
      consumo, "Consumo promedio por hora [L³/T], día a día. Si las dos líneas van juntas, el medidor es confiable."
        + (saltos ? ` No se dibujan ${saltos} ${saltos === 1 ? "hora" : "horas"} en que el contador saltó de golpe.` : "")),
  ];
}

async function graficoPeso(aviso) {
  const viajes = await (await fetch(`/api/viajes?aviso=${aviso.id}`)).json();
  if (!viajes.length) return null;
  const ancho = Math.max($("evidencia").clientWidth - 36, 280), alto = 330;
  const izq = 46, der = 12, arriba = 12, abajo = 46, minimo = 0, maximo = 280;
  const x = (i) => izq + (i + .5) * (ancho - izq - der) / viajes.length;
  const y = (v) => alto - abajo - (v - minimo) / (maximo - minimo) * (alto - arriba - abajo);
  const svg = nodo("svg", { viewBox: `0 0 ${ancho} ${alto}`, height: alto, role: "img",
    "aria-label": `Peso medido y registrado de ${viajes.length} viajes de ${aviso.equipo}` });
  for (const v of [0, 100, 200]) {
    svg.append(nodo("line", { x1: izq, x2: ancho - der, y1: y(v), y2: y(v), stroke: "var(--linea)" }));
    svg.append(nodo("text", { x: izq - 7, y: y(v) + 4, "text-anchor": "end" }, `${v} t`));
  }
  viajes.forEach((v, i) => {
    const fuerte = v.en_aviso ? 1 : .42;
    const grupo = nodo("g", { opacity: fuerte },
      nodo("line", { x1: x(i), x2: x(i), y1: y(v.toneladas), y2: y(v.toneladas_reales), stroke: v.en_aviso ? color("peso") : "#9fb0b4", "stroke-width": 2 }),
      nodo("circle", { cx: x(i), cy: y(v.toneladas), r: 4.5, fill: "#fff", stroke: color("registrado"), "stroke-width": 2.5 }),
      nodo("circle", { cx: x(i), cy: y(v.toneladas_reales), r: 5, fill: color("medido") }));
    const zona = nodo("rect", { x: x(i) - (ancho - izq - der) / viajes.length / 2, y: arriba, width: (ancho - izq - der) / viajes.length, height: alto - arriba - abajo, fill: "transparent" });
    zona.addEventListener("pointermove", (e) => globo(e, `${v.camion} a ${v.descarga}, ${diaHora(aMs(v.sale_cargado))}`,
      [["registrado", `${numero(v.toneladas)} t`, color("registrado")], ["medido", `${numero(v.toneladas_reales)} t`, "#9cc4cc"]]));
    zona.addEventListener("pointerleave", () => globo(null));
    svg.append(grupo, zona);
  });
  // Un corchete por cada tanda de viajes seguidos al mismo destino.
  for (let i = 0; i < viajes.length;) {
    let j = i;
    while (j + 1 < viajes.length && viajes[j + 1].descarga === viajes[i].descarga) j++;
    const x1 = x(i) - 5, x2 = x(j) + 5, nombre = viajes[i].descarga.replace("BOT-", "");
    svg.append(nodo("line", { x1, x2, y1: alto - abajo + 9, y2: alto - abajo + 9, stroke: "var(--tinta-2)", "stroke-width": 2 }));
    if (x2 - x1 > nombre.length * 6.4) svg.append(nodo("text", { x: (x1 + x2) / 2, y: alto - abajo + 26, "text-anchor": "middle" }, nombre));
    i = j + 1;
  }
  return marco("Peso registrado frente a peso medido, por viaje",
    [["Peso registrado, t (toneladas)", color("registrado"), "anillo"], ["Peso medido, t (toneladas_reales)", color("medido"), "punto"]],
    svg, "Los viajes del aviso van resaltados. Los demás son de la misma pala, unas 6 horas antes y después. Abajo, el destino de cada tanda.");
}

/* ---------- Evidencia ---------- */
let pedido = 0;
async function dibujarEvidencia() {
  const turno = ++pedido, caja = $("evidencia"), a = avisoElegido();
  if (!estado.equipo) {
    caja.replaceChildren(nodo("h2", {}, "La base está vacía"),
      nodo("p", { class: "mensaje" }, "Inicia la simulación: los camiones empezarán a enviar lecturas y aquí verás la evidencia de cada aviso."));
    return;
  }
  const contenido = [nodo("div", { class: "encabezado" }, nodo("h2", {}, estado.equipo), a ? etiquetaTipo(a.tipo) : null)];
  if (a) {
    const nota = nodo("input", { type: "text", maxlength: 300, placeholder: "Nota: qué se encontró o quién lo ve", "aria-label": "Nota de la revisión", value: a.nota || null });
    const listo = a.estado === "revisado", terminado = estado.reloj >= estado.fin;
    contenido.push(
      nodo("p", { class: "mensaje" }, a.mensaje),
      nodo("p", { class: "cuando" }, a.fin ? `Del ${diaHora(a.desde)} al ${diaHora(a.hasta)}.`
        : `Desde el ${diaHora(a.desde)}. ${terminado ? "Seguía así al terminar los datos." : "Sigue abierto."}`),
      nodo("p", { class: "accion" }, nodo("strong", {}, "Qué hacer: "), a.accion),
      nodo("form", { class: "revision", onsubmit: (e) => { e.preventDefault(); revisar(a, listo ? "pendiente" : "revisado", nota.value); } },
        nota, nodo("button", { type: "submit", class: listo ? null : "principal" }, listo ? "Volver a pendiente" : "Marcar revisado"),
        listo && a.revisado_en ? nodo("p", {}, `Revisado el ${a.revisado_en.slice(0, 16)}.`) : null));
  } else {
    contenido.push(nodo("p", { class: "mensaje" }, estado.avisos.some((v) => v.equipo === estado.equipo)
      ? "Este camión tiene avisos en el registro." : "Sin avisos hasta este momento."));
  }
  if (a?.tipo === "peso") contenido.push(await graficoPeso(a).catch(() => null));
  else contenido.push(...graficosCamion(estado.equipo));
  if (turno === pedido) caja.replaceChildren(...contenido.filter(Boolean));
}
const escribiendoNota = () => $("evidencia").contains(document.activeElement) && document.activeElement.tagName === "INPUT";

function mostrar(equipo, aviso) { estado.equipo = equipo; estado.aviso = aviso; dibujarEvidencia(); dibujarRegistro(); }
function elegirCamion(camion) { estado.seguir = false; mostrar(camion, null); }
function elegirAviso(aviso) { estado.seguir = false; mostrar(aviso.equipo, aviso.id); }

async function enviar(ruta, datos) {
  const respuesta = await fetch(ruta, { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify(datos) }).catch(() => null);
  if (!respuesta?.ok) alertaLocal("No se pudo guardar. Comprueba que servidor.py siga abierto.");
  return Boolean(respuesta?.ok);
}
async function revisar(aviso, nuevo, nota) {
  if (await enviar("/api/avisos", { id: aviso.id, estado: nuevo, nota })) { document.activeElement?.blur(); await consultar(); dibujarEvidencia(); }
}

/* ---------- Registro ---------- */
function dibujarRegistro() {
  const todos = estado.avisos;
  const opciones = [["todos", "Todos", todos.length], ...Object.entries(TIPOS).map(([t, n]) => [t, n, todos.filter((a) => a.tipo === t).length]),
    ["pendiente", "Pendientes", todos.filter((a) => a.estado === "pendiente").length]];
  $("filtros").replaceChildren(...opciones.map(([clave, nombre, cuantos]) =>
    nodo("button", { type: "button", "aria-pressed": String(estado.filtro === clave), onclick: () => { estado.filtro = clave; dibujarRegistro(); } },
      TIPOS[clave] ? nodo("i", { style: `background:${color(clave)}` }) : null, `${nombre} ${cuantos}`)));

  const lista = todos.filter((a) => estado.filtro === "todos" || a.tipo === estado.filtro || a.estado === estado.filtro).reverse();
  $("filas").replaceChildren(...lista.map((a) => nodo("tr", { class: a.id === estado.aviso ? "elegida" : null, onclick: () => elegirAviso(a) },
    nodo("td", {}, diaHora(a.ms)), nodo("td", {}, a.equipo),
    nodo("td", {}, nodo("button", { type: "button", class: "abrir" }, etiquetaTipo(a.tipo)), nodo("small", {}, a.mensaje)),
    nodo("td", { class: a.estado === "revisado" ? "hecho" : null }, a.estado === "revisado" ? "Revisado" : "Pendiente"))));
  $("vacio").hidden = lista.length > 0;
  $("vacio").textContent = todos.length ? "Ningún aviso con este filtro." : "Todavía no hay avisos. Aparecerán aquí a medida que entren los datos.";
}

/* ---------- Avisos emergentes ---------- */
function emergente(aviso) {
  const cerrar = () => caja.remove();
  const caja = nodo("section", { class: "emergente", style: `border-left-color:${color(aviso.tipo)}` },
    nodo("h3", {}, `${aviso.equipo}: ${TIPOS[aviso.tipo].toLowerCase()}`),
    nodo("p", { class: "hora" }, `Detectado el ${diaHora(aviso.ms)}`),
    nodo("p", {}, aviso.accion),
    nodo("div", {}, nodo("button", { type: "button", class: "principal", onclick: () => { elegirAviso(aviso); cerrar(); } }, "Ver evidencia"),
      nodo("button", { type: "button", onclick: cerrar }, "Cerrar")));
  $("emergentes").prepend(caja);
  while ($("emergentes").children.length > 2) $("emergentes").lastChild.remove();
  setTimeout(cerrar, 9000);
}
function alertaLocal(texto) {
  const caja = nodo("section", { class: "emergente", style: "border-left-color:var(--tinta)" }, nodo("h3", {}, texto));
  $("emergentes").prepend(caja);
  setTimeout(() => caja.remove(), 7000);
}

/* ---------- Consulta a la base ---------- */
/* Pregunta al servidor qué hay de nuevo y actualiza solo lo que cambió. */
async function consultar() {
  const datos = await (await fetch(`/api/estado?desde=${estado.ultimaHora}`)).json();
  const primera = estado.vuelta === null, reinicio = !primera && datos.vuelta !== estado.vuelta;
  if (reinicio && estado.ultimaHora > 0) {
    estado.vuelta = datos.vuelta; estado.ultimaHora = 0;
    Object.assign(estado, { avisos: [], equipo: null, aviso: null, seguir: true });
    for (const camion in estado.horas) estado.horas[camion] = [];
    $("emergentes").replaceChildren();
    armarCinta(); dibujarEvidencia(); dibujarRegistro();
    return consultar();
  }
  estado.vuelta = datos.vuelta;
  const cambioReloj = aMs(datos.ahora) !== estado.reloj;
  estado.reloj = aMs(datos.ahora);
  estado.corriendo = datos.corriendo;
  estado.ultimas = Object.fromEntries(datos.ultimas.map((u) => [u.camion, u]));
  if (primera) {
    estado.inicio = aMs(datos.inicio); estado.fin = aMs(datos.fin);
    for (const camion of datos.camiones) estado.horas[camion] = [];
  }
  for (const h of datos.horas) { h.ms = aMs(h.hora); estado.horas[h.camion].push(h); estado.ultimaHora = h.id; }

  const conocidos = new Set(estado.avisos.map((a) => a.id));
  const antes = JSON.stringify(estado.avisos.map((a) => [a.id, a.mensaje, a.fin, a.estado]));
  estado.avisos = datos.avisos.map((a) => ({ ...a, ms: aMs(a.detectado), desde: aMs(a.inicio), hasta: a.fin ? aMs(a.fin) : estado.reloj }));
  const nuevos = estado.avisos.filter((a) => !conocidos.has(a.id));
  const cambioAvisos = antes !== JSON.stringify(estado.avisos.map((a) => [a.id, a.mensaje, a.fin, a.estado]));

  if (primera) armarCinta(); else { pintarHoras(datos.horas); actualizarCinta(); }
  if (!primera && nuevos.length <= 4) nuevos.forEach(emergente);
  else if (!primera && nuevos.length) alertaLocal(`Entraron ${nuevos.length} avisos al registro.`);

  if (estado.seguir && nuevos.length) {
    const importante = nuevos.findLast((a) => a.tipo === "caudal_cero") ?? (nuevos.length > 4 ? null : nuevos.at(-1)) ?? nuevos.at(-1);
    estado.equipo = importante.equipo; estado.aviso = importante.id;
  } else if (!estado.equipo && datos.horas.length) estado.equipo = datos.horas[0].camion;
  if (cambioAvisos || primera) dibujarRegistro();
  if ((cambioReloj || primera) && !escribiendoNota()) dibujarEvidencia();
  marcadores(datos);
}

function marcadores(datos) {
  const vacia = datos.lecturas === 0, final = estado.reloj >= estado.fin;
  $("lecturas").textContent = numero(datos.lecturas);
  $("viajes").textContent = numero(datos.viajes);
  $("reloj").textContent = vacia ? "Base vacía" : diaHora(estado.reloj);
  $("situacion").textContent = estado.corriendo ? "Recibiendo datos" : final ? "Fin del mes" : vacia ? "Sin iniciar" : "En pausa";
  $("simular").textContent = estado.corriendo ? "Pausar" : vacia ? "Iniciar simulación" : "Continuar";
  $("simular").disabled = final && !estado.corriendo;
  $("completar").disabled = final;
  $("reiniciar").disabled = vacia;
}

$("simular").addEventListener("click", async () => {
  await enviar("/api/control", { corriendo: !estado.corriendo, velocidad: Number($("velocidad").value), pausar_en_aviso: $("pausar").checked });
  ahoraMismo();
});
$("velocidad").addEventListener("change", (e) => enviar("/api/control", { velocidad: Number(e.target.value) }));
$("pausar").addEventListener("change", (e) => enviar("/api/control", { pausar_en_aviso: e.target.checked }));
$("completar").addEventListener("click", async () => { await enviar("/api/control", { pedido: "completar" }); ahoraMismo(); });
$("reiniciar").addEventListener("click", async () => {
  if (confirm("Se borrarán las lecturas, los avisos y las notas del monitor. Los datos originales no se tocan.")) {
    await enviar("/api/control", { corriendo: false, pedido: "reiniciar" });
    ahoraMismo();
  }
});

/* ---------- Ciclo: consulta, espera y vuelve a consultar ---------- */
let temporizador = null, sinConexion = false, activoHasta = 0;
function ahoraMismo() { activoHasta = Date.now() + 8000; clearTimeout(temporizador); ciclo(); }
async function ciclo() {
  const reloj = estado.reloj;
  try {
    await consultar();
    sinConexion = false;
  } catch (error) {
    if (!sinConexion) console.error(error);
    sinConexion = true;
    $("situacion").textContent = "Sin conexión con la base";
    if (estado.vuelta === null) {
      $("evidencia").replaceChildren(nodo("h2", {}, "No se pudieron leer los datos"),
        nodo("p", { class: "mensaje" }, "Vuelve a ejecutar: python app/servidor.py. La página se conectará sola."));
    }
  }
  if (estado.reloj !== reloj) activoHasta = Date.now() + 2000;
  clearTimeout(temporizador);
  temporizador = setTimeout(ciclo, estado.corriendo || Date.now() < activoHasta ? 400 : 2000);
}

$("leyenda").replaceChildren(
  nodo("li", {}, nodo("i", { style: "background:linear-gradient(90deg,#d8e1e3,#7f9ea5)" }), "Más oscuro, más rápido"),
  ...Object.entries(TIPOS).map(([t, n]) => nodo("li", {}, nodo("i", { style: `background:${color(t)}` }), n)));
let espera;
addEventListener("resize", () => { clearTimeout(espera); espera = setTimeout(() => { if (estado.vuelta !== null) { armarCinta(); dibujarEvidencia(); } }, 150); });
ciclo();
