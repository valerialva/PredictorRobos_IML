// Mapa de puntos, ranking y detalle de colonia con el riesgo del modelo activo (SC-005). Requiere util.js y api.js.
// Lo ESTIMADO (índice del modelo) y lo HISTÓRICO (robos reportados) se distinguen: lo estimado lleva borde punteado y la etiqueta «Estimado».

const NOMBRE_GRANULARIDAD = { dia: "Día", semana: "Semana" };
const NOMBRE_VARIABLE = {
  dia_semana: "Día de la semana", mes: "Mes", dia_mes: "Día del mes", semana_iso: "Semana del año",
  rezago_1: "Robos del periodo anterior", rezago_7: "Robos 7 días antes", rezago_14: "Robos 14 días antes", rezago_28: "Robos 28 días antes",
  rezago_2: "Robos 2 periodos antes", rezago_4: "Robos 4 periodos antes", suma_7: "Robos de los últimos 7 días", suma_14: "Robos de los últimos 14 días",
  suma_2: "Robos de las últimas 2 semanas", suma_4: "Robos de las últimas 4 semanas",
};
const SERIE = { dia: { puntos: 30, unidad: "días" }, semana: { puntos: 12, unidad: "semanas" } }; // ventana del histórico en el detalle

const estado = {
  colonias: [],
  tipos: [],
  modelos: {}, // granularidad -> modelo activo (de /modelos/activo); vacío si no hay ninguno
  granularidad: "dia",
  fecha: null, // el día elegido o, en semana, el lunes elegido
  pred: null, // ranking de la fecha: { total, colonias, modelo, version, porId }
  puntos: new Map(), // id_colonia -> punto del mapa con su riesgo
  seleccion: null,
  resumen: null, // /riesgo/resumen del periodo
  historico: null, // /incidencia/resumen de la ciudad: los últimos 30 días con datos
  errorHistorico: null,
  busqueda: "",
  vistaMapa: "zonas", // "zonas" (hexágonos) o "puntos" (un círculo por colonia)
  cargaPred: 0, // descarta respuestas viejas al cambiar de periodo rápido
};

const $ = (id) => document.getElementById(id);
const sinAcentos = (t) => t.normalize("NFD").replace(/[̀-ͯ]/g, "").toLowerCase();
const predDe = (id) => estado.pred?.porId.get(id);
const modeloVista = () => estado.modelos[estado.granularidad] ?? null;

/** Ventana de la fecha elegida: el día, o de lunes a domingo. */
function ventana() {
  const desde = estado.fecha;
  return { desde, hasta: estado.granularidad === "semana" ? sumarDias(desde, 6) : desde };
}

function textoPeriodo() {
  if (!estado.fecha) return "Sin predicciones";
  const { desde, hasta } = ventana();
  const rango = desde === hasta ? fmtFecha(hasta) : `${fmtFecha(desde)} al ${fmtFecha(hasta)} (lunes a domingo)`;
  return `${NOMBRE_GRANULARIDAD[estado.granularidad]} · ${rango}`;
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

/* ---------- Modelos activos, ficha y controles ---------- */
async function cargarModelos() {
  try {
    const r = await Api.modelosActivos();
    // Hay un modelo por grupo de horizonte: la vista usa el de 1 paso (el de menor pasos_desde); el selector de horizonte no existe aún.
    const porPasos = [...r.modelos].sort((a, b) => b.pasos_desde - a.pasos_desde); // el último en escribirse gana: el de menos pasos
    return Object.fromEntries(porPasos.map((m) => [m.granularidad, m]));
  } catch (e) {
    if (e.status === 404) return {}; // no hay ningún modelo activo: se muestra solo el histórico
    throw e;
  }
}

/** Si la granularidad elegida no tiene modelo y la otra sí, se pasa a la otra. La fecha inicial es la más reciente con predicciones. */
function ajustarGranularidad() {
  if (!modeloVista()) {
    const otra = estado.granularidad === "dia" ? "semana" : "dia";
    if (estado.modelos[otra]) estado.granularidad = otra;
  }
  estado.fecha = modeloVista()?.predicciones.hasta ?? null;
}

function actualizarControles() {
  document.querySelectorAll(".period-btn").forEach((b) => {
    const g = b.dataset.period;
    const activo = g === estado.granularidad;
    const sinModelo = !estado.modelos[g];
    b.disabled = sinModelo;
    b.title = sinModelo ? "Sin modelo activo para esta granularidad" : "";
    b.classList.toggle("bg-white", activo);
    b.classList.toggle("text-[#1F4B7A]", activo);
    b.classList.toggle("font-bold", activo);
    b.classList.toggle("shadow-xs", activo);
    b.classList.toggle("text-white/80", !activo);
  });
  const m = modeloVista();
  Calendario.actualizar(estado.granularidad, estado.fecha, m?.predicciones ?? null, Boolean(m)); // mismo calendario en Día y Semana (en semana, desde y hasta son lunes)
  $("modeloInfo").textContent = m ? `Modelo ${m.modelo} · versión ${m.version}` : "Sin modelo activo";
}

/** Ficha del modelo que se está viendo, con las advertencias y el aviso de modelo posiblemente desactualizado. */
function renderFicha() {
  const cont = $("fichaCuerpo");
  const hayModelos = Object.keys(estado.modelos).length > 0;
  const m = modeloVista();
  if (!hayModelos) {
    cont.innerHTML = fichaAviso("inventory_2", "No hay un modelo activo.", "Se muestra solo el histórico de robos reportados; no hay riesgo estimado. El responsable de datos debe activar una versión del modelo.");
    return;
  }
  if (!m) {
    cont.innerHTML = fichaAviso("inventory_2", `No hay un modelo activo para la granularidad ${NOMBRE_GRANULARIDAD[estado.granularidad].toLowerCase()}.`, "Se muestra solo el histórico de robos reportados.");
    return;
  }
  const prueba = m.metricas_prueba?.resultados?.[m.metricas_prueba?.modelo]?.resumen;
  const metrica = prueba?.recall_at_20 != null ? `Recall@20 en la prueba: ${Number(prueba.recall_at_20).toFixed(3)}` : null;
  const dato = (etiqueta, valor) => `<div class="flex flex-col"><span class="text-[10px] uppercase font-semibold text-subtle">${esc(etiqueta)}</span><span class="font-semibold">${esc(valor)}</span></div>`;
  const desactualizado = m.datos_modificados_desde_entrenamiento
    ? `<p class="mt-1.5 text-[11px] text-amber-900"><strong>El modelo puede estar desactualizado:</strong> hubo altas, cambios, eliminaciones, restauraciones o cargas de datos después de entrenarlo. El reentrenamiento lo decide el responsable de datos.</p>` : "";
  const otra = estado.granularidad === "dia" ? "semana" : "dia";
  const faltante = estado.modelos[otra]
    ? "" : `<p class="mt-1.5 text-[11px] text-amber-900" id="avisoSinOtroModelo"><strong>Solo hay modelo ${estado.granularidad === "dia" ? "diario" : "semanal"}:</strong> no hay un modelo activo para la vista ${esc(NOMBRE_GRANULARIDAD[otra])}, por eso ese botón está desactivado.</p>`;
  cont.innerHTML = `<div class="flex flex-wrap items-start gap-x-6 gap-y-2">
      <div class="flex items-center gap-1.5"><span class="material-symbols-outlined text-inst-blue text-base">model_training</span><span class="font-bold">Modelo activo</span>
        <span class="px-1.5 py-0.5 rounded bg-inst-blue-light text-inst-blue font-bold text-[11px]">Vista: ${esc(NOMBRE_GRANULARIDAD[estado.granularidad])}${estado.granularidad === "semana" ? " (lunes a domingo)" : ""}</span>
        ${insigniaModelo(m)}</div>
      ${dato("Modelo", `${m.modelo} · versión ${m.version}`)}
      ${dato("Entrenado el", fmtFecha(m.entrenado_en))}
      ${dato("Datos hasta", fmtFecha(m.fecha_corte_datos))}
      ${dato("Predicciones", `${fmtFecha(m.predicciones.desde)} al ${fmtFecha(m.predicciones.hasta)}`)}
      ${metrica ? dato("Desempeño", metrica) : ""}
    </div>
    <p class="mt-1.5 text-[11px] text-subtle leading-relaxed">${m.advertencias.map((a) => esc(a)).join(" ")}</p>
    ${faltante}
    ${desactualizado}`;
}

function fichaAviso(icono, titulo, detalle) {
  return `<div class="flex items-start gap-2"><span class="material-symbols-outlined text-amber-700 text-base shrink-0">${icono}</span>
    <p><strong>${esc(titulo)}</strong> ${esc(detalle)}</p></div>`;
}

/* ---------- Carga de datos ---------- */
async function cargarBase() {
  $("coloniasListContainer").innerHTML = esqueletoLista();
  estadoMapa(bloqueEstado("progress_activity", "Cargando mapa…"));
  try {
    const [colonias, tipos, modelos] = await Promise.all([Api.colonias(), Api.tiposRobo(), cargarModelos()]);
    estado.colonias = colonias;
    estado.tipos = tipos;
    estado.modelos = modelos;
    ajustarGranularidad();
    actualizarControles();
    cargarHistorico();
    await cargarPredicciones();
  } catch (e) {
    $("coloniasListContainer").innerHTML = bloqueEstado("error", e.message, true);
    estadoMapa(bloqueEstado("error", e.message, true));
    $("fichaCuerpo").innerHTML = fichaAviso("error", "No se pudo cargar el modelo activo.", e.message);
  }
}

async function cargarPredicciones() {
  const token = ++estado.cargaPred;
  renderFicha();
  $("periodoTexto").textContent = textoPeriodo();
  if (!modeloVista() || !estado.fecha) { // sin modelo: solo histórico
    estado.pred = null;
    estado.puntos = new Map();
    estado.resumen = null;
    renderTodo();
    return;
  }
  try {
    const [ranking, mapa, resumen] = await Promise.all([
      Api.riesgoRanking(estado.granularidad, estado.fecha, 1000), Api.riesgoMapa(estado.granularidad, estado.fecha), Api.riesgoResumen(estado.granularidad, estado.fecha)]);
    if (token !== estado.cargaPred) return;
    estado.pred = { ...ranking, porId: new Map(ranking.colonias.map((c) => [c.id_colonia, c])) };
    estado.puntos = new Map(mapa.puntos.map((p) => [p.id_colonia, p]));
    estado.resumen = resumen;
    renderTodo();
  } catch (e) {
    if (token !== estado.cargaPred) return;
    estado.pred = null;
    estado.puntos = new Map();
    estado.resumen = null;
    const reintentable = e.status !== 404; // 404 = no hay predicciones para esa fecha: reintentar daría lo mismo
    const icono = reintentable ? "error" : "event_busy";
    capaCirculos.clearLayers(); // sin puntos ni detalle de la fecha anterior
    renderDetalle();
    $("coloniasListContainer").innerHTML = bloqueEstado(icono, e.message, reintentable);
    estadoMapa(bloqueEstado(icono, e.message, reintentable));
  }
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
        ${p ? `<span class="font-semibold ${sel ? "text-white" : "text-charcoal"}">Índice estimado: ${Number(p.score_riesgo).toFixed(1)}/100</span>` : (estado.pred ? "Sin predicción para este periodo" : "Sin modelo: solo histórico")}
      </div>
    </button>`;
  }).join("");
}

/* ---------- Mapa Leaflet: un círculo por colonia en su centroide (latitud/longitud, sin cartografía validada) ---------- */
// Teselas de OpenStreetMap (decisión del cliente, SC-009): es la única petición externa. Vacío = fondo liso, sin red externa.
const TESELAS_URL = "https://tile.openstreetmap.org/{z}/{x}/{y}.png";
const TESELAS_ATRIBUCION = '© <a href="https://www.openstreetmap.org/copyright" rel="noopener" target="_blank">OpenStreetMap</a>';
const CENTRO_LEON = [21.1236, -101.6860];

let mapa = null;
let capaCirculos = null;
let limitesMapa = null;

function iniciarMapa() {
  mapa = L.map("mapaLeaflet", { zoomControl: false, preferCanvas: true, minZoom: 8, maxZoom: 15, center: CENTRO_LEON, zoom: 11 });
  mapa.attributionControl.setPrefix(false);
  if (TESELAS_URL) L.tileLayer(TESELAS_URL, { maxNativeZoom: 15, maxZoom: 15, attribution: TESELAS_ATRIBUCION }).addTo(mapa);
  capaCirculos = L.layerGroup().addTo(mapa);
  new ResizeObserver(() => mapa.invalidateSize()).observe($("mapaLeaflet")); // al arrastrar el separador, minimizar o cambiar la ventana
}

function verTodoLeon() {
  if (limitesMapa) mapa.fitBounds(limitesMapa, { padding: [30, 30] });
  else mapa.setView(CENTRO_LEON, 11);
}

function renderMapa() {
  capaCirculos.clearLayers();
  const conCoord = estado.colonias.filter((c) => c.latitud != null && c.longitud != null);
  if (conCoord.length === 0) {
    estadoMapa(bloqueEstado("location_off", "Ninguna colonia tiene coordenadas para mostrar en el mapa."));
    return;
  }
  estadoMapa(estado.pred ? null : bloqueEstado("inventory_2", "No hay riesgo estimado para esta vista: se muestran las colonias sin nivel.", false));
  if (!limitesMapa) { // la primera vez, encuadra todas las colonias
    limitesMapa = L.latLngBounds(conCoord.map((c) => [c.latitud, c.longitud]));
    verTodoLeon();
  }
  $("leyendaMapaNota").textContent = estado.vistaMapa === "zonas"
    ? `Zonas hexagonales de ~${HEX_RADIO_M * 2 / 1000} km (índice promedio de sus colonias). Son agrupaciones aproximadas, no límites oficiales`
    : "Círculos por colonia (tamaño = índice), no hay cartografía validada";
  $("btnVistaMapa").querySelector("span:last-child").textContent = estado.vistaMapa === "zonas" ? "Ver puntos" : "Ver zonas";
  if (estado.vistaMapa === "zonas") dibujarZonas(conCoord);
  else dibujarPuntos(conCoord);
}

/* ---------- Zonas hexagonales (SC-017): agrupan colonias por cercanía; no son límites oficiales ---------- */
const HEX_RADIO_M = 700; // radio del hexágono (del centro a un vértice), en metros
const M_POR_GRADO_LAT = 110540;
const M_POR_GRADO_LNG = 111320 * Math.cos((CENTRO_LEON[0] * Math.PI) / 180);

/** Celda hexagonal (de punta plana, coordenadas axiales) que contiene el punto. */
function celdaHex(lat, lng) {
  const x = (lng - CENTRO_LEON[1]) * M_POR_GRADO_LNG, y = (lat - CENTRO_LEON[0]) * M_POR_GRADO_LAT;
  const fq = ((2 / 3) * x) / HEX_RADIO_M, fr = ((-1 / 3) * x + (Math.sqrt(3) / 3) * y) / HEX_RADIO_M;
  let q = Math.round(fq), r = Math.round(fr);
  const s = Math.round(-fq - fr), dq = Math.abs(q - fq), dr = Math.abs(r - fr), ds = Math.abs(s - (-fq - fr));
  if (dq > dr && dq > ds) q = -r - s; else if (dr > ds) r = -q - s;
  return { q, r };
}

function verticesHex({ q, r }) {
  const cx = HEX_RADIO_M * 1.5 * q, cy = HEX_RADIO_M * Math.sqrt(3) * (r + q / 2);
  return Array.from({ length: 6 }, (_, i) => {
    const a = (Math.PI / 3) * i;
    return [CENTRO_LEON[0] + (cy + HEX_RADIO_M * Math.sin(a)) / M_POR_GRADO_LAT, CENTRO_LEON[1] + (cx + HEX_RADIO_M * Math.cos(a)) / M_POR_GRADO_LNG];
  });
}

/** Mismos cortes del plan que la API: Bajo <30, Moderado 30–55, Alto 56–70, Muy alto >70 (aquí sobre el promedio de la zona). */
const nivelDeIndice = (s) => (s < 30 ? "BAJO" : s <= 55 ? "MODERADO" : s <= 70 ? "ALTO" : "MUY_ALTO");

function dibujarZonas(conCoord) {
  const celdas = new Map();
  for (const c of conCoord) {
    const h = celdaHex(c.latitud, c.longitud), k = `${h.q},${h.r}`;
    if (!celdas.has(k)) celdas.set(k, { ...h, colonias: [] });
    celdas.get(k).colonias.push({ c, punto: estado.puntos.get(c.id_colonia) });
  }
  for (const z of celdas.values()) {
    const conDato = z.colonias.filter((x) => x.punto);
    z.promedio = conDato.length ? conDato.reduce((t, x) => t + Number(x.punto.score_riesgo), 0) / conDato.length : null;
    z.maximo = conDato.length ? Math.max(...conDato.map((x) => Number(x.punto.score_riesgo))) : null;
    const sel = z.colonias.some((x) => x.c.id_colonia === estado.seleccion);
    const nivel = z.promedio == null ? NIVEL_SIN_DATO : NIVELES[nivelDeIndice(z.promedio)];
    const poligono = L.polygon(verticesHex(z), {
      fillColor: nivel.color, fillOpacity: z.promedio == null ? 0.45 : 0.78,
      color: sel ? "#172033" : "#FFFFFF", weight: sel ? 3 : 1, dashArray: z.promedio != null && !sel ? "2 2" : null,
    });
    poligono.on("click", (e) => abrirZona(z, e.latlng));
    poligono.on("mouseover mousemove", (e) => mostrarTooltipZona(z, e.originalEvent));
    poligono.on("mouseout", () => $("mapTooltip").classList.add("hidden"));
    poligono.addTo(capaCirculos);
  }
}

function mostrarTooltipZona(z, evento) {
  $("tooltipTitle").textContent = `Zona de ${z.colonias.length} colonia${z.colonias.length === 1 ? "" : "s"}`;
  $("tooltipRiskLevel").textContent = z.promedio == null ? "Sin dato" : `${NIVELES[nivelDeIndice(z.promedio)].etiqueta} (estimado)`;
  $("tooltipIndex").textContent = z.promedio == null ? "—" : `prom. ${z.promedio.toFixed(1)} · máx. ${z.maximo.toFixed(1)}`;
  $("tooltipRank").textContent = "clic para ver colonias";
  const caja = $("heatmapExpandedContent").getBoundingClientRect();
  const tip = $("mapTooltip");
  tip.style.left = `${Math.min(evento.clientX - caja.left + 14, caja.width - 240)}px`;
  tip.style.top = `${Math.max(evento.clientY - caja.top + 14, 60)}px`;
  tip.classList.remove("hidden");
}

/** Ventana con las colonias de la zona, de mayor a menor índice; al elegir una se abre su detalle. */
function abrirZona(z, latlng) {
  $("mapTooltip").classList.add("hidden");
  const cont = document.createElement("div");
  const titulo = document.createElement("strong");
  titulo.textContent = `Colonias de la zona (${z.colonias.length})`;
  cont.append(titulo);
  const orden = [...z.colonias].sort((a, b) => Number(b.punto?.score_riesgo ?? -1) - Number(a.punto?.score_riesgo ?? -1));
  for (const { c, punto } of orden.slice(0, 10)) {
    const b = document.createElement("button");
    b.type = "button";
    b.className = "block w-full text-left py-0.5 text-xs hover:underline";
    b.textContent = `${c.nombre_oficial} · ${punto ? Number(punto.score_riesgo).toFixed(1) : "sin dato"}`; // textContent: el texto de la API nunca se interpreta como HTML
    b.addEventListener("click", () => { mapa.closePopup(); seleccionar(c.id_colonia); });
    cont.append(b);
  }
  if (orden.length > 10) {
    const mas = document.createElement("p");
    mas.className = "text-[10px] text-subtle mt-1";
    mas.textContent = `y ${orden.length - 10} más: acerca el mapa o usa el ranking.`;
    cont.append(mas);
  }
  L.popup({ maxWidth: 260 }).setLatLng(latlng).setContent(cont).openOn(mapa);
}

function dibujarPuntos(conCoord) {
  const capa = (c) => (c.id_colonia === estado.seleccion ? 2 : estado.puntos.has(c.id_colonia) ? 1 : 0); // los círculos con dato quedan encima
  for (const c of [...conCoord].sort((a, b) => capa(a) - capa(b))) {
    const punto = estado.puntos.get(c.id_colonia); // el punto con riesgo viene de /riesgo/mapa
    const nivel = punto ? nivelInfo(punto.nivel_prioridad) : NIVEL_SIN_DATO;
    const sel = c.id_colonia === estado.seleccion;
    // el radio crece con el índice (6 a 14 px); sin dato, un círculo chico. Estimado: borde punteado.
    const radio = (punto ? 6 + (Number(punto.score_riesgo) / 100) * 8 : 3.5) + (sel ? 3 : 0);
    const circulo = L.circleMarker([c.latitud, c.longitud], {
      radius: radio, fillColor: nivel.color, fillOpacity: punto ? 0.8 : 0.6,
      color: sel || punto ? "#172033" : "#FFFFFF", weight: sel ? 3 : punto ? 1 : 1.5, dashArray: punto && !sel ? "2 2" : null,
    });
    circulo.on("click", () => seleccionar(c.id_colonia));
    circulo.on("mouseover mousemove", (e) => mostrarTooltip(c.id_colonia, e.originalEvent));
    circulo.on("mouseout", () => $("mapTooltip").classList.add("hidden"));
    if (sel) circulo.bindTooltip(esc(c.nombre_oficial), { permanent: true, direction: "bottom", offset: [0, radio], className: "etiqueta-colonia" });
    circulo.addTo(capaCirculos);
  }
}

function mostrarTooltip(id, evento) {
  const c = estado.colonias.find((x) => x.id_colonia === id);
  if (!c) return;
  const p = predDe(id);
  $("tooltipTitle").textContent = c.nombre_oficial;
  $("tooltipRiskLevel").textContent = p ? `${nivelInfo(p.nivel_prioridad).etiqueta} (estimado)` : "Sin dato";
  $("tooltipIndex").textContent = p ? `${Number(p.score_riesgo).toFixed(1)} / 100` : "—";
  $("tooltipRank").textContent = p ? `#${p.posicion_ranking} de ${estado.pred.total}` : "—";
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
  </div>`).join("") + `<div class="flex items-center gap-1.5 col-span-2 sm:col-span-5 text-[10px] text-subtle">
    <span class="w-3.5 h-3.5 rounded-full border border-dashed border-charcoal shrink-0"></span><span><strong class="text-charcoal">Borde punteado = estimado</strong> por el modelo.</span>
    <span class="w-3.5 h-2 bg-inst-blue/70 shrink-0 ml-2"></span><span><strong class="text-charcoal">Barra sólida = histórico</strong> de robos reportados.</span>
  </div>`;
}

/* ---------- Detalle de colonia ---------- */
function renderDetalle() {
  const c = estado.colonias.find((x) => x.id_colonia === estado.seleccion);
  const badge = $("detailRiskBadge");
  const cuerpo = $("detailCuerpo");
  $("tituloPanel").textContent = c ? "Detalle de la colonia" : "Resumen del periodo";
  $("tituloPanelIcono").textContent = c ? "location_city" : "dashboard";
  if (!c) { // sin colonia elegida: resumen del periodo (predicción) e histórico del último mes
    $("detailColoniaTitle").textContent = "Toda la ciudad";
    $("detailPeriodText").textContent = textoPeriodo();
    badge.classList.add("hidden");
    $("railIndexPreview").textContent = "—";
    renderResumen();
    return;
  }
  const p = predDe(c.id_colonia);
  const nivel = p ? nivelInfo(p.nivel_prioridad) : NIVEL_SIN_DATO;
  $("detailColoniaTitle").textContent = `Colonia ${c.nombre_oficial}`;
  $("detailPeriodText").textContent = textoPeriodo();
  badge.classList.remove("hidden");
  badge.className = `px-2 py-0.5 rounded text-[11px] font-bold ${nivel.fondo} ${nivel.texto}`;
  badge.textContent = p ? `${nivel.etiqueta} (estimado)` : nivel.etiqueta;
  $("railIndexPreview").textContent = p ? Math.round(p.score_riesgo) : "—";
  const sinModelo = !modeloVista();

  cuerpo.innerHTML = `
    <div class="grid grid-cols-2 gap-2.5">
      <div class="bg-[#FAFBFB] p-3 rounded-lg border border-dashed border-inst-blue/60 flex flex-col justify-between">
        <span class="text-[11px] font-semibold text-subtle uppercase flex items-center gap-1">Índice estimado <span class="px-1 rounded bg-inst-blue-light text-inst-blue text-[9px] font-bold">Estimado</span></span>
        <div class="flex items-baseline gap-1 mt-1">
          <span class="text-2xl font-bold text-charcoal">${p ? Number(p.score_riesgo).toFixed(1) : "—"}</span>
          <span class="text-xs text-subtle font-medium">/ 100</span>
        </div>
        <div class="w-full bg-[#E4E7EC] h-1.5 rounded-full overflow-hidden mt-2"><div class="h-full rounded-full ${nivel.fondo}" style="width:${p ? Math.min(p.score_riesgo, 100) : 0}%"></div></div>
        <span class="text-[10px] text-subtle mt-2" id="detailTendencia">${p ? "" : (sinModelo ? "Sin modelo activo" : "Sin predicción para este periodo")}</span>
      </div>
      <div class="bg-[#FAFBFB] p-3 rounded-lg border border-dashed border-inst-blue/60 flex flex-col justify-between">
        <span class="text-[11px] font-semibold text-subtle uppercase flex items-center gap-1">Posición en ranking <span class="px-1 rounded bg-inst-blue-light text-inst-blue text-[9px] font-bold">Estimado</span></span>
        <div class="flex items-baseline gap-1 mt-1">
          <span class="text-2xl font-bold text-inst-blue">${p ? `#${Number(p.posicion_ranking)}` : "—"}</span>
          <span class="text-xs text-subtle font-medium">${p ? `de ${estado.pred.total} colonias` : ""}</span>
        </div>
        <span class="text-[10px] text-subtle mt-2">${p ? (p.en_top_k ? "Dentro del Top-K de revisión" : "Fuera del Top-K") : "—"}</span>
      </div>
      <div class="bg-[#FAFBFB] p-3 rounded-lg border border-card-border col-span-2" id="detailRobos"></div>
    </div>
    <button class="btn-resumen-periodo -mt-2 inline-flex items-center justify-center gap-1.5 px-3 py-2 rounded-lg border border-inst-blue text-inst-blue text-xs font-semibold hover:bg-inst-blue-light transition-colors" type="button"><span class="material-symbols-outlined text-base">arrow_back</span>Resumen del periodo</button>
    <div class="p-3 bg-amber-50/70 border border-amber-200/80 rounded-lg flex items-start gap-2.5">
      <span class="material-symbols-outlined text-amber-700 text-base shrink-0 mt-0.5">warning</span>
      <p class="text-xs text-amber-900 leading-relaxed font-medium">El índice es una estimación del modelo: prioridad relativa basada en robos reportados. No garantiza la ocurrencia de un delito y hay subregistro.</p>
    </div>
    <div class="bg-white p-3.5 rounded-lg border border-card-border" id="detailSerie"></div>
    <div class="bg-white p-3.5 rounded-lg border border-card-border" id="detailTipos"></div>
    <div class="bg-white p-3.5 rounded-lg border border-dashed border-inst-blue/60 hidden" id="detailVariables"></div>
    <div class="p-3 bg-[#FAFBFB] rounded-lg border border-card-border text-[11px] text-subtle leading-relaxed flex flex-col gap-1.5">
      <div class="flex items-center gap-1 font-semibold text-charcoal"><span class="material-symbols-outlined text-sm text-inst-blue">menu_book</span>Metodología y advertencia de uso responsable</div>
      <p>Presenta un índice relativo por colonia a partir de robos reportados. No representa ubicaciones exactas ni domicilios, y puede estar afectado por subregistro o información incompleta. Úselo como apoyo a la decisión, con revisión humana.</p>
    </div>`;
  cargarConteos(c.id_colonia);
  cargarSerie(c.id_colonia);
  if (p) cargarRiesgoDetallado(c.id_colonia);
}

/** Tendencia y variables influyentes de la colonia (/riesgo/colonias/{id}): lo estimado que no trae el ranking. */
async function cargarRiesgoDetallado(idColonia) {
  try {
    const r = await Api.riesgoColonia(idColonia, estado.granularidad, estado.fecha);
    if (estado.seleccion !== idColonia) return;
    const tendencia = $("detailTendencia");
    if (tendencia && r.cambio_indice != null) {
      const icono = { SUBE: "trending_up", BAJA: "trending_down", IGUAL: "trending_flat" }[r.tendencia] ?? "trending_flat";
      const texto = { SUBE: "sube", BAJA: "baja", IGUAL: "igual" }[r.tendencia] ?? "";
      const signo = r.cambio_indice > 0 ? "+" : "";
      tendencia.innerHTML = `<span class="material-symbols-outlined text-sm align-middle">${icono}</span> ${esc(texto)} (${esc(signo + r.cambio_indice)} puntos contra la predicción anterior)`;
    }
    const vars = (r.variables_influyentes ?? []).map((v) => {
      const pct = Math.round(Number(v.peso) * 100);
      return `<div class="flex flex-col gap-1">
        <div class="flex items-center justify-between text-[11px]">
          <span class="text-charcoal font-medium flex items-center gap-1.5"><span class="w-1.5 h-1.5 rounded-full bg-inst-blue"></span>${esc(NOMBRE_VARIABLE[v.variable] ?? v.variable)}</span>
          <span class="font-bold text-inst-blue">${pct}%</span>
        </div>
        <div class="w-full bg-[#EEF0F2] h-1.5 rounded-full overflow-hidden"><div class="bg-inst-blue/70 h-full rounded-full" style="width:${Math.min(pct, 100)}%"></div></div>
      </div>`;
    }).join("");
    const cont = $("detailVariables");
    if (cont && vars) {
      cont.classList.remove("hidden");
      cont.innerHTML = `<div class="flex items-center justify-between mb-1"><h4 class="text-xs font-bold text-charcoal">Variables con mayor peso <span class="px-1 rounded bg-inst-blue-light text-inst-blue text-[9px] font-bold">Estimado</span></h4><span class="text-[10px] text-subtle font-medium">Peso relativo</span></div>
        <div class="flex flex-col gap-2.5 mt-2">${vars}</div>`;
    }
  } catch { /* sin detalle extra: el ranking ya mostró el índice y la posición */ }
}

/** Histórico real: robos reportados por periodo en la ventana que termina en la fecha elegida (o en el corte de los datos). */
async function cargarSerie(idColonia) {
  const cont = $("detailSerie");
  const { puntos, unidad } = SERIE[estado.granularidad];
  const corte = modeloVista()?.fecha_corte_datos;
  const hasta = estado.fecha && corte && estado.fecha > corte ? corte : (estado.fecha ?? hoyISO());
  const desde = sumarDias(hasta, -(puntos * (estado.granularidad === "semana" ? 7 : 1) - 1));
  cont.innerHTML = '<div class="h-16 rounded bg-[#EEF0F2] animate-pulse"></div>';
  try {
    const r = await Api.incidenciaSeries({ id_colonia: idColonia, granularidad: estado.granularidad, desde, hasta });
    if (estado.seleccion !== idColonia) return;
    const max = Math.max(...r.serie.map((x) => x.conteo), 1);
    const barras = r.serie.map((x) => `<div class="flex-1 flex flex-col justify-end h-full" title="${esc(x.periodo)}: ${Number(x.conteo)}">
      <div class="bg-inst-blue/80 rounded-t-sm min-h-[2px]" style="height:${(x.conteo / max) * 100}%"></div></div>`).join("");
    const total = r.serie.reduce((a, x) => a + x.conteo, 0);
    cont.innerHTML = `<div class="flex items-center justify-between mb-2"><h4 class="text-xs font-bold text-charcoal">Histórico de robos reportados <span class="px-1 rounded bg-[#EEF0F2] text-charcoal text-[9px] font-bold">Histórico</span></h4>
        <span class="text-[10px] text-subtle font-medium">${total} en ${puntos} ${unidad}</span></div>
      <div class="flex items-end gap-0.5 h-16">${barras}</div>
      <div class="flex justify-between text-[10px] text-subtle mt-1"><span>${esc(fmtFecha(r.desde))}</span><span>${esc(fmtFecha(r.hasta))}</span></div>`;
  } catch (e) {
    if (estado.seleccion !== idColonia) return;
    cont.innerHTML = `<p class="text-[11px] text-red-700">No se pudo cargar el histórico: ${esc(e.message)}</p>`;
  }
}

const DIAS_HISTORICO = 30;
const DIA_CORTO = ["Lun", "Mar", "Mié", "Jue", "Vie", "Sáb", "Dom"];

/** Barras horizontales (etiqueta, valor); el ancho es relativo al mayor. */
function barrasHorizontales(items) {
  const max = Math.max(...items.map((i) => i.valor), 1);
  return `<div class="flex flex-col gap-2">${items.map((i) => `
    <div class="flex flex-col gap-1">
      <div class="flex items-center justify-between text-[11px]"><span class="text-charcoal font-medium">${esc(i.etiqueta)}</span><span class="font-bold text-inst-blue">${Number(i.valor)}</span></div>
      <div class="w-full bg-[#EEF0F2] h-1.5 rounded-full overflow-hidden"><div class="bg-inst-blue/70 h-full rounded-full" style="width:${(i.valor / max) * 100}%"></div></div>
    </div>`).join("")}</div>`;
}

/** Fin de la ventana histórica: el corte de datos del modelo activo (datos hasta qué fecha); sin modelo, el API usa el último dato. */
const corteDatos = () => (modeloVista() ?? Object.values(estado.modelos)[0])?.fecha_corte_datos ?? undefined;

const rangoTexto = (r) => `${fmtFecha(r.desde)} al ${fmtFecha(r.hasta)}`;

/** Detalle de la colonia: robos de los últimos 30 días con datos (total, cambio, posición) y composición por tipo. */
async function cargarConteos(idColonia) {
  const robos = $("detailRobos");
  const tipos = $("detailTipos");
  const cargando = '<div class="h-10 rounded bg-[#EEF0F2] animate-pulse"></div>';
  robos.innerHTML = cargando;
  tipos.innerHTML = cargando;
  try {
    const r = await Api.incidenciaResumen({ id_colonia: idColonia, dias: DIAS_HISTORICO, hasta: corteDatos() });
    if (estado.seleccion !== idColonia) return; // el usuario ya eligió otra colonia
    const dif = r.anterior == null ? null : r.total - r.anterior;
    const cambio = dif == null ? "" : `<span class="text-[11px] text-subtle flex items-center gap-0.5"><span class="material-symbols-outlined" style="font-size:14px">${dif > 0 ? "arrow_upward" : dif < 0 ? "arrow_downward" : "trending_flat"}</span>${dif > 0 ? "+" : ""}${dif} contra los ${r.dias} días anteriores</span>`;
    robos.innerHTML = `<span class="text-[11px] font-semibold text-subtle uppercase flex items-center gap-1">Últimos ${Number(r.dias)} días <span class="px-1 rounded bg-[#EEF0F2] text-charcoal text-[9px] font-bold normal-case">Histórico</span></span>
      <div class="mt-1 flex items-baseline gap-2 flex-wrap"><span class="text-xl font-bold text-charcoal">${Number(r.total)}</span><span class="text-xs text-subtle">robos reportados · ${esc(rangoTexto(r))}</span></div>
      <div class="mt-1 flex flex-col gap-0.5">${cambio}${r.posicion != null ? `<span class="text-[11px] text-subtle">#${Number(r.posicion)} de ${Number(r.total_colonias)} colonias por robos reportados</span>` : ""}</div>`;
    tipos.innerHTML = r.total === 0
      ? `<h4 class="text-xs font-bold text-charcoal mb-1">Composición por tipo de robo</h4><p class="text-[11px] text-subtle">No hay robos reportados en los últimos ${Number(r.dias)} días.</p>`
      : `<h4 class="text-xs font-bold text-charcoal mb-2">Composición por tipo de robo · últimos ${Number(r.dias)} días</h4>${barrasHorizontales(r.por_tipo.map((t) => ({ etiqueta: t.nombre, valor: t.conteo })))}`;
  } catch (e) {
    if (estado.seleccion !== idColonia) return;
    robos.innerHTML = `<p class="text-[11px] text-red-700">No se pudieron cargar los robos recientes: ${esc(e.message)}</p>
      <button class="btn-reintentar-conteo mt-1 px-2.5 py-1 rounded-lg bg-inst-blue text-white text-[11px] font-semibold" type="button">Reintentar</button>`;
    tipos.innerHTML = "";
  }
}

/** Histórico de la ciudad (últimos 30 días con datos) para el resumen del periodo. */
async function cargarHistorico() {
  estado.historico = null;
  estado.errorHistorico = null;
  try {
    estado.historico = await Api.incidenciaResumen({ dias: DIAS_HISTORICO, hasta: corteDatos() });
  } catch (e) {
    estado.errorHistorico = e.message;
  }
  if (estado.seleccion == null) renderResumen();
}

/* ---------- Render y eventos ---------- */
function renderTodo() {
  renderLista();
  renderMapa();
  renderDetalle();
}

/** Panel derecho sin colonia: «Resumen del periodo» con la predicción (estimado) y, abajo, el histórico de los últimos 30 días. */
function renderResumen() {
  const cont = $("detailCuerpo");
  const r = estado.resumen;
  const tarjeta = (titulo, valor, extra = "") => `<div class="bg-white border border-dashed border-card-border rounded-lg px-3 py-2 flex flex-col gap-0.5">
      <span class="text-[10px] uppercase font-semibold text-subtle">${esc(titulo)}</span><span class="text-lg font-bold text-charcoal leading-tight">${valor}</span>${extra}</div>`;
  let prediccion;
  if (!r) {
    prediccion = bloqueEstado("event_busy", modeloVista() ? "No hay predicciones para este periodo." : "No hay un modelo activo: solo se muestra el histórico.");
  } else {
    const c = r.cambio_promedio;
    const cambio = c == null
      ? '<span class="text-[11px] text-subtle">Sin periodo anterior</span>'
      : `<span class="text-[11px] text-subtle flex items-center gap-0.5"><span class="material-symbols-outlined" style="font-size:14px">${c > 0 ? "arrow_upward" : c < 0 ? "arrow_downward" : "trending_flat"}</span>${c > 0 ? "+" : ""}${Number(c).toFixed(1)} contra el periodo anterior</span>`;
    const niveles = ["MUY_ALTO", "ALTO", "MODERADO", "BAJO"].map((k) => {
      const n = nivelInfo(k);
      return tarjeta(n.etiqueta, `<span class="inline-block w-2.5 h-2.5 rounded-full mr-1.5 align-middle" style="background:${n.color}"></span>${Number(r.por_nivel[k] ?? 0)}`, `<span class="text-[11px] text-subtle">${esc(n.rango)}</span>`);
    }).join("");
    prediccion = `<div class="grid grid-cols-2 gap-2">${tarjeta("Colonias evaluadas", Number(r.total))}${tarjeta("Índice promedio", Number(r.promedio).toFixed(1), cambio)}${niveles}</div>
      <p class="text-[10px] text-subtle">${esc(textoPeriodo())} · modelo ${esc(r.modelo)} ${esc(r.version)}</p>`;
  }

  const h = estado.historico;
  let historico;
  if (estado.errorHistorico) {
    historico = `<p class="text-[11px] text-red-700">No se pudo cargar el histórico: ${esc(estado.errorHistorico)}</p>
      <button class="btn-reintentar-historico px-2.5 py-1 rounded-lg bg-inst-blue text-white text-[11px] font-semibold self-start" type="button">Reintentar</button>`;
  } else if (!h) {
    historico = '<div class="h-24 rounded bg-[#EEF0F2] animate-pulse"></div>';
  } else {
    const maxDia = Math.max(...h.por_dia_semana.map((d) => d.conteo), 1);
    const dias = h.por_dia_semana.map((d, i) => `<div class="flex-1 flex flex-col items-center justify-end gap-1 h-full" title="${DIA_CORTO[i]}: ${Number(d.conteo)}">
        <span class="text-[10px] font-bold text-charcoal">${Number(d.conteo)}</span>
        <div class="w-full bg-inst-blue/80 rounded-t-sm min-h-[2px]" style="height:${(d.conteo / maxDia) * 70}%"></div>
        <span class="text-[10px] text-subtle">${DIA_CORTO[i]}</span></div>`).join("");
    const topCol = h.top_colonias.map((t, i) => `<button class="fila-top w-full flex items-center gap-2 px-2.5 py-1.5 rounded-lg border border-card-border bg-white text-xs hover:border-inst-blue transition-colors text-left" data-id="${Number(t.id_colonia)}" type="button">
        <span class="font-bold text-subtle w-6">#${i + 1}</span><span class="font-semibold text-charcoal flex-1 truncate">${esc(t.colonia)}</span><span class="font-bold text-inst-blue">${Number(t.conteo)}</span></button>`).join("");
    historico = `<div><span class="text-2xl font-bold text-charcoal">${Number(h.total)}</span> <span class="text-xs text-subtle">robos reportados · ${esc(rangoTexto(h))}</span></div>
      <div><h4 class="text-xs font-bold text-charcoal mb-2">Robos por tipo</h4>${barrasHorizontales(h.por_tipo.map((t) => ({ etiqueta: t.nombre, valor: t.conteo })))}</div>
      <div><h4 class="text-xs font-bold text-charcoal mb-2">Robos por día de la semana</h4><div class="flex items-end gap-1 h-24">${dias}</div></div>
      <div class="flex flex-col gap-1.5"><h4 class="text-xs font-bold text-charcoal">Top 5 colonias con más robos reportados</h4>${topCol || '<p class="text-[11px] text-subtle">Sin datos.</p>'}</div>`;
  }
  const insignia = (texto, estimado) => `<span class="px-1.5 py-0.5 rounded text-[9px] font-bold normal-case ${estimado ? "border border-dashed border-charcoal text-charcoal" : "bg-[#EEF0F2] text-charcoal"}">${texto}</span>`;
  cont.innerHTML = `<section aria-label="Predicción del periodo" class="flex flex-col gap-3">
      <h4 class="text-sm font-bold text-charcoal flex items-center gap-2">Predicción ${insignia("Estimado", true)}</h4>${prediccion}</section>
    <section aria-label="Histórico del último mes" class="flex flex-col gap-3 pt-3 border-t border-card-border">
      <h4 class="text-sm font-bold text-charcoal flex items-center gap-2">Histórico · últimos ${DIAS_HISTORICO} días ${insignia("Histórico", false)}</h4>${historico}</section>`;
}

/** Con `id` muestra el detalle de esa colonia; sin él, el resumen del periodo. El hash `#colonia=ID` permite volver con el botón Atrás. */
function aplicarVista(vista, id = null, historial = true) {
  estado.seleccion = vista === "colonia" ? id : null;
  if (historial) history.pushState(null, "", vista === "colonia" ? `#colonia=${Number(id)}` : location.pathname + location.search);
  renderTodo();
  const c = estado.colonias.find((x) => x.id_colonia === id);
  if (vista === "colonia" && c?.latitud != null) mapa.setView([c.latitud, c.longitud], 14);
  else verTodoLeon();
}

function seleccionar(id) {
  aplicarVista("colonia", id);
}

function leerHash() {
  const id = Number(/^#colonia=(\d+)$/.exec(location.hash)?.[1]);
  if (id && estado.colonias.some((c) => c.id_colonia === id)) aplicarVista("colonia", id, false);
  else if (estado.seleccion != null) aplicarVista("general", null, false);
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

function iniciar() {
  iniciarMapa();
  renderLeyenda();
  renderDetalle();

  document.querySelectorAll(".period-btn").forEach((b) => b.addEventListener("click", () => {
    if (b.disabled || b.dataset.period === estado.granularidad) return;
    estado.granularidad = b.dataset.period;
    estado.fecha = modeloVista()?.predicciones.hasta ?? null; // al cambiar de granularidad se vuelve a la fecha más reciente
    actualizarControles();
    cargarPredicciones();
  }));
  Calendario.iniciar({ boton: $("btnCalendarioPeriodo"), popover: $("popoverPeriodo"), texto: $("textoPeriodoCal"), alElegir: (fecha) => {
    estado.fecha = fecha;
    actualizarControles(); // el texto del botón sigue a la fecha elegida
    cargarPredicciones();
  } });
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
    const fila = e.target.closest(".fila-top");
    if (fila) seleccionar(Number(fila.dataset.id));
    else if (e.target.closest(".btn-resumen-periodo")) aplicarVista("general");
    else if (e.target.closest(".btn-reintentar-conteo")) cargarConteos(estado.seleccion);
    else if (e.target.closest(".btn-reintentar-historico")) { estado.errorHistorico = null; estado.historico = null; renderResumen(); cargarHistorico(); }
  });
  window.addEventListener("popstate", leerHash);
  $("btnVistaMapa").addEventListener("click", () => { estado.vistaMapa = estado.vistaMapa === "zonas" ? "puntos" : "zonas"; renderMapa(); });
  $("btnZoomIn").addEventListener("click", () => mapa.zoomIn());
  $("btnZoomOut").addEventListener("click", () => mapa.zoomOut());
  $("btnResetCompass").addEventListener("click", verTodoLeon);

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
  document.addEventListener("keydown", (e) => {
    if (e.key !== "Escape") return;
    if (!modal.classList.contains("hidden")) abrir(false);
    else if (estado.seleccion != null && !e.defaultPrevented && !e.target.closest?.("#popoverPeriodo")) aplicarVista("general"); // Esc: vuelve al resumen del periodo
  });

  iniciarRedimension();
  cargarBase().then(leerHash);
}

iniciar();
