// Utilidades compartidas. Scripts clásicos: todo queda en el ámbito global.

/** Escapa texto antes de insertarlo en HTML. Todo texto que viene de la API pasa por aquí. */
function esc(valor) {
  return String(valor ?? "").replace(/[&<>"'`]/g, (c) => (
    { "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;", "`": "&#96;" }[c]
  ));
}

/** Niveles del plan: Bajo <30, Moderado 30–55, Alto 56–70, Muy alto >70. Se usa el nivel que devuelve la API. */
const NIVELES = {
  BAJO: { etiqueta: "Bajo", color: "#7DB7E8", fondo: "bg-risk-low", texto: "text-charcoal", rango: "Índice < 30" },
  MODERADO: { etiqueta: "Moderado", color: "#E9C46A", fondo: "bg-risk-mod", texto: "text-charcoal", rango: "Índice 30 - 55" },
  ALTO: { etiqueta: "Alto", color: "#F4A261", fondo: "bg-risk-high", texto: "text-charcoal", rango: "Índice 56 - 70" },
  MUY_ALTO: { etiqueta: "Muy alto", color: "#C73A3A", fondo: "bg-risk-vhigh", texto: "text-white", rango: "Índice > 70" },
};
const NIVEL_SIN_DATO = { etiqueta: "Sin dato", color: "#C9CED6", fondo: "bg-risk-insuf", texto: "text-charcoal", rango: "Sin predicción" };

function nivelInfo(clave) {
  return NIVELES[clave] ?? NIVEL_SIN_DATO;
}

const MESES_CORTOS = ["ene", "feb", "mar", "abr", "may", "jun", "jul", "ago", "sep", "oct", "nov", "dic"];

/** '2026-11-02' → '2 nov 2026' (solo fecha, sin hora, sin desfase de zona horaria). */
function fmtFecha(iso) {
  if (!iso) return "—";
  const [a, m, d] = String(iso).slice(0, 10).split("-").map(Number);
  return `${d} ${MESES_CORTOS[m - 1]} ${a}`;
}

/** '2026-11-02T17:30:28Z' → '2 nov 2026, 11:30' (hora local del navegador). */
function fmtFechaHora(iso) {
  if (!iso) return "—";
  const f = new Date(iso);
  const hh = String(f.getHours()).padStart(2, "0");
  const mm = String(f.getMinutes()).padStart(2, "0");
  return `${f.getDate()} ${MESES_CORTOS[f.getMonth()]} ${f.getFullYear()}, ${hh}:${mm}`;
}

/** Fecha local de hoy como 'YYYY-MM-DD'. */
function hoyISO() {
  const f = new Date();
  return `${f.getFullYear()}-${String(f.getMonth() + 1).padStart(2, "0")}-${String(f.getDate()).padStart(2, "0")}`;
}

/** Suma días a una fecha 'YYYY-MM-DD'. */
function sumarDias(iso, dias) {
  const [a, m, d] = iso.split("-").map(Number);
  const f = new Date(a, m - 1, d + dias);
  return `${f.getFullYear()}-${String(f.getMonth() + 1).padStart(2, "0")}-${String(f.getDate()).padStart(2, "0")}`;
}

/** Insignia de entrenamiento (SC-009): qué día se entrenó el modelo, hasta qué fecha llegan sus datos y si los datos cambiaron después. `m` es un modelo de /modelos/activo. */
function insigniaModelo(m) {
  const neutra = m.datos_modificados_desde_entrenamiento === undefined; // p. ej. una versión de /modelos: se sabe cuándo se entrenó, no si los datos cambiaron
  const viejo = Boolean(m.datos_modificados_desde_entrenamiento);
  const clases = neutra ? "bg-slate-50 border-slate-300 text-slate-700" : viejo ? "bg-amber-50 border-amber-300 text-amber-900" : "bg-emerald-50 border-emerald-300 text-emerald-900";
  const titulo = neutra ? "Fecha de entrenamiento y datos usados." : viejo
    ? "Hubo altas, cambios, eliminaciones, restauraciones o cargas de datos después de entrenarlo. El reentrenamiento lo decide el responsable de datos."
    : "No hubo cambios en los datos después del entrenamiento.";
  const estado = neutra ? "" : `${viejo ? "Posiblemente desactualizado" : "Vigente"} · `;
  return `<span class="insignia-entrenamiento inline-flex items-center gap-1 px-2 py-0.5 rounded-full border text-[11px] font-semibold ${clases}" data-estado="${neutra ? "sin-dato" : viejo ? "desactualizado" : "vigente"}" title="${esc(titulo)}">`
    + `<span class="material-symbols-outlined" style="font-size:14px">${neutra ? "model_training" : viejo ? "update" : "check_circle"}</span>`
    + `${estado}entrenado ${esc(fmtFecha(m.entrenado_en))} · datos hasta ${esc(fmtFecha(m.fecha_corte_datos))}</span>`;
}

const FORMA_ACCION = { CON_VIOLENCIA: "Con violencia", SIN_VIOLENCIA: "Sin violencia" };
const ORIGEN = { FISCALIA: "Fiscalía", CSV: "CSV", ENCUESTA: "Encuesta" };
const ESTADO_COLONIA = { VALIDADA: "Validada", AMBIGUA: "Ambigua", SIN_COLONIA: "Sin colonia" };
