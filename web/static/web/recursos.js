/*
 * recursos.js — qué columnas, filtros y campos tiene cada pantalla de CRUD.
 * crud.js lee esta configuración y arma la tabla y el formulario.
 *
 * Tipos de campo: texto, correo, numero, fecha, area, check, select, multi, escala.
 * - opciones: lista fija [[valor, texto], ...]
 * - opcionesApi: {ruta, texto(fila)} para llenar un select desde la API
 * - visible(valores, opcionDe): muestra el campo solo cuando aplica
 * - vacio: valor que se envía cuando el campo está oculto o vacío
 */

const ESTADOS_EVENTO = [["planificado", "Planificado"], ["en_curso", "En curso"], ["finalizado", "Finalizado"]];
const ESTADOS_TORNEO = [
  ["borrador", "Borrador"],
  ["inscripciones_abiertas", "Inscripciones abiertas"],
  ["en_curso", "En curso"],
  ["finalizado", "Finalizado"],
];
const FORMATOS = [
  ["eliminacion_directa", "Eliminación directa"],
  ["por_puntos", "Por puntos"],
  ["por_marca", "Por marca (ranking)"],
];
const ROLES = [["jugador", "Jugador"], ["juez", "Juez"], ["portero", "Portero"]];
const TIPOS_PANTALLA = [
  ["sin_asignar", "Nada todavía (muestra solo su nombre)"],
  ["mesa", "Una mesa: la partida que se juega ahí"],
  ["juego", "Un juego: un torneo completo"],
  ["evento", "Tablero general del evento (ideal para la entrada)"],
];
const TIPOS = [["enfrentamiento", "Por resultado (1 vs 1)"], ["marca", "Por marcas (tiempos, puntajes...)"]];

const esMarcaDisciplina = (valores) => valores.tipo_competencia === "marca";
const disciplinaElegidaEsMarca = (valores, opcionDe) => opcionDe("disciplina")?.tipo_competencia === "marca";

const RECURSOS = {
  eventos: {
    ruta: "/eventos/",
    singular: "evento",
    descripcion: "Jornadas que agrupan varios torneos en paralelo.",
    filtros: [{ nombre: "estado", etiqueta: "Estado", opciones: ESTADOS_EVENTO }],
    columnas: [
      { titulo: "Nombre", valor: (f) => `<strong>${esc(f.nombre)}</strong><br><span class="suave">${esc(f.sede)}</span>` },
      { titulo: "Inicio", valor: (f) => fechaHora(f.fecha_inicio) },
      { titulo: "Término", valor: (f) => fechaHora(f.fecha_fin) },
      { titulo: "Estado", valor: (f) => `<span class="etiqueta ${f.estado}">${esc(f.estado_nombre)}</span>` },
      { titulo: "Torneos", valor: (f) => f.cantidad_torneos, clase: "numero" },
    ],
    acciones: (f) =>
      `<a class="boton chico" href="/torneos/?evento=${f.id}">Torneos</a>
       <a class="boton chico" href="/tablero/${f.id}/" target="_blank">Tablero</a>`,
    campos: [
      { nombre: "nombre", etiqueta: "Nombre", tipo: "texto" },
      { nombre: "sede", etiqueta: "Sede", tipo: "texto", defecto: "INACAP Puerto Montt" },
      { nombre: "fecha_inicio", etiqueta: "Inicio", tipo: "fecha" },
      { nombre: "fecha_fin", etiqueta: "Término", tipo: "fecha" },
      { nombre: "estado", etiqueta: "Estado", tipo: "select", opciones: ESTADOS_EVENTO, defecto: "planificado" },
      { nombre: "descripcion", etiqueta: "Descripción", tipo: "area", vacio: "" },
    ],
  },

  disciplinas: {
    ruta: "/disciplinas/",
    singular: "disciplina",
    descripcion: "Catálogo de reglas. Por resultado (gana uno o empatan) o por marcas (tiempos, puntajes, distancias).",
    filtros: [{ nombre: "tipo", etiqueta: "Tipo", opciones: TIPOS }],
    columnas: [
      { titulo: "Nombre", valor: (f) => `<strong>${esc(f.nombre)}</strong>` },
      { titulo: "Tipo", valor: (f) => esc(f.tipo_competencia_nombre) },
      {
        titulo: "Cómo se mide",
        valor: (f) =>
          f.tipo_competencia === "marca"
            ? `${f.gana_menor ? "Gana la menor" : "Gana la mayor"} · ${esc(f.unidad || "sin unidad")} · ${f.decimales} decimales` +
              (f.penalizacion ? ` · penalización ${deEscala(f.penalizacion, f.decimales)}` : "")
            : f.permite_empate ? "Admite empate (por puntos)" : "Sin empate",
      },
      { titulo: "Activa", valor: (f) => (f.activa ? "Sí" : "No") },
      { titulo: "Torneos", valor: (f) => f.cantidad_torneos, clase: "numero" },
    ],
    campos: [
      { nombre: "nombre", etiqueta: "Nombre", tipo: "texto" },
      { nombre: "tipo_competencia", etiqueta: "Cómo se decide", tipo: "select", opciones: TIPOS, defecto: "enfrentamiento" },
      { nombre: "permite_empate", etiqueta: "Permite empate (solo en torneos por puntos)", tipo: "check" },
      { nombre: "gana_menor", etiqueta: "Gana la marca menor (desmarcar si gana la mayor)", tipo: "check", defecto: true, visible: esMarcaDisciplina, vacio: true },
      { nombre: "unidad", etiqueta: "Unidad (texto libre: s, puntos, m...)", tipo: "texto", visible: esMarcaDisciplina, vacio: "" },
      { nombre: "decimales", etiqueta: "Decimales (0 a 3)", tipo: "numero", defecto: 0, visible: esMarcaDisciplina, vacio: 0 },
      {
        nombre: "penalizacion", etiqueta: "Penalización (en la unidad de la marca; 0 = sin penalización)", tipo: "escala",
        decimalesDe: (v) => Number(v.decimales || 0), defecto: 0, visible: esMarcaDisciplina, vacio: 0,
      },
      { nombre: "reglas", etiqueta: "Reglas", tipo: "area", vacio: "" },
      { nombre: "activa", etiqueta: "Activa", tipo: "check", defecto: true },
    ],
  },

  espacios: {
    ruta: "/espacios/",
    singular: "espacio",
    descripcion: "Mesas, consolas y estaciones donde se juega, con las disciplinas que aceptan.",
    filtros: [
      { nombre: "activo", etiqueta: "Activo", opciones: [["true", "Activos"], ["false", "Inactivos"]] },
      { nombre: "disciplina", etiqueta: "Disciplina", opcionesApi: { ruta: "/disciplinas/", texto: (d) => d.nombre } },
    ],
    columnas: [
      { titulo: "Nombre", valor: (f) => `<strong>${esc(f.nombre)}</strong><br><span class="suave">${esc(f.tipo)}</span>` },
      { titulo: "Ubicación", valor: (f) => esc(f.ubicacion) },
      { titulo: "Disciplinas", valor: (f) => esc(f.disciplinas_nombres.join(", ")) },
      { titulo: "Activo", valor: (f) => (f.activo ? "Sí" : "No") },
    ],
    campos: [
      { nombre: "nombre", etiqueta: "Nombre", tipo: "texto" },
      { nombre: "ubicacion", etiqueta: "Ubicación", tipo: "texto" },
      { nombre: "tipo", etiqueta: "Tipo (Mesa, Consola, Cancha...)", tipo: "texto", vacio: "" },
      { nombre: "disciplinas", etiqueta: "Disciplinas que se juegan aquí", tipo: "multi", opcionesApi: { ruta: "/disciplinas/", texto: (d) => d.nombre } },
      { nombre: "observaciones", etiqueta: "Observaciones", tipo: "area", vacio: "" },
      { nombre: "activo", etiqueta: "Activo", tipo: "check", defecto: true },
    ],
  },

  participantes: {
    ruta: "/participantes/",
    singular: "participante",
    descripcion: "Todas las personas de la jornada. El rol decide qué pantallas ven en la app móvil.",
    buscar: "Buscar por nombre o RUT",
    filtros: [{ nombre: "rol", etiqueta: "Rol", opciones: ROLES }],
    columnas: [
      { titulo: "Nombre", valor: (f) => `<strong>${esc(f.nombre_completo)}</strong>${f.alias ? ` <span class="suave">“${esc(f.alias)}”</span>` : ""}` },
      { titulo: "RUT", valor: (f) => esc(f.rut) },
      { titulo: "Rol", valor: (f) => `<span class="etiqueta ${f.rol}">${esc(f.rol_nombre)}</span>` },
      { titulo: "Correo", valor: (f) => esc(f.correo) },
      { titulo: "Carrera", valor: (f) => esc(f.carrera) },
      { titulo: "Activo", valor: (f) => (f.activo ? "Sí" : "No") },
    ],
    campos: [
      { nombre: "nombre_completo", etiqueta: "Nombre completo", tipo: "texto" },
      { nombre: "rut", etiqueta: "RUT (con o sin puntos)", tipo: "texto" },
      { nombre: "correo", etiqueta: "Correo", tipo: "correo" },
      { nombre: "rol", etiqueta: "Rol en la jornada", tipo: "select", opciones: ROLES, defecto: "jugador" },
      { nombre: "carrera", etiqueta: "Carrera", tipo: "texto", vacio: "" },
      { nombre: "alias", etiqueta: "Alias", tipo: "texto", vacio: "" },
      { nombre: "telefono", etiqueta: "Teléfono", tipo: "texto", vacio: "" },
      { nombre: "activo", etiqueta: "Activo", tipo: "check", defecto: true },
    ],
  },

  torneos: {
    ruta: "/torneos/",
    singular: "torneo",
    descripcion: "Torneos de cada evento. Ábrelos para inscribir, iniciar y cargar resultados.",
    filtros: [
      { nombre: "evento", etiqueta: "Evento", opcionesApi: { ruta: "/eventos/", texto: (e) => e.nombre } },
      { nombre: "estado", etiqueta: "Estado", opciones: ESTADOS_TORNEO },
    ],
    columnas: [
      { titulo: "Torneo", valor: (f) => `<a href="/torneos/${f.id}/"><strong>${esc(f.nombre)}</strong></a><br><span class="suave">${esc(f.evento_nombre)}</span>` },
      { titulo: "Disciplina", valor: (f) => esc(f.disciplina_nombre) },
      { titulo: "Formato", valor: (f) => esc(f.formato_nombre) + (f.marca ? `<br><span class="suave">${esc(f.marca.descripcion)}</span>` : "") },
      { titulo: "Estado", valor: (f) => `<span class="etiqueta ${f.estado}">${esc(f.estado_nombre)}</span>${f.ronda_actual ? ` <span class="suave">R${f.ronda_actual}</span>` : ""}` },
      { titulo: "Inscritos", valor: (f) => `${f.confirmados} / ${f.cupo_maximo}<br><span class="suave">${f.inscritos} inscritos</span>`, clase: "numero" },
    ],
    acciones: (f) => `<a class="boton chico primario" href="/torneos/${f.id}/">Abrir</a>`,
    campos: [
      { nombre: "evento", etiqueta: "Evento", tipo: "select", opcionesApi: { ruta: "/eventos/", texto: (e) => e.nombre } },
      {
        nombre: "disciplina", etiqueta: "Disciplina", tipo: "select",
        opcionesApi: { ruta: "/disciplinas/?activa=true", texto: (d) => `${d.nombre} (${d.tipo_competencia_nombre.toLowerCase()})` },
      },
      { nombre: "nombre", etiqueta: "Nombre", tipo: "texto" },
      { nombre: "formato", etiqueta: "Formato", tipo: "select", opciones: FORMATOS, defecto: "eliminacion_directa" },
      { nombre: "cupo_maximo", etiqueta: "Cupo máximo", tipo: "numero", defecto: 16 },
      {
        nombre: "estado", etiqueta: "Estado", tipo: "select", opciones: ESTADOS_TORNEO, defecto: "borrador",
        ayuda: "A mano solo entre borrador e inscripciones abiertas. Iniciar y terminar se hace desde el detalle.",
      },
      { nombre: "intentos", etiqueta: "Intentos por competidor", tipo: "numero", visible: disciplinaElegidaEsMarca, vacio: null },
      { nombre: "descartar_mejores", etiqueta: "Descartar mejores", tipo: "numero", defecto: 0, visible: disciplinaElegidaEsMarca, vacio: 0 },
      { nombre: "descartar_peores", etiqueta: "Descartar peores", tipo: "numero", defecto: 0, visible: disciplinaElegidaEsMarca, vacio: 0 },
      {
        nombre: "clasifican_por_ronda", etiqueta: "Clasifican a la ronda siguiente", tipo: "numero",
        visible: (v) => v.formato === "por_marca", vacio: null,
      },
    ],
  },

  pantallas: {
    ruta: "/pantallas/",
    singular: "pantalla",
    descripcion:
      "Cada TV se registra sola: en la TV abre “Pantallas TV ↗” (menú Salida) y escribe un nombre, por ejemplo Pantalla 01. " +
      "Aquí aparece y le eliges qué muestra; la TV cambia sola en unos segundos.",
    ordenable: true,
    refrescar: 10000,
    columnas: [
      {
        titulo: "Pantalla",
        valor: (f) => `<strong>${esc(f.nombre)}</strong><br>
          <span class="etiqueta ${f.en_linea ? "en_juego" : ""}">${f.en_linea ? "● Encendida" : "○ Apagada"}</span>`,
      },
      { titulo: "Muestra", valor: (f) => `<span class="etiqueta ${f.tipo === "sin_asignar" ? "cancelada" : "pendiente"}">${esc(f.tipo_nombre)}</span><br>${esc(f.muestra)}` },
      { titulo: "Activa", valor: (f) => (f.activa ? "Sí" : "No") },
    ],
    acciones: (f) => `<a class="boton chico" href="${f.url}" target="_blank">Vista previa ↗</a>`,
    textoEditar: "Asignar",
    campos: [
      { nombre: "nombre", etiqueta: "Nombre", tipo: "texto" },
      { nombre: "tipo", etiqueta: "Qué muestra", tipo: "select", opciones: TIPOS_PANTALLA, defecto: "sin_asignar" },
      {
        nombre: "espacio", etiqueta: "Mesa", tipo: "select", visible: (v) => v.tipo === "mesa", vacio: null,
        opcionesApi: { ruta: "/espacios/?activo=true", texto: (e) => `${e.nombre} · ${e.ubicacion}` },
      },
      {
        nombre: "torneo", etiqueta: "Juego (torneo)", tipo: "select", visible: (v) => v.tipo === "juego", vacio: null,
        opcionesApi: { ruta: "/torneos/", texto: (t) => `${t.nombre} · ${t.evento_nombre}` },
      },
      {
        nombre: "evento", etiqueta: "Evento", tipo: "select", visible: (v) => v.tipo === "evento", vacio: null,
        opcionesApi: { ruta: "/eventos/", texto: (e) => `${e.nombre} (${e.estado_nombre})` },
      },
      { nombre: "activa", etiqueta: "Activa", tipo: "check", defecto: true },
    ],
  },
};
