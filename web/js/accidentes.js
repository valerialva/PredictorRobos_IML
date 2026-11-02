// Listado de accidentes: consulta, detalle, alta por encuesta, modificación, baja lógica, restauración e historial.
// Requiere util.js y api.js. Todo texto que viene de la API se escapa con esc() antes de entrar al HTML.

const $ = (id) => document.getElementById(id);

const est = {
  colonias: [],
  tipos: [],
  items: [],
  total: 0,
  page: 1,
  pageSize: 20,
  filtros: {},
  editando: null, // accidente en edición (null = alta)
  eliminando: null,
  carga: 0, // descarta respuestas viejas
};

/* ---------- Avisos y modales ---------- */
function toast(mensaje, tipo = "success") {
  const el = document.createElement("div");
  const color = tipo === "error" ? "bg-error text-white" : "bg-primary text-white";
  el.className = `flex items-center gap-space-sm px-space-lg py-3 rounded-xl shadow-lg font-title-sm text-title-sm transition-all opacity-0 translate-y-2 ${color}`;
  const icono = document.createElement("span");
  icono.className = "material-symbols-outlined text-xl";
  icono.textContent = tipo === "error" ? "error" : "check_circle";
  const texto = document.createElement("span");
  texto.textContent = mensaje;
  el.append(icono, texto);
  $("toast-container").appendChild(el);
  requestAnimationFrame(() => el.classList.remove("opacity-0", "translate-y-2"));
  setTimeout(() => { el.classList.add("opacity-0"); setTimeout(() => el.remove(), 300); }, 4000);
}

const abrir = (id) => $(id).classList.remove("hidden");
const cerrar = (id) => $(id).classList.add("hidden");

/* ---------- Catálogos ---------- */
const opciones = (lista, valor, texto, vacio) =>
  (vacio ? `<option value="">${esc(vacio)}</option>` : "") +
  lista.map((x) => `<option value="${Number(x[valor])}">${esc(x[texto])}</option>`).join("");

async function cargarCatalogos() {
  [est.colonias, est.tipos] = await Promise.all([Api.colonias(), Api.tiposRobo()]);
  $("fColonia").innerHTML = opciones(est.colonias, "id_colonia", "nombre_oficial", "Todas");
  $("fTipo").innerHTML = opciones(est.tipos, "id_tipo_robo", "nombre", "Todos");
  $("aColonia").innerHTML = opciones(est.colonias, "id_colonia", "nombre_oficial", "Seleccione una colonia…");
  $("aTipo").innerHTML = opciones(est.tipos, "id_tipo_robo", "nombre", "Seleccione un tipo de robo…");
}

const nombreColonia = (id) => est.colonias.find((c) => c.id_colonia === id)?.nombre_oficial ?? `Colonia ${id}`;
const nombreTipo = (id) => est.tipos.find((t) => t.id_tipo_robo === id)?.nombre ?? `Tipo ${id}`;

/* ---------- Listado ---------- */
const FILAS_VACIAS = (icono, texto, reintento = false) => `<tr><td colspan="8" class="text-center py-12 text-on-surface-variant">
  <span class="material-symbols-outlined text-4xl block mb-2 opacity-40">${icono}</span>${esc(texto)}
  ${reintento ? '<div><button class="btn-reintentar mt-3 px-space-lg py-2 rounded-lg bg-primary text-white font-title-sm text-title-sm cursor-pointer" type="button">Reintentar</button></div>' : ""}
</td></tr>`;

function leerFiltros() {
  const v = (id) => $(id).value || undefined;
  return {
    desde: v("fDesde"), hasta: v("fHasta"), id_colonia: v("fColonia"), id_tipo_robo: v("fTipo"),
    origen: v("fOrigen"), estado_colonia: v("fEstadoColonia"), requiere_verificacion: v("fVerificacion"), orden: $("fOrden").value,
    solo_eliminados: $("fEliminados").checked ? true : undefined,
  };
}

async function cargarLista() {
  const token = ++est.carga;
  $("tablaCuerpo").innerHTML = Array.from({ length: 4 }, () =>
    '<tr><td colspan="8" class="px-space-lg py-2"><div class="h-8 rounded bg-surface-container animate-pulse"></div></td></tr>').join("");
  try {
    const r = await Api.accidentes({ ...est.filtros, page: est.page, page_size: est.pageSize });
    if (token !== est.carga) return;
    if (r.items.length === 0 && r.total > 0 && est.page > 1) { // la última página quedó vacía (p. ej. tras eliminar)
      est.page = Math.max(1, Math.ceil(r.total / est.pageSize));
      return cargarLista();
    }
    est.items = r.items;
    est.total = r.total;
    renderTabla();
  } catch (e) {
    if (token !== est.carga) return;
    est.items = [];
    $("tablaCuerpo").innerHTML = FILAS_VACIAS("error", e.message, true);
    $("badgeTotal").textContent = "— resultados";
    $("pieConteo").textContent = "";
    $("btnAnterior").disabled = $("btnSiguiente").disabled = true;
  }
}

const chip = (texto, clases) => `<span class="px-space-sm py-0.5 rounded-full text-label-sm font-label-sm ${clases}">${esc(texto)}</span>`;

function btnAccion(accion, id, icono, titulo, clases = "text-on-surface-variant hover:text-primary hover:bg-surface-container") {
  return `<button type="button" class="accion p-1.5 rounded-lg transition-colors cursor-pointer ${clases}" data-accion="${accion}" data-id="${Number(id)}" title="${esc(titulo)}" aria-label="${esc(titulo)}"><span class="material-symbols-outlined text-lg">${icono}</span></button>`;
}

function renderTabla() {
  $("badgeTotal").textContent = `${est.total} ${est.total === 1 ? "resultado" : "resultados"}`;
  if (est.items.length === 0) {
    $("tablaCuerpo").innerHTML = FILAS_VACIAS("find_in_page", "No hay accidentes que coincidan con los filtros.");
  } else {
    $("tablaCuerpo").innerHTML = est.items.map((a) => {
      // El rol solo decide qué botones se muestran; la API vuelve a validar cada operación.
      const historial = Auth.puede("historial") ? btnAccion("historial", a.id_robo, "history", "Ver historial") : "";
      const acciones = a.eliminado
        ? btnAccion("detalle", a.id_robo, "visibility", "Ver detalle") + historial +
          (Auth.puede("restaurar") ? btnAccion("restaurar", a.id_robo, "restore_from_trash", "Restaurar registro") : "")
        : btnAccion("detalle", a.id_robo, "visibility", "Ver detalle") +
          (Auth.puede("modificar") ? btnAccion("editar", a.id_robo, "edit", "Modificar") : "") + historial +
          (Auth.puede("eliminar") ? btnAccion("eliminar", a.id_robo, "delete", "Eliminar", "text-on-surface-variant hover:text-error hover:bg-error-container/30") : "");
      const estadoCol = a.estado_colonia === "VALIDADA" ? "" : ` ${chip(ESTADO_COLONIA[a.estado_colonia] ?? a.estado_colonia, "bg-error-container text-error")}`;
      const verificar = a.requiere_verificacion ? ` ${chip("Requiere verificación", "bg-amber-100 text-amber-900")}` : "";
      return `<tr class="border-t border-surface-container ${a.eliminado ? "opacity-60 bg-surface-container-low/60" : ""}">
        <td class="py-3 px-space-lg font-data-mono text-data-mono">#${Number(a.id_robo)}</td>
        <td class="py-3 px-space-md whitespace-nowrap">${esc(fmtFecha(a.fecha_hecho))}${verificar}</td>
        <td class="py-3 px-space-md">${esc(a.tipo_robo)}</td>
        <td class="py-3 px-space-md">${a.colonia ? esc(a.colonia) : '<span class="italic text-on-surface-variant">Sin colonia asignada</span>'}${estadoCol}</td>
        <td class="py-3 px-space-md">${esc(FORMA_ACCION[a.forma_accion] ?? "—")}</td>
        <td class="py-3 px-space-md">${chip(ORIGEN[a.origen] ?? a.origen, "bg-surface-container text-on-surface-variant")}</td>
        <td class="py-3 px-space-md">${a.eliminado ? chip("Eliminado", "bg-error-container text-error") : chip("Vigente", "bg-secondary-container text-primary")}</td>
        <td class="py-3 px-space-lg text-right whitespace-nowrap">${acciones}</td>
      </tr>`;
    }).join("");
  }
  const paginas = Math.max(1, Math.ceil(est.total / est.pageSize));
  const desde = est.total === 0 ? 0 : (est.page - 1) * est.pageSize + 1;
  const hasta = Math.min(est.page * est.pageSize, est.total);
  $("pieConteo").innerHTML = `Mostrando <span class="font-semibold text-on-surface">${desde}–${hasta}</span> de <span class="font-semibold text-primary">${est.total}</span> registros`;
  $("paginaActual").textContent = `${est.page} / ${paginas}`;
  $("btnAnterior").disabled = est.page <= 1;
  $("btnSiguiente").disabled = est.page >= paginas;
}

/* ---------- Detalle e historial ---------- */
async function verDetalle(id) {
  const fila = est.items.find((a) => a.id_robo === id);
  $("detalleTitulo").textContent = `Accidente #${id}`;
  $("detalleCuerpo").innerHTML = '<div class="h-24 rounded bg-surface-container animate-pulse"></div>';
  abrir("modalDetalle");
  try {
    const a = await Api.accidente(id, fila?.eliminado);
    const campo = (k, v) => `<div class="flex justify-between gap-space-md py-2 border-b border-surface-container"><dt class="text-on-surface-variant">${esc(k)}</dt><dd class="font-semibold text-right">${v}</dd></div>`;
    $("detalleCuerpo").innerHTML = `<dl class="text-body-md">
      ${campo("Fecha del hecho", esc(fmtFecha(a.fecha_hecho)))}
      ${campo("Tipo de robo", esc(a.tipo_robo))}
      ${campo("Colonia", a.colonia ? esc(a.colonia) : "Sin colonia asignada")}
      ${campo("Estado de la colonia", esc(ESTADO_COLONIA[a.estado_colonia] ?? a.estado_colonia))}
      ${campo("Forma de acción", esc(FORMA_ACCION[a.forma_accion] ?? "—"))}
      ${campo("Origen", esc(ORIGEN[a.origen] ?? a.origen))}
      ${campo("Verificación", a.requiere_verificacion ? "Requiere verificación" : "Sin marca")}
      ${campo("Estado", a.eliminado ? "Eliminado (borrado lógico)" : "Vigente")}
      ${campo("Creado", esc(fmtFechaHora(a.creado_en)))}
      ${campo("Última modificación", esc(fmtFechaHora(a.actualizado_en)))}
    </dl>`;
  } catch (e) {
    $("detalleCuerpo").innerHTML = `<p class="text-error">${esc(e.message)}</p>`;
  }
}

/** Convierte un valor del historial (ids, enumeraciones) a texto legible. */
function etiquetaValor(campo, valor) {
  if (valor === null || valor === undefined) return "—";
  if (campo === "id_colonia") return nombreColonia(valor);
  if (campo === "id_tipo_robo") return nombreTipo(valor);
  if (campo === "forma_accion") return FORMA_ACCION[valor] ?? valor;
  if (campo === "estado_colonia") return ESTADO_COLONIA[valor] ?? valor;
  if (campo === "fecha_hecho") return fmtFecha(valor);
  if (campo === "eliminado" || campo === "requiere_verificacion") return valor ? "Sí" : "No";
  return String(valor);
}
const NOMBRE_CAMPO = {
  fecha_hecho: "Fecha del hecho", id_tipo_robo: "Tipo de robo", id_colonia: "Colonia",
  forma_accion: "Forma de acción", estado_colonia: "Estado de la colonia", eliminado: "Eliminado", requiere_verificacion: "Requiere verificación",
};
const ACCION_HISTORIAL = {
  CREAR: ["Alta", "bg-secondary-container text-primary"], MODIFICAR: ["Modificación", "bg-surface-container text-on-surface-variant"],
  ELIMINAR: ["Baja lógica", "bg-error-container text-error"], RESTAURAR: ["Restauración", "bg-secondary-container text-primary"],
};

function cambiosHtml(h) {
  const antes = h.valores_anteriores ?? {};
  const nuevos = h.valores_nuevos ?? {};
  const claves = [...new Set([...Object.keys(antes), ...Object.keys(nuevos)])]
    .filter((k) => h.accion === "CREAR" || JSON.stringify(antes[k]) !== JSON.stringify(nuevos[k]));
  if (claves.length === 0) return "";
  return `<ul class="mt-1 text-label-md font-label-md text-on-surface-variant flex flex-col gap-0.5">${claves.map((k) => h.accion === "CREAR"
    ? `<li>${esc(NOMBRE_CAMPO[k] ?? k)}: <strong>${esc(etiquetaValor(k, nuevos[k]))}</strong></li>`
    : `<li>${esc(NOMBRE_CAMPO[k] ?? k)}: ${esc(etiquetaValor(k, antes[k]))} → <strong>${esc(etiquetaValor(k, nuevos[k]))}</strong></li>`).join("")}</ul>`;
}

async function verHistorial(id) {
  $("historialTitulo").textContent = `Historial del accidente #${id}`;
  $("historialCuerpo").innerHTML = '<div class="h-24 rounded bg-surface-container animate-pulse"></div>';
  abrir("modalHistorial");
  try {
    const lista = await Api.historial(id);
    $("historialCuerpo").innerHTML = lista.length === 0
      ? '<p class="text-on-surface-variant">Este registro no tiene cambios en el historial.</p>'
      : lista.map((h) => {
        const [texto, clases] = ACCION_HISTORIAL[h.accion] ?? [h.accion, "bg-surface-container"];
        return `<div class="p-space-md rounded-lg border border-outline-variant/40">
          <div class="flex items-center justify-between gap-space-sm">${chip(texto, clases)}
            <span class="text-label-md font-label-md text-on-surface-variant">${esc(fmtFechaHora(h.ocurrido_en))} · Usuario #${Number(h.id_usuario)}</span></div>
          ${h.motivo ? `<p class="mt-1 text-body-md"><span class="text-on-surface-variant">Motivo:</span> ${esc(h.motivo)}</p>` : ""}
          ${cambiosHtml(h)}
        </div>`;
      }).join("");
  } catch (e) {
    $("historialCuerpo").innerHTML = `<p class="text-error">${esc(e.message)}</p>`;
  }
}

/* ---------- Alta y modificación ---------- */
function abrirFormulario(accidente) {
  est.editando = accidente;
  $("formError").textContent = "";
  $("formTitulo").textContent = accidente ? `Modificar accidente #${accidente.id_robo}` : "Registrar accidente";
  $("formSubtitulo").textContent = accidente
    ? "Solo se pueden corregir fecha, tipo de robo, colonia, forma de acción y la marca de verificación."
    : "Captura por encuesta. No se registran calle ni datos personales.";
  $("btnGuardarTexto").textContent = accidente ? "Guardar cambios" : "Guardar";
  $("aFecha").max = hoyISO();
  $("aFecha").value = accidente?.fecha_hecho ?? "";
  $("aTipo").value = accidente?.id_tipo_robo ?? "";
  // si la colonia del registro ya no está activa en el catálogo, se agrega para no perder el valor
  if (accidente?.id_colonia && !est.colonias.some((c) => c.id_colonia === accidente.id_colonia)) {
    $("aColonia").insertAdjacentHTML("beforeend", `<option value="${Number(accidente.id_colonia)}">${esc(accidente.colonia)}</option>`);
  }
  $("aColonia").value = accidente?.id_colonia ?? "";
  document.querySelectorAll('input[name="aForma"]').forEach((r) => { r.checked = r.value === accidente?.forma_accion; });
  $("aVerificar").checked = Boolean(accidente?.requiere_verificacion);
  abrir("modalForm");
}

async function guardar(evento) {
  evento.preventDefault();
  const error = (t) => { $("formError").textContent = t; };
  const forma = document.querySelector('input[name="aForma"]:checked')?.value;
  const datos = {
    fecha_hecho: $("aFecha").value,
    id_tipo_robo: Number($("aTipo").value),
    id_colonia: Number($("aColonia").value),
    forma_accion: forma,
    requiere_verificacion: $("aVerificar").checked,
  };
  if (!datos.fecha_hecho) return error("Indique la fecha del hecho.");
  if (datos.fecha_hecho > hoyISO()) return error("La fecha del hecho no puede ser futura.");
  if (datos.fecha_hecho < "2020-01-01") return error("La fecha del hecho no puede ser anterior a 2020-01-01.");
  if (!datos.id_tipo_robo) return error("Seleccione el tipo de robo.");
  if (!datos.id_colonia) return error("Seleccione la colonia.");
  if (!datos.forma_accion) return error("Seleccione la forma de acción.");
  error("");

  const original = est.editando;
  const cambios = original
    ? Object.fromEntries(Object.entries(datos).filter(([k, v]) => original[k] !== v))
    : datos;
  if (original && Object.keys(cambios).length === 0) return error("No hay cambios que guardar.");

  $("btnGuardar").disabled = true;
  try {
    if (original) await Api.modificarAccidente(original.id_robo, cambios);
    else await Api.crearAccidente(datos);
    cerrar("modalForm");
    toast(original ? `Accidente #${original.id_robo} actualizado.` : "Accidente registrado.");
    if (!original) est.page = 1;
    cargarLista();
  } catch (e) {
    error(e.message);
    if (e.status === 404 || e.status === 409) cargarLista(); // el registro cambió mientras se editaba
  } finally {
    $("btnGuardar").disabled = false;
  }
}

/* ---------- Baja lógica y restauración ---------- */
function abrirEliminar(a) {
  est.eliminando = a;
  $("eliminarTitulo").textContent = `Eliminar accidente #${a.id_robo}`;
  $("eMotivo").value = "";
  $("eContador").textContent = "0/200";
  $("eliminarError").textContent = "";
  abrir("modalEliminar");
}

async function confirmarEliminar(evento) {
  evento.preventDefault();
  const motivo = $("eMotivo").value.trim();
  if (motivo.length < 5) { $("eliminarError").textContent = "El motivo es obligatorio: mínimo 5 caracteres."; return; }
  $("btnEliminar").disabled = true;
  try {
    await Api.eliminarAccidente(est.eliminando.id_robo, motivo);
    cerrar("modalEliminar");
    toast(`Accidente #${est.eliminando.id_robo} eliminado (borrado lógico). Puede restaurarse.`);
    cargarLista();
  } catch (e) {
    $("eliminarError").textContent = e.message;
    if (e.status === 404 || e.status === 409) cargarLista();
  } finally {
    $("btnEliminar").disabled = false;
  }
}

function abrirRestaurar(id) {
  est.restaurando = id;
  $("restaurarTitulo").textContent = `Restaurar accidente #${id}`;
  abrir("modalRestaurar");
}

async function restaurar() {
  const id = est.restaurando;
  $("btnRestaurar").disabled = true;
  try {
    await Api.restaurarAccidente(id);
    toast(`Accidente #${id} restaurado.`);
  } catch (e) {
    toast(e.message, "error");
  } finally {
    $("btnRestaurar").disabled = false;
    cerrar("modalRestaurar");
  }
  cargarLista();
}

/* ---------- Eventos ---------- */
function aplicarFiltros(evento) {
  evento?.preventDefault();
  const f = leerFiltros();
  if (f.desde && f.hasta && f.desde > f.hasta) {
    $("filtrosError").textContent = "«Desde» no puede ser posterior a «Hasta».";
    return;
  }
  $("filtrosError").textContent = "";
  est.filtros = f;
  est.page = 1;
  cargarLista();
}

function iniciar() {
  $("formFiltros").addEventListener("submit", aplicarFiltros);
  $("btnLimpiar").addEventListener("click", () => { $("formFiltros").reset(); aplicarFiltros(); });
  $("tamPagina").addEventListener("change", (e) => { est.pageSize = Number(e.target.value); est.page = 1; cargarLista(); });
  $("btnAnterior").addEventListener("click", () => { est.page -= 1; cargarLista(); });
  $("btnSiguiente").addEventListener("click", () => { est.page += 1; cargarLista(); });
  $("btnNuevo").addEventListener("click", () => abrirFormulario(null));
  $("formAccidente").addEventListener("submit", guardar);
  $("formEliminar").addEventListener("submit", confirmarEliminar);
  $("btnRestaurar").addEventListener("click", restaurar);
  $("eMotivo").addEventListener("input", (e) => { $("eContador").textContent = `${e.target.value.length}/200`; });

  $("tablaCuerpo").addEventListener("click", (e) => {
    if (e.target.closest(".btn-reintentar")) return iniciarDatos();
    const boton = e.target.closest(".accion");
    if (!boton) return;
    const id = Number(boton.dataset.id);
    const fila = est.items.find((a) => a.id_robo === id);
    ({
      detalle: () => verDetalle(id),
      historial: () => verHistorial(id),
      editar: () => fila && abrirFormulario(fila),
      eliminar: () => fila && abrirEliminar(fila),
      restaurar: () => abrirRestaurar(id),
    })[boton.dataset.accion]?.();
  });

  for (const modal of ["modalForm", "modalDetalle", "modalEliminar", "modalRestaurar", "modalHistorial"]) {
    $(modal).addEventListener("click", (e) => { if (e.target === $(modal) || e.target.closest("[data-cerrar]")) cerrar(modal); });
  }
  document.addEventListener("keydown", (e) => {
    if (e.key === "Escape") ["modalForm", "modalDetalle", "modalEliminar", "modalRestaurar", "modalHistorial"].forEach(cerrar);
  });

  $("btnNuevo").classList.toggle("hidden", !Auth.puede("crear"));
  $("fEliminados").closest("label").classList.toggle("hidden", !Auth.puede("verEliminados"));
  $("fDesde").max = $("fHasta").max = hoyISO();
  iniciarDatos();
}

async function iniciarDatos() {
  try {
    await cargarCatalogos();
  } catch (e) {
    $("tablaCuerpo").innerHTML = FILAS_VACIAS("error", e.message, true);
    return;
  }
  est.filtros = leerFiltros();
  cargarLista();
}

iniciar();
