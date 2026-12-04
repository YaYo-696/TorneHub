// Ayudas de formato: fechas en hora de Chile y marcas de las disciplinas.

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

/**
 * Marcas: la API las guarda como enteros en la unidad más chica.
 * Con 2 decimales, 1234 = "12.34"; con 0 decimales, 7 = "7".
 */

/** "12.34" (o "12,34") con 2 decimales -> 1234. Vacío -> null. Inválido -> NaN. */
export function textoAMarca(texto, decimales = 0) {
  const limpio = String(texto ?? "").trim().replace(",", ".");
  if (!limpio) return null;
  if (!/^\d+(\.\d*)?$/.test(limpio)) return NaN;
  const [entera, fraccion = ""] = limpio.split(".");
  if (fraccion.length > decimales) return NaN; // más decimales de los que admite la disciplina
  return Number(entera) * 10 ** decimales + Number(fraccion.padEnd(decimales, "0") || 0);
}

/** 1234 con 2 decimales -> "12.34"; null -> "" */
export function marcaATexto(valor, decimales = 0) {
  if (valor === null || valor === undefined) return "";
  if (!decimales) return String(valor);
  const escala = 10 ** decimales;
  return `${Math.floor(valor / escala)}.${String(valor % escala).padStart(decimales, "0")}`;
}

/** Marca con su unidad: "12.34 s", "58 pts", "Nulo". */
export function conUnidad(texto, unidad) {
  if (!texto || texto === "Nulo" || !unidad) return texto;
  // "14.34+" (penalizado) -> "14.34 s+"
  return texto.endsWith("+") ? `${texto.slice(0, -1)} ${unidad}+` : `${texto} ${unidad}`;
}

/**
 * La regla de un torneo en palabras (igual que describir() de marcas.py),
 * para mostrarla mientras se llena el formulario.
 */
export function describirRegla(intentos, mejores = 0, peores = 0, ganaMenor = true) {
  const n = Number(intentos);
  if (!n) return "";
  const m = Number(mejores) || 0;
  const p = Number(peores) || 0;
  const cuentan = n - m - p;
  if (cuentan < 1) return "Tiene que contar al menos un intento.";
  const cantidad = (k, uno, varios) => (k === 1 ? `el ${uno}` : `los ${k} ${varios}`);
  let texto;
  if (n === 1) texto = "1 intento";
  else if (cuentan === 1 && m === 0) texto = `Mejor de ${n} intentos`;
  else if (cuentan === n) texto = `Promedio de ${n} intentos`;
  else {
    const sin = [];
    if (m) sin.push(cantidad(m, "mejor", "mejores"));
    if (p) sin.push(cantidad(p, "peor", "peores"));
    texto = `Promedio de ${cuentan} de ${n} intentos (sin ${sin.join(" y ")})`;
  }
  return `${texto}. Gana la marca ${ganaMenor ? "menor" : "mayor"}.`;
}

export function puntos(valor) {
  return Number(valor).toLocaleString("es-CL", { maximumFractionDigits: 1 });
}
