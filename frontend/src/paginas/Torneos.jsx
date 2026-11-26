import { Link, useSearchParams } from "react-router-dom";
import { api } from "../api.js";
import { Etiqueta } from "../componentes/Basicos.jsx";
import PaginaCrud from "../componentes/PaginaCrud.jsx";
import { useDatos } from "../useDatos.js";
import { ESTADOS_TORNEO, etiqueta, FORMATOS_TORNEO, opciones } from "../textos.js";

const CAMPOS = [
  { nombre: "nombre", etiqueta: "Nombre", tipo: "texto", requerido: true },
  {
    nombre: "evento",
    etiqueta: "Evento",
    tipo: "seleccion",
    fuente: { recurso: "eventos", texto: (e) => e.nombre },
    requerido: true,
  },
  {
    nombre: "disciplina",
    etiqueta: "Disciplina",
    tipo: "seleccion",
    fuente: { recurso: "disciplinas", params: { activa: true }, texto: (d) => d.nombre },
    requerido: true,
  },
  { nombre: "formato", etiqueta: "Formato", tipo: "seleccion", opciones: opciones(FORMATOS_TORNEO), requerido: true },
  { nombre: "cupo_maximo", etiqueta: "Cupo máximo", tipo: "numero", requerido: true },
  {
    nombre: "clasifican_por_ronda",
    etiqueta: "Clasifican por ronda",
    tipo: "numero",
    ayuda: "Solo en torneos por marca: cuántos pasan a la ronda siguiente.",
  },
  {
    nombre: "estado",
    etiqueta: "Estado",
    tipo: "seleccion",
    // En curso y finalizado se ponen solo con los botones del detalle
    opciones: opciones(ESTADOS_TORNEO.slice(0, 2)),
    defecto: "borrador",
  },
];

const COLUMNAS = [
  { titulo: "Torneo", valor: (t) => <Link to={`/torneos/${t.id}`}>{t.nombre}</Link> },
  { titulo: "Evento", valor: (t) => t.evento_nombre },
  { titulo: "Disciplina", valor: (t) => t.disciplina_nombre },
  { titulo: "Formato", valor: (t) => etiqueta(FORMATOS_TORNEO, t.formato) },
  { titulo: "Estado", valor: (t) => <Etiqueta valor={t.estado} pares={ESTADOS_TORNEO} /> },
  { titulo: "Ronda", valor: (t) => t.ronda_actual || "—" },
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
