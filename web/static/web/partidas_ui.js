/*
 * partidas_ui.js — tarjetas de partida y carga de intentos.
 * Lo usan el kanban de Partidas y el detalle de cada torneo.
 */

const REGISTRADO_POR = "Organización (panel)";

const PartidasUI = {
  espacios: [],

  async cargarEspacios() {
    this.espacios = await api("/espacios/?activo=true");
  },

  /** HTML de una partida con sus botones según el estado. */
  tarjeta(p, { mostrarTorneo = true } = {}) {
    const res = p.resultado;
    const ganaA = res && res.ganador === p.jugador_a;
    const ganaB = res && p.jugador_b && res.ganador === p.jugador_b;
    const marcador =
      res && res.puntaje_a !== null && res.puntaje_b !== null ? ` <small>(${res.puntaje_a} - ${res.puntaje_b})</small>` : "";
    const empate = res && res.ganador === null ? " <small>· empate</small>" : "";
    let marcas = "";
    if (p.es_por_marcas && p.marcas && p.jugador_b) {
      const a = p.marcas.a, b = p.marcas.b;
      marcas = `<div class="marcas">A: ${a.intentos.map((i) => esc(i.texto)).join(" · ") || "—"} → <strong>${esc(a.resultado)}</strong><br>
                B: ${b.intentos.map((i) => esc(i.texto)).join(" · ") || "—"} → <strong>${esc(b.resultado)}</strong></div>`;
    }
    let mesa = "";
    if (p.estado !== "finalizada") {
      const opciones = this.espacios
        .map((e) => `<option value="${e.id}" ${e.id === p.espacio ? "selected" : ""}>${esc(e.nombre)}</option>`)
        .join("");
      mesa = `<select data-mesa="${p.id}" title="Mesa"><option value="">Sin mesa</option>${opciones}</select>`;
    }
    const botones = [];
    if (p.estado === "pendiente") botones.push(`<button class="chico" data-accion="llamar" data-id="${p.id}">Llamar a mesa</button>`);
    if (p.estado === "pendiente" || p.estado === "llamada")
      botones.push(`<button class="chico ok" data-accion="jugar" data-id="${p.id}">En juego</button>`);
    if (p.estado === "en_juego" && !p.es_por_marcas) {
      botones.push(`<button class="chico" data-accion="ganaA" data-id="${p.id}">Gana A</button>`);
      botones.push(`<button class="chico" data-accion="ganaB" data-id="${p.id}">Gana B</button>`);
      if (p.admite_empate) botones.push(`<button class="chico" data-accion="empate" data-id="${p.id}">Empate</button>`);
    }
    if (p.es_por_marcas && p.jugador_b && (p.estado === "en_juego" || p.estado === "finalizada")) {
      botones.push(`<button class="chico" data-accion="intentosA" data-id="${p.id}">Intentos A</button>`);
      botones.push(`<button class="chico" data-accion="intentosB" data-id="${p.id}">Intentos B</button>`);
      const empateMarcas = p.estado === "en_juego" && p.marcas?.a?.completo && p.marcas?.b?.completo;
      if (empateMarcas) {
        botones.push(`<button class="chico" data-accion="ganaA" data-id="${p.id}">Desempate: A</button>`);
        botones.push(`<button class="chico" data-accion="ganaB" data-id="${p.id}">Desempate: B</button>`);
      }
    }
    if (p.estado === "finalizada" && res && p.jugador_b && !p.es_por_marcas)
      botones.push(`<button class="chico peligro" data-accion="deshacer" data-id="${p.id}">Borrar resultado</button>`);

    return `<div class="partida ${p.estado}">
      <div class="cabeza"><span>${mostrarTorneo ? esc(p.torneo_nombre) + " · " : ""}Ronda ${p.ronda}</span>
        <span>${p.hora_programada ? hora(p.hora_programada) : ""} ${p.espacio_nombre ? "· " + esc(p.espacio_nombre) : ""}</span></div>
      <div class="vs"><span class="${ganaA ? "ganador" : ""}">A: ${esc(p.jugador_a_nombre)}</span><br>
        <span class="${ganaB ? "ganador" : ""}">B: ${esc(p.jugador_b_nombre)}</span>${marcador}${empate}</div>
      ${marcas}
      <div class="acciones">${mesa}${botones.join("")}</div>
    </div>`;
  },

  /** Conecta los botones de las tarjetas dentro de `contenedor`. */
  enlazar(contenedor, buscarPartida, recargar) {
    contenedor.addEventListener("change", async (evento) => {
      const select = evento.target.closest("[data-mesa]");
      if (!select) return;
      const espacio = select.value ? Number(select.value) : null;
      try {
        await api(`/partidas/${select.dataset.mesa}/`, { metodo: "PATCH", datos: { espacio } });
        avisar("Mesa asignada.");
      } catch (error) {
        avisarError(error);
      }
      recargar();
    });

    contenedor.addEventListener("click", async (evento) => {
      const boton = evento.target.closest("[data-accion]");
      if (!boton) return;
      const p = buscarPartida(Number(boton.dataset.id));
      if (!p) return;
      const accion = boton.dataset.accion;
      try {
        if (accion === "llamar") await api(`/partidas/${p.id}/`, { metodo: "PATCH", datos: { estado: "llamada" } });
        if (accion === "jugar") await api(`/partidas/${p.id}/`, { metodo: "PATCH", datos: { estado: "en_juego" } });
        if (accion === "ganaA" || accion === "ganaB" || accion === "empate") {
          const ganador = accion === "ganaA" ? p.jugador_a : accion === "ganaB" ? p.jugador_b : null;
          const nombre = accion === "empate" ? "empate" : `gana ${accion === "ganaA" ? p.jugador_a_nombre : p.jugador_b_nombre}`;
          if (!confirm(`¿Registrar resultado: ${nombre}?`)) return;
          await api("/resultados/", {
            metodo: "POST",
            datos: { partida: p.id, ganador, registrado_por: REGISTRADO_POR, observaciones: p.es_por_marcas ? "Desempate del juez" : "" },
          });
        }
        if (accion === "deshacer") {
          if (!confirm("¿Borrar el resultado? La partida vuelve a 'en juego'.")) return;
          await api(`/resultados/${p.resultado.id}/`, { metodo: "DELETE" });
        }
        if (accion === "intentosA" || accion === "intentosB") {
          const lado = accion === "intentosA" ? "a" : "b";
          await abrirIntentos({
            titulo: `Intentos de ${lado === "a" ? p.jugador_a_nombre : p.jugador_b_nombre}`,
            inscripcion: lado === "a" ? p.jugador_a : p.jugador_b,
            partida: p.id,
            ronda: p.ronda,
            regla: p.marcas.regla,
            existentes: p.marcas[lado].intentos,
          });
        }
        recargar();
      } catch (error) {
        avisarError(error);
        recargar();
      }
    });
  },
};

/**
 * Diálogo para cargar, corregir o borrar los intentos 1..N de un competidor.
 * Devuelve una promesa que se resuelve al cerrar el diálogo.
 */
function abrirIntentos({ titulo, inscripcion, partida = null, ronda, regla, existentes }) {
  return new Promise((resolver) => {
    const dialogo = document.createElement("dialog");
    const porNumero = {};
    existentes.forEach((i) => (porNumero[i.numero] = i));
    const filas = [];
    for (let n = 1; n <= regla.intentos; n++) {
      const i = porNumero[n];
      filas.push(`<tr data-numero="${n}">
        <td>${n}</td>
        <td><input data-valor inputmode="decimal" placeholder="${regla.decimales ? "12.34" : "0"}" value="${i && !i.nulo ? esc(deEscala(i.valor, regla.decimales)) : ""}"></td>
        ${regla.penalizacion ? `<td><input type="checkbox" data-penalizado ${i && i.penalizado ? "checked" : ""}></td>` : ""}
        <td><input type="checkbox" data-nulo ${i && i.nulo ? "checked" : ""}></td>
        <td class="suave" data-estado>${i ? esc(i.texto) : ""}</td>
      </tr>`);
    }
    dialogo.innerHTML = `<form method="dialog">
      <div class="dialogo-cuerpo">
        <h2>${esc(titulo)}</h2>
        <p class="suave">${esc(regla.descripcion)} Unidad: ${esc(regla.unidad || "—")}.
          ${regla.decimales ? `Escribe con punto (12.34) o sin él (1234 = ${deEscala(1234, regla.decimales)}).` : ""}
          Deja vacío un intento para borrarlo.</p>
        <table><thead><tr><th>#</th><th>Marca</th>${regla.penalizacion ? `<th>+${esc(regla.penalizacion_texto)}</th>` : ""}<th>Nulo</th><th></th></tr></thead>
          <tbody>${filas.join("")}</tbody></table>
        <div class="error-form" hidden data-error-general></div>
      </div>
      <div class="dialogo-pie"><button type="button" data-cerrar>Cerrar</button><button type="submit" class="primario">Guardar intentos</button></div>
    </form>`;
    document.body.appendChild(dialogo);
    const cerrar = () => {
      dialogo.close();
      dialogo.remove();
      resolver();
    };
    dialogo.querySelector("[data-cerrar]").addEventListener("click", cerrar);
    dialogo.addEventListener("cancel", cerrar);

    dialogo.querySelector("form").addEventListener("submit", async (evento) => {
      evento.preventDefault();
      let errores = 0;
      for (const fila of dialogo.querySelectorAll("tr[data-numero]")) {
        const numero = Number(fila.dataset.numero);
        const existente = porNumero[numero];
        const texto = fila.querySelector("[data-valor]").value;
        const nulo = fila.querySelector("[data-nulo]").checked;
        const penalizado = fila.querySelector("[data-penalizado]")?.checked || false;
        const lugar = fila.querySelector("[data-estado]");
        const valor = nulo ? null : aEscala(texto, regla.decimales);
        if (!nulo && texto.trim() !== "" && valor === null) {
          lugar.textContent = "Número inválido";
          errores++;
          continue;
        }
        const vacio = !nulo && valor === null;
        try {
          if (existente && vacio) {
            await api(`/intentos/${existente.id}/`, { metodo: "DELETE" });
            delete porNumero[numero];
            lugar.textContent = "Borrado";
          } else if (existente) {
            const cambio = existente.valor !== valor || existente.nulo !== nulo || existente.penalizado !== penalizado;
            if (cambio) {
              const r = await api(`/intentos/${existente.id}/`, { metodo: "PATCH", datos: { valor, nulo, penalizado } });
              porNumero[numero] = r;
              lugar.textContent = `✔ ${r.texto}`;
            }
          } else if (!vacio) {
            const datos = { inscripcion, ronda, numero, valor, nulo, penalizado, registrado_por: REGISTRADO_POR };
            if (partida) datos.partida = partida;
            const r = await api("/intentos/", { metodo: "POST", datos });
            porNumero[numero] = r;
            lugar.textContent = `✔ ${r.texto}`;
          }
        } catch (error) {
          errores++;
          lugar.textContent = error.message;
          if (error.tipo === "conexion") break;
        }
      }
      if (!errores) cerrar();
      else {
        const general = dialogo.querySelector("[data-error-general]");
        general.textContent = "Algunos intentos no se guardaron: revisa los mensajes.";
        general.hidden = false;
      }
    });
    dialogo.showModal();
  });
}
