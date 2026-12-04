import { Link } from "react-router-dom";
import { Etiqueta } from "../componentes/Basicos.jsx";
import PaginaCrud from "../componentes/PaginaCrud.jsx";
import { fechaHora, hora } from "../formato.js";
import { ESTADOS_EVENTO, opciones } from "../textos.js";

const CAMPOS = [
  { nombre: "nombre", etiqueta: "Nombre", tipo: "texto", requerido: true },
  { nombre: "sede", etiqueta: "Sede", tipo: "texto", defecto: "INACAP Puerto Montt" },
  { nombre: "fecha_inicio", etiqueta: "Inicio", tipo: "fecha", requerido: true },
  { nombre: "fecha_fin", etiqueta: "Término", tipo: "fecha", requerido: true },
  { nombre: "estado", etiqueta: "Estado", tipo: "seleccion", opciones: opciones(ESTADOS_EVENTO), defecto: "planificado" },
  {
    nombre: "despacho_automatico",
    etiqueta: "Llamar partidas automáticamente",
    tipo: "casilla",
    defecto: true,
    ayuda: "Cuando una mesa se libera, la API llama sola a la siguiente partida cuyos jugadores ya llegaron.",
  },
  { nombre: "descripcion", etiqueta: "Descripción", tipo: "area" },
];

const COLUMNAS = [
  { titulo: "Evento", valor: (e) => <strong>{e.nombre}</strong> },
  { titulo: "Sede", valor: (e) => e.sede },
  { titulo: "Horario", valor: (e) => `${fechaHora(e.fecha_inicio)} – ${hora(e.fecha_fin)}` },
  { titulo: "Estado", valor: (e) => <Etiqueta valor={e.estado} pares={ESTADOS_EVENTO} /> },
  { titulo: "Despacho", valor: (e) => (e.despacho_automatico ? "Automático" : "A mano") },
];

export default function Eventos() {
  return (
    <PaginaCrud
      titulo="Eventos"
      descripcion="Jornadas que agrupan varios torneos en paralelo."
      recurso="eventos"
      campos={CAMPOS}
      columnas={COLUMNAS}
      describir={(e) => `el evento "${e.nombre}"`}
      accionesExtra={(e) => (
        <>
          <Link className="boton primario" to={`/jornada?evento=${e.id}`}>
            Dirigir
          </Link>
          <a className="boton" href={`/tablero/${e.id}`} target="_blank" rel="noreferrer">
            Tablero ↗
          </a>
        </>
      )}
    />
  );
}
