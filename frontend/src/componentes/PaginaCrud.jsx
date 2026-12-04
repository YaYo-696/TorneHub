import { useState } from "react";
import { api } from "../api.js";
import { useDatos } from "../useDatos.js";
import { Aviso, EstadoCarga } from "./Basicos.jsx";
import Formulario from "./Formulario.jsx";

/**
 * Página de CRUD de un recurso: tabla + crear (POST) + editar (PATCH) + borrar (DELETE).
 *
 * columnas: [{ titulo, valor: (fila) => lo que se muestra }]
 * campos: definiciones del formulario (ver Campo.jsx)
 * filtros: query params fijos para listar (ej. { evento: 4 })
 * conBusqueda: muestra el buscador (?search=)
 * describir(fila): cómo se nombra el registro al pedir confirmación para borrar
 * accionesExtra(fila): botones o enlaces adicionales por fila
 */
export default function PaginaCrud({
  titulo,
  descripcion,
  recurso,
  columnas,
  campos,
  filtros = {},
  conBusqueda = false,
  textoBusqueda = "Buscar…",
  describir = (fila) => `el registro ${fila.id}`,
  accionesExtra,
  encabezadoExtra,
  version = 0, // cambiarlo obliga a recargar la lista (por ejemplo, después de importar)
}) {
  const [textoBuscador, setTextoBuscador] = useState("");
  const [busqueda, setBusqueda] = useState("");
  const [edicion, setEdicion] = useState(null); // null | "nuevo" | el registro que se edita
  const [aviso, setAviso] = useState(null);

  const claveFiltros = JSON.stringify(filtros);
  const { datos, error, cargando, recargar } = useDatos(
    () => api.listar(recurso, { ...filtros, search: busqueda }),
    [recurso, busqueda, claveFiltros, version],
  );

  async function borrar(fila) {
    if (!window.confirm(`¿Seguro que quieres borrar ${describir(fila)}? No se puede deshacer.`)) return;
    try {
      await api.borrar(recurso, fila.id);
      setAviso({ tipo: "ok", texto: "Registro borrado." });
      recargar();
    } catch (e) {
      // 409: la API explica qué lo impide (por ejemplo, "tiene 3 torneos asociados")
      setAviso({ tipo: "error", texto: e.detalle });
    }
  }

  function abrir(modo) {
    setAviso(null);
    setEdicion(modo);
  }

  return (
    <section>
      <header className="encabezado-pagina">
        <div>
          <h1>{titulo}</h1>
          {descripcion && <p className="descripcion">{descripcion}</p>}
        </div>
        <button type="button" className="primario" onClick={() => abrir("nuevo")}>
          + Nuevo
        </button>
      </header>

      <div className="barra-filtros">
        {encabezadoExtra}
        {conBusqueda && (
          <form
            className="buscador"
            onSubmit={(e) => {
              e.preventDefault();
              setBusqueda(textoBuscador.trim());
            }}
          >
            <input
              type="search"
              placeholder={textoBusqueda}
              value={textoBuscador}
              onChange={(e) => setTextoBuscador(e.target.value)}
            />
            <button type="submit">Buscar</button>
          </form>
        )}
      </div>

      <Aviso aviso={aviso} alCerrar={() => setAviso(null)} />

      {edicion && (
        <div className="panel">
          <h2>{edicion === "nuevo" ? `Nuevo registro` : `Editar ${describir(edicion)}`}</h2>
          <Formulario
            key={edicion === "nuevo" ? "nuevo" : edicion.id}
            campos={campos}
            inicial={edicion === "nuevo" ? null : edicion}
            enviar={(datosFormulario) =>
              edicion === "nuevo"
                ? api.crear(recurso, datosFormulario)
                : api.editar(recurso, edicion.id, datosFormulario)
            }
            alTerminar={() => {
              setAviso({ tipo: "ok", texto: edicion === "nuevo" ? "Registro creado." : "Cambios guardados." });
              setEdicion(null);
              recargar();
            }}
            alCancelar={() => setEdicion(null)}
          />
        </div>
      )}

      <EstadoCarga datos={datos} error={error} cargando={cargando} />

      {datos && datos.length === 0 && <p className="vacio">No hay registros.</p>}

      {datos && datos.length > 0 && (
        <table className="tabla">
          <thead>
            <tr>
              {columnas.map((columna) => (
                <th key={columna.titulo}>{columna.titulo}</th>
              ))}
              <th className="columna-acciones">Acciones</th>
            </tr>
          </thead>
          <tbody>
            {datos.map((fila) => (
              <tr key={fila.id}>
                {columnas.map((columna) => (
                  <td key={columna.titulo}>{columna.valor(fila)}</td>
                ))}
                <td className="acciones">
                  {accionesExtra && accionesExtra(fila)}
                  <button type="button" onClick={() => abrir(fila)}>
                    Editar
                  </button>
                  <button type="button" className="peligro" onClick={() => borrar(fila)}>
                    Borrar
                  </button>
                </td>
              </tr>
            ))}
          </tbody>
        </table>
      )}
    </section>
  );
}
