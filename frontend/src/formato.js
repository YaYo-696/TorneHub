// Ayudas de formato: fechas en hora de Chile y tiempos del cubo.

const ZONA = "America/Santiago";

export function fechaHora(iso) {
  if (!iso) return "—";
  return new Date(iso).toLocaleString("es-CL", {
    timeZone: ZONA,
    dateStyle: "short",
    timeStyle: "short",
  });
}

export function hora(iso) {
  if (!iso) return "—";
  return new Date(iso).toLocaleTimeString("es-CL", { timeZone: ZONA, timeStyle: "short" });
}

/**
 * Para un <input type="datetime-local">: "2026-12-01T09:00:00-03:00" -> "2026-12-01T09:00".
 * La API ya entrega la hora en America/Santiago, así que basta con cortar el texto.
 */
export function aInputFecha(iso) {
  return iso ? iso.slice(0, 16) : "";
}

/** "12.34" o "1:05.21" -> centésimas (1234 / 6521). Vacío -> null. Inválido -> NaN. */
export function textoACentesimas(texto) {
  const limpio = String(texto).trim().replace(",", ".");
  if (!limpio) return null;
  const partes = limpio.split(":");
  const segundos =
    partes.length === 2 ? Number(partes[0]) * 60 + Number(partes[1]) : Number(limpio);
  if (!Number.isFinite(segundos) || segundos <= 0) return NaN;
  return Math.round(segundos * 100);
}

/** 1234 -> "12.34"; 6521 -> "1:05.21"; null -> "" */
export function centesimasATexto(cs) {
  if (cs === null || cs === undefined) return "";
  const minutos = Math.floor(cs / 6000);
  const resto = cs % 6000;
  const segundos = Math.floor(resto / 100);
  const centesimas = String(resto % 100).padStart(2, "0");
  return minutos
    ? `${minutos}:${String(segundos).padStart(2, "0")}.${centesimas}`
    : `${segundos}.${centesimas}`;
}

export function puntos(valor) {
  return Number(valor).toLocaleString("es-CL", { maximumFractionDigits: 1 });
}
