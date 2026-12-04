import { useState } from "react";
import { api } from "../api.js";
import { Etiqueta } from "../componentes/Basicos.jsx";
import PaginaCrud from "../componentes/PaginaCrud.jsx";
import { ROLES, opciones } from "../textos.js";

const esStaff = (valores) => valores.rol === "juez" || valores.rol === "portero";

const CAMPOS = [
  { nombre: "nombre_completo", etiqueta: "Nombre completo", tipo: "texto", requerido: true },
  { nombre: "rut", etiqueta: "RUT", tipo: "texto", requerido: true, ayuda: "Con o sin puntos: 12.345.678-5" },
  { nombre: "correo", etiqueta: "Correo", tipo: "correo", requerido: true },
  {
    nombre: "rol",
    etiqueta: "Rol",
    tipo: "seleccion",
    opciones: opciones(ROLES),
    defecto: "jugador",
    requerido: true,
    ayuda: "Decide qué pantallas ve en la app. Solo los jugadores se inscriben en torneos.",
  },
  {
    // Solo se escribe: la API lo guarda con hash y nunca lo devuelve
    nombre: "pin",
    etiqueta: "PIN para la app",
    tipo: "clave",
    visible: esStaff,
    ayuda: "4 a 6 dígitos; la app lo pide después del RUT. Al editar, vacío = se mantiene el actual.",
  },
  { nombre: "carrera", etiqueta: "Carrera o cargo", tipo: "texto" },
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
  { titulo: "Rol", valor: (p) => <Etiqueta valor={p.rol} pares={ROLES} /> },
  {
    titulo: "App",
    valor: (p) =>
      p.rol === "jugador" ? (
        <span className="secundario">Solo RUT</span>
      ) : p.tiene_pin ? (
        "RUT + PIN"
      ) : (
        <span className="texto-error">Sin PIN</span>
      ),
  },
  { titulo: "Carrera o cargo", valor: (p) => p.carrera || "—" },
  { titulo: "Activo", valor: (p) => (p.activo ? "Sí" : "No") },
];

export default function Participantes() {
  const [rol, setRol] = useState(""); // "" = todos los roles
  const [importando, setImportando] = useState(false);
  const [version, setVersion] = useState(0);

  return (
    <>
      {importando && (
        <ImportarPersonas
          alTerminar={() => setVersion((v) => v + 1)}
          alCerrar={() => setImportando(false)}
        />
      )}
      <PaginaCrud
        titulo="Personas"
        descripcion="Jugadores, jueces y porteros de la jornada. Quien tiene inscripciones no se borra: se marca como inactivo."
        recurso="participantes"
        campos={CAMPOS}
        columnas={COLUMNAS}
        filtros={rol ? { rol } : {}}
        version={version}
        conBusqueda
        textoBusqueda="Buscar por nombre, alias o RUT…"
        describir={(p) => `a ${p.nombre_completo}`}
        encabezadoExtra={
          <>
            <label className="filtro">
              Rol{" "}
              <select value={rol} onChange={(e) => setRol(e.target.value)}>
                <option value="">Todos</option>
                {ROLES.map(([valor, texto]) => (
                  <option key={valor} value={valor}>
                    {texto}
                  </option>
                ))}
              </select>
            </label>
            {!importando && (
              <button type="button" onClick={() => setImportando(true)}>
                Importar lista…
              </button>
            )}
          </>
        }
      />
    </>
  );
}

/**
 * Importar personas pegando una lista (por ejemplo, copiada de una planilla):
 * una persona por línea, con los datos separados por punto y coma o tabulación:
 *     Nombre completo; RUT; correo; rol (opcional); alias (opcional)
 * Se crean una por una con POST /participantes/ (las mismas validaciones de
 * siempre: RUT válido, sin repetir) y se informa el resultado de cada línea.
 */
function ImportarPersonas({ alTerminar, alCerrar }) {
  const [texto, setTexto] = useState("");
  const [resultados, setResultados] = useState(null);
  const [enviando, setEnviando] = useState(false);

  async function importar() {
    const lineas = texto
      .split("\n")
      .map((linea) => linea.trim())
      .filter(Boolean);
    if (lineas.length === 0) return;
    setEnviando(true);
    const filas = [];
    for (const linea of lineas) {
      const partes = linea.split(/[;\t]/).map((parte) => parte.trim());
      const [nombre_completo, rut, correo, rolTexto = "", alias = ""] = partes;
      const rol = (rolTexto || "jugador").toLowerCase();
      try {
        await api.crear("participantes", { nombre_completo, rut, correo, rol, alias });
        filas.push({ linea, ok: true, detalle: "Creada" });
      } catch (e) {
        filas.push({ linea, ok: false, detalle: e.tipo === "conexion" ? "Sin conexión con la API." : e.detalle });
      }
    }
    setResultados(filas);
    setEnviando(false);
    alTerminar();
  }

  const creadas = resultados ? resultados.filter((r) => r.ok).length : 0;

  return (
    <div className="panel">
      <h2>Importar personas</h2>
      <p className="secundario">
        Una persona por línea: <code>Nombre completo; RUT; correo; rol; alias</code>. El rol y el alias son
        opcionales (sin rol, queda como jugador). Los jueces y porteros importados necesitan después un PIN.
      </p>
      <textarea
        className="area-importar"
        rows={6}
        value={texto}
        onChange={(e) => setTexto(e.target.value)}
        placeholder={"Ana Pérez Soto; 12.345.678-5; ana.perez@correo.cl\nLuis Rojas; 11.111.111-1; luis@correo.cl; jugador; Lucho"}
      />
      <div className="formulario-botones">
        <button type="button" className="primario" onClick={importar} disabled={enviando || !texto.trim()}>
          {enviando ? "Importando…" : "Importar"}
        </button>
        <button type="button" onClick={alCerrar} disabled={enviando}>
          Cerrar
        </button>
      </div>
      {resultados && (
        <>
          <p>
            <strong>
              {creadas} de {resultados.length} creadas.
            </strong>
          </p>
          <ul className="lista-resultados">
            {resultados.map((fila, indice) => (
              <li key={indice} className={fila.ok ? "ok" : "error"}>
                {fila.ok ? "✔" : "✖"} <code>{fila.linea}</code> — {fila.detalle}
              </li>
            ))}
          </ul>
        </>
      )}
    </div>
  );
}
