/**
 * Único wrapper de fetch del front.
 *
 * - Corta la petición si la API no responde en TIEMPO_MAXIMO_MS (AbortController).
 * - Distingue "API caída" (tipo "conexion") de "dato inválido" (tipo "validacion")
 *   y de los demás errores (404 "no_encontrado", 409 "conflicto", 500 "servidor").
 * - Normaliza los errores de DRF por campo: {"campo": ["msg"]} -> campos.campo = "msg".
 * - Avisa a quien escuche (el banner rojo) si hay o no conexión.
 */
import { API_URL } from "./config.js";

const TIEMPO_MAXIMO_MS = 8000;

// --- Estado de conexión compartido ----------------------------------------

let conectado = true;
const oyentes = new Set();

export function estaConectado() {
  return conectado;
}

/** Llama a fn(true/false) cada vez que cambia la conexión. Devuelve cómo dejar de escuchar. */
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

const MENSAJE_REVISA = "Revisa los datos marcados.";

export class ErrorApi extends Error {
  /**
   * tipo: "conexion" | "validacion" | "no_encontrado" | "conflicto" | "servidor"
   * campos: errores por campo, ya como texto ({ rut: "El dígito verificador..." })
   * detalle: todo el error en una línea (para avisos fuera de un formulario)
   */
  constructor({ tipo, mensaje, campos = {}, status = 0 }) {
    super(mensaje);
    this.tipo = tipo;
    this.campos = campos;
    this.status = status;
    const deCampos = Object.values(campos);
    this.detalle = deCampos.length && mensaje === MENSAJE_REVISA ? deCampos.join(" ") : [mensaje, ...deCampos].join(" ");
  }
}

function aTexto(valor) {
  if (Array.isArray(valor)) return valor.map(aTexto).join(" ");
  if (valor && typeof valor === "object") return Object.values(valor).map(aTexto).join(" ");
  return String(valor);
}

/** Formato de DRF -> { general, campos }. */
export function normalizarErrores(cuerpo) {
  if (!cuerpo) return { general: "", campos: {} };
  if (typeof cuerpo === "string") return { general: "", campos: {} };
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
  const url = new URL(API_URL + ruta);
  Object.entries(params || {}).forEach(([clave, valor]) => {
    if (valor !== undefined && valor !== null && valor !== "") url.searchParams.set(clave, valor);
  });
  return url.toString();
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
    // fetch solo falla así cuando no hubo respuesta: API apagada, red caída o timeout
    marcarConexion(false);
    throw new ErrorApi({ tipo: "conexion", mensaje: "No hay conexión con la API." });
  } finally {
    clearTimeout(temporizador);
  }
  marcarConexion(true);

  if (respuesta.status === 204) return null; // DELETE correcto: sin cuerpo

  const texto = await respuesta.text();
  let cuerpo = null;
  if (texto) {
    try {
      cuerpo = JSON.parse(texto);
    } catch {
      cuerpo = texto; // por ejemplo, la página HTML de un error 500
    }
  }
  if (respuesta.ok) return cuerpo;

  const tipos = { 400: "validacion", 404: "no_encontrado", 409: "conflicto" };
  const tipo = tipos[respuesta.status] || "servidor";
  const { general, campos } = tipo === "servidor" ? { general: "", campos: {} } : normalizarErrores(cuerpo);

  let mensaje = general;
  if (!mensaje && tipo === "validacion") mensaje = MENSAJE_REVISA;
  if (!mensaje && tipo === "no_encontrado") mensaje = "No se encontró el registro.";
  if (!mensaje) mensaje = `Error del servidor (${respuesta.status}).`;

  throw new ErrorApi({ tipo, mensaje, campos, status: respuesta.status });
}

// --- Atajos por recurso -------------------------------------------------------

export const api = {
  listar: (recurso, params) => pedir(`/${recurso}/`, { params }),
  obtener: (recurso, id) => pedir(`/${recurso}/${id}/`),
  crear: (recurso, datos) => pedir(`/${recurso}/`, { metodo: "POST", datos }),
  // Para editar se usa PATCH: solo viajan los campos que cambiaron
  editar: (recurso, id, datos) => pedir(`/${recurso}/${id}/`, { metodo: "PATCH", datos }),
  borrar: (recurso, id) => pedir(`/${recurso}/${id}/`, { metodo: "DELETE" }),
  accion: (recurso, id, nombre, datos = {}) =>
    pedir(`/${recurso}/${id}/${nombre}/`, { metodo: "POST", datos }),
  consultar: (ruta, params) => pedir(ruta, { params }),
  ping: () => pedir("/"),
};
