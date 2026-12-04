import { Link, useSearchParams } from "react-router-dom";
import { api } from "../api.js";
import { Etiqueta } from "../componentes/Basicos.jsx";
import PaginaCrud from "../componentes/PaginaCrud.jsx";
import { useDatos } from "../useDatos.js";
import { describirRegla } from "../formato.js";
import { ESTADOS_TORNEO, etiqueta, FORMATOS_TORNEO, opciones } from "../textos.js";

/** La disciplina elegida en el formulario (de las que trajo la fuente). */
function disciplinaElegida(valores, filas) {
  return (filas.disciplina || []).find((d) => String(d.id) === String(valores.disciplina));
}
const porMarcas = (valores, filas) => disciplinaElegida(valores, filas)?.tipo_competencia === "marca";

/**
 * Campos del formulario de torneo. eventoPorDefecto: el evento que queda
 * elegido al crear (desde el centro de control de la jornada).
 * Se usa también en Jornada.jsx.
 */
export function camposTorneo(eventoPorDefecto = "") {
  return [
  { nombre: "nombre", etiqueta: "Nombre", tipo: "texto", requerido: true },
  {
    nombre: "evento",
    etiqueta: "Evento",
    tipo: "seleccion",
    fuente: { recurso: "eventos", texto: (e) => e.nombre },
    defecto: eventoPorDefecto ? String(eventoPorDefecto) : "",
    requerido: true,
  },
  {
    nombre: "disciplina",
    etiqueta: "Disciplina",
    tipo: "seleccion",
    // Todas (también las inactivas) para que al editar se reconozca la disciplina actual
    fuente: { recurso: "disciplinas", texto: (d) => (d.activa ? d.nombre : `${d.nombre} (inactiva)`) },
    requerido: true,
  },
  {
    nombre: "formato",
    etiqueta: "Formato",
    tipo: "seleccion",
    // Eliminación y por puntos sirven para cualquier disciplina; el ranking, solo por marcas
    opciones: (valores, filas) =>
      opciones(porMarcas(valores, filas) ? FORMATOS_TORNEO : FORMATOS_TORNEO.filter(([v]) => v !== "por_marca")),
    requerido: true,
    ayuda: (valores, filas) =>
      porMarcas(valores, filas) && valores.formato && valores.formato !== "por_marca"
        ? "Partidas 1 vs 1: cada duelo lo gana la mejor marca."
        : "",
  },
  { nombre: "cupo_maximo", etiqueta: "Cupo máximo", tipo: "numero", requerido: true, defecto: "16" },
  {
    nombre: "rondas_totales",
    etiqueta: "Rondas",
    tipo: "numero",
    visible: (valores) => valores.formato === "por_puntos",
    vacio: null,
    ayuda: "Al cerrar la última, el torneo termina solo. Vacío = lo cierras tú con «Finalizar».",
  },
  {
    nombre: "clasifican_por_ronda",
    etiqueta: "Clasifican por ronda",
    tipo: "numero",
    visible: (valores) => valores.formato === "por_marca",
    vacio: null,
    ayuda: "Cuántos pasan a la ronda siguiente.",
  },
  // --- Solo disciplinas por marcas: cómo se calcula la marca de cada uno ---
  {
    nombre: "intentos",
    etiqueta: "Intentos por ronda",
    tipo: "numero",
    visible: porMarcas,
    vacio: null,
    requerido: true,
  },
  { nombre: "descartar_mejores", etiqueta: "Descartar los mejores", tipo: "numero", visible: porMarcas, vacio: 0 },
  {
    nombre: "descartar_peores",
    etiqueta: "Descartar los peores",
    tipo: "numero",
    visible: porMarcas,
    vacio: 0,
    ayuda: (valores, filas) =>
      describirRegla(
        valores.intentos,
        valores.descartar_mejores,
        valores.descartar_peores,
        disciplinaElegida(valores, filas)?.gana_menor ?? true,
      ),
  },
  {
    nombre: "estado",
    etiqueta: "Estado",
    tipo: "seleccion",
    // En curso y finalizado se ponen solo con los botones del detalle
    opciones: opciones(ESTADOS_TORNEO.slice(0, 2)),
    defecto: "inscripciones_abiertas",
  },
  ];
}

const CAMPOS = camposTorneo();

const COLUMNAS = [
  { titulo: "Torneo", valor: (t) => <Link to={`/torneos/${t.id}`}>{t.nombre}</Link> },
  { titulo: "Evento", valor: (t) => t.evento_nombre },
  { titulo: "Disciplina", valor: (t) => t.disciplina_nombre },
  {
    titulo: "Formato",
    valor: (t) => (
      <>
        {etiqueta(FORMATOS_TORNEO, t.formato)}
        {t.marca && <small className="ayuda"> · {t.marca.intentos} intento(s)</small>}
      </>
    ),
  },
  { titulo: "Estado", valor: (t) => <Etiqueta valor={t.estado} pares={ESTADOS_TORNEO} /> },
  {
    titulo: "Ronda",
    valor: (t) => (t.ronda_actual ? `${t.ronda_actual}${t.rondas_totales ? ` de ${t.rondas_totales}` : ""}` : "—"),
  },
  { titulo: "Inscritos", valor: (t) => `${t.inscritos_confirmados} / ${t.cupo_maximo}` },
];

export default function Torneos() {
  const [parametros, setParametros] = useSearchParams();
  const eventoId = parametros.get("evento") || "";
  const eventos = useDatos(() => api.listar("eventos"), []);

  const filtroEvento = (
    <label className="filtro">
      Evento:{" "}
      <select
        value={eventoId}
        onChange={(e) => setParametros(e.target.value ? { evento: e.target.value } : {})}
      >
        <option value="">Todos</option>
        {(eventos.datos || []).map((evento) => (
          <option key={evento.id} value={evento.id}>
            {evento.nombre}
          </option>
        ))}
      </select>
    </label>
  );

  return (
    <PaginaCrud
      titulo="Torneos"
      descripcion="Haz clic en un torneo para ver sus inscripciones, iniciarlo y seguir sus rondas."
      recurso="torneos"
      campos={CAMPOS}
      columnas={COLUMNAS}
      filtros={eventoId ? { evento: eventoId } : {}}
      encabezadoExtra={filtroEvento}
      describir={(t) => `el torneo "${t.nombre}" (con sus inscripciones y partidas)`}
      accionesExtra={(t) => (
        <Link className="boton" to={`/torneos/${t.id}`}>
          Ver
        </Link>
      )}
    />
  );
}
