// Etiquetas legibles para los "choices" de la API: [valor, texto]

export const ESTADOS_EVENTO = [
  ["planificado", "Planificado"],
  ["en_curso", "En curso"],
  ["finalizado", "Finalizado"],
];

export const TIPOS_COMPETENCIA = [
  ["enfrentamiento", "Por resultado (se informa quién ganó)"],
  ["marca", "Por marcas (cada uno registra intentos)"],
];

export const FORMATOS_TORNEO = [
  ["eliminacion_directa", "Eliminación directa"],
  ["por_puntos", "Por puntos"],
  ["por_marca", "Por marca (ranking por rondas)"],
];

export const ESTADOS_TORNEO = [
  ["borrador", "Borrador"],
  ["inscripciones_abiertas", "Inscripciones abiertas"],
  ["en_curso", "En curso"],
  ["finalizado", "Finalizado"],
];

export const ROLES = [
  ["jugador", "Jugador"],
  ["juez", "Juez"],
  ["portero", "Portero"],
];

export const ESTADOS_INSCRIPCION = [
  ["pendiente", "Pendiente"],
  ["confirmada", "Confirmada"],
  ["cancelada", "Cancelada"],
];

export const ESTADOS_PARTIDA = [
  ["pendiente", "Pendiente"],
  ["llamada", "Llamada a mesa"],
  ["en_juego", "En juego"],
  ["finalizada", "Finalizada"],
];

/** [["a", "A"]] -> [{ valor: "a", texto: "A" }] (para los <select>) */
export function opciones(pares) {
  return pares.map(([valor, texto]) => ({ valor, texto }));
}

/** Texto legible de un valor; si no está en la lista, el mismo valor. */
export function etiqueta(pares, valor) {
  const par = pares.find(([v]) => v === valor);
  return par ? par[1] : valor;
}
