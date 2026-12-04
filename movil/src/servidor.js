import AsyncStorage from "@react-native-async-storage/async-storage";
import { API_URL } from "./config";

/**
 * Dirección del servidor (la API de Django) que usa la app.
 *
 * Como la app se instala como APK, la IP del PC no puede quedar fija al
 * compilar: el día de la presentación la red (y la IP) es otra. Por eso la
 * dirección se cambia desde la pantalla de entrada ("Servidor") y se guarda en
 * el teléfono con AsyncStorage. Es lo ÚNICO que se guarda: la sesión no.
 *
 * Por defecto se usa la de src/config.js.
 */
const CLAVE = "torneohub.servidor";
let actual = API_URL;

/** La URL base de la API en uso, por ejemplo "http://192.168.1.50:8000/api". */
export function urlApi() {
  return actual;
}

/** Lee la dirección guardada en el teléfono (al abrir la app). */
export async function cargarServidor() {
  try {
    const guardada = await AsyncStorage.getItem(CLAVE);
    if (guardada) actual = guardada;
  } catch {
    // sin almacenamiento: se queda la de config.js
  }
  return actual;
}

/**
 * Lo que escribe la persona -> URL de la API:
 * "192.168.1.50" -> "http://192.168.1.50:8000/api"
 * "192.168.1.50:8000" o "http://192.168.1.50:8000/api" -> igual.
 */
export function normalizarServidor(texto) {
  let limpio = String(texto || "").trim().replace(/\/+$/, "");
  if (!limpio) return "";
  if (!/^https?:\/\//.test(limpio)) limpio = `http://${limpio}`;
  const conPuerto = /^https?:\/\/[^/]+:\d+/.test(limpio) ? limpio : limpio.replace(/^(https?:\/\/[^/]+)/, "$1:8000");
  return conPuerto.endsWith("/api") ? conPuerto : `${conPuerto}/api`;
}

/** Prueba que en esa dirección responda la API (GET /api/). Devuelve true o false. */
export async function probarServidor(url) {
  const control = new AbortController();
  const temporizador = setTimeout(() => control.abort(), 5000);
  try {
    const respuesta = await fetch(`${url}/`, { headers: { Accept: "application/json" }, signal: control.signal });
    return respuesta.ok;
  } catch {
    return false;
  } finally {
    clearTimeout(temporizador);
  }
}

/** Guarda la nueva dirección (y la usa desde ya). */
export async function guardarServidor(url) {
  actual = url;
  try {
    await AsyncStorage.setItem(CLAVE, url);
  } catch {
    // si no se pudo guardar, igual queda en uso hasta cerrar la app
  }
}

/** "http://192.168.1.50:8000/api" -> "192.168.1.50:8000" (para mostrar). */
export function servidorCorto(url = actual) {
  return url.replace(/^https?:\/\//, "").replace(/\/api$/, "");
}
