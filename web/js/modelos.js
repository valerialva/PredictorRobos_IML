// Panel de comparación de modelos (SC-009): solo lectura de GET /modelos (ANALISTA y ADMIN_DATOS). Requiere util.js, auth.js y api.js.
// Por corrida de `predecir`: sus versiones por granularidad y grupo de horizonte, con las métricas de prueba de cada candidato.

const PanelModelos = (() => {
  const GRANULARIDAD = { dia: "Día", semana: "Semana" };
  const METRICAS = [["recall_at_20", "Recall@20"], ["precision_at_20", "Precisión@20"], ["pr_auc", "PR-AUC"]];
  const num = (v) => (v == null || Number.isNaN(Number(v)) ? "—" : Number(v).toFixed(3));
  const grupo = (v) => (v.horizonte_min == null ? "paso 1" : v.horizonte_min === v.horizonte_max ? `paso ${Number(v.horizonte_min)}` : `pasos ${Number(v.horizonte_min)} a ${Number(v.horizonte_max)}`);

  /** Un candidato por fila; el elegido para la versión va marcado. */
  function tablaMetricas(v) {
    const mp = v.metricas_prueba;
    const resultados = Object.entries(mp?.resultados ?? {});
    if (resultados.length === 0) return '<p class="text-[11px]">Sin métricas de prueba registradas.</p>';
    const cols = METRICAS.filter(([k]) => resultados.some(([, r]) => r.resumen?.[k] != null));
    return `<table class="w-full text-[11px]"><thead><tr class="text-left text-subtle"><th class="py-1 pr-3 font-semibold">Candidato</th>${cols.map(([, t]) => `<th class="py-1 px-2 font-semibold text-right">${esc(t)}</th>`).join("")}</tr></thead><tbody>
      ${resultados.map(([nombre, r]) => `<tr class="border-t border-card-border ${nombre === mp.modelo ? "font-bold text-charcoal" : ""}"><td class="py-1 pr-3">${esc(nombre)}${nombre === mp.modelo ? ' <span class="px-1.5 rounded bg-inst-blue-light text-inst-blue text-[10px]">elegido</span>' : ""}</td>${cols.map(([k]) => `<td class="py-1 px-2 text-right">${num(r.resumen?.[k])}</td>`).join("")}</tr>`).join("")}
    </tbody></table>`;
  }

  function renderJuego(j) {
    const versiones = [...j.versiones].sort((a, b) => a.granularidad.localeCompare(b.granularidad) || (a.horizonte_min ?? 1) - (b.horizonte_min ?? 1));
    return `<section class="shrink-0 border border-card-border rounded-lg overflow-hidden" data-id-corrida="${Number(j.id_corrida)}">
      <header class="px-3 py-2 bg-[#FAFBFB] flex flex-wrap items-center gap-2 border-b border-card-border">
        <strong class="text-charcoal text-xs">Corrida #${Number(j.id_corrida)}</strong>
        <span>${esc(fmtFechaHora(j.corrida_en))}</span><span>· datos hasta ${esc(fmtFecha(j.corte))}</span>
        <span class="ml-auto px-2 py-0.5 rounded-full font-bold text-[10px] ${j.activo ? "bg-emerald-100 text-emerald-900" : "bg-slate-100 text-slate-700"}">${j.activo ? "Activo" : "No activo"}</span>
      </header>
      ${j.versiones_faltantes.length ? `<p class="px-3 pt-2 text-amber-900">Faltan versiones de esta corrida: ${j.versiones_faltantes.map(Number).join(", ")}.</p>` : ""}
      <div class="p-3 flex flex-col gap-3">${versiones.map((v) => `<div class="flex flex-col gap-1.5" data-version="${esc(v.version)}">
        <div class="flex flex-wrap items-center gap-2"><strong class="text-charcoal">${esc(GRANULARIDAD[v.granularidad] ?? v.granularidad)} · ${esc(grupo(v))}</strong>
          <span>${esc(v.modelo)} · versión ${esc(v.version)}</span>${v.es_activa ? '<span class="px-1.5 rounded bg-emerald-100 text-emerald-900 text-[10px] font-bold">activa</span>' : ""}${insigniaModelo(v)}</div>
        ${tablaMetricas(v)}</div>`).join("")}</div>
    </section>`;
  }

  async function cargar() {
    const cuerpo = document.getElementById("cuerpoModelos");
    cuerpo.innerHTML = '<p class="text-center py-6">Cargando modelos…</p>';
    try {
      const { juegos } = await Api.modelos();
      cuerpo.innerHTML = juegos.length === 0
        ? '<p class="text-center py-6">Aún no hay corridas registradas. El pipeline registra una al correr «predecir»; los modelos activos anteriores no tienen corrida.</p>'
        : `<p class="text-[11px]">Métricas medidas una sola vez en el periodo de prueba, con datos posteriores a los de entrenamiento. Solo lectura: activar un modelo se hace desde la API (administrador de datos).</p>${juegos.map(renderJuego).join("")}`;
    } catch (e) {
      cuerpo.innerHTML = `<div class="text-center py-6 text-red-700"><p>${esc(e.message)}</p><button class="btn-reintentar-modelos mt-2 px-3 py-1.5 rounded-lg bg-inst-blue text-white font-semibold" type="button">Reintentar</button></div>`;
    }
  }

  return {
    iniciar() {
      const boton = document.getElementById("btnCompararModelos");
      if (!Auth.puede("compararModelos")) return; // la API también lo impone (403 para MANDO)
      boton.classList.remove("hidden");
      const panel = document.getElementById("panelModelos");
      const abrir = (v) => panel.classList.toggle("hidden", !v);
      boton.addEventListener("click", () => { abrir(true); cargar(); });
      document.getElementById("btnCerrarModelos").addEventListener("click", () => abrir(false));
      panel.addEventListener("click", (e) => {
        if (e.target === panel) abrir(false);
        else if (e.target.closest(".btn-reintentar-modelos")) cargar();
      });
      document.addEventListener("keydown", (e) => { if (e.key === "Escape") abrir(false); });
    },
  };
})();
