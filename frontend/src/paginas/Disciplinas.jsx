import PaginaCrud from "../componentes/PaginaCrud.jsx";
import { etiqueta, FORMATOS_MARCA, opciones, TIPOS_COMPETENCIA } from "../textos.js";

const CAMPOS = [
  { nombre: "nombre", etiqueta: "Nombre", tipo: "texto", requerido: true },
  {
    nombre: "tipo_competencia",
    etiqueta: "Tipo de competencia",
    tipo: "seleccion",
    opciones: opciones(TIPOS_COMPETENCIA),
    requerido: true,
  },
  {
    nombre: "formato_marca",
    etiqueta: "Formato de marca",
    tipo: "seleccion",
    opciones: opciones(FORMATOS_MARCA),
    ayuda: "Solo para disciplinas de marca (cubo).",
  },
  { nombre: "permite_empate", etiqueta: "Permite empate", tipo: "casilla" },
  { nombre: "activa", etiqueta: "Activa", tipo: "casilla", defecto: true },
  { nombre: "reglas", etiqueta: "Reglas", tipo: "area" },
];

const COLUMNAS = [
  { titulo: "Disciplina", valor: (d) => <strong>{d.nombre}</strong> },
  { titulo: "Tipo", valor: (d) => etiqueta(TIPOS_COMPETENCIA, d.tipo_competencia) },
  { titulo: "Formato", valor: (d) => (d.formato_marca ? etiqueta(FORMATOS_MARCA, d.formato_marca) : "—") },
  { titulo: "Empate", valor: (d) => (d.permite_empate ? "Sí" : "No") },
  { titulo: "Activa", valor: (d) => (d.activa ? "Sí" : "No") },
];

export default function Disciplinas() {
  return (
    <PaginaCrud
      titulo="Disciplinas"
      descripcion="Catálogo de reglas. Una disciplina con torneos no se borra: se marca como inactiva."
      recurso="disciplinas"
      campos={CAMPOS}
      columnas={COLUMNAS}
      describir={(d) => `la disciplina "${d.nombre}"`}
    />
  );
}
