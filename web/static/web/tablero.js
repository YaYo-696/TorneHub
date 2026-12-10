/*
 * tablero.js — pantalla del hall. Consulta GET /api/tablero/?evento= cada 5 s.
 * El HTML lo arma htmlTablero() de tablero_ui.js. Si la API se cae, se vacía
 * todo y aparece el banner rojo.
 */

async function actualizar() {
  try {
    const d = await api(`/tablero/?evento=${EVENTO_ID}`);
    document.getElementById("evento").textContent = d.evento.nombre;
    document.getElementById("tablero").innerHTML = htmlTablero(d);
    document.getElementById("pie").textContent = `Actualizado ${new Date().toLocaleTimeString("es-CL")} · se actualiza solo cada 5 segundos`;
  } catch (error) {
    if (error.tipo === "conexion") vaciar();
    else document.getElementById("pie").textContent = error.message;
  }
}

function vaciar() {
  document.getElementById("tablero").innerHTML = "";
  document.getElementById("pie").textContent = "Sin conexión: reintentando cada 5 segundos…";
}

function reloj() {
  document.getElementById("reloj").textContent = new Date().toLocaleTimeString("es-CL", { hour: "2-digit", minute: "2-digit" });
}

alPerderConexion(vaciar, null);
reloj();
setInterval(reloj, 10000);
actualizar();
setInterval(actualizar, 5000);
