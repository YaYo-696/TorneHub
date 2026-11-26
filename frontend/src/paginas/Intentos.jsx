import { useEffect, useState } from "react";
import { api } from "../api.js";
import { Aviso, EstadoCarga } from "../componentes/Basicos.jsx";
import { centesimasATexto, textoACentesimas } from "../formato.js";
import { useDatos } from "../useDatos.js";
import { etiqueta, PENALIZACIONES } from "../textos.js";

/**
 * Intentos de los torneos por marca (cubo): listar, corregir y borrar.
 * Los intentos se cargan normalmente desde la app del juez.
 * Solo se corrigen los de la ronda actual (lo controla la API).
 */
export default function Intentos() {
  const torneos = useDatos(() => api.listar("torneos"), []);
  const torneosMarca = (torneos.datos || []).filter((t) => t.formato === "por_marca" && t.ronda_actual > 0);

  const [torneoId, setTorneoId] = useState("");
  const [ronda, setRonda] = useState("");
  const [editando, setEditando] = useState(null); // { id, tiempo, penalizacion }
  const [aviso, setAviso] = useState(null);

  // Por defecto: el primer torneo por marca en curso, en su ronda actual
  useEffect(() => {
    if (!torneoId && torneosMarca.length > 0) {
      const elegido = torneosMarca.find((t) => t.estado === "en_curso") || torneosMarca[0];
      setTorneoId(String(elegido.id));
      setRonda(String(elegido.ronda_actual));
    }
  }, [torneosMarca, torneoId]);

  const torneo = torneosMarca.find((t) => String(t.id) === torneoId);
  const intentos = useDatos(
    () => (torneoId ? api.listar("intentos", { torneo: torneoId, ronda }) : Promise.resolve([])),
    [torneoId, ronda],
  );

  async function guardar(intento) {
    const datos = { penalizacion: editando.penalizacion };
    if (editando.penalizacion !== "dnf") {
      const centesimas = textoACentesimas(editando.tiempo);
      if (!centesimas) {
        setAviso({ tipo: "error", texto: "Escribe el tiempo en segundos, por ejemplo 12.34 o 1:05.21." });
        return;
      }
      datos.tiempo_cs = centesimas;
    }
    try {
      await api.editar("intentos", intento.id, datos);
      setAviso({ tipo: "ok", texto: "Intento corregido." });
      setEditando(null);
      intentos.recargar();
    } catch (e) {
      setAviso({ tipo: "error", texto: e.detalle });
    }
  }

  async function borrar(intento) {
    if (!window.confirm(`¿Borrar el intento ${intento.numero} de ${intento.participante_nombre}?`)) return;
    try {
      await api.borrar("intentos", intento.id);
      setAviso({ tipo: "ok", texto: "Intento borrado." });
      intentos.recargar();
    } catch (e) {
      setAviso({ tipo: "error", texto: e.detalle });
    }
  }

  return (
    <section>
      <header className="encabezado-pagina">
        <div>
          <h1>Intentos del cubo</h1>
          <p className="descripcion">Tiempos en segundos: escribe 12.34 o 1:05.21. Con DNF no hay tiempo.</p>
        </div>
      </header>

      <div className="barra-filtros">
        <label className="filtro">
          Torneo:{" "}
          <select
            value={torneoId}
            onChange={(e) => {
              const elegido = torneosMarca.find((t) => String(t.id) === e.target.value);
              setTorneoId(e.target.value);
              setRonda(elegido ? String(elegido.ronda_actual) : "");
              setEditando(null);
            }}
          >
            {torneosMarca.map((t) => (
              <option key={t.id} value={t.id}>
                {t.nombre} ({t.evento_nombre})
              </option>
            ))}
          </select>
        </label>
        {torneo && (
          <label className="filtro">
            Ronda:{" "}
            <select value={ronda} onChange={(e) => setRonda(e.target.value)}>
              {Array.from({ length: torneo.ronda_actual }, (_, i) => i + 1).map((r) => (
                <option key={r} value={r}>
                  {r}
                </option>
              ))}
            </select>
          </label>
        )}
      </div>

      {torneos.datos && torneosMarca.length === 0 && (
        <p className="vacio">No hay torneos por marca iniciados.</p>
      )}

      <Aviso aviso={aviso} alCerrar={() => setAviso(null)} />
      <EstadoCarga {...intentos} />

      {intentos.datos && intentos.datos.length === 0 && torneoId && (
        <p className="vacio">No hay intentos en esta ronda.</p>
      )}

      {intentos.datos && intentos.datos.length > 0 && (
        <table className="tabla">
          <thead>
            <tr>
              <th>Competidor</th>
              <th>Intento</th>
              <th>Tiempo</th>
              <th>Penalización</th>
              <th>Juez</th>
              <th className="columna-acciones">Acciones</th>
            </tr>
          </thead>
          <tbody>
            {intentos.datos.map((intento) =>
              editando?.id === intento.id ? (
                <tr key={intento.id} className="fila-editando">
                  <td>{intento.participante_nombre}</td>
                  <td>{intento.numero}</td>
                  <td>
                    <input
                      type="text"
                      inputMode="decimal"
                      value={editando.tiempo}
                      disabled={editando.penalizacion === "dnf"}
                      onChange={(e) => setEditando({ ...editando, tiempo: e.target.value })}
                      aria-label="Tiempo en segundos"
                    />
                  </td>
                  <td>
                    <select
                      value={editando.penalizacion}
                      onChange={(e) => setEditando({ ...editando, penalizacion: e.target.value })}
                      aria-label="Penalización"
                    >
                      {PENALIZACIONES.map(([valor, texto]) => (
                        <option key={valor} value={valor}>
                          {texto}
                        </option>
                      ))}
                    </select>
                  </td>
                  <td>{intento.registrado_por}</td>
                  <td className="acciones">
                    <button type="button" className="primario" onClick={() => guardar(intento)}>
                      Guardar
                    </button>
                    <button type="button" onClick={() => setEditando(null)}>
                      Cancelar
                    </button>
                  </td>
                </tr>
              ) : (
                <tr key={intento.id}>
                  <td>{intento.participante_nombre}</td>
                  <td>{intento.numero}</td>
                  <td className="tiempo">
                    <strong>{intento.tiempo_texto}</strong>
                  </td>
                  <td>{etiqueta(PENALIZACIONES, intento.penalizacion)}</td>
                  <td>{intento.registrado_por}</td>
                  <td className="acciones">
                    <button
                      type="button"
                      onClick={() => {
                        setAviso(null);
                        setEditando({
                          id: intento.id,
                          tiempo: centesimasATexto(intento.tiempo_cs),
                          penalizacion: intento.penalizacion,
                        });
                      }}
                    >
                      Corregir
                    </button>
                    <button type="button" className="peligro" onClick={() => borrar(intento)}>
                      Borrar
                    </button>
                  </td>
                </tr>
              ),
            )}
          </tbody>
        </table>
      )}
    </section>
  );
}
