import PaginaCrud from "../componentes/PaginaCrud.jsx";
import { conUnidad, marcaATexto } from "../formato.js";
import { etiqueta, opciones, TIPOS_COMPETENCIA } from "../textos.js";

const porMarcas = (valores) => valores.tipo_competencia === "marca";
const decimalesDe = (registro) => Number(registro?.decimales) || 0;

const CAMPOS = [
  { nombre: "nombre", etiqueta: "Nombre", tipo: "texto", requerido: true },
  {
    nombre: "tipo_competencia",
    etiqueta: "¿Cómo se decide?",
    tipo: "seleccion",
    opciones: opciones(TIPOS_COMPETENCIA),
    requerido: true,
  },
  { nombre: "permite_empate", etiqueta: "Permite empate", tipo: "casilla" },
  // --- Solo por marcas: describen la marca, sin ninguna lista fija ---
  {
    nombre: "gana_menor",
    etiqueta: "Gana la marca menor",
    tipo: "casilla",
    defecto: true,
    visible: porMarcas,
    ayuda: (v) =>
      v.gana_menor ? "Ej.: un tiempo (el más rápido gana)." : "Desmarcado: gana la mayor (puntos, distancia).",
  },
  {
    nombre: "unidad",
    etiqueta: "Unidad",
    tipo: "texto",
    visible: porMarcas,
    vacio: "",
    ayuda: 'Texto libre para mostrar: "s", "pts", "m"… Puede ir vacío.',
  },
  {
    nombre: "decimales",
    etiqueta: "Decimales de la marca",
    tipo: "numero",
    visible: porMarcas,
    vacio: 0,
    ayuda: "De 0 a 3. Vacío = sin decimales.",
  },
  {
    nombre: "penalizacion",
    etiqueta: "Penalización",
    tipo: "marca",
    decimales: decimalesDe,
    visible: porMarcas,
    vacio: 0,
    ayuda: "Cuánto se suma a un intento penalizado, en la misma unidad. Vacío = no hay penalización.",
  },
  { nombre: "activa", etiqueta: "Activa", tipo: "casilla", defecto: true },
  { nombre: "reglas", etiqueta: "Reglas", tipo: "area" },
];

function marca(d) {
  if (d.tipo_competencia !== "marca") return "—";
  const partes = [`gana la ${d.gana_menor ? "menor" : "mayor"}`];
  if (d.unidad) partes.push(`en ${d.unidad}`);
  if (d.decimales) partes.push(`${d.decimales} decimal(es)`);
  if (d.penalizacion) partes.push(`penaliza +${conUnidad(marcaATexto(d.penalizacion, d.decimales), d.unidad)}`);
  return partes.join(", ");
}

const COLUMNAS = [
  { titulo: "Disciplina", valor: (d) => <strong>{d.nombre}</strong> },
  { titulo: "Se decide", valor: (d) => etiqueta(TIPOS_COMPETENCIA, d.tipo_competencia) },
  { titulo: "Marca", valor: marca },
  { titulo: "Empate", valor: (d) => (d.permite_empate ? "Sí" : "No") },
  { titulo: "Activa", valor: (d) => (d.activa ? "Sí" : "No") },
];

export default function Disciplinas() {
  return (
    <PaginaCrud
      titulo="Disciplinas"
      descripcion="Qué se juega y cómo se decide. Una disciplina con torneos no se borra: se marca como inactiva."
      recurso="disciplinas"
      campos={CAMPOS}
      columnas={COLUMNAS}
      describir={(d) => `la disciplina "${d.nombre}"`}
    />
  );
}
