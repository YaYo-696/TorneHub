/*
 * app.js — App móvil de TorneoHub (una sola página, pantallas por rol).
 *
 * Entrada: la persona escribe su RUT -> GET /participantes/por_rut/?rut=
 * Con el "rol" de la respuesta se elige la pantalla:
 *   jugador -> #/agenda    juez -> #/arbitraje    portero -> #/ingreso
 * La sesión vive en sessionStorage: si se cierra la pestaña, vuelve a pedir el RUT.
 * El RUT NO es una contraseña (decisión del MVP, ver docs/defensa.md).
 */

const RUTA_POR_ROL = { jugador: "#/agenda", juez: "#/arbitraje", portero: "#/ingreso" };
const NOMBRE_ROL = { jugador: "Jugador", juez: "Juez", portero: "Portero" };
const CLAVE_SESION = "torneohub_sesion";

const vista = document.getElementById("vista");
const capa = document.getElementById("capa");
const barra = document.getElementById("barra");

// --- Sesión ------------------------------------------------------------------------------------

let sesionEnMemoria = null;

function sesion() {
  if (sesionEnMemoria) return sesionEnMemoria;
  try {
    sesionEnMemoria = JSON.parse(sessionStorage.getItem(CLAVE_SESION));
  } catch (e) {
    sesionEnMemoria = null;
  }
  return sesionEnMemoria;
}

function guardarSesion(participante) {
  sesionEnMemoria = participante;
  try {
    sessionStorage.setItem(CLAVE_SESION, JSON.stringify(participante));
  } catch (e) {
    /* sin almacenamiento: queda solo en memoria */
  }
}

function cerrarSesion() {
  sesionEnMemoria = null;
  try {
    sessionStorage.removeItem(CLAVE_SESION);
  } catch (e) {
    /* nada que borrar */
  }
  location.hash = "";
  mostrar();
}

document.getElementById("boton-salir").addEventListener("click", cerrarSesion);

// --- Pantalla actual, polling y "tirar para actualizar" ----------------------------------------------

const pantalla = { cargar: null, vaciar: null, reloj: null };

function usarPantalla(cargar, vaciar, cadaMs) {
  clearInterval(pantalla.reloj);
  pantalla.cargar = cargar;
  pantalla.vaciar = vaciar;
  pantalla.reloj = cadaMs
    ? setInterval(() => {
        if (capa.hidden && document.visibilityState === "visible") cargar();
      }, cadaMs)
    : null;
}

alPerderConexion(
  () => pantalla.vaciar && pantalla.vaciar(),
  () => pantalla.cargar && pantalla.cargar()
);

let tirarDesde = null;
window.addEventListener("touchstart", (e) => {
  tirarDesde = window.scrollY <= 0 && capa.hidden ? e.touches[0].clientY : null;
}, { passive: true });
window.addEventListener("touchmove", (e) => {
  const aviso = document.getElementById("tirar");
  if (tirarDesde !== null && aviso) aviso.classList.toggle("visible", e.touches[0].clientY - tirarDesde > 80);
}, { passive: true });
window.addEventListener("touchend", () => {
  const aviso = document.getElementById("tirar");
  if (aviso && aviso.classList.contains("visible")) {
    aviso.classList.remove("visible");
    if (pantalla.cargar) pantalla.cargar();
  }
  tirarDesde = null;
});

// --- Hoja inferior (confirmaciones) --------------------------------------------------------------------

function abrirHoja(html) {
  capa.innerHTML = `<div class="hoja">${html}</div>`;
  capa.hidden = false;
  return capa.firstElementChild;
}

function cerrarHoja() {
  capa.hidden = true;
  capa.innerHTML = "";
}

capa.addEventListener("click", (e) => {
  if (e.target === capa || e.target.closest("[data-cerrar]")) cerrarHoja();
});

// --- Utilidades ---------------------------------------------------------------------------------------------

function sinTildes(texto) {
  return String(texto || "").normalize("NFD").replace(/[̀-ͯ]/g, "").toLowerCase();
}

function formatearRut(texto) {
  const limpio = String(texto).toUpperCase().replace(/[^0-9K]/g, "");
  if (limpio.length < 2) return limpio;
  const cuerpo = limpio.slice(0, -1).replace(/K/g, "");
  const dv = limpio.slice(-1);
  return cuerpo.replace(/\B(?=(\d{3})+(?!\d))/g, ".") + "-" + dv;
}

function mensajeError(error) {
  if (error.tipo === "conexion") return "Sin conexión con el servidor.";
  return error.message;
}

function primerNombre(p) {
  return (p.alias || p.nombre_completo.split(" ")[0]).trim();
}

async function eventosEnCurso() {
  return api("/eventos/?estado=en_curso");
}

function selectorEvento(eventos, elegido) {
  if (eventos.length <= 1) return "";
  return `<label for="sel-evento">Evento</label><select id="sel-evento">
    ${eventos.map((e) => `<option value="${e.id}" ${e.id === elegido ? "selected" : ""}>${esc(e.nombre)}</option>`).join("")}
  </select>`;
}

/** Cada pantalla dibuja en un contenedor nuevo: así sus eventos se van con ella al cambiar. */
function nuevaRaiz() {
  const raiz = document.createElement("div");
  vista.replaceChildren(raiz);
  return raiz;
}

// --- Navegación --------------------------------------------------------------------------------------------------

function mostrar() {
  cerrarHoja();
  const p = sesion();
  if (!p) {
    barra.hidden = true;
    pantallaEntrada();
    return;
  }
  const ruta = RUTA_POR_ROL[p.rol];
  if (!ruta) {
    cerrarSesion();
    return;
  }
  if (location.hash !== ruta) {
    location.hash = ruta; // dispara hashchange -> mostrar()
    return;
  }
  barra.hidden = false;
  document.getElementById("barra-rol").textContent = NOMBRE_ROL[p.rol];
  document.getElementById("barra-nombre").textContent = p.nombre_completo;
  window.scrollTo(0, 0);
  if (p.rol === "jugador") pantallaJugador(p);
  if (p.rol === "juez") pantallaJuez(p);
  if (p.rol === "portero") pantallaPortero(p);
}

window.addEventListener("hashchange", mostrar);

// =====================================================================================================
// Entrada por RUT
// =====================================================================================================

function pantallaEntrada() {
  usarPantalla(null, null, 0);
  const icono = document.querySelector('link[rel="icon"]').href;
  const raiz = nuevaRaiz();
  raiz.innerHTML = `<div class="entrada">
    <img src="${esc(icono)}" alt="">
    <h1>TorneoHub Campus</h1>
    <p>Escribe tu RUT para ver tu jornada.</p>
    <form id="form-rut" autocomplete="off">
      <input id="rut" class="grande" placeholder="12.345.678-9" autocapitalize="characters" spellcheck="false">
      <button class="boton" id="boton-entrar">Entrar</button>
      <div class="error" id="error-rut"></div>
    </form>
  </div>`;
  const campo = document.getElementById("rut");
  campo.addEventListener("input", () => (campo.value = formatearRut(campo.value)));
  document.getElementById("form-rut").addEventListener("submit", async (e) => {
    e.preventDefault();
    const error = document.getElementById("error-rut");
    const boton = document.getElementById("boton-entrar");
    error.textContent = "";
    boton.disabled = true;
    try {
      const p = await api(`/participantes/por_rut/?rut=${encodeURIComponent(campo.value)}`);
      if (!p.activo) {
        error.textContent = "Tu acceso está desactivado. Acércate a la organización.";
      } else {
        guardarSesion(p);
        mostrar();
      }
    } catch (err) {
      if (err.status === 404) error.textContent = "RUT no registrado. Acércate a la organización.";
      else error.textContent = err.errores?.rut || mensajeError(err);
    } finally {
      boton.disabled = false;
    }
  });
}

// =====================================================================================================
// Jugador: agenda multi-torneo
// =====================================================================================================

function pantallaJugador(p) {
  const raiz = nuevaRaiz();
  raiz.innerHTML = `<div class="tirar" id="tirar">Suelta para actualizar</div>
    <h1>Hola, ${esc(primerNombre(p))}</h1>
    <div id="agenda"><p class="suave">Cargando tu agenda…</p></div>`;
  const zona = document.getElementById("agenda");

  async function cargar() {
    try {
      const agenda = await api(`/participantes/${p.id}/agenda/`);
      zona.innerHTML = htmlAgenda(agenda);
    } catch (error) {
      if (error.tipo === "conexion") vaciar();
      else zona.innerHTML = `<p class="error">${esc(error.message)}</p>`;
    }
  }
  function vaciar() {
    zona.innerHTML = `<p class="suave">Sin datos: no hay conexión con el servidor.</p>`;
  }
  usarPantalla(cargar, vaciar, 10000);
  cargar();
}

function htmlAgenda(agenda) {
  const mias = new Set(agenda.inscripciones.map((i) => i.id));
  const rival = (x) => (mias.has(x.jugador_a) ? x.jugador_b_nombre : x.jugador_a_nombre);
  const activas = agenda.partidas.filter((x) => x.estado === "llamada" || x.estado === "en_juego");
  const pendientes = agenda.partidas.filter((x) => x.estado === "pendiente");
  let html = "";

  html += activas
    .map((x) => `<div class="tarjeta llamado">
      <div class="cabeza"><span>${x.estado === "llamada" ? "📣 Te llaman a mesa" : "▶ Estás jugando"}</span><span>${esc(x.torneo_nombre)}</span></div>
      <div class="mesa">${esc(x.espacio_nombre || "Mesa por asignar")}</div>
      <div class="titulo">vs ${esc(rival(x))}</div>
      <div class="suave">Ronda ${x.ronda}</div>
    </div>`)
    .join("");

  html += `<h2>Próximas partidas</h2>`;
  html += pendientes.length
    ? pendientes
        .map((x) => `<div class="tarjeta">
          <div class="cabeza"><span>${esc(x.torneo_nombre)} · Ronda ${x.ronda}</span><span>${x.hora_programada ? hora(x.hora_programada) : ""}</span></div>
          <div class="titulo">vs ${esc(rival(x))}</div>
          <div class="suave">${esc(x.espacio_nombre || "Mesa por asignar")}</div></div>`)
        .join("")
    : `<p class="suave">No tienes partidas pendientes.</p>`;

  if (agenda.rankings.length) {
    html += `<h2>Rankings por marca</h2>`;
    html += agenda.rankings
      .map((r) => `<div class="tarjeta">
        <div class="cabeza"><span>${esc(r.torneo_nombre)}</span><span>Ronda ${r.ronda}</span></div>
        <div class="titulo">${r.posicion ? `Puesto ${r.posicion} de ${r.competidores}` : esc(r.resultado)}</div>
        <div>Marca: <strong>${esc(r.resultado)}</strong></div>
        <div class="suave">Intentos: ${r.intentos.map((i) => esc(i.texto)).join(" · ") || "—"} (${r.intentos.length}/${r.intentos_totales})</div>
      </div>`)
      .join("");
  }

  html += `<h2>Mis torneos</h2>`;
  html += agenda.inscripciones.length
    ? agenda.inscripciones
        .map((i) => `<div class="tarjeta"><div class="titulo">${esc(i.torneo_nombre)}</div>
          <span class="etiqueta ${i.estado === "confirmada" ? "ok" : "alerta"}">${esc(i.estado_nombre)}</span>
          ${i.check_in ? `<span class="etiqueta ok">Ingreso registrado</span>` : `<span class="etiqueta">Sin ingreso</span>`}</div>`)
        .join("")
    : `<p class="suave">No estás inscrito en torneos.</p>`;
  return html;
}

// =====================================================================================================
// Juez: partidas y marcas
// =====================================================================================================

function pantallaJuez(p) {
  const J = { eventos: [], evento: null, pestana: "partidas", partidas: [], torneos: [], torneo: null, tabla: null };
  const raiz = nuevaRaiz();
  raiz.innerHTML = `<div class="tirar" id="tirar">Suelta para actualizar</div>
    <div id="zona-evento"></div>
    <div class="pestanas"><button data-pestana="partidas" class="activa">Partidas</button><button data-pestana="marcas">Marcas</button></div>
    <div id="juez"><p class="suave">Cargando…</p></div>`;
  const zona = document.getElementById("juez");

  async function cargar() {
    try {
      if (!J.eventos.length) {
        J.eventos = await eventosEnCurso();
        J.evento = J.eventos[0]?.id || null;
        document.getElementById("zona-evento").innerHTML = selectorEvento(J.eventos, J.evento);
      }
      if (!J.evento) {
        zona.innerHTML = `<p class="suave">No hay eventos en curso.</p>`;
        return;
      }
      if (J.pestana === "partidas") {
        J.partidas = await api(`/partidas/?evento=${J.evento}&estado=llamada,en_juego`);
        zona.innerHTML = htmlPartidasJuez(J.partidas);
      } else {
        J.torneos = (await api(`/torneos/?evento=${J.evento}&estado=en_curso`)).filter((t) => t.formato === "por_marca");
        if (!J.torneos.find((t) => t.id === J.torneo)) J.torneo = J.torneos[0]?.id || null;
        J.tabla = J.torneo ? await api(`/torneos/${J.torneo}/tabla/`) : null;
        zona.innerHTML = htmlMarcasJuez(J);
      }
    } catch (error) {
      if (error.tipo === "conexion") vaciar();
      else zona.innerHTML = `<p class="error">${esc(error.message)}</p>`;
    }
  }
  function vaciar() {
    J.eventos = [];
    zona.innerHTML = `<p class="suave">Sin datos: no hay conexión con el servidor.</p>`;
  }

  raiz.addEventListener("change", (e) => {
    if (e.target.id === "sel-evento") {
      J.evento = Number(e.target.value);
      cargar();
    }
    if (e.target.id === "sel-torneo") {
      J.torneo = Number(e.target.value);
      cargar();
    }
  });

  raiz.addEventListener("click", async (e) => {
    const pest = e.target.closest("[data-pestana]");
    if (pest) {
      J.pestana = pest.dataset.pestana;
      raiz.querySelectorAll("[data-pestana]").forEach((b) => b.classList.toggle("activa", b === pest));
      zona.innerHTML = `<p class="suave">Cargando…</p>`;
      cargar();
      return;
    }
    const boton = e.target.closest("[data-j]");
    if (!boton) return;
    const accion = boton.dataset.j;
    if (accion === "competidor") {
      const fila = J.tabla.filas.find((f) => f.inscripcion === Number(boton.dataset.id));
      editorIntentos(p, {
        titulo: fila.participante_nombre,
        inscripcion: fila.inscripcion,
        partida: null,
        ronda: J.tabla.ronda,
        regla: J.tabla.marca,
        existentes: fila.intentos,
        alTerminar: cargar,
      });
      return;
    }
    const partida = J.partidas.find((x) => x.id === Number(boton.dataset.id));
    if (!partida) return;
    if (accion === "jugar") {
      try {
        await api(`/partidas/${partida.id}/`, { metodo: "PATCH", datos: { estado: "en_juego" } });
        avisar("Partida en juego.");
      } catch (error) {
        avisar(mensajeError(error), "error");
      }
      cargar();
    }
    if (accion === "resultado") hojaResultado(p, partida, cargar);
    if (accion === "intentosA" || accion === "intentosB") {
      const lado = accion === "intentosA" ? "a" : "b";
      editorIntentos(p, {
        titulo: lado === "a" ? partida.jugador_a_nombre : partida.jugador_b_nombre,
        inscripcion: lado === "a" ? partida.jugador_a : partida.jugador_b,
        partida: partida.id,
        ronda: partida.ronda,
        regla: partida.marcas.regla,
        existentes: partida.marcas[lado].intentos,
        alTerminar: cargar,
      });
    }
  });

  usarPantalla(cargar, vaciar, 10000);
  cargar();
}

function htmlPartidasJuez(partidas) {
  if (!partidas.length) return `<p class="suave">No hay partidas llamadas ni en juego.</p>`;
  return partidas
    .map((x) => {
      let cuerpo = "";
      if (x.estado === "llamada") {
        cuerpo = `<button class="boton ok" data-j="jugar" data-id="${x.id}">Pasar a en juego</button>`;
      } else if (x.es_por_marcas) {
        const a = x.marcas.a, b = x.marcas.b;
        cuerpo = `<div class="suave">A: ${a.intentos.map((i) => esc(i.texto)).join(" · ") || "—"} → <strong>${esc(a.resultado)}</strong></div>
          <div class="suave">B: ${b.intentos.map((i) => esc(i.texto)).join(" · ") || "—"} → <strong>${esc(b.resultado)}</strong></div>
          <div class="botones" style="margin-top:.7rem">
            <button class="boton" data-j="intentosA" data-id="${x.id}">Intentos A</button>
            <button class="boton" data-j="intentosB" data-id="${x.id}">Intentos B</button>
          </div>
          ${a.completo && b.completo ? `<button class="boton alerta" data-j="resultado" data-id="${x.id}">Empate total: desempatar</button>` : ""}`;
      } else {
        cuerpo = `<button class="boton ok" data-j="resultado" data-id="${x.id}">Cargar resultado</button>`;
      }
      return `<div class="tarjeta ${x.estado === "en_juego" ? "en-juego" : "llamado"}">
        <div class="cabeza"><span>${esc(x.espacio_nombre || "Sin mesa")}</span><span>${esc(x.torneo_nombre)} · R${x.ronda}</span></div>
        <div class="titulo">A: ${esc(x.jugador_a_nombre)}<br>B: ${esc(x.jugador_b_nombre)}</div>
        <span class="etiqueta ${x.estado === "en_juego" ? "ok" : "alerta"}">${esc(x.estado_nombre)}</span>
        ${cuerpo}
      </div>`;
    })
    .join("");
}

function htmlMarcasJuez(J) {
  if (!J.torneos.length) return `<p class="suave">No hay torneos por marca en curso. Los duelos por marcas se cargan desde la pestaña Partidas.</p>`;
  const selector = `<label for="sel-torneo">Torneo</label><select id="sel-torneo">
    ${J.torneos.map((t) => `<option value="${t.id}" ${t.id === J.torneo ? "selected" : ""}>${esc(t.nombre)}</option>`).join("")}</select>`;
  const t = J.tabla;
  const filas = t.filas
    .map((f) => `<button class="tarjeta" style="width:100%;text-align:left;color:inherit;font:inherit" data-j="competidor" data-id="${f.inscripcion}">
      <div class="cabeza"><span>#${f.posicion}</span><span>${f.intentos.length}/${t.marca.intentos} intentos</span></div>
      <div class="titulo">${esc(f.participante_nombre)}</div>
      <div class="suave">${f.intentos.map((i) => esc(i.texto)).join(" · ") || "Sin intentos"} → <strong>${esc(f.resultado)}</strong></div>
    </button>`)
    .join("");
  return `${selector}<p class="suave">Ronda ${t.ronda} · ${esc(t.marca.descripcion)}</p>${filas || `<p class="suave">Sin competidores.</p>`}`;
}

/** Hoja para cargar el resultado de una partida (o el desempate de un duelo por marcas). */
function hojaResultado(p, x, alTerminar) {
  const hoja = abrirHoja(`<h2 style="margin-top:0">Resultado · ${esc(x.espacio_nombre || "")}</h2>
    <div class="suave">${esc(x.torneo_nombre)} · Ronda ${x.ronda}</div>
    <button class="boton" data-ganador="a">Gana A: ${esc(x.jugador_a_nombre)}</button>
    <button class="boton" data-ganador="b">Gana B: ${esc(x.jugador_b_nombre)}</button>
    ${x.admite_empate ? `<button class="boton secundario" data-ganador="empate">Empate</button>` : ""}
    ${x.es_por_marcas ? "" : `<div class="botones" style="margin-top:.8rem">
      <div><label for="pa">Puntaje A (opcional)</label><input id="pa" inputmode="numeric" pattern="[0-9]*"></div>
      <div><label for="pb">Puntaje B (opcional)</label><input id="pb" inputmode="numeric" pattern="[0-9]*"></div></div>`}
    <div id="confirmar"></div>
    <div class="error" id="error-resultado"></div>
    <button class="boton secundario" data-cerrar>Cancelar</button>`);

  hoja.addEventListener("click", (e) => {
    const eleccion = e.target.closest("[data-ganador]");
    if (!eleccion) return;
    const lado = eleccion.dataset.ganador;
    const ganador = lado === "a" ? x.jugador_a : lado === "b" ? x.jugador_b : null;
    const texto = lado === "empate" ? "Empate" : `Gana ${lado === "a" ? x.jugador_a_nombre : x.jugador_b_nombre}`;
    hoja.querySelector("#confirmar").innerHTML = `<div class="tarjeta" style="margin-top:1rem">
      <div class="suave">¿Confirmas?</div><div class="titulo">${esc(texto)}</div>
      <button class="boton ok" id="enviar-resultado">Confirmar y enviar</button></div>`;
    hoja.querySelector("#enviar-resultado").addEventListener("click", async (ev) => {
      ev.target.disabled = true;
      const numero = (id) => {
        const v = hoja.querySelector(id)?.value.trim();
        return v ? Number(v) : null;
      };
      try {
        await api("/resultados/", {
          metodo: "POST",
          datos: {
            partida: x.id,
            ganador,
            puntaje_a: numero("#pa"),
            puntaje_b: numero("#pb"),
            registrado_por: p.nombre_completo,
            observaciones: x.es_por_marcas ? "Desempate del juez" : "",
          },
        });
        cerrarHoja();
        avisar("Resultado registrado.");
        alTerminar();
      } catch (error) {
        hoja.querySelector("#error-resultado").textContent = mensajeError(error);
        ev.target.disabled = false;
      }
    });
  });
}

/**
 * Editor de intentos 1..N con teclado numérico. Se escribe solo con dígitos:
 * con 2 decimales, 1234 = 12.34. Deja vacío un intento para borrarlo.
 */
function editorIntentos(p, { titulo, inscripcion, partida, ronda, regla, existentes, alTerminar }) {
  const porNumero = {};
  existentes.forEach((i) => (porNumero[i.numero] = i));
  const filas = [];
  for (let n = 1; n <= regla.intentos; n++) {
    const i = porNumero[n];
    filas.push(`<div class="intento" data-n="${n}">
      <div class="num">${n}</div>
      <input inputmode="numeric" pattern="[0-9]*" placeholder="${regla.decimales ? "1234" : "0"}" value="${i && !i.nulo ? i.valor : ""}" data-valor>
      <div class="toggles">
        ${regla.penalizacion ? `<button type="button" class="toggle ${i && i.penalizado ? "activo" : ""}" data-toggle="penalizado">+${esc(regla.penalizacion_texto)}</button>` : ""}
        <button type="button" class="toggle ${i && i.nulo ? "activo" : ""}" data-toggle="nulo">Nulo</button>
      </div>
      <div class="vista" data-vista>${i ? "Guardado: " + esc(i.texto) : ""}</div>
    </div>`);
  }
  const hoja = abrirHoja(`<h2 style="margin-top:0">${esc(titulo)}</h2>
    <p class="suave">Ronda ${ronda} · ${esc(regla.descripcion)}
      ${regla.decimales ? `<br>Escribe solo números: 1234 = ${deEscala(1234, regla.decimales)} ${esc(regla.unidad)}.` : ""}
      <br>Deja vacío un intento para borrarlo.</p>
    ${filas.join("")}
    <div class="error" id="error-intentos"></div>
    <button class="boton ok" id="guardar-intentos">Guardar intentos</button>
    <button class="boton secundario" data-cerrar>Cerrar</button>`);

  function vistaPrevia(fila) {
    const input = fila.querySelector("[data-valor]");
    const nulo = fila.querySelector('[data-toggle="nulo"]').classList.contains("activo");
    const penal = fila.querySelector('[data-toggle="penalizado"]')?.classList.contains("activo");
    const digitos = input.value.replace(/\D/g, "");
    input.value = digitos;
    input.disabled = nulo;
    const lugar = fila.querySelector("[data-vista]");
    if (nulo) lugar.textContent = "Nulo";
    else if (digitos) {
      const valor = parseInt(digitos, 10) + (penal ? regla.penalizacion : 0);
      lugar.textContent = `${deEscala(valor, regla.decimales)}${penal ? "+" : ""} ${regla.unidad || ""}`;
    } else lugar.textContent = porNumero[fila.dataset.n] ? "Se borrará" : "";
  }

  let confirmado = false;
  const botonGuardar = hoja.querySelector("#guardar-intentos");
  hoja.addEventListener("input", (e) => {
    const fila = e.target.closest(".intento");
    if (fila) vistaPrevia(fila);
    confirmado = false;
    botonGuardar.textContent = "Guardar intentos";
  });
  hoja.addEventListener("click", (e) => {
    const toggle = e.target.closest("[data-toggle]");
    if (!toggle) return;
    toggle.classList.toggle("activo");
    if (toggle.dataset.toggle === "nulo" && toggle.classList.contains("activo")) {
      toggle.parentElement.querySelector('[data-toggle="penalizado"]')?.classList.remove("activo");
    }
    vistaPrevia(toggle.closest(".intento"));
    confirmado = false;
    botonGuardar.textContent = "Guardar intentos";
  });

  botonGuardar.addEventListener("click", async () => {
    // Confirmación antes de enviar: el primer toque pide revisar, el segundo envía.
    if (!confirmado) {
      confirmado = true;
      botonGuardar.textContent = "Revisa las marcas y toca otra vez para confirmar";
      return;
    }
    botonGuardar.disabled = true;
    let errores = 0;
    for (const fila of hoja.querySelectorAll(".intento")) {
      const numero = Number(fila.dataset.n);
      const existente = porNumero[numero];
      const digitos = fila.querySelector("[data-valor]").value;
      const nulo = fila.querySelector('[data-toggle="nulo"]').classList.contains("activo");
      const penalizado = fila.querySelector('[data-toggle="penalizado"]')?.classList.contains("activo") || false;
      const valor = nulo || !digitos ? null : parseInt(digitos, 10);
      const vacio = !nulo && valor === null;
      const lugar = fila.querySelector("[data-vista]");
      try {
        if (existente && vacio) {
          await api(`/intentos/${existente.id}/`, { metodo: "DELETE" });
          delete porNumero[numero];
          lugar.textContent = "Borrado";
        } else if (existente) {
          if (existente.valor !== valor || existente.nulo !== nulo || existente.penalizado !== penalizado) {
            const r = await api(`/intentos/${existente.id}/`, { metodo: "PATCH", datos: { valor, nulo, penalizado } });
            porNumero[numero] = r;
            lugar.textContent = `✔ ${r.texto}`;
          }
        } else if (!vacio) {
          const datos = { inscripcion, ronda, numero, valor, nulo, penalizado, registrado_por: p.nombre_completo };
          if (partida) datos.partida = partida;
          const r = await api("/intentos/", { metodo: "POST", datos });
          porNumero[numero] = r;
          lugar.textContent = `✔ ${r.texto}`;
        }
      } catch (error) {
        errores++;
        lugar.textContent = `✖ ${mensajeError(error)}`;
        if (error.tipo === "conexion") break;
      }
    }
    botonGuardar.disabled = false;
    confirmado = false;
    botonGuardar.textContent = "Guardar intentos";
    if (errores) {
      hoja.querySelector("#error-intentos").textContent = "Algunos intentos no se guardaron: revisa los mensajes.";
    } else {
      cerrarHoja();
      avisar("Intentos guardados.");
      alTerminar();
    }
  });
}

// =====================================================================================================
// Portero: control de ingreso
// =====================================================================================================

function pantallaPortero(p) {
  const P = { eventos: [], evento: null, lista: [], filtro: "por_ingresar" };
  const raiz = nuevaRaiz();
  raiz.innerHTML = `<div class="tirar" id="tirar">Suelta para actualizar</div>
    <div id="zona-evento"></div>
    <div class="tarjeta contador"><div class="numeros" id="contador">– / –</div><div class="suave">jugadores ingresaron</div></div>
    <div class="pestanas"><button data-filtro="por_ingresar" class="activa">Por ingresar</button><button data-filtro="ingresaron">Ingresaron</button></div>
    <input id="buscar" placeholder="Nombre, alias o RUT" autocomplete="off" spellcheck="false">
    <div id="lista" style="margin-top:.8rem"><p class="suave">Cargando…</p></div>`;
  const zona = document.getElementById("lista");
  const buscar = document.getElementById("buscar");

  async function cargar() {
    try {
      if (!P.eventos.length) {
        P.eventos = await eventosEnCurso();
        P.evento = P.eventos[0]?.id || null;
        document.getElementById("zona-evento").innerHTML = selectorEvento(P.eventos, P.evento);
      }
      if (!P.evento) {
        zona.innerHTML = `<p class="suave">No hay eventos en curso.</p>`;
        return;
      }
      P.lista = await api(`/eventos/${P.evento}/asistencia/`);
      dibujar();
    } catch (error) {
      if (error.tipo === "conexion") vaciar();
      else zona.innerHTML = `<p class="error">${esc(error.message)}</p>`;
    }
  }
  function vaciar() {
    P.eventos = [];
    P.lista = [];
    document.getElementById("contador").textContent = "– / –";
    zona.innerHTML = `<p class="suave">Sin datos: no hay conexión con el servidor.</p>`;
  }

  function coincide(persona, texto) {
    const limpio = texto.trim();
    if (!limpio) return true;
    const digitos = limpio.replace(/[.\-\s]/g, "");
    if (/^\d+[kK]?$/.test(digitos)) {
      return digitos.length >= 3 && persona.rut.replace("-", "").toUpperCase().includes(digitos.toUpperCase());
    }
    const donde = sinTildes(`${persona.nombre_completo} ${persona.alias}`);
    return sinTildes(limpio).split(/\s+/).every((palabra) => donde.includes(palabra));
  }

  function dibujar() {
    const ingresaron = P.lista.filter((x) => x.ingresado).length;
    document.getElementById("contador").textContent = `${ingresaron} / ${P.lista.length}`;
    const visibles = P.lista
      .filter((x) => (P.filtro === "ingresaron" ? x.ingresado : !x.ingresado))
      .filter((x) => coincide(x, buscar.value));
    zona.innerHTML = visibles.length
      ? visibles
          .map((x) => `<div class="tarjeta persona">
            <div>
              <div class="nombre">${esc(x.nombre_completo)}${x.alias ? ` <span class="suave">“${esc(x.alias)}”</span>` : ""}</div>
              <div class="suave chico">${esc(x.rut)} · ${x.torneos.map((t) => esc(t.torneo_nombre)).join(", ")}</div>
              ${x.activo ? "" : `<span class="etiqueta alerta">Inactivo</span>`}
            </div>
            ${x.ingresado
              ? `<span class="etiqueta ok">Ingresó</span>`
              : `<button class="boton mini ok" data-ingreso="${x.id}">Registrar ingreso</button>`}
          </div>`)
          .join("")
      : `<p class="suave">${buscar.value ? "Nadie coincide con la búsqueda." : "No hay nadie en esta lista."}</p>`;
  }

  buscar.addEventListener("input", dibujar);

  raiz.addEventListener("change", (e) => {
    if (e.target.id === "sel-evento") {
      P.evento = Number(e.target.value);
      cargar();
    }
  });

  raiz.addEventListener("click", (e) => {
    const filtro = e.target.closest("[data-filtro]");
    if (filtro) {
      P.filtro = filtro.dataset.filtro;
      raiz.querySelectorAll("[data-filtro]").forEach((b) => b.classList.toggle("activa", b === filtro));
      dibujar();
      return;
    }
    const boton = e.target.closest("[data-ingreso]");
    if (boton) confirmarIngreso(P.lista.find((x) => x.id === Number(boton.dataset.ingreso)));
  });

  function confirmarIngreso(persona) {
    const hoja = abrirHoja(`<div class="confirmacion">
      <div class="suave">Registrar ingreso de</div>
      <div class="nombre-grande">${esc(persona.nombre_completo)}</div>
      <div class="suave">${esc(persona.rut)}${persona.alias ? ` · “${esc(persona.alias)}”` : ""}</div>
      <h2>Sus torneos</h2>
      <ul>${persona.torneos.map((t) => `<li>${esc(t.torneo_nombre)}</li>`).join("")}</ul>
      <button class="boton ok" id="marcar">Marcar ingreso</button>
      <button class="boton secundario" data-cerrar>Cancelar</button>
      <div class="error" id="error-ingreso"></div></div>`);
    hoja.querySelector("#marcar").addEventListener("click", async (ev) => {
      ev.target.disabled = true;
      try {
        const r = await api(`/eventos/${P.evento}/registrar_ingreso/`, {
          metodo: "POST",
          datos: { participante: persona.id },
        });
        mostrarResultadoIngreso(r);
      } catch (error) {
        hoja.querySelector("#error-ingreso").textContent = mensajeError(error);
        ev.target.disabled = false;
      }
    });
  }

  function mostrarResultadoIngreso(r) {
    const hoja = abrirHoja(`<div class="confirmacion">
      <div class="suave">Ingreso registrado</div>
      <div class="nombre-grande">✔ ${esc(r.nombre_completo)}</div>
      <ul class="resultado-ingreso">${r.torneos
        .map((t) => `<li>${t.ok ? "✔" : "✖"} <strong>${esc(t.torneo_nombre)}</strong> — ${esc(t.detalle)}</li>`)
        .join("")}</ul>
      <button class="boton" id="siguiente">Siguiente</button></div>`);
    hoja.querySelector("#siguiente").addEventListener("click", () => {
      cerrarHoja();
      buscar.value = "";
      cargar();
      buscar.focus();
    });
  }

  usarPantalla(cargar, vaciar, 10000);
  cargar();
}

// --- Arranque -----------------------------------------------------------------------------------------------------
mostrar();
