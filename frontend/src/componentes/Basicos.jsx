// Piezas chicas que se repiten en todas las páginas.
import { etiqueta } from "../textos.js";

/** Mensaje de éxito o error de una operación. aviso = { tipo: "ok" | "error", texto } */
export function Aviso({ aviso, alCerrar }) {
  if (!aviso) return null;
  return (
    <div className={`aviso aviso-${aviso.tipo}`} role={aviso.tipo === "error" ? "alert" : "status"}>
      <span>{aviso.texto}</span>
      {alCerrar && (
        <button type="button" className="boton-cerrar" onClick={alCerrar} aria-label="Cerrar">
          ×
        </button>
      )}
    </div>
  );
}

/** Qué mostrar mientras no hay datos: cargando, sin conexión o el error de la API. */
export function EstadoCarga({ datos, error, cargando }) {
  if (error && error.tipo === "conexion") {
    return <p className="vacio">Sin datos: no hay conexión con la API.</p>;
  }
  if (error) return <p className="vacio texto-error">{error.message}</p>;
  if (cargando && !datos) return <p className="vacio">Cargando…</p>;
  return null;
}

/** Píldora de color para un estado ("en_curso" -> "En curso"). */
export function Etiqueta({ valor, pares }) {
  return <span className={`etiqueta etiqueta-${valor}`}>{etiqueta(pares, valor)}</span>;
}
