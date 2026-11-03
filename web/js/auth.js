// Sesión del front. El token JWT vive en sessionStorage (se pierde al cerrar la pestaña).
// La API es quien impone los permisos; aquí solo se oculta lo que el rol no puede usar. Requiere util.js.
// Las páginas públicas (login) cargan este script con el atributo data-publica.

const Auth = {
  CLAVE: "sesion",
  // Misma matriz que la API (A5). Si cambia allá, cambia aquí.
  PERMISOS: {
    crear: ["ANALISTA", "ADMIN_DATOS"], modificar: ["ANALISTA", "ADMIN_DATOS"], historial: ["ANALISTA", "ADMIN_DATOS"],
    eliminar: ["ADMIN_DATOS"], restaurar: ["ADMIN_DATOS"], verEliminados: ["ADMIN_DATOS"],
    compararModelos: ["ANALISTA", "ADMIN_DATOS"], // GET /modelos
  },
  ETIQUETA_ROL: { MANDO: "Mando", ANALISTA: "Analista", ADMIN_DATOS: "Administrador de datos" },

  /** Sesión vigente o null (también si ya venció según el reloj del navegador). */
  leer() {
    try {
      const s = JSON.parse(sessionStorage.getItem(this.CLAVE));
      return s && s.token && s.expira > Date.now() ? s : null;
    } catch { return null; }
  },
  guardar(respuesta) {
    const s = { token: respuesta.access_token, expira: Date.now() + respuesta.expires_in * 1000, usuario: respuesta.usuario };
    try { sessionStorage.setItem(this.CLAVE, JSON.stringify(s)); } catch { /* sin almacenamiento: no hay sesión */ }
  },
  limpiar() {
    try { sessionStorage.removeItem(this.CLAVE); } catch { /* nada que limpiar */ }
  },
  token() { return this.leer()?.token ?? null; },
  usuario() { return this.leer()?.usuario ?? null; },
  puede(accion) { return (this.PERMISOS[accion] ?? []).includes(this.usuario()?.rol); },

  /** Lleva al login y, al iniciar sesión, regresa a esta página. `motivo` = "expirada" muestra el aviso. */
  irALogin(motivo) {
    this.limpiar();
    const params = new URLSearchParams({ volver: location.pathname.split("/").pop() || "index.html" });
    if (motivo) params.set("motivo", motivo);
    location.replace(`login.html?${params}`);
  },
  /** Revoca el token en la API (R14) y vuelve al login; si la API no responde, la sesión se cierra igual en el navegador. */
  async cerrar() {
    try { await Api.logout(); } catch { /* el token vence solo a los 30 min */ }
    this.limpiar();
    location.replace("login.html");
  },

  /** Nombre, rol y «Cerrar sesión» en el contenedor #sesionUsuario del encabezado. */
  pintar() {
    const contenedor = document.getElementById("sesionUsuario");
    const u = this.usuario();
    if (!contenedor || !u) return;
    contenedor.innerHTML = `<span class="hidden md:flex flex-col leading-tight text-right">
      <span class="text-xs font-semibold text-white">${esc(u.nombre_completo)}</span>
      <span class="text-[11px] text-white/75">${esc(this.ETIQUETA_ROL[u.rol] ?? u.rol)}</span></span>
      <button class="flex items-center gap-1.5 px-3 py-1.5 rounded-lg border border-white/25 bg-white/15 text-white hover:bg-white/20 transition-colors text-xs font-semibold shadow-xs cursor-pointer" id="btnCerrarSesion" type="button">
      <span class="material-symbols-outlined text-base text-white/90">logout</span><span>Cerrar sesión</span></button>`;
    document.getElementById("btnCerrarSesion").addEventListener("click", () => this.cerrar());
  },
};

if (!document.currentScript?.hasAttribute("data-publica")) {
  if (Auth.leer()) Auth.pintar();
  else Auth.irALogin();
}
