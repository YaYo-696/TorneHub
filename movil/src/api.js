/**
 * Único wrapper de fetch de la app (la misma idea que en el front web).
 *
 * - Corta la petición si la API no responde en TIEMPO_MAXIMO_MS.
 * - Distingue "sin conexión" (tipo "conexion") de "dato inválido" (tipo "validacion").
 * - Normaliza los errores de DRF por campo.
 *
 * La app nativa no pasa por CORS: CORS es una regla de los navegadores, y la
 * app no es un navegador. Por eso Django no necesita permitir su "origen".
 */
import { API_URL } from "./config";

const TIEMPO_MAXIMO_MS = 8000;
const MENSAJE_REVISA = "Revisa los datos.";

// --- Estado de conexión compartido (para el aviso "Sin conexión") ----------

let conectado = true;
const oyentes = new Set();

export function estaConectado() {
  return conectado;
}

export function escucharConexion(fn) {
  oyentes.add(fn);
  return () => {
    oyentes.delete(fn);
  };
}

function marcarConexion(valor) {
  if (conectado !== valor) {
    conectado = valor;
    oyentes.forEach((fn) => fn(valor));
  }
}

// --- Errores ----------------------------------------------------------------

export class ErrorApi extends Error {
  constructor({ tipo, mensaje, campos = {}, status = 0 }) {
    super(mensaje);
    this.tipo = tipo; // "conexion" | "validacion" | "no_encontrado" | "conflicto" | "servidor"
    this.campos = campos;
    this.status = status;
    const deCampos = Object.values(campos);
    // Todo el error en una línea, para mostrarlo en pantalla
    this.detalle =
      deCampos.length && mensaje === MENSAJE_REVISA ? deCampos.join(" ") : [mensaje, ...deCampos].join(" ");
  }
}

function aTexto(valor) {
  if (Array.isArray(valor)) return valor.map(aTexto).join(" ");
  if (valor && typeof valor === "object") return Object.values(valor).map(aTexto).join(" ");
  return String(valor);
}

function normalizarErrores(cuerpo) {
  if (!cuerpo || typeof cuerpo === "string") return { general: "", campos: {} };
  if (Array.isArray(cuerpo)) return { general: aTexto(cuerpo), campos: {} };
  const campos = {};
  const generales = [];
  for (const [clave, valor] of Object.entries(cuerpo)) {
    if (clave === "detail" || clave === "non_field_errors") generales.push(aTexto(valor));
    else campos[clave] = aTexto(valor);
  }
  return { general: generales.join(" "), campos };
}

// --- Petición -----------------------------------------------------------------

function armarUrl(ruta, params) {
  // Se arma a mano: en React Native, URL.searchParams no está completo
  const partes = Object.entries(params || {})
    .filter(([, valor]) => valor !== undefined && valor !== null && valor !== "")
    .map(([clave, valor]) => `${encodeURIComponent(clave)}=${encodeURIComponent(valor)}`);
  return API_URL + ruta + (partes.length ? `?${partes.join("&")}` : "");
}

export async function pedir(ruta, { metodo = "GET", datos, params } = {}) {
  const control = new AbortController();
  const temporizador = setTimeout(() => control.abort(), TIEMPO_MAXIMO_MS);

  let respuesta;
  try {
    respuesta = await fetch(armarUrl(ruta, params), {
      method: metodo,
      headers:
        datos === undefined
          ? { Accept: "application/json" }
          : { Accept: "application/json", "Content-Type": "application/json" },
      body: datos === undefined ? undefined : JSON.stringify(datos),
      signal: control.signal,
    });
  } catch {
    marcarConexion(false);
    throw new ErrorApi({ tipo: "conexion", mensaje: "Sin conexión con el sistema." });
  } finally {
    clearTimeout(temporizador);
  }
  marcarConexion(true);

  if (respuesta.status === 204) return null;

  const texto = await respuesta.text();
  let cuerpo = null;
  if (texto) {
    try {
      cuerpo = JSON.parse(texto);
    } catch {
      cuerpo = texto;
    }
  }
  if (respuesta.ok) return cuerpo;

  const tipos = { 400: "validacion", 404: "no_encontrado", 409: "conflicto" };
  const tipo = tipos[respuesta.status] || "servidor";
  const { general, campos } = tipo === "servidor" ? { general: "", campos: {} } : normalizarErrores(cuerpo);

  let mensaje = general;
  if (!mensaje && tipo === "validacion") mensaje = MENSAJE_REVISA;
  if (!mensaje && tipo === "no_encontrado") mensaje = "No se encontró.";
  if (!mensaje) mensaje = `Error del servidor (${respuesta.status}).`;

  throw new ErrorApi({ tipo, mensaje, campos, status: respuesta.status });
}

export const api = {
  listar: (recurso, params) => pedir(`/${recurso}/`, { params }),
  crear: (recurso, datos) => pedir(`/${recurso}/`, { metodo: "POST", datos }),
  editar: (recurso, id, datos) => pedir(`/${recurso}/${id}/`, { metodo: "PATCH", datos }),
  borrar: (recurso, id) => pedir(`/${recurso}/${id}/`, { metodo: "DELETE" }),
  accion: (recurso, id, nombre, datos = {}) =>
    pedir(`/${recurso}/${id}/${nombre}/`, { metodo: "POST", datos }),
  consultar: (ruta, params) => pedir(ruta, { params }),
};
