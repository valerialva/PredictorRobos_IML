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

const FORMA_ACCION = { CON_VIOLENCIA: "Con violencia", SIN_VIOLENCIA: "Sin violencia" };
const ORIGEN = { FISCALIA: "Fiscalía", CSV: "CSV", ENCUESTA: "Encuesta" };
const ESTADO_COLONIA = { VALIDADA: "Validada", AMBIGUA: "Ambigua", SIN_COLONIA: "Sin colonia" };
