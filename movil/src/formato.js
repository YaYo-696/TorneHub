// Ayudas de formato para la app.

/**
 * Las marcas llegan como enteros en la unidad más chica de la disciplina:
 * con 2 decimales, 1234 = "12.34"; con 0 decimales, 58 = "58". null -> "".
 */
export function marcaATexto(valor, decimales = 0) {
  if (valor === null || valor === undefined || Number.isNaN(valor)) return "";
  if (!decimales) return String(valor);
  const escala = 10 ** decimales;
  return `${Math.floor(valor / escala)}.${String(valor % escala).padStart(decimales, "0")}`;
}

/**
 * El juez escribe solo dígitos en el teclado numérico y la coma la pone la
 * disciplina: con 2 decimales, "1234" -> 1234 (se ve 12.34). Vacío -> null.
 */
export function digitosAMarca(digitos) {
  return digitos ? Number(digitos) : null;
}

/** Marca con su unidad: "12.34 s", "58 pts". "14.34+" -> "14.34 s+". */
export function conUnidad(texto, unidad) {
  if (!texto || texto === "Nulo" || !unidad) return texto;
  return texto.endsWith("+") ? `${texto.slice(0, -1)} ${unidad}+` : `${texto} ${unidad}`;
}

/** "2026-12-01T10:50:00-03:00" -> "10:50". La API ya entrega la hora de Chile. */
export function hora(iso) {
  return iso ? iso.slice(11, 16) : "";
}

/**
 * Mientras se escribe el RUT: "123456785" -> "12.345.678-5".
 * El último carácter es el dígito verificador (puede ser K).
 */
export function formatearRut(crudo) {
  if (crudo.length < 2) return crudo;
  const cuerpo = crudo.slice(0, -1);
  const dv = crudo.slice(-1);
  const conPuntos = cuerpo.replace(/\B(?=(\d{3})+(?!\d))/g, ".");
  return `${conPuntos}-${dv}`;
}
