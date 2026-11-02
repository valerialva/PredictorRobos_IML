// Mapa de puntos, ranking y detalle de colonia. Requiere util.js y api.js.
// Los datos de riesgo (/predicciones, /modelo/estado) son SIMULADOS: todo lo que los muestra lo indica.

const VENTANA_DIAS = { DIA: 1, SEMANA: 7, MES: 30 };
const NOMBRE_HORIZONTE = { DIA: "Día", SEMANA: "Semana", MES: "Mes" };
const NOMBRE_VARIABLE = {
  robos_ultimos_30_dias: "Robos en los últimos 30 días",
  promedio_historico_mes: "Promedio histórico del mes",
  proporcion_con_violencia: "Proporción de casos con violencia",
};

const estado = {
  colonias: [],
  tipos: [],
  pred: null,
  modelo: null,
  horizonte: "SEMANA",
  fecha: hoyISO(),
  seleccion: null,
  busqueda: "",
  zoom: 1,
  cargaPred: 0, // descarta respuestas viejas al cambiar de periodo rápido
};

const $ = (id) => document.getElementById(id);
const sinAcentos = (t) => t.normalize("NFD").replace(/[̀-ͯ]/g, "").toLowerCase();
const predDe = (id) => estado.pred?.predicciones.find((p) => p.id_colonia === id);

function ventana() {
  const hasta = estado.fecha;
  return { desde: sumarDias(hasta, -(VENTANA_DIAS[estado.horizonte] - 1)), hasta };
}

/* ---------- Estados (carga, vacío, error) ---------- */
function bloqueEstado(icono, texto, conReintento = false) {
  return `<div class="flex flex-col items-center justify-center gap-2 p-6 text-center text-xs text-subtle">
    <span class="material-symbols-outlined text-2xl text-subtle/70">${icono}</span>
    <p>${esc(texto)}</p>
    ${conReintento ? '<button class="btn-reintentar px-3 py-1.5 rounded-lg bg-inst-blue text-white font-semibold hover:bg-inst-blue-dark transition-colors" type="button">Reintentar</button>' : ""}
  </div>`;
}

const esqueletoLista = () =>
  Array.from({ length: 5 }, () => '<div class="h-16 rounded-lg bg-[#EEF0F2] animate-pulse"></div>').join("");

function estadoMapa(html) {
  const el = $("mapEstado");
  el.classList.toggle("hidden", !html);
  el.innerHTML = html ?? "";
}

/* ---------- Carga de datos ---------- */
async function cargarBase() {
  $("coloniasListContainer").innerHTML = esqueletoLista();
  estadoMapa(bloqueEstado("progress_activity", "Cargando mapa…"));
  try {
    const [colonias, tipos, modelo] = await Promise.all([Api.colonias(), Api.tiposRobo(), Api.modeloEstado()]);
    estado.colonias = colonias;
    estado.tipos = tipos;
    estado.modelo = modelo;
    $("modeloInfo").textContent = `Modelo simulado: ${modelo.modelo} (${modelo.version_modelo})`;
    await cargarPredicciones();
  } catch (e) {
    $("coloniasListContainer").innerHTML = bloqueEstado("error", e.message, true);
    estadoMapa(bloqueEstado("error", e.message, true));
  }
}

async function cargarPredicciones() {
  const token = ++estado.cargaPred;
  try {
    const pred = await Api.predicciones(estado.horizonte, estado.fecha);
    if (token !== estado.cargaPred) return;
    estado.pred = pred;
    $("bannerSimulado").classList.toggle("hidden", pred.simulado === false);
    if (pred.aviso) $("bannerAviso").textContent = pred.aviso.replace(/^SIMULADO:\s*/, "");
    $("periodoTexto").textContent = textoPeriodo();
    renderTodo();
  } catch (e) {
    if (token !== estado.cargaPred) return;
    estado.pred = null;
    $("coloniasListContainer").innerHTML = bloqueEstado("error", e.message, true);
    estadoMapa(bloqueEstado("error", e.message, true));
  }
}

function textoPeriodo() {
  const { desde, hasta } = ventana();
  const rango = desde === hasta ? fmtFecha(hasta) : `${fmtFecha(desde)} al ${fmtFecha(hasta)}`;
  return `${NOMBRE_HORIZONTE[estado.horizonte]} · ${rango}`;
}

/* ---------- Ranking ---------- */
function coloniasVisibles() {
  const q = sinAcentos(estado.busqueda.trim());
  const filtradas = estado.colonias.filter((c) => !q || sinAcentos(c.nombre_oficial).includes(q));
  const pos = (c) => predDe(c.id_colonia)?.posicion_ranking ?? Infinity;
  return filtradas.sort((a, b) => pos(a) - pos(b) || a.nombre_oficial.localeCompare(b.nombre_oficial, "es"));
}

function renderLista() {
  const cont = $("coloniasListContainer");
  const lista = coloniasVisibles();
  $("totalColoniasBadge").textContent = `${lista.length} en vista`;
  if (estado.colonias.length === 0) {
    cont.innerHTML = bloqueEstado("location_off", "No hay colonias registradas.");
    return;
  }
  if (lista.length === 0) {
    cont.innerHTML = bloqueEstado("search_off", "Ninguna colonia coincide con la búsqueda.");
    return;
  }
  cont.innerHTML = lista.map((c) => {
    const p = predDe(c.id_colonia);
    const sel = c.id_colonia === estado.seleccion;
    const nivel = p ? nivelInfo(p.nivel_prioridad) : NIVEL_SIN_DATO;
    const base = sel ? "bg-inst-blue text-white shadow-xs border-inst-blue" : "bg-white hover:bg-[#F9FAFB] text-charcoal border-card-border";
    const chipPos = sel ? "bg-white/20 text-white" : "bg-[#EEF0F2] text-subtle";
    const chipNivel = sel ? "bg-white text-inst-blue" : `${nivel.fondo} ${nivel.texto}`;
    return `<button type="button" data-id="${Number(c.id_colonia)}" class="fila-colonia text-left p-3 rounded-lg cursor-pointer transition-all duration-150 flex flex-col gap-1.5 border ${base}">
      <div class="flex items-center justify-between gap-1">
        <div class="flex items-center gap-1.5 overflow-hidden">
          <span class="text-[11px] font-bold px-1.5 rounded ${chipPos}">${p ? `#${Number(p.posicion_ranking)}` : "—"}</span>
          <span class="font-bold text-xs truncate">${esc(c.nombre_oficial)}</span>
        </div>
        <span class="text-[10px] px-2 py-0.5 rounded-full shrink-0 font-bold ${chipNivel}">${esc(nivel.etiqueta)}</span>
      </div>
      <div class="text-[11px] ${sel ? "text-blue-100" : "text-subtle"}">
        ${p ? `<span class="font-semibold ${sel ? "text-white" : "text-charcoal"}">Índice (simulado): ${Number(p.score_riesgo).toFixed(1)}/100</span>` : "Sin predicción para este periodo"}
      </div>
    </button>`;
  }).join("");
}

/* ---------- Mapa de puntos (latitud/longitud de la colonia, sin cartografía) ---------- */
function proyectar(colonias) {
  const k = Math.cos((21.12 * Math.PI) / 180); // la longitud mide menos que la latitud a esta latitud
  const lats = colonias.map((c) => c.latitud);
  const lons = colonias.map((c) => c.longitud * k);
  const [minLat, maxLat, minLon, maxLon] = [Math.min(...lats), Math.max(...lats), Math.min(...lons), Math.max(...lons)];
  const escala = Math.min(760 / ((maxLon - minLon) || 1), 640 / ((maxLat - minLat) || 1));
  const x0 = 500 - ((maxLon - minLon) * escala) / 2;
  const y0 = 450 + ((maxLat - minLat) * escala) / 2;
  return (c) => [x0 + (c.longitud * k - minLon) * escala, y0 - (c.latitud - minLat) * escala];
}

function renderMapa() {
  const grupo = $("puntosColonias");
  const conCoord = estado.colonias.filter((c) => c.latitud != null && c.longitud != null);
  if (conCoord.length === 0) {
    grupo.innerHTML = "";
    estadoMapa(bloqueEstado("location_off", "Ninguna colonia tiene coordenadas para mostrar en el mapa."));
    return;
  }
  estadoMapa(null);
  const xy = proyectar(conCoord);
  const capa = (c) => (c.id_colonia === estado.seleccion ? 2 : predDe(c.id_colonia) ? 1 : 0); // los puntos con dato quedan encima
  grupo.innerHTML = [...conCoord].sort((a, b) => capa(a) - capa(b)).map((c) => {
    const p = predDe(c.id_colonia);
    const nivel = p ? nivelInfo(p.nivel_prioridad) : NIVEL_SIN_DATO;
    const sel = c.id_colonia === estado.seleccion;
    const [x, y] = xy(c);
    // con ~1,000 colonias: puntos chicos y nombre solo para la seleccionada o las que tienen predicción
    const r = sel ? 10 : p ? 7 : 4;
    const etiqueta = sel || p
      ? `<text x="${x.toFixed(1)}" y="${(y + r + 13).toFixed(1)}" fill="#172033" font-family="Plus Jakarta Sans" font-size="11" font-weight="600" text-anchor="middle" pointer-events="none">${esc(c.nombre_oficial)}</text>`
      : "";
    return `<g>
      <circle class="punto-colonia" data-id="${Number(c.id_colonia)}" cx="${x.toFixed(1)}" cy="${y.toFixed(1)}" r="${r}" fill="${nivel.color}" stroke="${sel ? "#172033" : "#FFFFFF"}" stroke-width="${sel ? 3 : 1.5}"></circle>
      ${etiqueta}
    </g>`;
  }).join("");
}

function mostrarTooltip(id, evento) {
  const c = estado.colonias.find((x) => x.id_colonia === id);
  if (!c) return;
  const p = predDe(id);
  $("tooltipTitle").textContent = c.nombre_oficial;
  $("tooltipRiskLevel").textContent = p ? nivelInfo(p.nivel_prioridad).etiqueta : "Sin dato";
  $("tooltipIndex").textContent = p ? `${Number(p.score_riesgo).toFixed(1)} / 100` : "—";
  $("tooltipRank").textContent = p ? `#${p.posicion_ranking} de ${estado.pred.predicciones.length}` : "—";
  const caja = $("heatmapExpandedContent").getBoundingClientRect();
  const tip = $("mapTooltip");
  tip.style.left = `${Math.min(evento.clientX - caja.left + 14, caja.width - 240)}px`;
  tip.style.top = `${Math.max(evento.clientY - caja.top + 14, 60)}px`;
  tip.classList.remove("hidden");
}

function renderLeyenda() {
  const items = [NIVEL_SIN_DATO, NIVELES.BAJO, NIVELES.MODERADO, NIVELES.ALTO, NIVELES.MUY_ALTO];
  $("leyendaNiveles").innerHTML = items.map((n) => `<div class="flex items-center gap-1.5">
    <span class="w-3.5 h-3.5 rounded-full border border-card-border shrink-0" style="background:${n.color}"></span>
    <div class="flex flex-col"><span class="font-semibold text-charcoal text-[11px]">${esc(n.etiqueta)}</span><span class="text-[10px] text-subtle">${esc(n.rango)}</span></div>
  </div>`).join("");
}

/* ---------- Detalle de colonia ---------- */
function renderDetalle() {
  const c = estado.colonias.find((x) => x.id_colonia === estado.seleccion);
  const badge = $("detailRiskBadge");
  const cuerpo = $("detailCuerpo");
  if (!c) {
    $("detailColoniaTitle").textContent = "Seleccione una colonia";
    $("detailPeriodText").textContent = "";
    badge.classList.add("hidden");
    $("railIndexPreview").textContent = "—";
    cuerpo.innerHTML = bloqueEstado("touch_app", "Elija una colonia en la lista o en el mapa para ver su detalle.");
    return;
  }
  const p = predDe(c.id_colonia);
  const nivel = p ? nivelInfo(p.nivel_prioridad) : NIVEL_SIN_DATO;
  $("detailColoniaTitle").textContent = `Colonia ${c.nombre_oficial}`;
  $("detailPeriodText").textContent = textoPeriodo();
  badge.className = `px-2 py-0.5 rounded text-[11px] font-bold ${nivel.fondo} ${nivel.texto}`;
  badge.textContent = nivel.etiqueta;
  $("railIndexPreview").textContent = p ? Math.round(p.score_riesgo) : "—";

  const variables = (p?.variables_influyentes ?? []).map((v) => {
    const pct = Math.round(Number(v.peso) * 100);
    return `<div class="flex flex-col gap-1">
      <div class="flex items-center justify-between text-[11px]">
        <span class="text-charcoal font-medium flex items-center gap-1.5"><span class="w-1.5 h-1.5 rounded-full bg-inst-blue"></span>${esc(NOMBRE_VARIABLE[v.variable] ?? v.variable)}</span>
        <span class="font-bold text-inst-blue">${pct}%</span>
      </div>
      <div class="w-full bg-[#EEF0F2] h-1.5 rounded-full overflow-hidden"><div class="bg-inst-blue/70 h-full rounded-full" style="width:${Math.min(pct, 100)}%"></div></div>
    </div>`;
  }).join("");

  cuerpo.innerHTML = `
    <div class="grid grid-cols-2 gap-2.5">
      <div class="bg-[#FAFBFB] p-3 rounded-lg border border-card-border flex flex-col justify-between">
        <span class="text-[11px] font-semibold text-subtle uppercase">Índice estimado (simulado)</span>
        <div class="flex items-baseline gap-1 mt-1">
          <span class="text-2xl font-bold text-charcoal">${p ? Number(p.score_riesgo).toFixed(1) : "—"}</span>
          <span class="text-xs text-subtle font-medium">/ 100</span>
        </div>
        <div class="w-full bg-[#E4E7EC] h-1.5 rounded-full overflow-hidden mt-2"><div class="h-full rounded-full ${nivel.fondo}" style="width:${p ? Math.min(p.score_riesgo, 100) : 0}%"></div></div>
      </div>
      <div class="bg-[#FAFBFB] p-3 rounded-lg border border-card-border flex flex-col justify-between">
        <span class="text-[11px] font-semibold text-subtle uppercase">Posición en ranking</span>
        <div class="flex items-baseline gap-1 mt-1">
          <span class="text-2xl font-bold text-inst-blue">${p ? `#${Number(p.posicion_ranking)}` : "—"}</span>
          <span class="text-xs text-subtle font-medium">${p ? `de ${estado.pred.predicciones.length} colonias` : ""}</span>
        </div>
        <span class="text-[10px] text-subtle mt-2">${p ? (p.en_top_k ? "Dentro del Top-K de revisión" : "Fuera del Top-K") : "Sin predicción para este periodo"}</span>
      </div>
      <div class="bg-[#FAFBFB] p-3 rounded-lg border border-card-border col-span-2" id="detailRobos"></div>
    </div>
    <div class="p-3 bg-amber-50/70 border border-amber-200/80 rounded-lg flex items-start gap-2.5">
      <span class="material-symbols-outlined text-amber-700 text-base shrink-0 mt-0.5">warning</span>
      <p class="text-xs text-amber-900 leading-relaxed font-medium">Índice simulado: no proviene de un modelo entrenado. Es prioridad relativa basada en robos reportados; no garantiza la ocurrencia de un delito y hay subregistro.</p>
    </div>
    <div class="bg-white p-3.5 rounded-lg border border-card-border" id="detailTipos"></div>
    ${p ? `<div class="bg-white p-3.5 rounded-lg border border-card-border">
      <div class="flex items-center justify-between mb-1">
        <h4 class="text-xs font-bold text-charcoal">Variables con mayor peso (simuladas)</h4>
        <span class="text-[10px] text-subtle font-medium">Peso relativo</span>
      </div>
      <div class="flex flex-col gap-2.5 mt-2">${variables || '<p class="text-[11px] text-subtle">Sin variables para mostrar.</p>'}</div>
    </div>` : ""}
    <div class="p-3 bg-[#FAFBFB] rounded-lg border border-card-border text-[11px] text-subtle leading-relaxed flex flex-col gap-1.5">
      <div class="flex items-center gap-1 font-semibold text-charcoal"><span class="material-symbols-outlined text-sm text-inst-blue">menu_book</span>Metodología y advertencia de uso responsable</div>
      <p>Presenta un índice relativo por colonia a partir de robos reportados. No representa ubicaciones exactas ni domicilios, y puede estar afectado por subregistro o información incompleta. Úselo como apoyo a la decisión, con revisión humana.</p>
    </div>`;
  cargarConteos(c.id_colonia);
}

/** Robos reportados vigentes en la ventana del periodo, por tipo (un conteo por tipo; total = suma). */
async function cargarConteos(idColonia) {
  const robos = $("detailRobos");
  const tipos = $("detailTipos");
  const { desde, hasta } = ventana();
  const cargando = '<div class="h-10 rounded bg-[#EEF0F2] animate-pulse"></div>';
  robos.innerHTML = cargando;
  tipos.innerHTML = cargando;
  try {
    const totales = await Promise.all(estado.tipos.map((t) =>
      Api.accidentes({ id_colonia: idColonia, id_tipo_robo: t.id_tipo_robo, desde, hasta, page: 1, page_size: 1 }).then((r) => r.total)));
    if (estado.seleccion !== idColonia) return; // el usuario ya eligió otra colonia
    const suma = totales.reduce((a, b) => a + b, 0);
    const rango = desde === hasta ? fmtFecha(hasta) : `${fmtFecha(desde)} al ${fmtFecha(hasta)}`;
    robos.innerHTML = `<span class="text-[11px] font-semibold text-subtle uppercase">Robos reportados en el periodo</span>
      <div class="mt-1"><span class="text-xl font-bold text-charcoal">${suma}</span> <span class="text-xs text-subtle">reportados · ${esc(rango)}</span></div>`;
    const max = Math.max(...totales, 1);
    tipos.innerHTML = suma === 0
      ? '<h4 class="text-xs font-bold text-charcoal mb-1">Composición por tipo de robo</h4><p class="text-[11px] text-subtle">No hay robos reportados en este periodo.</p>'
      : `<h4 class="text-xs font-bold text-charcoal mb-2">Composición por tipo de robo</h4><div class="flex flex-col gap-2">${estado.tipos.map((t, i) => `
        <div class="flex flex-col gap-1">
          <div class="flex items-center justify-between text-[11px]"><span class="text-charcoal font-medium">${esc(t.nombre)}</span><span class="font-bold text-inst-blue">${totales[i]}</span></div>
          <div class="w-full bg-[#EEF0F2] h-1.5 rounded-full overflow-hidden"><div class="bg-inst-blue/70 h-full rounded-full" style="width:${(totales[i] / max) * 100}%"></div></div>
        </div>`).join("")}</div>`;
  } catch (e) {
    if (estado.seleccion !== idColonia) return;
    const falla = `<p class="text-[11px] text-red-700">No se pudieron cargar los robos del periodo: ${esc(e.message)}</p>
      <button class="btn-reintentar-conteo mt-1 px-2.5 py-1 rounded-lg bg-inst-blue text-white text-[11px] font-semibold" type="button">Reintentar</button>`;
    robos.innerHTML = falla;
    tipos.innerHTML = "";
  }
}

/* ---------- Render y eventos ---------- */
function renderTodo() {
  renderLista();
  renderMapa();
  renderDetalle();
}

function seleccionar(id) {
  estado.seleccion = id;
  renderTodo();
}

/** Minimiza un panel a un riel vertical (o lo despliega). El mapa es flexible; el detalle tiene ancho fijo. */
function colapsar(contenido, riel, panel, colapsado) {
  $(contenido).classList.toggle("hidden", colapsado);
  $(riel).classList.toggle("hidden", !colapsado);
  $(riel).classList.toggle("flex", colapsado);
  const p = $(panel);
  p.classList.toggle("lg:w-14", colapsado);
  p.classList.toggle(panel === "heatmapPanel" ? "flex-1" : "lg:w-[var(--w-detalle)]", !colapsado);
  if (panel === "heatmapPanel") p.classList.toggle("shrink-0", colapsado);
  if (panel === "explainabilityPanel") $("separadorDetalle").classList.toggle("!hidden", colapsado); // colapsado: nada que redimensionar
  reajustarAnchos();
}

/* ---------- Paneles laterales redimensionables (solo en pantallas anchas, ≥ lg) ----------
   Se arrastra el separador, se usan las flechas (Mayús = paso grande) o doble clic para restablecer.
   El ancho vive en variables CSS de #layoutPrincipal y se recuerda en este navegador. */
const PANELES = {
  ranking: { variable: "--w-ranking", panel: "coloniasRankingPanel", otro: "explainabilityPanel", separador: "separadorRanking", min: 260, max: 560, inicial: 350, signo: 1 },
  detalle: { variable: "--w-detalle", panel: "explainabilityPanel", otro: "coloniasRankingPanel", separador: "separadorDetalle", min: 320, max: 720, inicial: 440, signo: -1 },
};
const ANCHO_MAPA_MIN = 320; // el mapa nunca queda más angosto que esto
const ANCHO_PANEL_COLAPSADO = 56; // lg:w-14
const CLAVE_ANCHOS = "anchosPaneles";
const preferido = { ranking: PANELES.ranking.inicial, detalle: PANELES.detalle.inicial };
const esPantallaAncha = () => window.matchMedia("(min-width: 1024px)").matches;

/** Mínimo y máximo del panel según el espacio libre (deja al menos ANCHO_MAPA_MIN al mapa). */
function limitesAncho(clave) {
  const cfg = PANELES[clave];
  const layout = $("layoutPrincipal");
  const estilo = getComputedStyle(layout);
  const interior = layout.clientWidth - parseFloat(estilo.paddingLeft) - parseFloat(estilo.paddingRight);
  const mapa = $("heatmapPanel").classList.contains("lg:w-14") ? ANCHO_PANEL_COLAPSADO : ANCHO_MAPA_MIN;
  const libre = interior - $(cfg.otro).offsetWidth - mapa - 32; // 32 = los dos huecos entre paneles
  return { min: cfg.min, max: Math.max(cfg.min, Math.min(cfg.max, libre)) };
}

/** Aplica el ancho preferido recortado a los límites actuales (no lo sobrescribe: al ampliar la ventana vuelve). */
function aplicarAncho(clave) {
  if (!esPantallaAncha()) return;
  const cfg = PANELES[clave];
  const { min, max } = limitesAncho(clave);
  const ancho = Math.round(Math.min(max, Math.max(min, preferido[clave])));
  $("layoutPrincipal").style.setProperty(cfg.variable, `${ancho}px`);
  const sep = $(cfg.separador);
  sep.setAttribute("aria-valuemin", min);
  sep.setAttribute("aria-valuemax", Math.round(max));
  sep.setAttribute("aria-valuenow", ancho);
}

function reajustarAnchos() {
  Object.keys(PANELES).forEach(aplicarAncho);
}

/** Reajusta sin animar (carga y cambio de ventana): al leer offsetWidth el cambio se aplica antes de volver a activar la transición. */
function reajustarAnchosSinAnimar() {
  const layout = $("layoutPrincipal");
  layout.classList.add("sin-transicion");
  reajustarAnchos();
  void layout.offsetWidth;
  layout.classList.remove("sin-transicion");
}

function fijarAncho(clave, px) {
  const { min, max } = limitesAncho(clave);
  preferido[clave] = Math.round(Math.min(max, Math.max(min, px)));
  aplicarAncho(clave);
}

function guardarAnchos() {
  try { localStorage.setItem(CLAVE_ANCHOS, JSON.stringify(preferido)); } catch { /* sin almacenamiento: no se recuerda */ }
}

function iniciarSeparador(clave) {
  const cfg = PANELES[clave];
  const sep = $(cfg.separador);
  const layout = $("layoutPrincipal");
  let arrastre = null;

  sep.addEventListener("pointerdown", (e) => {
    if (e.button !== 0) return;
    arrastre = { x: e.clientX, ancho: $(cfg.panel).offsetWidth };
    sep.setPointerCapture(e.pointerId);
    layout.classList.add("arrastrando");
    e.preventDefault();
  });
  sep.addEventListener("pointermove", (e) => {
    if (arrastre) fijarAncho(clave, arrastre.ancho + cfg.signo * (e.clientX - arrastre.x));
  });
  const soltar = () => {
    if (!arrastre) return;
    arrastre = null;
    layout.classList.remove("arrastrando");
    guardarAnchos();
  };
  sep.addEventListener("pointerup", soltar);
  sep.addEventListener("pointercancel", soltar);
  sep.addEventListener("dblclick", () => { fijarAncho(clave, cfg.inicial); guardarAnchos(); });
  sep.addEventListener("keydown", (e) => {
    const flecha = { ArrowLeft: -1, ArrowRight: 1 }[e.key];
    // se parte del ancho ya aplicado (aria-valuenow), no de offsetWidth: este va retrasado por la transición del panel
    if (flecha) fijarAncho(clave, Number(sep.getAttribute("aria-valuenow")) + cfg.signo * flecha * (e.shiftKey ? 48 : 16));
    else if (e.key === "Home") fijarAncho(clave, cfg.inicial);
    else return;
    e.preventDefault();
    guardarAnchos();
  });
}

function iniciarRedimension() {
  try {
    const guardado = JSON.parse(localStorage.getItem(CLAVE_ANCHOS));
    for (const clave of Object.keys(PANELES)) {
      if (Number.isFinite(guardado?.[clave])) preferido[clave] = guardado[clave];
    }
  } catch { /* valor ilegible o sin almacenamiento: se usan los anchos iniciales */ }
  Object.keys(PANELES).forEach(iniciarSeparador);
  reajustarAnchosSinAnimar();
  window.addEventListener("resize", reajustarAnchosSinAnimar);
}

function aplicarZoom(z) {
  estado.zoom = Math.min(3, Math.max(0.75, z));
  $("leonMapSvg").style.transform = `scale(${estado.zoom})`;
}

function iniciar() {
  renderLeyenda();
  renderDetalle();
  $("fechaObjetivo").value = estado.fecha;

  document.querySelectorAll(".period-btn").forEach((b) => b.addEventListener("click", () => {
    estado.horizonte = b.dataset.period;
    document.querySelectorAll(".period-btn").forEach((o) => {
      const activo = o === b;
      o.classList.toggle("bg-white", activo);
      o.classList.toggle("text-[#1F4B7A]", activo);
      o.classList.toggle("font-bold", activo);
      o.classList.toggle("shadow-xs", activo);
      o.classList.toggle("text-white/80", !activo);
    });
    cargarPredicciones();
  }));
  $("fechaObjetivo").addEventListener("change", (e) => {
    if (!e.target.value) return;
    estado.fecha = e.target.value;
    cargarPredicciones();
  });
  $("coloniaSearch").addEventListener("input", (e) => {
    estado.busqueda = e.target.value;
    renderLista();
  });

  $("coloniasListContainer").addEventListener("click", (e) => {
    const fila = e.target.closest(".fila-colonia");
    if (fila) seleccionar(Number(fila.dataset.id));
    else if (e.target.closest(".btn-reintentar")) cargarBase();
  });
  $("mapEstado").addEventListener("click", (e) => {
    if (e.target.closest(".btn-reintentar")) cargarBase();
  });
  $("detailCuerpo").addEventListener("click", (e) => {
    if (e.target.closest(".btn-reintentar-conteo")) cargarConteos(estado.seleccion);
  });
  const puntos = $("puntosColonias");
  puntos.addEventListener("click", (e) => {
    const punto = e.target.closest("[data-id]");
    if (punto) seleccionar(Number(punto.dataset.id));
  });
  puntos.addEventListener("mousemove", (e) => {
    const punto = e.target.closest("[data-id]");
    if (punto) mostrarTooltip(Number(punto.dataset.id), e);
    else $("mapTooltip").classList.add("hidden");
  });
  puntos.addEventListener("mouseleave", () => $("mapTooltip").classList.add("hidden"));

  $("btnZoomIn").addEventListener("click", () => aplicarZoom(estado.zoom + 0.25));
  $("btnZoomOut").addEventListener("click", () => aplicarZoom(estado.zoom - 0.25));
  $("btnResetCompass").addEventListener("click", () => aplicarZoom(1));

  $("btnCollapseMap").addEventListener("click", () => colapsar("heatmapExpandedContent", "heatmapCollapsedRail", "heatmapPanel", true));
  $("heatmapCollapsedRail").addEventListener("click", () => colapsar("heatmapExpandedContent", "heatmapCollapsedRail", "heatmapPanel", false));
  $("btnCollapseExplainability").addEventListener("click", () => colapsar("explainabilityExpandedContent", "explainabilityCollapsedRail", "explainabilityPanel", true));
  $("explainabilityCollapsedRail").addEventListener("click", () => colapsar("explainabilityExpandedContent", "explainabilityCollapsedRail", "explainabilityPanel", false));

  const modal = $("methodologyModal");
  const abrir = (v) => modal.classList.toggle("hidden", !v);
  $("btnOpenMethodology").addEventListener("click", () => abrir(true));
  $("btnCloseModal").addEventListener("click", () => abrir(false));
  $("btnCloseModalBtn").addEventListener("click", () => abrir(false));
  modal.addEventListener("click", (e) => { if (e.target === modal) abrir(false); });
  document.addEventListener("keydown", (e) => { if (e.key === "Escape") abrir(false); });

  iniciarRedimension();
  cargarBase();
}

iniciar();
