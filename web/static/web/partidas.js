/*
 * partidas.js — vista kanban de partidas por estado, con polling cada 10 s.
 */

const K = { partidas: [], eventos: [], torneos: [] };
const COLUMNAS = [
  ["pendiente", "Pendientes"],
  ["llamada", "Llamadas a mesa"],
  ["en_juego", "En juego"],
  ["finalizada", "Finalizadas (últimas 15)"],
];
const kanban = document.getElementById("kanban");
const selEvento = document.getElementById("f-evento");
const selTorneo = document.getElementById("f-torneo");

async function iniciarKanban() {
  try {
    K.eventos = await api("/eventos/");
  } catch (error) {
    if (error.tipo === "conexion") vaciarKanban();
    return;
  }
  const preferido = K.eventos.find((e) => e.estado === "en_curso") || K.eventos[0];
  selEvento.innerHTML = K.eventos
    .map((e) => `<option value="${e.id}" ${preferido && e.id === preferido.id ? "selected" : ""}>${esc(e.nombre)} (${esc(e.estado_nombre)})</option>`)
    .join("");
  await cargarTorneos();
  cargarKanban();
}

async function cargarTorneos() {
  if (!selEvento.value) return;
  document.getElementById("enlace-tablero").href = `/tablero/${selEvento.value}/`;
  try {
    K.torneos = (await api(`/torneos/?evento=${selEvento.value}`)).filter((t) => t.formato !== "por_marca");
    selTorneo.innerHTML =
      `<option value="">Todos</option>` + K.torneos.map((t) => `<option value="${t.id}">${esc(t.nombre)}</option>`).join("");
  } catch (error) {
    avisarError(error);
  }
}

async function cargarKanban() {
  if (!selEvento.value) {
    kanban.innerHTML = `<p class="vacio">No hay eventos.</p>`;
    return;
  }
  let ruta = `/partidas/?evento=${selEvento.value}`;
  if (selTorneo.value) ruta += `&torneo=${selTorneo.value}`;
  try {
    const [partidas, espacios] = await Promise.all([api(ruta), api("/espacios/?activo=true")]);
    // Solo las mesas que aceptan la disciplina se ofrecen en cada tarjeta (la API igual lo valida).
    PartidasUI.espacios = espacios;
    K.partidas = partidas;
    dibujarKanban();
  } catch (error) {
    if (error.tipo === "conexion") vaciarKanban();
    else avisarError(error);
  }
}

function dibujarKanban() {
  kanban.innerHTML = COLUMNAS.map(([estado, titulo]) => {
    let lista = K.partidas.filter((p) => p.estado === estado);
    if (estado === "finalizada") {
      lista = lista
        .filter((p) => p.jugador_b) // los pases libres no se muestran
        .sort((a, b) => (b.hora_fin || "").localeCompare(a.hora_fin || ""))
        .slice(0, 15);
    }
    return `<div class="columna"><h3>${titulo}<span class="suave">${lista.length}</span></h3>
      ${lista.map((p) => PartidasUI.tarjeta(p)).join("") || `<p class="suave" style="padding:.3rem">Nada aquí.</p>`}</div>`;
  }).join("");
}

function vaciarKanban() {
  K.partidas = [];
  kanban.innerHTML = `<p class="vacio">Sin datos: no hay conexión con la API.</p>`;
}

selEvento.addEventListener("change", async () => {
  await cargarTorneos();
  cargarKanban();
});
selTorneo.addEventListener("change", cargarKanban);
PartidasUI.enlazar(kanban, (id) => K.partidas.find((p) => p.id === id), cargarKanban);

// Polling cada 10 s, salvo que haya un diálogo abierto.
setInterval(() => {
  if (!document.querySelector("dialog[open]")) cargarKanban();
}, 10000);

alPerderConexion(vaciarKanban, iniciarKanban);
iniciarKanban();
