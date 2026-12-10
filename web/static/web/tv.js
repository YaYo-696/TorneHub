/*
 * tv.js — lo que corre en cada TV del evento.
 *
 * 1. La primera vez la TV pide un nombre ("Pantalla 01") y se registra con
 *    POST /api/pantallas/registrar/. El id queda guardado en este navegador.
 * 2. Después consulta GET /api/pantallas/{id}/vista/ cada 5 s y muestra lo que
 *    el organizador le asignó en el panel (Gestión → Pantallas): una mesa, un
 *    juego o el tablero general. Si nadie le asignó nada, muestra su nombre.
 * 3. Si se borran los datos del navegador, basta escribir el mismo nombre: se
 *    reconecta a la misma pantalla, no se crea otra.
 */

const CLAVE_TV = "torneohub_pantalla";
const $p = (id) => document.getElementById(id);
let relojVista = null;

function idGuardado() {
  if (PANTALLA_FIJA) return PANTALLA_FIJA;
  try {
    return Number(localStorage.getItem(CLAVE_TV)) || null;
  } catch (e) {
    return null;
  }
}

function guardarId(id) {
  try {
    localStorage.setItem(CLAVE_TV, String(id));
  } catch (e) {
    /* sin almacenamiento: queda solo mientras la página esté abierta */
  }
}

function olvidarId() {
  try {
    localStorage.removeItem(CLAVE_TV);
  } catch (e) {
    /* nada que borrar */
  }
}

// --- Registro ----------------------------------------------------------------------------------

function pantallaRegistro(mensaje = "") {
  clearInterval(relojVista);
  document.body.classList.add("modo-registro");
  $p("cabecera").hidden = true;
  $p("pie").textContent = "";
  $p("p-cuerpo").innerHTML = `<div class="registro">
    <img src="${esc(document.querySelector('link[rel="icon"]').href)}" alt="">
    <h1>Nueva pantalla</h1>
    <p class="detalle">Escribe un nombre para esta TV. Después, desde el panel (Gestión → Pantallas) decides qué muestra.</p>
    <form id="form-tv" autocomplete="off">
      <input id="nombre-tv" placeholder="Pantalla 01" maxlength="80" autofocus>
      <button>Registrar pantalla</button>
      <div class="error" id="error-tv">${esc(mensaje)}</div>
    </form>
  </div>`;
  const campo = $p("nombre-tv");
  campo.focus();
  $p("form-tv").addEventListener("submit", async (evento) => {
    evento.preventDefault();
    $p("error-tv").textContent = "";
    try {
      const p = await api("/pantallas/registrar/", { metodo: "POST", datos: { nombre: campo.value } });
      guardarId(p.id);
      iniciarVista(p.id);
    } catch (error) {
      $p("error-tv").textContent = error.tipo === "conexion" ? "Sin conexión con el servidor." : error.message;
    }
  });
}

// --- Vista ----------------------------------------------------------------------------------------

function iniciarVista(id) {
  document.body.classList.remove("modo-registro");
  $p("cabecera").hidden = false;
  clearInterval(relojVista);
  actualizarPantalla(id);
  relojVista = setInterval(() => actualizarPantalla(id), 5000);
}

function dibujarSinAsignar(d) {
  $p("p-titulo").textContent = d.pantalla.nombre;
  $p("p-detalle").textContent = "";
  $p("p-cuerpo").innerHTML = `<div class="espera">
    <div class="espera-nombre">${esc(d.pantalla.nombre)}</div>
    <div class="espera-texto">Esperando asignación</div>
    <div class="detalle">Asígnala desde el panel: Gestión → Pantallas. Esta TV cambiará sola.</div>
  </div>`;
}

function dibujarEvento(d) {
  $p("p-titulo").textContent = d.tablero.evento.nombre;
  $p("p-detalle").textContent = `Tablero general · ${d.tablero.evento.sede}`;
  $p("p-cuerpo").innerHTML = htmlTablero(d.tablero);
}

async function actualizarPantalla(id) {
  try {
    const d = await api(`/pantallas/${id}/vista/`);
    document.title = `${d.pantalla.nombre} · TorneoHub`;
    $p("p-nombre").textContent = d.pantalla.nombre + (d.pantalla.activa ? "" : " (desactivada)");
    if (d.sin_asignar) dibujarSinAsignar(d);
    else if (d.pantalla.tipo === "mesa") dibujarMesa(d);
    else if (d.pantalla.tipo === "juego") dibujarJuego(d);
    else dibujarEvento(d);
    $p("pie").innerHTML = `Actualizado ${new Date().toLocaleTimeString("es-CL")} · se actualiza solo cada 5 segundos` +
      (PANTALLA_FIJA ? "" : ` · <button class="cambiar" id="cambiar-tv">Esta TV es “${esc(d.pantalla.nombre)}” · cambiar</button>`);
    const cambiar = $p("cambiar-tv");
    if (cambiar) cambiar.addEventListener("click", () => {
      if (confirm("¿Registrar esta TV con otro nombre?")) {
        olvidarId();
        pantallaRegistro();
      }
    });
  } catch (error) {
    if (error.tipo === "conexion") vaciarPantalla();
    else if (error.status === 404 && !PANTALLA_FIJA) {
      // La borraron en el panel: se vuelve a registrar.
      olvidarId();
      pantallaRegistro("Esta pantalla ya no existe en el panel. Regístrala de nuevo.");
    } else {
      $p("p-cuerpo").innerHTML = `<div class="sin-asignar">${esc(error.message)}</div>`;
    }
  }
}

function vaciarPantalla() {
  $p("p-cuerpo").innerHTML = "";
  $p("pie").textContent = "Sin conexión: reintentando cada 5 segundos…";
}

function relojPantalla() {
  $p("reloj").textContent = new Date().toLocaleTimeString("es-CL", { hour: "2-digit", minute: "2-digit" });
}

// --- Mesa y juego --------------------------------------------------------------------------------

const ESTADO_TEXTO = { en_juego: "En juego", llamada: "Llamada a mesa", pendiente: "Pendiente", finalizada: "Finalizada" };

function marcasDe(p) {
  if (!p.es_por_marcas || !p.marcas || !p.marcas.a || !p.marcas.b) return "";
  const lado = (x, nombre) => `<div><div class="detalle">${esc(nombre)}</div>
    <div>${x.intentos.map((i) => esc(i.texto)).join(" · ") || "—"}</div>
    <div class="total">${esc(x.resultado)}</div></div>`;
  return `<div class="marcas-grandes">${lado(p.marcas.a, p.jugador_a_nombre)}${lado(p.marcas.b, p.jugador_b_nombre)}</div>`;
}

function resultadoCorto(p) {
  const r = p.resultado;
  if (!r) return "";
  const marcador = r.puntaje_a !== null && r.puntaje_b !== null ? ` · ${r.puntaje_a}-${r.puntaje_b}` : "";
  return r.ganador === null ? `Empate${marcador}` : `Gana ${esc(r.ganador_nombre)}${marcador}`;
}

function itemPartida(p, conMesa = true) {
  const clase = p.estado === "en_juego" ? "en-juego" : "";
  const detalle = [
    `Ronda ${p.ronda}`,
    conMesa ? esc(p.espacio_nombre || "Mesa por asignar") : esc(p.torneo_nombre),
    p.hora_programada && p.estado === "pendiente" ? hora(p.hora_programada) : "",
  ].filter(Boolean).join(" · ");
  return `<div class="item ${clase}">
    ${p.estado === "llamada" && conMesa ? `<div class="mesa">${esc(p.espacio_nombre || "")}</div>` : ""}
    <div class="jugadores">${esc(p.jugador_a_nombre)} <span class="detalle">vs</span> ${esc(p.jugador_b_nombre)}</div>
    <div class="detalle">${detalle}</div>
    ${p.estado === "finalizada" ? `<div class="ganador">${resultadoCorto(p)}</div>` : ""}
  </div>`;
}

// --- Mesa ---------------------------------------------------------------------------------------

function dibujarMesa(d) {
  $p("p-titulo").textContent = d.espacio.nombre;
  $p("p-detalle").textContent = [d.espacio.tipo, d.espacio.ubicacion].filter(Boolean).join(" · ");
  const a = d.actual;
  let ahora;
  if (a) {
    ahora = `<div class="ahora ${a.estado === "llamada" ? "llamada" : ""}">
      <div class="estado-grande">${a.estado === "llamada" ? "📣 Llamada a esta mesa" : "▶ En juego"}</div>
      <div class="detalle">${esc(a.torneo_nombre)} · Ronda ${a.ronda}${a.hora_inicio ? " · desde " + hora(a.hora_inicio) : ""}</div>
      <div class="jugador">${esc(a.jugador_a_nombre)}</div>
      <div class="versus">vs</div>
      <div class="jugador">${esc(a.jugador_b_nombre)}</div>
      ${marcasDe(a)}
    </div>`;
  } else {
    ahora = `<div class="ahora libre"><div class="estado-grande" style="color:#9fb3c8">Mesa libre</div>
      <div class="jugador">Esperando la siguiente partida</div></div>`;
  }
  const otras = d.otras_activas.length
    ? `<div class="detalle" style="margin-top:.6em">También asignada: ${d.otras_activas.map((p) => esc(p.jugador_a_nombre) + " vs " + esc(p.jugador_b_nombre)).join(", ")}</div>`
    : "";
  $p("p-cuerpo").innerHTML = `<div class="vista-mesa">
    <section>${ahora}${otras}</section>
    <section>
      <h2>A continuación</h2>
      <div class="lista">${d.siguientes.map((p) => itemPartida(p, false)).join("") || `<div class="vacio">Nada programado en esta mesa</div>`}</div>
      <h2 style="margin-top:1.2em">Últimos resultados aquí</h2>
      <div class="lista">${d.ultimas.map((p) => itemPartida(p, false)).join("") || `<div class="vacio">Todavía no hay resultados</div>`}</div>
    </section>
  </div>`;
}

// --- Juego (torneo) -------------------------------------------------------------------------------

function tablaPuntos(tabla) {
  const filas = tabla.filas
    .map((f) => `<tr><td>${f.posicion}</td><td>${esc(f.participante_nombre)}</td><td class="num">${f.pj}</td>
      <td class="num">${f.g}</td><td class="num">${f.e}</td><td class="num">${f.p}</td>
      <td class="num fuerte">${String(f.pts).replace(".", ",")}</td></tr>`)
    .join("");
  return `<h2>Tabla de posiciones</h2><table class="tabla-grande"><tr><th>#</th><th>Jugador</th><th class="num">PJ</th>
    <th class="num">G</th><th class="num">E</th><th class="num">P</th><th class="num">Pts</th></tr>${filas}</table>`;
}

function tablaRanking(tabla, intentos) {
  const encabezado = Array.from({ length: intentos }, (_, k) => `<th class="num">${k + 1}</th>`).join("");
  const filas = tabla.filas
    .map((f) => {
      const celdas = Array.from({ length: intentos }, (_, k) => {
        const i = f.intentos.find((x) => x.numero === k + 1);
        return `<td class="num">${i ? esc(i.texto) : "·"}</td>`;
      }).join("");
      const clasifica = tabla.clasifican_por_ronda && f.posicion <= tabla.clasifican_por_ronda;
      return `<tr class="${clasifica ? "clasifica" : ""}"><td>${f.posicion}</td><td>${esc(f.participante_nombre)}</td>
        ${celdas}<td class="num">${esc(f.mejor)}</td><td class="num fuerte">${esc(f.resultado)}</td></tr>`;
    })
    .join("");
  return `<h2>Ranking · ronda ${tabla.ronda} <span class="detalle">(clasifican ${tabla.clasifican_por_ronda})</span></h2>
    <table class="tabla-grande"><tr><th>#</th><th>Competidor</th>${encabezado}<th class="num">Mejor</th><th class="num">Marca</th></tr>${filas}</table>`;
}

function cuadro(tabla) {
  return `<h2>Cuadro</h2>${tabla.rondas
    .map((r) => `<div class="ronda-cuadro"><h3>Ronda ${r.ronda}</h3><div class="lista">${r.partidas
      .map((p) => `<div class="item ${p.estado === "en_juego" ? "en-juego" : ""}">
        <div class="jugadores">${esc(p.jugador_a_nombre)} <span class="detalle">vs</span> ${esc(p.jugador_b_nombre)}</div>
        <div class="detalle">${p.estado === "finalizada" ? `<span class="ganador">${resultadoCorto(p)}</span>` : ESTADO_TEXTO[p.estado]}</div></div>`)
      .join("")}</div></div>`)
    .join("") || `<div class="vacio">El cuadro se arma al iniciar el torneo</div>`}`;
}

function dibujarJuego(d) {
  const t = d.torneo;
  $p("p-titulo").textContent = t.nombre;
  $p("p-detalle").textContent = [t.disciplina_nombre, t.formato_nombre, t.ronda_actual ? `Ronda ${t.ronda_actual}` : "", t.estado_nombre]
    .filter(Boolean).join(" · ") + (t.marca ? ` — ${t.marca.descripcion}` : "");
  const campeon = d.tabla.campeon ? `<div class="campeon-grande">🏆 Campeón: ${esc(d.tabla.campeon.participante_nombre)}</div>` : "";

  let tabla = "";
  if (d.tabla.formato === "por_puntos") tabla = tablaPuntos(d.tabla);
  else if (d.tabla.formato === "por_marca") tabla = tablaRanking(d.tabla, t.intentos || 0);
  else tabla = cuadro(d.tabla);

  if (d.tabla.formato === "por_marca") {
    $p("p-cuerpo").innerHTML = `${campeon}<div class="vista-juego solo-tabla"><section>${tabla}</section></div>`;
    return;
  }
  const grupo = (estado) => d.partidas.filter((p) => p.estado === estado);
  const lista = (titulo, items) =>
    items.length ? `<h2>${titulo}</h2><div class="lista" style="margin-bottom:1em">${items.map((p) => itemPartida(p)).join("")}</div>` : "";
  const partidas =
    lista("📣 Llamados a mesa", grupo("llamada")) +
    lista("▶ En juego", grupo("en_juego")) +
    lista("Por jugar", grupo("pendiente")) +
    lista("✔ Terminadas en esta ronda", grupo("finalizada")) ||
    `<h2>Ronda ${t.ronda_actual}</h2><div class="vacio">Sin partidas en esta ronda</div>`;
  $p("p-cuerpo").innerHTML = `${campeon}<div class="vista-juego"><section>${partidas}</section><section>${tabla}</section></div>`;
}

// --- Arranque ----------------------------------------------------------------------------------------

alPerderConexion(() => {
  if (!document.body.classList.contains("modo-registro")) vaciarPantalla();
}, null);
relojPantalla();
setInterval(relojPantalla, 10000);
const inicial = idGuardado();
if (inicial) iniciarVista(inicial);
else pantallaRegistro();
