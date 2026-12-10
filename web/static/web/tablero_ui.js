/*
 * tablero_ui.js — arma el HTML del tablero general de un evento.
 * Lo usan la página /tablero/{id}/ y las pantallas de TV de tipo "tablero general".
 */

function tbPartida(p, clase = "") {
  let marcas = "";
  if (p.es_por_marcas && p.marcas && p.marcas.a && p.marcas.b) {
    marcas = `<div class="detalle">Marcas: ${esc(p.marcas.a.resultado)} vs ${esc(p.marcas.b.resultado)}</div>`;
  }
  return `<div class="item ${clase}">
    <div class="mesa">${esc(p.espacio_nombre || "Mesa por asignar")}</div>
    <div class="jugadores">${esc(p.jugador_a_nombre)} <span class="detalle">vs</span> ${esc(p.jugador_b_nombre)}</div>
    <div class="detalle">${esc(p.torneo_nombre)} · Ronda ${p.ronda}${p.hora_inicio ? " · desde " + hora(p.hora_inicio) : ""}</div>
    ${marcas}
  </div>`;
}

function tbResultado(r) {
  return `<div class="item">
    <div class="jugadores">${r.es_empate ? "Empate" : `<span class="ganador">${esc(r.ganador_nombre)}</span> gana`}</div>
    <div class="detalle">${esc(r.partida_texto)}${r.puntaje_a !== null && r.puntaje_b !== null ? ` · ${r.puntaje_a}-${r.puntaje_b}` : ""}</div>
    <div class="detalle">${esc(r.torneo_nombre)} · ${hora(r.registrado_en)}</div>
  </div>`;
}

function tbRanking(r) {
  const filas = r.top
    .map((f) => `<tr><td>${f.posicion}. ${esc(f.participante_nombre)}</td><td class="num">${esc(f.resultado)}</td><td class="num detalle">${esc(f.mejor)}</td></tr>`)
    .join("");
  return `<div class="ranking"><h3>${esc(r.torneo_nombre)}</h3>
    <div class="detalle">Ronda ${r.ronda} · ${esc(r.marca?.descripcion || "")}</div>
    <table>${filas || `<tr><td class="vacio">Sin marcas todavía</td></tr>`}</table></div>`;
}

function tbLista(elementos, plantilla, vacio) {
  return elementos.length ? elementos.map(plantilla).join("") : `<div class="vacio">${vacio}</div>`;
}

/** HTML completo del tablero a partir de GET /api/tablero/?evento= (o de la vista de una pantalla). */
function htmlTablero(d) {
  const campeones = d.torneos.filter((t) => t.campeon);
  const rankings =
    d.rankings.map(tbRanking).join("") +
      campeones
        .map((t) => `<div class="ranking"><h3>🏆 ${esc(t.nombre)}</h3><div class="jugadores ganador">${esc(t.campeon.participante_nombre)}</div></div>`)
        .join("") || `<div class="vacio">Sin torneos por marca en este evento</div>`;
  return `<div class="tablero-grid">
    <section class="llamados"><h2>📣 Llamados a mesa</h2>
      <div class="lista">${tbLista(d.llamados, (p) => tbPartida(p), "Nadie llamado por ahora")}</div></section>
    <section><h2>▶ En juego</h2>
      <div class="lista">${tbLista(d.en_juego, (p) => tbPartida(p, "en-juego"), "Sin partidas en juego")}</div></section>
    <section><h2>✔ Últimos resultados</h2>
      <div class="lista">${tbLista(d.ultimos_resultados, tbResultado, "Todavía no hay resultados")}</div></section>
    <section class="ancho"><h2>⏱ Rankings por marca</h2><div class="rankings">${rankings}</div></section>
  </div>`;
}
