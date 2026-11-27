// Ayudas de formato para la app.

/** 1234 -> "12.34"; 6521 -> "1:05.21"; null -> "" */
export function centesimasATexto(cs) {
  if (cs === null || cs === undefined || Number.isNaN(cs)) return "";
  const minutos = Math.floor(cs / 6000);
  const resto = cs % 6000;
  const segundos = Math.floor(resto / 100);
  const centesimas = String(resto % 100).padStart(2, "0");
  return minutos
    ? `${minutos}:${String(segundos).padStart(2, "0")}.${centesimas}`
    : `${segundos}.${centesimas}`;
}

/**
 * El juez escribe solo dígitos en el teclado numérico: "1234" -> 1234 centésimas (12.34 s).
 * Vacío -> null.
 */
export function digitosACentesimas(digitos) {
  return digitos ? Number(digitos) : null;
}

/** "2026-12-01T10:50:00-03:00" -> "10:50". La API ya entrega la hora de Chile. */
export function hora(iso) {
  return iso ? iso.slice(11, 16) : "";
}
