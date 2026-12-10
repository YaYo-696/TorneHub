/*
 * inicio.js — resumen: eventos en curso con sus torneos y la lista de eventos.
 */

async function cargarInicio() {
  try {
    const eventos = await api("/eventos/");
    const enCurso = eventos.filter((e) => e.estado === "en_curso");
    let html = "";
    for (const evento of enCurso) {
      const torneos = await api(`/torneos/?evento=${evento.id}`);
      html += `<section class="tarjeta">
        <div class="encabezado"><div><h2 style="margin:0">${esc(evento.nombre)}</h2>
          <span class="suave">${esc(evento.sede)} · ${fechaHora(evento.fecha_inicio)}</span></div>
          <div class="acciones"><a class="boton primario" href="/tablero/${evento.id}/" target="_blank">Abrir tablero del hall</a>
          <a class="boton" href="/partidas/">Partidas</a></div></div>
        <div class="rejilla">${torneos
          .map(
            (t) => `<a class="tarjeta" style="text-decoration:none;color:inherit;margin:0" href="/torneos/${t.id}/">
              <strong>${esc(t.nombre)}</strong><br>
              <span class="suave">${esc(t.disciplina_nombre)} · ${esc(t.formato_nombre)}</span><br>
              <span class="etiqueta ${t.estado}">${esc(t.estado_nombre)}</span>
              ${t.ronda_actual ? ` <span class="suave">Ronda ${t.ronda_actual}</span>` : ""}
              <span class="suave"> · ${t.confirmados}/${t.cupo_maximo}</span></a>`
          )
          .join("") || `<p class="suave">Sin torneos.</p>`}</div>
      </section>`;
    }
    document.getElementById("en-curso").innerHTML = html || `<p class="suave">No hay eventos en curso.</p>`;
    document.getElementById("tabla-eventos").innerHTML = `<thead><tr><th>Evento</th><th>Inicio</th><th>Estado</th><th class="numero">Torneos</th><th></th></tr></thead>
      <tbody>${eventos
        .map((e) => `<tr><td><strong>${esc(e.nombre)}</strong></td><td>${fechaHora(e.fecha_inicio)}</td>
          <td><span class="etiqueta ${e.estado}">${esc(e.estado_nombre)}</span></td><td class="numero">${e.cantidad_torneos}</td>
          <td><div class="acciones"><a class="boton chico" href="/torneos/?evento=${e.id}">Torneos</a>
          <a class="boton chico" href="/tablero/${e.id}/" target="_blank">Tablero</a></div></td></tr>`)
        .join("")}</tbody>`;
  } catch (error) {
    if (error.tipo === "conexion") vaciarInicio();
    else avisarError(error);
  }
}

function vaciarInicio() {
  document.getElementById("en-curso").innerHTML = `<p class="vacio">Sin datos: no hay conexión con la API.</p>`;
  document.getElementById("tabla-eventos").innerHTML = "";
}

alPerderConexion(vaciarInicio, cargarInicio);
cargarInicio();
