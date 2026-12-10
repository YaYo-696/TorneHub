/*
 * torneo.js — detalle de un torneo: inscripciones, botones de estado y,
 * según el formato, tabla de puntos, cuadro de eliminación o ranking por marca.
 */

const T = { torneo: null, inscripciones: [], tabla: null, partidas: [], jugadores: [], rondaVista: null };

const $ = (id) => document.getElementById(id);

async function cargarTorneo() {
  try {
    const torneo = await api(`/torneos/${TORNEO_ID}/`);
    const rondaTabla = torneo.formato === "por_marca" && T.rondaVista ? `?ronda=${T.rondaVista}` : "";
    const [inscripciones, tabla, partidas, espacios, jugadores] = await Promise.all([
      api(`/inscripciones/?torneo=${TORNEO_ID}`),
      api(`/torneos/${TORNEO_ID}/tabla/${rondaTabla}`),
      torneo.formato === "por_marca" ? [] : api(`/partidas/?torneo=${TORNEO_ID}`),
      api(`/espacios/?activo=true&disciplina=${torneo.disciplina}`),
      torneo.estado === "inscripciones_abiertas" ? api("/participantes/?rol=jugador&activo=true") : [],
    ]);
    Object.assign(T, { torneo, inscripciones, tabla, partidas, jugadores });
    PartidasUI.espacios = espacios;
    dibujar();
  } catch (error) {
    if (error.tipo === "conexion") vaciar();
    else avisarError(error);
  }
}

function vaciar() {
  $("t-nombre").textContent = "Torneo";
  $("t-detalle").textContent = "Sin datos: no hay conexión con la API.";
  $("t-acciones").innerHTML = "";
  $("t-campeon").innerHTML = "";
  $("tabla-inscripciones").innerHTML = "";
  $("competencia").innerHTML = "";
  $("form-inscribir").hidden = true;
}

function dibujar() {
  const t = T.torneo;
  document.title = `${t.nombre} · TorneoHub Campus`;
  $("t-nombre").textContent = t.nombre;
  $("t-detalle").innerHTML = `${esc(t.evento_nombre)} · ${esc(t.disciplina_nombre)} · ${esc(t.formato_nombre)} ·
    <span class="etiqueta ${t.estado}">${esc(t.estado_nombre)}</span>
    ${t.ronda_actual ? ` · Ronda ${t.ronda_actual}` : ""}
    ${t.marca ? `<br>${esc(t.marca.descripcion)}` : ""}`;
  dibujarAcciones();
  $("t-campeon").innerHTML = T.tabla.campeon
    ? `<div class="campeon">🏆 Campeón: ${esc(T.tabla.campeon.participante_nombre)}</div>`
    : "";
  dibujarInscripciones();
  if (t.formato === "por_puntos") dibujarPuntos();
  else if (t.formato === "eliminacion_directa") dibujarCuadro();
  else dibujarRanking();
}

// --- Botones de estado ------------------------------------------------------------------------

function dibujarAcciones() {
  const t = T.torneo;
  const botones = [];
  if (t.estado === "borrador") botones.push(`<button class="primario" data-t="abrir">Abrir inscripciones</button>`);
  if (t.estado === "inscripciones_abiertas") {
    botones.push(`<button data-t="borrador">Volver a borrador</button>`);
    botones.push(`<button class="primario" data-t="iniciar">Iniciar torneo</button>`);
  }
  if (t.estado === "en_curso") {
    botones.push(`<button class="primario" data-t="siguiente_ronda">${t.formato === "por_puntos" ? "Siguiente ronda" : "Cerrar ronda y avanzar"}</button>`);
    if (t.formato === "por_puntos") botones.push(`<button data-t="finalizar">Finalizar torneo</button>`);
  }
  botones.push(`<a class="boton" href="/tablero/${t.evento}/" target="_blank">Tablero del evento</a>`);
  $("t-acciones").innerHTML = botones.join("");
}

$("t-acciones").addEventListener("click", async (evento) => {
  const boton = evento.target.closest("[data-t]");
  if (!boton) return;
  const accion = boton.dataset.t;
  const textos = {
    iniciar: "¿Iniciar el torneo? Se cierran las inscripciones" + (T.torneo.formato === "eliminacion_directa" ? " y se arma el cuadro." : "."),
    siguiente_ronda: "¿Cerrar la ronda actual y avanzar?",
    finalizar: "¿Finalizar el torneo? El campeón será el primero de la tabla.",
  };
  if (textos[accion] && !confirm(textos[accion])) return;
  boton.disabled = true;
  try {
    if (accion === "abrir" || accion === "borrador") {
      const nuevo = accion === "abrir" ? "inscripciones_abiertas" : "borrador";
      await api(`/torneos/${TORNEO_ID}/`, { metodo: "PATCH", datos: { estado: nuevo } });
    } else {
      const r = await api(`/torneos/${TORNEO_ID}/${accion}/`, { metodo: "POST" });
      avisar(r.estado === "finalizado" ? "Torneo finalizado." : `Listo: ronda ${r.ronda_actual}.`);
      T.rondaVista = null;
    }
  } catch (error) {
    avisarError(error);
  }
  cargarTorneo();
});

// --- Inscripciones -------------------------------------------------------------------------------

function dibujarInscripciones() {
  const t = T.torneo;
  const vigentes = T.inscripciones.filter((i) => i.estado !== "cancelada");
  $("i-resumen").textContent = `· ${t.confirmados} confirmados de ${t.cupo_maximo} · ${vigentes.length} inscritos`;

  const formulario = $("form-inscribir");
  formulario.hidden = t.estado !== "inscripciones_abiertas";
  if (!formulario.hidden) {
    const inscritos = new Set(T.inscripciones.map((i) => i.participante));
    const libres = T.jugadores.filter((j) => !inscritos.has(j.id));
    $("i-participante").innerHTML =
      `<option value="">— Elige un jugador activo —</option>` +
      libres.map((j) => `<option value="${j.id}">${esc(j.nombre_completo)} · ${esc(j.rut)}</option>`).join("");
  }

  const muestraRonda = t.formato !== "por_puntos";
  const filas = T.inscripciones
    .map((i) => {
      const botones = [];
      if (i.estado !== "cancelada" && !i.check_in) botones.push(`<button class="chico ok" data-i="check_in" data-id="${i.id}">Check-in</button>`);
      if (i.estado === "pendiente") botones.push(`<button class="chico" data-i="confirmar" data-id="${i.id}">Confirmar</button>`);
      if (i.estado !== "cancelada") botones.push(`<button class="chico" data-i="cancelar" data-id="${i.id}">Cancelar</button>`);
      botones.push(`<button class="chico peligro" data-i="borrar" data-id="${i.id}">Borrar</button>`);
      return `<tr>
        <td style="width:90px"><input type="number" min="1" data-semilla="${i.id}" value="${i.semilla ?? ""}" ${t.estado !== "inscripciones_abiertas" && t.estado !== "borrador" ? "disabled" : ""}></td>
        <td><strong>${esc(i.participante_nombre)}</strong>${i.participante_alias ? ` <span class="suave">“${esc(i.participante_alias)}”</span>` : ""}<br><span class="suave">${esc(i.participante_rut)}</span></td>
        <td><span class="etiqueta ${i.estado}">${esc(i.estado_nombre)}</span></td>
        <td>${i.check_in ? "✔ Llegó" : "—"}</td>
        ${muestraRonda ? `<td class="numero">${i.ronda_alcanzada}</td>` : ""}
        <td><div class="acciones">${botones.join("")}</div></td>
      </tr>`;
    })
    .join("");
  $("tabla-inscripciones").innerHTML = `<thead><tr><th>Semilla</th><th>Jugador</th><th>Estado</th><th>Check-in</th>
      ${muestraRonda ? `<th class="numero">Ronda alcanzada</th>` : ""}<th></th></tr></thead>
    <tbody>${filas || `<tr><td colspan="6" class="vacio">Nadie inscrito todavía.</td></tr>`}</tbody>`;
}

$("form-inscribir").addEventListener("submit", async (evento) => {
  evento.preventDefault();
  $("i-error").textContent = "";
  const participante = Number($("i-participante").value) || null;
  const semilla = $("i-semilla").value ? Number($("i-semilla").value) : null;
  try {
    await api("/inscripciones/", { metodo: "POST", datos: { torneo: TORNEO_ID, participante, semilla } });
    $("i-semilla").value = "";
    avisar("Jugador inscrito.");
    cargarTorneo();
  } catch (error) {
    if (error.tipo !== "conexion") $("i-error").textContent = error.message;
  }
});

$("tabla-inscripciones").addEventListener("click", async (evento) => {
  const boton = evento.target.closest("[data-i]");
  if (!boton) return;
  const id = boton.dataset.id;
  const accion = boton.dataset.i;
  try {
    if (accion === "check_in") await api(`/inscripciones/${id}/check_in/`, { metodo: "POST" });
    if (accion === "confirmar") await api(`/inscripciones/${id}/`, { metodo: "PATCH", datos: { estado: "confirmada" } });
    if (accion === "cancelar") {
      if (!confirm("¿Cancelar esta inscripción?")) return;
      await api(`/inscripciones/${id}/`, { metodo: "PATCH", datos: { estado: "cancelada" } });
    }
    if (accion === "borrar") {
      if (!confirm("¿Borrar esta inscripción?")) return;
      await api(`/inscripciones/${id}/`, { metodo: "DELETE" });
    }
  } catch (error) {
    avisarError(error);
  }
  cargarTorneo();
});

$("tabla-inscripciones").addEventListener("change", async (evento) => {
  const campo = evento.target.closest("[data-semilla]");
  if (!campo) return;
  try {
    await api(`/inscripciones/${campo.dataset.semilla}/`, {
      metodo: "PATCH",
      datos: { semilla: campo.value ? Number(campo.value) : null },
    });
    avisar("Semilla guardada.");
  } catch (error) {
    avisarError(error);
    cargarTorneo();
  }
});

// --- Por puntos -------------------------------------------------------------------------------------

function dibujarPuntos() {
  const t = T.torneo;
  $("c-titulo").textContent = "Tabla de posiciones";
  const filas = T.tabla.filas
    .map((f) => `<tr><td class="numero">${f.posicion}</td><td>${esc(f.participante_nombre)}</td>
      <td class="numero">${f.pj}</td><td class="numero">${f.g}</td><td class="numero">${f.e}</td><td class="numero">${f.p}</td>
      <td class="numero"><strong>${String(f.pts).replace(".", ",")}</strong></td></tr>`)
    .join("");
  let html = `<div class="tabla-envoltura"><table><thead><tr><th class="numero">#</th><th>Jugador</th>
    <th class="numero">PJ</th><th class="numero">G</th><th class="numero">E</th><th class="numero">P</th><th class="numero">Pts</th></tr></thead>
    <tbody>${filas || `<tr><td colspan="7" class="vacio">Sin confirmados.</td></tr>`}</tbody></table></div>
    <p class="suave">Victoria 1 punto, empate 0,5 y pase libre 1.</p>`;

  if (t.estado === "en_curso") html += formularioNuevaPartida();
  html += partidasPorRonda();
  $("competencia").innerHTML = html;
  enlazarNuevaPartida();
}

function formularioNuevaPartida() {
  const t = T.torneo;
  const ocupados = new Set();
  T.partidas.filter((p) => p.ronda === t.ronda_actual).forEach((p) => { ocupados.add(p.jugador_a); ocupados.add(p.jugador_b); });
  const libres = T.inscripciones.filter((i) => i.estado === "confirmada" && !ocupados.has(i.id));
  const opciones = libres.map((i) => `<option value="${i.id}">${esc(i.participante_nombre)}</option>`).join("");
  const mesas = PartidasUI.espacios.map((e) => `<option value="${e.id}">${esc(e.nombre)}</option>`).join("");
  return `<h3>Nueva partida · ronda ${t.ronda_actual}</h3>
    <form class="filtros" id="form-partida">
      <div><label>Jugador A</label><select id="p-a"><option value="">—</option>${opciones}</select></div>
      <div><label>Jugador B</label><select id="p-b"><option value="">—</option>${opciones}</select></div>
      <div><label>Mesa</label><select id="p-mesa"><option value="">Sin mesa</option>${mesas}</select></div>
      <div><label>Hora</label><input id="p-hora" type="datetime-local"></div>
      <div><button class="primario" type="submit">Crear partida</button></div>
      <span class="error" id="p-error"></span>
    </form>
    <p class="suave">${libres.length} jugadores sin partida en esta ronda.</p>`;
}

function enlazarNuevaPartida() {
  const formulario = $("form-partida");
  if (!formulario) return;
  formulario.addEventListener("submit", async (evento) => {
    evento.preventDefault();
    $("p-error").textContent = "";
    const datos = {
      torneo: TORNEO_ID,
      ronda: T.torneo.ronda_actual,
      jugador_a: Number($("p-a").value) || null,
      jugador_b: Number($("p-b").value) || null,
      espacio: Number($("p-mesa").value) || null,
      hora_programada: deInputFecha($("p-hora").value),
    };
    try {
      await api("/partidas/", { metodo: "POST", datos });
      avisar("Partida creada.");
      cargarTorneo();
    } catch (error) {
      if (error.tipo !== "conexion") $("p-error").textContent = error.message;
    }
  });
}

function partidasPorRonda() {
  const rondas = {};
  T.partidas.forEach((p) => (rondas[p.ronda] = rondas[p.ronda] || []).push(p));
  return Object.keys(rondas)
    .sort((a, b) => b - a)
    .map((r) => `<h3>Ronda ${r}</h3><div class="rejilla">${rondas[r].map((p) => PartidasUI.tarjeta(p, { mostrarTorneo: false })).join("")}</div>`)
    .join("");
}

// --- Eliminación directa ---------------------------------------------------------------------------------

function dibujarCuadro() {
  $("c-titulo").textContent = "Cuadro de eliminación";
  if (!T.tabla.rondas.length) {
    $("competencia").innerHTML = `<p class="vacio">El cuadro se arma al iniciar el torneo (la semilla 1 contra la última...).</p>`;
    return;
  }
  const columnas = T.tabla.rondas
    .map((r) => `<div class="ronda"><h3>Ronda ${r.ronda}</h3>${r.partidas.map((p) => PartidasUI.tarjeta(p, { mostrarTorneo: false })).join("")}</div>`)
    .join("");
  $("competencia").innerHTML = `<div class="cuadro">${columnas}</div>`;
}

// --- Por marca (ranking) ------------------------------------------------------------------------------------

function dibujarRanking() {
  const t = T.torneo;
  const tabla = T.tabla;
  $("c-titulo").textContent = `Ranking · ronda ${tabla.ronda}`;
  const n = t.intentos || 0;
  const rondas = Array.from({ length: Math.max(t.ronda_actual, 1) }, (_, k) => k + 1);
  const editable = t.estado === "en_curso" && tabla.ronda === t.ronda_actual;
  const filas = tabla.filas
    .map((f) => {
      const celdas = [];
      for (let k = 1; k <= n; k++) {
        const i = f.intentos.find((x) => x.numero === k);
        celdas.push(`<td class="intento-celda numero">${i ? esc(i.texto) : "·"}</td>`);
      }
      const clasifica = tabla.clasifican_por_ronda && f.posicion <= tabla.clasifican_por_ronda;
      return `<tr>
        <td class="numero">${f.posicion}${clasifica && t.estado === "en_curso" ? " ✓" : ""}</td>
        <td><strong>${esc(f.participante_nombre)}</strong>${f.alias ? ` <span class="suave">“${esc(f.alias)}”</span>` : ""}</td>
        ${celdas.join("")}
        <td class="numero">${esc(f.mejor)}</td>
        <td class="numero"><strong>${esc(f.resultado)}</strong></td>
        <td>${editable ? `<button class="chico" data-cargar="${f.inscripcion}">Intentos</button>` : ""}</td>
      </tr>`;
    })
    .join("");
  const encabezadoIntentos = Array.from({ length: n }, (_, k) => `<th class="numero">${k + 1}</th>`).join("");
  $("competencia").innerHTML = `
    <div class="filtros"><div><label for="ronda-vista">Ronda</label>
      <select id="ronda-vista">${rondas.map((r) => `<option ${r === tabla.ronda ? "selected" : ""}>${r}</option>`).join("")}</select></div>
      <p class="suave">Clasifican ${tabla.clasifican_por_ronda} por ronda. ${esc(tabla.marca?.descripcion || "")}</p></div>
    <div class="tabla-envoltura"><table><thead><tr><th class="numero">#</th><th>Competidor</th>${encabezadoIntentos}
      <th class="numero">Mejor</th><th class="numero">Marca</th><th></th></tr></thead>
      <tbody>${filas || `<tr><td colspan="${n + 5}" class="vacio">Sin competidores en carrera.</td></tr>`}</tbody></table></div>`;

  $("ronda-vista").addEventListener("change", (e) => {
    T.rondaVista = Number(e.target.value);
    cargarTorneo();
  });
}

$("competencia").addEventListener("click", async (evento) => {
  const boton = evento.target.closest("[data-cargar]");
  if (!boton) return;
  const fila = T.tabla.filas.find((f) => f.inscripcion === Number(boton.dataset.cargar));
  await abrirIntentos({
    titulo: `Intentos de ${fila.participante_nombre} · ronda ${T.tabla.ronda}`,
    inscripcion: fila.inscripcion,
    ronda: T.tabla.ronda,
    regla: T.tabla.marca,
    existentes: fila.intentos,
  });
  cargarTorneo();
});

PartidasUI.enlazar($("competencia"), (id) => T.partidas.find((p) => p.id === id) || buscarEnCuadro(id), cargarTorneo);

function buscarEnCuadro(id) {
  for (const r of T.tabla?.rondas || []) {
    const p = r.partidas.find((x) => x.id === id);
    if (p) return p;
  }
  return null;
}

alPerderConexion(vaciar, cargarTorneo);
cargarTorneo();
