import PaginaCrud from "../componentes/PaginaCrud.jsx";

const CAMPOS = [
  { nombre: "nombre_completo", etiqueta: "Nombre completo", tipo: "texto", requerido: true },
  { nombre: "rut", etiqueta: "RUT", tipo: "texto", requerido: true, ayuda: "Con o sin puntos: 12.345.678-5" },
  { nombre: "correo", etiqueta: "Correo", tipo: "correo", requerido: true },
  { nombre: "carrera", etiqueta: "Carrera", tipo: "texto" },
  { nombre: "alias", etiqueta: "Alias", tipo: "texto" },
  { nombre: "telefono", etiqueta: "Teléfono", tipo: "texto" },
  { nombre: "activo", etiqueta: "Activo", tipo: "casilla", defecto: true },
];

const COLUMNAS = [
  {
    titulo: "Participante",
    valor: (p) => (
      <>
        <strong>{p.nombre_completo}</strong>
        {p.alias && <span className="secundario"> ({p.alias})</span>}
      </>
    ),
  },
  { titulo: "RUT", valor: (p) => p.rut },
  { titulo: "Correo", valor: (p) => p.correo },
  { titulo: "Carrera", valor: (p) => p.carrera || "—" },
  { titulo: "Activo", valor: (p) => (p.activo ? "Sí" : "No") },
];

export default function Participantes() {
  return (
    <PaginaCrud
      titulo="Participantes"
      descripcion="Quien tiene inscripciones no se borra: se marca como inactivo."
      recurso="participantes"
      campos={CAMPOS}
      columnas={COLUMNAS}
      conBusqueda
      textoBusqueda="Buscar por nombre o RUT…"
      describir={(p) => `a ${p.nombre_completo}`}
    />
  );
}
