// Etiquetas legibles para los "choices" de la API: [valor, texto]

export const ESTADOS_EVENTO = [
  ["planificado", "Planificado"],
  ["en_curso", "En curso"],
  ["finalizado", "Finalizado"],
];

export const TIPOS_COMPETENCIA = [
  ["enfrentamiento", "Enfrentamiento (1 vs 1)"],
  ["marca", "Marca por tiempo"],
];

export const FORMATOS_MARCA = [
  ["ao5", "Ao5 (promedio de 5)"],
  ["mo3", "Mo3 (media de 3)"],
];

export const FORMATOS_TORNEO = [
  ["eliminacion_directa", "Eliminación directa"],
  ["por_puntos", "Por puntos"],
  ["por_marca", "Por marca (tiempo)"],
];

export const ESTADOS_TORNEO = [
  ["borrador", "Borrador"],
  ["inscripciones_abiertas", "Inscripciones abiertas"],
  ["en_curso", "En curso"],
  ["finalizado", "Finalizado"],
];

export const ESTADOS_INSCRIPCION = [
  ["pendiente", "Pendiente"],
  ["confirmada", "Confirmada"],
  ["cancelada", "Cancelada"],
];

export const TIPOS_ESPACIO = [
  ["mesa", "Mesa"],
  ["estacion_cubo", "Estación de cubo"],
  ["consola", "Consola"],
  ["tablero", "Tablero"],
  ["otro", "Otro"],
];

export const ESTADOS_PARTIDA = [
  ["pendiente", "Pendiente"],
  ["llamada", "Llamada a mesa"],
  ["en_juego", "En juego"],
  ["finalizada", "Finalizada"],
];

export const PENALIZACIONES = [
  ["ninguna", "Sin penalización"],
  ["mas_dos", "+2"],
  ["dnf", "DNF"],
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
