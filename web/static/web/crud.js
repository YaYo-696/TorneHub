/*
 * crud.js — pantalla genérica de listar, crear, editar (PATCH) y borrar.
 * La configuración de cada recurso está en recursos.js.
 */

const config = RECURSOS[RECURSO];
const estado = { filas: [], editando: null, opciones: {} };

const tabla = document.getElementById("tabla");
const dialogo = document.getElementById("dialogo");
const formulario = document.getElementById("formulario");
const zonaCampos = document.getElementById("campos");
const errorGeneral = document.getElementById("error-general");

document.getElementById("descripcion").textContent = config.descripcion || "";

// --- Opciones que vienen de la API (selects) -----------------------------------------

async function cargarOpciones(ruta) {
  if (!estado.opciones[ruta]) estado.opciones[ruta] = await api(ruta);
  return estado.opciones[ruta];
}

// --- Filtros ----------------------------------------------------------------------------

const zonaFiltros = document.getElementById("filtros");
const parametrosIniciales = new URLSearchParams(location.search);

async function armarFiltros() {
  let html = "";
  if (config.buscar) {
    html += `<div style="min-width:260px"><label for="f-search">Buscar</label>
      <input id="f-search" data-filtro="search" placeholder="${esc(config.buscar)}" value="${esc(parametrosIniciales.get("search") || "")}"></div>`;
  }
  for (const filtro of config.filtros || []) {
    let opciones = filtro.opciones || [];
    if (filtro.opcionesApi) {
      try {
        const datos = await cargarOpciones(filtro.opcionesApi.ruta);
        opciones = datos.map((d) => [String(d.id), filtro.opcionesApi.texto(d)]);
      } catch (e) {
        opciones = [];
      }
    }
    const actual = parametrosIniciales.get(filtro.nombre) || "";
    html += `<div><label for="f-${filtro.nombre}">${esc(filtro.etiqueta)}</label>
      <select id="f-${filtro.nombre}" data-filtro="${filtro.nombre}">
        <option value="">Todos</option>
        ${opciones.map(([v, t]) => `<option value="${esc(v)}" ${v === actual ? "selected" : ""}>${esc(t)}</option>`).join("")}
      </select></div>`;
  }
  zonaFiltros.innerHTML = html;
  let espera;
  zonaFiltros.querySelectorAll("[data-filtro]").forEach((el) => {
    el.addEventListener(el.tagName === "INPUT" ? "input" : "change", () => {
      clearTimeout(espera);
      espera = setTimeout(cargar, 250);
    });
  });
}

function consulta() {
  const params = new URLSearchParams();
  zonaFiltros.querySelectorAll("[data-filtro]").forEach((el) => {
    if (el.value) params.set(el.dataset.filtro, el.value);
  });
  const texto = params.toString();
  return texto ? `?${texto}` : "";
}

// --- Tabla -----------------------------------------------------------------------------

function dibujarTabla() {
  const encabezado =
    (config.ordenable ? `<th class="numero">Orden</th>` : "") +
    config.columnas.map((c) => `<th class="${c.clase || ""}">${esc(c.titulo)}</th>`).join("");
  const columnasTotales = config.columnas.length + (config.ordenable ? 2 : 1);
  if (!estado.filas.length) {
    tabla.innerHTML = `<thead><tr>${encabezado}<th></th></tr></thead>
      <tbody><tr><td colspan="${columnasTotales}" class="vacio">No hay registros.</td></tr></tbody>`;
    return;
  }
  const filas = estado.filas
    .map(
      (fila, indice) => `<tr>
        ${config.ordenable ? `<td class="numero" style="white-space:nowrap">${indice + 1}
          <button class="chico" title="Subir" data-mover="-1" data-id="${fila.id}" ${indice === 0 ? "disabled" : ""}>↑</button>
          <button class="chico" title="Bajar" data-mover="1" data-id="${fila.id}" ${indice === estado.filas.length - 1 ? "disabled" : ""}>↓</button></td>` : ""}
        ${config.columnas.map((c) => `<td class="${c.clase || ""}">${c.valor(fila) ?? ""}</td>`).join("")}
        <td><div class="acciones">
          ${config.acciones ? config.acciones(fila) : ""}
          <button class="chico" data-editar="${fila.id}">${config.textoEditar || "Editar"}</button>
          <button class="chico peligro" data-borrar="${fila.id}">Borrar</button>
        </div></td>
      </tr>`
    )
    .join("");
  tabla.innerHTML = `<thead><tr>${encabezado}<th></th></tr></thead><tbody>${filas}</tbody>`;
}

function vaciarTabla() {
  estado.filas = [];
  tabla.innerHTML = `<tbody><tr><td class="vacio">Sin datos: no hay conexión con la API.</td></tr></tbody>`;
}

async function cargar() {
  try {
    estado.filas = await api(config.ruta + consulta());
    dibujarTabla();
  } catch (error) {
    if (error.tipo === "conexion") vaciarTabla();
    else avisarError(error);
  }
}

/** Sube o baja una fila y guarda el orden completo con POST {ruta}ordenar/. */
async function mover(id, paso) {
  const ids = estado.filas.map((f) => f.id);
  const desde = ids.indexOf(id);
  const hasta = desde + paso;
  if (desde < 0 || hasta < 0 || hasta >= ids.length) return;
  [ids[desde], ids[hasta]] = [ids[hasta], ids[desde]];
  try {
    estado.filas = await api(`${config.ruta}ordenar/`, { metodo: "POST", datos: { orden: ids } });
    dibujarTabla();
  } catch (error) {
    avisarError(error);
    cargar();
  }
}

tabla.addEventListener("click", async (evento) => {
  const mov = evento.target.closest("[data-mover]");
  if (mov) {
    mover(Number(mov.dataset.id), Number(mov.dataset.mover));
    return;
  }
  const editar = evento.target.closest("[data-editar]");
  const borrar = evento.target.closest("[data-borrar]");
  if (editar) abrirFormulario(estado.filas.find((f) => String(f.id) === editar.dataset.editar));
  if (borrar) {
    const fila = estado.filas.find((f) => String(f.id) === borrar.dataset.borrar);
    const nombre = fila.nombre || fila.nombre_completo || `#${fila.id}`;
    if (!confirm(`¿Borrar ${config.singular} "${nombre}"? Esta acción no se puede deshacer.`)) return;
    try {
      await api(`${config.ruta}${fila.id}/`, { metodo: "DELETE" });
      avisar(`Se borró ${config.singular} "${nombre}".`);
      cargar();
    } catch (error) {
      avisarError(error); // un 409 muestra el mensaje de la API
    }
  }
});

// --- Formulario --------------------------------------------------------------------------

function valoresDelFormulario() {
  const valores = {};
  for (const campo of config.campos) {
    const contenedor = zonaCampos.querySelector(`[data-campo="${campo.nombre}"]`);
    if (!contenedor) continue;
    if (campo.tipo === "check") valores[campo.nombre] = contenedor.querySelector("input").checked;
    else if (campo.tipo === "multi")
      valores[campo.nombre] = [...contenedor.querySelectorAll("input:checked")].map((i) => Number(i.value));
    else valores[campo.nombre] = contenedor.querySelector("input, select, textarea").value;
  }
  return valores;
}

function opcionElegida(nombreCampo) {
  const campo = config.campos.find((c) => c.nombre === nombreCampo);
  if (!campo || !campo.opcionesApi) return null;
  const valor = zonaCampos.querySelector(`[data-campo="${nombreCampo}"] select`)?.value;
  return (estado.opciones[campo.opcionesApi.ruta] || []).find((o) => String(o.id) === String(valor)) || null;
}

function esVisible(campo, valores) {
  return !campo.visible || campo.visible(valores, opcionElegida);
}

function actualizarVisibilidad() {
  const valores = valoresDelFormulario();
  for (const campo of config.campos) {
    const contenedor = zonaCampos.querySelector(`[data-campo="${campo.nombre}"]`);
    if (contenedor) contenedor.hidden = !esVisible(campo, valores);
  }
}

async function htmlCampo(campo, valor) {
  const id = `c-${campo.nombre}`;
  const ayuda = campo.ayuda ? `<span class="ayuda">${esc(campo.ayuda)}</span>` : "";
  let control = "";
  if (campo.tipo === "check") {
    return `<div class="campo" data-campo="${campo.nombre}">
      <label class="casilla"><input type="checkbox" id="${id}" ${valor ? "checked" : ""}> ${esc(campo.etiqueta)}</label>
      ${ayuda}<span class="error" data-error="${campo.nombre}"></span></div>`;
  }
  let opciones = campo.opciones || [];
  if (campo.opcionesApi) {
    const datos = await cargarOpciones(campo.opcionesApi.ruta);
    opciones = datos.map((d) => [String(d.id), campo.opcionesApi.texto(d)]);
  }
  if (campo.tipo === "select") {
    control = `<select id="${id}"><option value="">— Elige —</option>
      ${opciones.map(([v, t]) => `<option value="${esc(v)}" ${String(valor ?? "") === String(v) ? "selected" : ""}>${esc(t)}</option>`).join("")}
    </select>`;
  } else if (campo.tipo === "multi") {
    const elegidos = (valor || []).map(String);
    control = `<div class="multi">${opciones
      .map(([v, t]) => `<label><input type="checkbox" value="${esc(v)}" ${elegidos.includes(String(v)) ? "checked" : ""}> ${esc(t)}</label>`)
      .join("")}</div>`;
  } else if (campo.tipo === "area") {
    control = `<textarea id="${id}">${esc(valor ?? "")}</textarea>`;
  } else if (campo.tipo === "fecha") {
    control = `<input id="${id}" type="datetime-local" value="${esc(aInputFecha(valor))}">`;
  } else if (campo.tipo === "numero") {
    control = `<input id="${id}" type="number" min="0" value="${esc(valor ?? "")}">`;
  } else if (campo.tipo === "escala") {
    const decimales = campo.decimalesDe(estado.editando || {});
    control = `<input id="${id}" inputmode="decimal" value="${esc(deEscala(valor ?? 0, decimales))}">`;
  } else {
    control = `<input id="${id}" type="${campo.tipo === "correo" ? "email" : "text"}" value="${esc(valor ?? "")}">`;
  }
  return `<div class="campo" data-campo="${campo.nombre}">
    <label for="${id}">${esc(campo.etiqueta)}</label>${control}${ayuda}
    <span class="error" data-error="${campo.nombre}"></span></div>`;
}

async function abrirFormulario(fila = null) {
  estado.editando = fila;
  limpiarErrores();
  document.getElementById("dialogo-titulo").textContent = fila
    ? `Editar ${config.singular}`
    : `Nuevo ${config.singular}`;
  try {
    const partes = [];
    for (const campo of config.campos) {
      const valor = fila ? fila[campo.nombre] : campo.defecto;
      partes.push(await htmlCampo(campo, valor));
    }
    zonaCampos.innerHTML = partes.join("");
  } catch (error) {
    avisarError(error);
    return;
  }
  zonaCampos.querySelectorAll("input, select, textarea").forEach((el) => el.addEventListener("change", actualizarVisibilidad));
  actualizarVisibilidad();
  dialogo.showModal();
}

function limpiarErrores() {
  errorGeneral.hidden = true;
  errorGeneral.textContent = "";
  zonaCampos.querySelectorAll(".campo").forEach((c) => c.classList.remove("con-error"));
  zonaCampos.querySelectorAll("[data-error]").forEach((e) => (e.textContent = ""));
}

function mostrarErrores(error) {
  const sueltos = [];
  for (const [campo, mensaje] of Object.entries(error.errores || {})) {
    const lugar = zonaCampos.querySelector(`[data-error="${campo}"]`);
    if (lugar && !lugar.closest(".campo").hidden) {
      lugar.textContent = mensaje;
      lugar.closest(".campo").classList.add("con-error");
    } else {
      sueltos.push(campo === "non_field_errors" || campo === "detail" ? mensaje : `${campo}: ${mensaje}`);
    }
  }
  if (sueltos.length || !Object.keys(error.errores || {}).length) {
    errorGeneral.textContent = sueltos.join(" ") || error.message;
    errorGeneral.hidden = false;
  }
}

function datosParaEnviar() {
  const valores = valoresDelFormulario();
  const datos = {};
  for (const campo of config.campos) {
    const visible = esVisible(campo, valores);
    let v = valores[campo.nombre];
    if (!visible) {
      if ("vacio" in campo) datos[campo.nombre] = campo.vacio;
      continue;
    }
    if (campo.tipo === "numero") v = v === "" ? (campo.vacio ?? null) : Number(v);
    else if (campo.tipo === "fecha") v = deInputFecha(v);
    else if (campo.tipo === "select" && campo.opcionesApi) v = v === "" ? null : Number(v);
    else if (campo.tipo === "escala") {
      const escalado = aEscala(v, campo.decimalesDe(valores));
      v = escalado === null ? campo.vacio ?? 0 : escalado;
    }
    datos[campo.nombre] = v;
  }
  return datos;
}

formulario.addEventListener("submit", async (evento) => {
  evento.preventDefault();
  limpiarErrores();
  const boton = document.getElementById("boton-guardar");
  boton.disabled = true;
  try {
    if (estado.editando) {
      await api(`${config.ruta}${estado.editando.id}/`, { metodo: "PATCH", datos: datosParaEnviar() });
      avisar("Cambios guardados.");
    } else {
      await api(config.ruta, { metodo: "POST", datos: datosParaEnviar() });
      avisar(`Se creó ${config.singular}.`);
    }
    dialogo.close();
    estado.opciones = {};
    cargar();
  } catch (error) {
    if (error.tipo === "conexion") {
      errorGeneral.textContent = "No hay conexión con la API: no se guardó nada.";
      errorGeneral.hidden = false;
    } else {
      mostrarErrores(error);
    }
  } finally {
    boton.disabled = false;
  }
});

document.getElementById("boton-cancelar").addEventListener("click", () => dialogo.close());
document.getElementById("boton-nuevo").addEventListener("click", () => abrirFormulario());

alPerderConexion(vaciarTabla, cargar);
armarFiltros().then(cargar);

// Algunas listas cambian solas (por ejemplo, las pantallas que se encienden):
// se vuelven a pedir cada cierto tiempo, salvo que haya un formulario abierto.
if (config.refrescar) {
  setInterval(() => {
    if (!dialogo.open && document.visibilityState === "visible") cargar();
  }, config.refrescar);
}
