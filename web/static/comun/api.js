/*
 * api.js — el ÚNICO lugar donde el panel y la app móvil hablan con la API.
 *
 * - API_URL es la única URL de la API en todo el front.
 * - api() usa fetch con timeout (AbortController) y distingue dos casos:
 *     "conexion": Django no responde -> banner rojo y se vacían los datos.
 *     "validacion": la API respondió 400/404/409 -> se muestra su mensaje.
 * - Los errores de DRF ({"campo": ["mensaje"]}) se normalizan a {campo: "mensaje"}.
 */

const API_URL = "/api";
const TIMEOUT_MS = 8000;

class ErrorApi extends Error {
  constructor(tipo, mensaje, status = 0, errores = {}) {
    super(mensaje);
    this.tipo = tipo; // "conexion" | "validacion" | "servidor"
    this.status = status;
    this.errores = errores; // {campo: "mensaje"}
  }
}

function leerCookie(nombre) {
  const fila = document.cookie.split("; ").find((c) => c.startsWith(nombre + "="));
  return fila ? decodeURIComponent(fila.split("=")[1]) : "";
}

function normalizarErrores(cuerpo) {
  const errores = {};
  if (!cuerpo || typeof cuerpo !== "object") return errores;
  for (const [campo, valor] of Object.entries(cuerpo)) {
    if (Array.isArray(valor)) errores[campo] = valor.join(" ");
    else if (typeof valor === "string") errores[campo] = valor;
    else if (valor && typeof valor === "object") errores[campo] = Object.values(valor).flat().join(" ");
  }
  return errores;
}

function mensajePrincipal(errores) {
  if (errores.detail) return errores.detail;
  if (errores.non_field_errors) return errores.non_field_errors;
  const primero = Object.entries(errores)[0];
  return primero ? `${primero[0]}: ${primero[1]}` : "La API rechazó la operación.";
}

const avisosConexion = { caida: false, alCaer: [], alVolver: [] };

function marcarConexion(ok) {
  const banner = document.getElementById("banner-api");
  if (ok) {
    if (avisosConexion.caida) avisosConexion.alVolver.forEach((fn) => fn());
    avisosConexion.caida = false;
    if (banner) banner.hidden = true;
  } else {
    avisosConexion.caida = true;
    if (banner) banner.hidden = false;
    // Nunca se muestran datos viejos: cada pantalla registra cómo vaciarse.
    avisosConexion.alCaer.forEach((fn) => fn());
  }
}

/** Registra qué hacer cuando la API se cae (vaciar) y cuando vuelve (recargar). */
function alPerderConexion(vaciar, recargar) {
  if (vaciar) avisosConexion.alCaer.push(vaciar);
  if (recargar) avisosConexion.alVolver.push(recargar);
  if (!avisosConexion.vigilando) {
    avisosConexion.vigilando = true;
    setInterval(vigilarConexion, 10000);
  }
}

/**
 * Cada 10 s pregunta a la raíz de la API si sigue viva. Así, aunque la
 * pantalla no esté haciendo nada, si Django se apaga aparece el banner y se
 * vacían los datos; cuando vuelve, la pantalla se recarga sola.
 */
async function vigilarConexion() {
  if (document.visibilityState !== "visible") return;
  const control = new AbortController();
  const reloj = setTimeout(() => control.abort(), 4000);
  try {
    const r = await fetch(API_URL + "/", { method: "HEAD", cache: "no-store", signal: control.signal });
    marcarConexion(!(r.status === 503 && r.headers.get("X-Sin-Conexion")));
  } catch (e) {
    marcarConexion(false);
  } finally {
    clearTimeout(reloj);
  }
}

/**
 * api("/torneos/", {metodo: "POST", datos: {...}}) -> JSON de la respuesta.
 * Lanza ErrorApi si algo falla.
 */
async function api(ruta, { metodo = "GET", datos = null } = {}) {
  const control = new AbortController();
  const reloj = setTimeout(() => control.abort(), TIMEOUT_MS);
  const opciones = {
    method: metodo,
    headers: { Accept: "application/json" },
    signal: control.signal,
    cache: "no-store",
  };
  if (datos !== null) {
    opciones.headers["Content-Type"] = "application/json";
    opciones.body = JSON.stringify(datos);
  }
  if (metodo !== "GET") opciones.headers["X-CSRFToken"] = leerCookie("csrftoken");

  let respuesta;
  try {
    respuesta = await fetch(API_URL + ruta, opciones);
  } catch (e) {
    marcarConexion(false);
    throw new ErrorApi("conexion", "No hay conexión con la API.");
  } finally {
    clearTimeout(reloj);
  }
  // El service worker responde 503 cuando el servidor no está.
  if (respuesta.status === 503 && respuesta.headers.get("X-Sin-Conexion")) {
    marcarConexion(false);
    throw new ErrorApi("conexion", "No hay conexión con la API.");
  }
  marcarConexion(true);

  if (respuesta.status === 204) return null;
  let cuerpo = null;
  try {
    cuerpo = await respuesta.json();
  } catch (e) {
    cuerpo = null;
  }
  if (!respuesta.ok) {
    const errores = normalizarErrores(cuerpo);
    const tipo = respuesta.status >= 500 ? "servidor" : "validacion";
    throw new ErrorApi(tipo, mensajePrincipal(errores), respuesta.status, errores);
  }
  return cuerpo;
}

// --- Utilidades de pantalla compartidas -------------------------------------------

/** Escapa texto para insertarlo en HTML sin riesgo. */
function esc(texto) {
  return String(texto ?? "")
    .replaceAll("&", "&amp;")
    .replaceAll("<", "&lt;")
    .replaceAll(">", "&gt;")
    .replaceAll('"', "&quot;")
    .replaceAll("'", "&#39;");
}

function fechaHora(iso) {
  if (!iso) return "";
  const d = new Date(iso);
  return d.toLocaleString("es-CL", { dateStyle: "short", timeStyle: "short" });
}

function hora(iso) {
  if (!iso) return "";
  return new Date(iso).toLocaleTimeString("es-CL", { hour: "2-digit", minute: "2-digit" });
}

/** "2026-12-10T09:00:00-03:00" -> "2026-12-10T09:00" para <input type="datetime-local">. */
function aInputFecha(iso) {
  if (!iso) return "";
  const d = new Date(iso);
  const dos = (n) => String(n).padStart(2, "0");
  return `${d.getFullYear()}-${dos(d.getMonth() + 1)}-${dos(d.getDate())}T${dos(d.getHours())}:${dos(d.getMinutes())}`;
}

/** Valor de un <input type="datetime-local"> -> ISO con la zona del navegador. */
function deInputFecha(valor) {
  return valor ? new Date(valor).toISOString() : null;
}

/** "1234" con 2 decimales -> 1234 ; "12.34" -> 1234 ; "12,3" -> 1230. Devuelve null si no es número. */
function aEscala(texto, decimales) {
  const limpio = String(texto ?? "").trim().replace(",", ".");
  if (limpio === "") return null;
  if (!/^\d+(\.\d+)?$/.test(limpio)) return null;
  if (!limpio.includes(".")) return parseInt(limpio, 10);
  const [entero, frac] = limpio.split(".");
  const fraccion = (frac + "000").slice(0, decimales);
  return parseInt(entero, 10) * 10 ** decimales + (decimales ? parseInt(fraccion, 10) : 0);
}

function deEscala(valor, decimales) {
  if (valor === null || valor === undefined) return "";
  if (!decimales) return String(valor);
  const base = 10 ** decimales;
  return `${Math.floor(valor / base)}.${String(valor % base).padStart(decimales, "0")}`;
}

/** Muestra un aviso corto abajo a la derecha. */
function avisar(texto, tipo = "ok") {
  let caja = document.getElementById("avisos");
  if (!caja) {
    caja = document.createElement("div");
    caja.id = "avisos";
    document.body.appendChild(caja);
  }
  const aviso = document.createElement("div");
  aviso.className = `aviso aviso-${tipo}`;
  aviso.textContent = texto;
  caja.appendChild(aviso);
  setTimeout(() => aviso.remove(), 4500);
}

/** Maneja un error de api(): la caída ya la muestra el banner. */
function avisarError(error) {
  if (error instanceof ErrorApi && error.tipo === "conexion") return;
  avisar(error.message || "Ocurrió un error.", "error");
}

// Service worker: guarda las pantallas para que, si Django se apaga, la página
// cargue igual y muestre "No hay conexión" en vez de un error del navegador.
if ("serviceWorker" in navigator && window.isSecureContext) {
  window.addEventListener("load", () => {
    navigator.serviceWorker.register("/sw.js").catch(() => {});
  });
}
