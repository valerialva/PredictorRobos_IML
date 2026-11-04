// Calendario único para Día y Semana (SC-009, SC-011). En semana marca la semana completa (lunes a domingo); en día, un solo día. Sin librerías.
// Solo se pueden elegir las fechas con predicción. Requiere util.js (esc, fmtFecha, sumarDias).

const Calendario = (() => {
  const MESES = ["enero", "febrero", "marzo", "abril", "mayo", "junio", "julio", "agosto", "septiembre", "octubre", "noviembre", "diciembre"];
  const SEMANA = ["L", "M", "X", "J", "V", "S", "D"];
  let boton, popover, texto, alElegir;
  let modo = "semana"; // "dia" o "semana"
  let elegido = null; // fecha elegida (en semana, el lunes)
  let rango = null; // { desde, hasta }: fechas con predicción (en semana, desde es lunes)
  let mes = ""; // "YYYY-MM" del mes que se ve
  let foco = null; // día con el foco del teclado

  const lunesDe = (iso) => {
    const [a, m, d] = iso.split("-").map(Number);
    return sumarDias(iso, -((new Date(a, m - 1, d).getDay() + 6) % 7));
  };
  const cambiarMes = (delta) => {
    const [a, m] = mes.split("-").map(Number);
    const f = new Date(a, m - 1 + delta, 1);
    return `${f.getFullYear()}-${String(f.getMonth() + 1).padStart(2, "0")}`;
  };

  /** ¿Se puede elegir este día? En semana, si su lunes tiene predicción. */
  const hayPrediccion = (f) => {
    if (!rango) return false;
    const clave = modo === "semana" ? lunesDe(f) : f;
    return clave >= rango.desde && clave <= rango.hasta;
  };

  function dibujar() {
    const [a, m] = mes.split("-").map(Number);
    const inicio = lunesDe(`${mes}-01`);
    const filas = [];
    for (let i = 0; i < 6; i++) {
      const lunes = sumarDias(inicio, 7 * i);
      if (i >= 4 && lunes.slice(0, 7) > mes) break; // no dibuja semanas enteras del mes siguiente
      const dispoSemana = modo === "semana" && hayPrediccion(lunes);
      const hayAlguno = modo === "semana" ? dispoSemana : Array.from({ length: 7 }, (_, k) => hayPrediccion(sumarDias(lunes, k))).some(Boolean);
      const dias = Array.from({ length: 7 }, (_, k) => {
        const f = sumarDias(lunes, k);
        const fuera = f.slice(0, 7) !== mes;
        const dispo = hayPrediccion(f);
        const sel = modo === "semana" ? lunes === elegido : f === elegido;
        return `<button type="button" role="gridcell" class="sem-dia${fuera ? " fuera" : ""}${modo === "dia" && sel ? " sel" : ""}" data-fecha="${f}" tabindex="${f === foco ? 0 : -1}" ${dispo ? "" : "disabled"} aria-selected="${sel}" aria-label="${esc(fmtFecha(f))}">${Number(f.slice(8))}</button>`;
      }).join("");
      filas.push(`<div role="row" class="sem-fila${hayAlguno ? "" : " sem-no"}${modo === "semana" && lunes === elegido ? " sel" : ""}" data-lunes="${lunes}"${modo === "semana" ? ` title="${dispoSemana ? esc(`Semana del ${fmtFecha(lunes)} al ${fmtFecha(sumarDias(lunes, 6))}`) : "Sin predicción en esta semana"}"` : ""}>${dias}</div>`);
    }
    popover.innerHTML = `<div class="flex items-center justify-between mb-2">
        <button type="button" class="sem-nav" data-mes="-1" aria-label="Mes anterior"><span class="material-symbols-outlined" style="font-size:18px">chevron_left</span></button>
        <strong class="text-xs capitalize">${MESES[m - 1]} ${a}</strong>
        <button type="button" class="sem-nav" data-mes="1" aria-label="Mes siguiente"><span class="material-symbols-outlined" style="font-size:18px">chevron_right</span></button>
      </div>
      <div class="sem-encabezado">${SEMANA.map((d) => `<span>${d}</span>`).join("")}</div>
      <div role="grid" class="flex flex-col gap-0.5">${filas.join("")}</div>
      <p class="mt-2 text-[10px] text-subtle">${modo === "semana" ? "Se elige la semana completa, de lunes a domingo. Solo hay semanas con predicción." : "Se elige un día. Solo hay días con predicción."}</p>`;
    popover.classList.toggle("sem-modo-dia", modo === "dia");
  }

  function abrir() {
    mes = (foco ?? elegido ?? hoyISO()).slice(0, 7);
    foco = foco ?? elegido ?? rango?.hasta ?? hoyISO();
    dibujar();
    popover.classList.remove("hidden");
    boton.setAttribute("aria-expanded", "true");
    popover.querySelector(`[data-fecha="${foco}"]`)?.focus();
  }
  function cerrar(devolverFoco = true) {
    popover.classList.add("hidden");
    boton.setAttribute("aria-expanded", "false");
    if (devolverFoco) boton.focus();
  }
  function elegir(fecha) {
    cerrar();
    if (fecha !== elegido) alElegir(fecha);
  }
  function mover(dias) {
    foco = sumarDias(foco, dias);
    if (foco.slice(0, 7) !== mes) { mes = foco.slice(0, 7); dibujar(); }
    else popover.querySelectorAll(".sem-dia").forEach((b) => { b.tabIndex = b.dataset.fecha === foco ? 0 : -1; });
    popover.querySelector(`[data-fecha="${foco}"]`)?.focus();
  }

  return {
    iniciar(opciones) {
      ({ boton, popover, texto, alElegir } = opciones);
      boton.addEventListener("click", () => (popover.classList.contains("hidden") ? abrir() : cerrar(false)));
      popover.addEventListener("click", (e) => {
        const nav = e.target.closest(".sem-nav");
        if (nav) { mes = cambiarMes(Number(nav.dataset.mes)); dibujar(); return; }
        const dia = e.target.closest(".sem-dia:not(:disabled)");
        if (dia) elegir(modo === "semana" ? lunesDe(dia.dataset.fecha) : dia.dataset.fecha);
      });
      popover.addEventListener("keydown", (e) => {
        const paso = { ArrowLeft: -1, ArrowRight: 1, ArrowUp: -7, ArrowDown: 7 }[e.key];
        if (paso && document.activeElement?.classList.contains("sem-dia")) { e.preventDefault(); mover(paso); }
        else if (e.key === "PageUp" || e.key === "PageDown") { e.preventDefault(); mes = cambiarMes(e.key === "PageUp" ? -1 : 1); foco = `${mes}-01`; dibujar(); popover.querySelector(`[data-fecha="${foco}"]`)?.focus(); }
        else if (e.key === "Escape") { e.stopPropagation(); cerrar(); }
      });
      document.addEventListener("click", (e) => {
        if (!popover.classList.contains("hidden") && !boton.contains(e.target) && !popover.contains(e.target)) cerrar(false);
      });
    },
    /** `elegida`: la fecha elegida (en semana, el lunes); `rangoPrediccion`: { desde, hasta } con predicción (en semana, desde es lunes); `activo`: false si no hay modelo. */
    actualizar(nuevoModo, elegida, rangoPrediccion, activo) {
      modo = nuevoModo;
      elegido = elegida;
      rango = rangoPrediccion;
      foco = elegida;
      boton.disabled = !activo;
      texto.textContent = !elegida ? "Sin predicciones" : modo === "semana" ? `${fmtFecha(elegida)} – ${fmtFecha(sumarDias(elegida, 6))}` : fmtFecha(elegida);
      if (!popover.classList.contains("hidden")) cerrar(false);
    },
  };
})();
