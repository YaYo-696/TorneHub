import PaginaCrud from "../componentes/PaginaCrud.jsx";
import { etiqueta, opciones, TIPOS_ESPACIO } from "../textos.js";

const CAMPOS = [
  { nombre: "nombre", etiqueta: "Nombre", tipo: "texto", requerido: true },
  { nombre: "ubicacion", etiqueta: "Ubicación", tipo: "texto", requerido: true },
  { nombre: "tipo", etiqueta: "Tipo", tipo: "seleccion", opciones: opciones(TIPOS_ESPACIO), requerido: true },
  {
    nombre: "disciplinas",
    etiqueta: "Disciplinas que se juegan aquí",
    tipo: "multiple",
    fuente: { recurso: "disciplinas", texto: (d) => d.nombre },
    requerido: true,
  },
  { nombre: "activo", etiqueta: "Activo", tipo: "casilla", defecto: true },
  { nombre: "observaciones", etiqueta: "Observaciones", tipo: "area" },
];

const COLUMNAS = [
  { titulo: "Espacio", valor: (e) => <strong>{e.nombre}</strong> },
  { titulo: "Ubicación", valor: (e) => e.ubicacion },
  { titulo: "Tipo", valor: (e) => etiqueta(TIPOS_ESPACIO, e.tipo) },
  { titulo: "Disciplinas", valor: (e) => e.disciplinas_nombres.join(", ") },
  { titulo: "Activo", valor: (e) => (e.activo ? "Sí" : "No") },
];

export default function Espacios() {
  return (
    <PaginaCrud
      titulo="Espacios"
      descripcion="Mesas, estaciones de cubo, consolas y tableros donde se juega."
      recurso="espacios"
      campos={CAMPOS}
      columnas={COLUMNAS}
      describir={(e) => `el espacio "${e.nombre}"`}
    />
  );
}
