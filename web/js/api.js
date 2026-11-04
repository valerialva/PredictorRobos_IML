// Cliente de la API. Mismo origen: nginx quita /api, el navegador ve /api/v1/...
const API_BASE = "/api/v1";
const TIMEOUT_MS = 15000;

/** Error de la API; `mensaje` ya viene en español (detail de la API o texto genérico). */
class ApiError extends Error {
  constructor(status, mensaje) {
    super(mensaje);
    this.status = status;
  }
}

async function api(ruta, { method = "GET", params, body } = {}) {
  const url = new URL(API_BASE + ruta, window.location.origin);
  for (const [k, v] of Object.entries(params ?? {})) {
    if (v !== undefined && v !== null && v !== "") url.searchParams.set(k, v);
  }
  const publica = ruta === "/auth/login";
  const token = publica ? null : Auth.token();
  if (!publica && !token) { // sin sesión no se llama a la API: se manda al login
    Auth.irALogin();
    throw new ApiError(401, "Inicie sesión para continuar.");
  }
  let resp;
  try {
    resp = await fetch(url, {
      method,
      headers: { ...(body ? { "Content-Type": "application/json" } : {}), ...(token ? { Authorization: `Bearer ${token}` } : {}) },
      body: body ? JSON.stringify(body) : undefined,
      signal: AbortSignal.timeout(TIMEOUT_MS),
    });
  } catch (e) {
    throw new ApiError(0, e.name === "TimeoutError"
      ? "El servidor tardó demasiado en responder. Intente de nuevo en un momento."
      : "No se pudo conectar con el servidor. Revise su conexión e intente de nuevo.");
  }
  if (resp.status === 204) return null;
  let datos = null;
  try {
    datos = await resp.json();
  } catch { /* respuesta sin JSON */ }
  if (resp.status === 401 && !publica) Auth.irALogin("expirada"); // token vencido o inválido
  if (!resp.ok) {
    // La API antepone el campo ("fecha_hecho: no puede..."); al usuario solo le sirve el mensaje.
    const detalle = datos && typeof datos.detail === "string" ? datos.detail.replace(/^[a-z_]+:\s+(\S)/, (_, c) => c.toUpperCase()) : null;
    throw new ApiError(
      resp.status,
      detalle ?? (resp.status >= 500 ? "Error del servidor. Intente de nuevo en un momento." : "No se pudo completar la operación."),
    );
  }
  return datos;
}

const Api = {
  login: (correo, password) => api("/auth/login", { method: "POST", body: { correo, password } }),
  logout: () => api("/auth/logout", { method: "POST" }),
  /** Todas las colonias activas (la API pagina a 100 como máximo). */
  async colonias() {
    const items = [];
    for (let page = 1; ; page++) {
      const r = await api("/colonias", { params: { activa: true, page, page_size: 100 } });
      items.push(...r.items);
      if (items.length >= r.total || r.items.length === 0) return items;
    }
  },
  tiposRobo: () => api("/tipos-robo"),
  // Riesgo del modelo activo (SC-005). granularidad: "dia" o "semana"; en semana, la fecha es el lunes.
  modelosActivos: () => api("/modelos/activo"),
  riesgoRanking: (granularidad, fechaObjetivo, topK) => api("/riesgo/ranking", { params: { granularidad, fecha_objetivo: fechaObjetivo, top_k: topK } }),
  /** Juegos de versiones de modelo con sus métricas (ANALISTA y ADMIN_DATOS). */
  modelos: () => api("/modelos"),
  riesgoResumen: (granularidad, fechaObjetivo) => api("/riesgo/resumen", { params: { granularidad, fecha_objetivo: fechaObjetivo } }),
  riesgoMapa: (granularidad, fechaObjetivo) => api("/riesgo/mapa", { params: { granularidad, fecha_objetivo: fechaObjetivo } }),
  riesgoColonia: (id, granularidad, fechaObjetivo) => api(`/riesgo/colonias/${id}`, { params: { granularidad, fecha_objetivo: fechaObjetivo } }),
  /** Conteo histórico de accidentes vigentes por periodo (datos reales agregados, nunca registros). */
  incidenciaSeries: (filtros) => api("/incidencia/series", { params: filtros }),
  incidenciaResumen: (filtros = {}) => api("/incidencia/resumen", { params: filtros }),

  accidentes: (filtros) => api("/accidentes", { params: filtros }),
  accidente: (id, incluirEliminados = false) => api(`/accidentes/${id}`, { params: { incluir_eliminados: incluirEliminados || undefined } }),
  crearAccidente: (datos) => api("/accidentes", { method: "POST", body: datos }),
  modificarAccidente: (id, cambios) => api(`/accidentes/${id}`, { method: "PATCH", body: cambios }),
  eliminarAccidente: (id, motivo) => api(`/accidentes/${id}`, { method: "DELETE", params: { motivo } }),
  restaurarAccidente: (id) => api(`/accidentes/${id}/restaurar`, { method: "POST" }),
  historial: (id) => api(`/accidentes/${id}/historial`),
};
