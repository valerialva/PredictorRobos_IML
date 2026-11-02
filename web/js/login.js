// Pantalla de inicio de sesión. Requiere util.js, auth.js y api.js.
const $ = (id) => document.getElementById(id);
const DESTINOS =["index.html", "accidentes.html"]; // lista cerrada: no se redirige a cualquier URL

function destino() {
  const volver = new URLSearchParams(location.search).get("volver");
  return DESTINOS.includes(volver) ? volver : "index.html";
}

async function entrar(evento) {
  evento.preventDefault();
  const correo = $("correo").value.trim();
  const password = $("password").value;
  if (!correo || !password) {
    $("loginError").textContent = "Escriba su correo y su contraseña.";
    return;
  }
  $("loginError").textContent = "";
  $("btnLogin").disabled = true;
  try {
    Auth.guardar(await Api.login(correo, password));
    location.replace(destino());
  } catch (e) {
    $("loginError").textContent = e.message;
    $("password").value = "";
    $("btnLogin").disabled = false;
  }
}

if (Auth.leer()) {
  location.replace(destino()); // ya hay sesión vigente
} else {
  if (new URLSearchParams(location.search).get("motivo") === "expirada") {
    $("loginMotivo").textContent = "Su sesión expiró. Inicie sesión de nuevo.";
    $("loginMotivo").classList.remove("hidden");
  }
  $("formLogin").addEventListener("submit", entrar);
}
