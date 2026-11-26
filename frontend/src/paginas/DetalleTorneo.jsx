import { useState } from "react";
import { Link, useParams } from "react-router-dom";
import { api } from "../api.js";
import { Aviso, EstadoCarga, Etiqueta } from "../componentes/Basicos.jsx";
import { puntos } from "../formato.js";
import { useDatos } from "../useDatos.js";
import {
  ESTADOS_INSCRIPCION,
  ESTADOS_PARTIDA,
  ESTADOS_TORNEO,
  etiqueta,
  FORMATOS_MARCA,
  FORMATOS_TORNEO,
} from "../textos.js";

/**
 * Detalle de un torneo: datos, botones de las acciones (iniciar, siguiente
 * ronda, finalizar), inscripciones con check-in y, según el formato, el
 * cuadro de eliminación, la tabla de puntos o el ranking del cubo.
 */
export default function DetalleTorneo() {
  const { id } = useParams();
  const [ronda, setRonda] = useState(""); // ronda elegida del ranking (solo por marca)
  const [aviso, setAviso] = useState(null);

  const torneo = useDatos(() => api.obtener("torneos", id), [id]);
  const inscripciones = useDatos(() => api.listar("inscripciones", { torneo: id }), [id]);
  const tabla = useDatos(() => api.consultar(`/torneos/${id}/tabla/`, { ronda }), [id, ronda]);

  function recargarTodo() {
    torneo.recargar();
    inscripciones.recargar();
    tabla.recargar();
  }

  /** Ejecuta una operación, muestra el resultado y vuelve a cargar todo. */
  async function ejecutar(operacion, textoOk, pregunta) {
    if (pregunta && !window.confirm(pregunta)) return;
    setAviso(null);
    try {
      await operacion();
      setAviso({ tipo: "ok", texto: textoOk });
      recargarTodo();
    } catch (e) {
      setAviso({ tipo: "error", texto: e.detalle });
    }
  }

  const t = torneo.datos;
  if (!t) {
    return (
      <section>
        <Link to="/torneos">← Torneos</Link>
        <EstadoCarga datos={t} error={torneo.error} cargando={torneo.cargando} />
      </section>
    );
  }

  const abiertas = t.estado === "inscripciones_abiertas";
  const enCurso = t.estado === "en_curso";

  return (
    <section>
      <Link to={`/torneos?evento=${t.evento}`}>← Torneos de {t.evento_nombre}</Link>

      <header className="encabezado-pagina">
        <div>
          <h1>{t.nombre}</h1>
          <p className="descripcion">
            {t.disciplina_nombre} · {etiqueta(FORMATOS_TORNEO, t.formato)}
            {t.formato_marca && ` · ${etiqueta(FORMATOS_MARCA, t.formato_marca)}`} · {t.evento_nombre}
          </p>
          <p>
            <Etiqueta valor={t.estado} pares={ESTADOS_TORNEO} />{" "}
            {t.ronda_actual > 0 && <span className="secundario">Ronda {t.ronda_actual}</span>}{" "}
            <span className="secundario">
              · {t.inscritos_confirmados} / {t.cupo_maximo} confirmados
            </span>
          </p>
          {tabla.datos?.campeon && <p className="campeon">🏆 Campeón: {tabla.datos.campeon}</p>}
        </div>

        <div className="botones-accion">
          {t.estado === "borrador" && (
            <button
              type="button"
              onClick={() =>
                ejecutar(() => api.editar("torneos", t.id, { estado: "inscripciones_abiertas" }), "Inscripciones abiertas.")
              }
            >
              Abrir inscripciones
            </button>
          )}
          {abiertas && (
            <button
              type="button"
              className="primario"
              onClick={() =>
                ejecutar(
                  () => api.accion("torneos", t.id, "iniciar"),
                  "Torneo iniciado: ronda 1.",
                  "¿Iniciar el torneo? Se cierran las inscripciones.",
                )
              }
            >
              Iniciar torneo
            </button>
          )}
          {enCurso && (
            <button
              type="button"
              className="primario"
              onClick={() =>
                ejecutar(
                  () => api.accion("torneos", t.id, "siguiente_ronda"),
                  "Listo: se avanzó de ronda (o el torneo terminó).",
                  `¿Cerrar la ronda ${t.ronda_actual} y avanzar?`,
                )
              }
            >
              Siguiente ronda
            </button>
          )}
          {enCurso && t.formato === "por_puntos" && (
            <button
              type="button"
              className="peligro"
              onClick={() =>
                ejecutar(
                  () => api.accion("torneos", t.id, "finalizar"),
                  "Torneo finalizado.",
                  "¿Finalizar el torneo? El campeón será el primero de la tabla.",
                )
              }
            >
              Finalizar torneo
            </button>
          )}
        </div>
      </header>

      <Aviso aviso={aviso} alCerrar={() => setAviso(null)} />

      <div className="panel">
        {t.formato === "eliminacion_directa" && (
          <>
            <h2>Cuadro</h2>
            <EstadoCarga {...tabla} />
            {tabla.datos && <Cuadro rondas={tabla.datos.rondas} />}
          </>
        )}
        {t.formato === "por_puntos" && (
          <>
            <h2>Tabla de posiciones</h2>
            <EstadoCarga {...tabla} />
            {tabla.datos && <TablaPuntos filas={tabla.datos.filas} />}
            {enCurso && (
              <PareosPorPuntos torneo={t} inscripciones={inscripciones.datos || []} alCambiar={recargarTodo} />
            )}
          </>
        )}
        {t.formato === "por_marca" && (
          <>
            <h2>Ranking</h2>
            <EstadoCarga {...tabla} />
            {tabla.datos && <Ranking tabla={tabla.datos} ronda={ronda} setRonda={setRonda} />}
          </>
        )}
      </div>
      <div className="panel">
        <h2>Inscripciones</h2>
        <Inscripciones
          torneo={t}
          inscripciones={inscripciones}
          ejecutar={ejecutar}
        />
      </div>
    </section>
  );
}

// --- Inscripciones ------------------------------------------------------------

function Inscripciones({ torneo, inscripciones, ejecutar }) {
  const abiertas = torneo.estado === "inscripciones_abiertas";
  const participantes = useDatos(
    () => (abiertas ? api.listar("participantes") : Promise.resolve([])),
    [abiertas],
  );
  const [nuevo, setNuevo] = useState("");

  const lista = inscripciones.datos;
  const yaInscritos = new Set((lista || []).map((i) => i.participante));

  return (
    <>
      {abiertas && (
        <form
          className="fila-formulario"
          onSubmit={(e) => {
            e.preventDefault();
            if (!nuevo) return;
            ejecutar(
              () => api.crear("inscripciones", { torneo: torneo.id, participante: Number(nuevo) }),
              "Participante inscrito.",
            );
            setNuevo("");
          }}
        >
          <select value={nuevo} onChange={(e) => setNuevo(e.target.value)}>
            <option value="">— Inscribir a… —</option>
            {(participantes.datos || [])
              .filter((p) => p.activo && !yaInscritos.has(p.id))
              .map((p) => (
                <option key={p.id} value={p.id}>
                  {p.nombre_completo} ({p.rut})
                </option>
              ))}
          </select>
          <button type="submit" className="primario">
            Inscribir
          </button>
        </form>
      )}

      <EstadoCarga {...inscripciones} />
      {lista && lista.length === 0 && <p className="vacio">Todavía no hay inscritos.</p>}
      {lista && lista.length > 0 && (
        <table className="tabla tabla-compacta">
          <thead>
            <tr>
              <th>Participante</th>
              <th>Estado</th>
              <th>Check-in</th>
              <th>Semilla</th>
              <th>Ronda</th>
              <th className="columna-acciones">Acciones</th>
            </tr>
          </thead>
          <tbody>
            {lista.map((inscripcion) => (
              <tr key={inscripcion.id}>
                <td>
                  {inscripcion.participante_nombre}
                  <div className="secundario">{inscripcion.participante_rut}</div>
                </td>
                <td>
                  <Etiqueta valor={inscripcion.estado} pares={ESTADOS_INSCRIPCION} />
                </td>
                <td>{inscripcion.check_in ? "✔" : "—"}</td>
                <td>{inscripcion.semilla ?? "—"}</td>
                <td>{inscripcion.ronda_alcanzada}</td>
                <td className="acciones">
                  {!inscripcion.check_in && inscripcion.estado !== "cancelada" && (
                    <button
                      type="button"
                      onClick={() =>
                        ejecutar(
                          () => api.accion("inscripciones", inscripcion.id, "check_in"),
                          `Check-in de ${inscripcion.participante_nombre}.`,
                        )
                      }
                    >
                      Check-in
                    </button>
                  )}
                  {abiertas && inscripcion.estado !== "cancelada" && (
                    <button
                      type="button"
                      onClick={() =>
                        ejecutar(
                          () => api.editar("inscripciones", inscripcion.id, { estado: "cancelada" }),
                          "Inscripción cancelada.",
                        )
                      }
                    >
                      Cancelar
                    </button>
                  )}
                  <button
                    type="button"
                    className="peligro"
                    onClick={() =>
                      ejecutar(
                        () => api.borrar("inscripciones", inscripcion.id),
                        "Inscripción borrada.",
                        `¿Borrar la inscripción de ${inscripcion.participante_nombre}?`,
                      )
                    }
                  >
                    Borrar
                  </button>
                </td>
              </tr>
            ))}
          </tbody>
        </table>
      )}
    </>
  );
}

// --- Eliminación directa: cuadro por rondas ------------------------------------

function Cuadro({ rondas }) {
  if (!rondas || rondas.length === 0) {
    return <p className="vacio">Las partidas se crean al iniciar el torneo.</p>;
  }
  return (
    <div className="cuadro">
      {rondas.map((ronda) => (
        <div key={ronda.ronda} className="cuadro-ronda">
          <h3>Ronda {ronda.ronda}</h3>
          {ronda.partidas.map((partida) => (
            <TarjetaPartida key={partida.id} partida={partida} />
          ))}
        </div>
      ))}
    </div>
  );
}

function TarjetaPartida({ partida }) {
  const ganador = partida.ganador_nombre;
  return (
    <div className={`tarjeta-cuadro estado-${partida.estado}`}>
      <div className={ganador && ganador === partida.jugador_a_nombre ? "ganador" : ""}>
        {partida.jugador_a_nombre}
      </div>
      <div className={ganador && ganador === partida.jugador_b_nombre ? "ganador" : ""}>
        {partida.es_bye ? <em>Pase libre</em> : partida.jugador_b_nombre}
      </div>
      <small>
        {etiqueta(ESTADOS_PARTIDA, partida.estado)}
        {partida.espacio_nombre && ` · ${partida.espacio_nombre}`}
      </small>
    </div>
  );
}

// --- Por puntos: tabla y pareos manuales ---------------------------------------

function TablaPuntos({ filas }) {
  if (!filas || filas.length === 0) return <p className="vacio">Sin jugadores confirmados.</p>;
  return (
    <table className="tabla tabla-compacta">
      <thead>
        <tr>
          <th>#</th>
          <th>Jugador</th>
          <th>PJ</th>
          <th>G</th>
          <th>E</th>
          <th>P</th>
          <th>Pts</th>
        </tr>
      </thead>
      <tbody>
        {filas.map((fila) => (
          <tr key={fila.inscripcion}>
            <td>{fila.posicion}</td>
            <td>{fila.participante_nombre}</td>
            <td>{fila.pj}</td>
            <td>{fila.g}</td>
            <td>{fila.e}</td>
            <td>{fila.p}</td>
            <td>
              <strong>{puntos(fila.pts)}</strong>
            </td>
          </tr>
        ))}
      </tbody>
    </table>
  );
}

function PareosPorPuntos({ torneo, inscripciones, alCambiar }) {
  const partidas = useDatos(
    () => api.listar("partidas", { torneo: torneo.id, ronda: torneo.ronda_actual }),
    [torneo.id, torneo.ronda_actual],
  );
  const [jugadorA, setJugadorA] = useState("");
  const [jugadorB, setJugadorB] = useState("");
  const [errores, setErrores] = useState(null);

  const confirmadas = inscripciones.filter((i) => i.estado === "confirmada");

  async function crear(evento) {
    evento.preventDefault();
    setErrores(null);
    try {
      await api.crear("partidas", {
        torneo: torneo.id,
        jugador_a: jugadorA ? Number(jugadorA) : null,
        jugador_b: jugadorB ? Number(jugadorB) : null,
      });
      setJugadorA("");
      setJugadorB("");
      partidas.recargar();
      alCambiar();
    } catch (e) {
      setErrores(e);
    }
  }

  const selector = (valor, setValor, campo) => (
    <div className={`campo ${errores?.campos[campo] ? "campo-con-error" : ""}`}>
      <select value={valor} onChange={(e) => setValor(e.target.value)} aria-label={campo}>
        <option value="">— Jugador —</option>
        {confirmadas.map((i) => (
          <option key={i.id} value={i.id}>
            {i.participante_nombre}
          </option>
        ))}
      </select>
      {errores?.campos[campo] && <small className="error-campo">{errores.campos[campo]}</small>}
    </div>
  );

  return (
    <>
      <h3>Pareos de la ronda {torneo.ronda_actual}</h3>
      <form className="fila-formulario" onSubmit={crear}>
        {selector(jugadorA, setJugadorA, "jugador_a")}
        <span>vs</span>
        {selector(jugadorB, setJugadorB, "jugador_b")}
        <button type="submit" className="primario">
          Crear pareo
        </button>
      </form>
      {errores && Object.keys(errores.campos).length === 0 && (
        <div className="aviso aviso-error">{errores.message}</div>
      )}
      <EstadoCarga {...partidas} />
      {partidas.datos && partidas.datos.length === 0 && (
        <p className="vacio">Todavía no hay pareos en esta ronda.</p>
      )}
      <ul className="lista-pareos">
        {(partidas.datos || []).map((p) => (
          <li key={p.id}>
            {p.jugador_a_nombre} vs {p.jugador_b_nombre}{" "}
            <Etiqueta valor={p.estado} pares={ESTADOS_PARTIDA} />
            {p.ganador_nombre && <span className="secundario"> · {p.ganador_nombre === "Empate" ? "Empate" : `Gana ${p.ganador_nombre}`}</span>}
          </li>
        ))}
      </ul>
      <p className="secundario">Las mesas y los resultados se manejan en Partidas o desde la app.</p>
    </>
  );
}

// --- Por marca: ranking de la ronda ------------------------------------------

function Ranking({ tabla, ronda, setRonda }) {
  const cantidad = tabla.formato_marca === "mo3" ? 3 : 5;
  const rondaMostrada = tabla.ronda || 0;

  if (!rondaMostrada) return <p className="vacio">El ranking aparece al iniciar el torneo.</p>;

  const rondas = Array.from({ length: tabla.ronda_actual }, (_, i) => i + 1);
  const numeros = Array.from({ length: cantidad }, (_, i) => i + 1);

  return (
    <>
      <label className="filtro">
        Ronda:{" "}
        <select value={ronda || rondaMostrada} onChange={(e) => setRonda(e.target.value)}>
          {rondas.map((r) => (
            <option key={r} value={r}>
              {r}
            </option>
          ))}
        </select>
      </label>
      <span className="secundario"> · Clasifican {tabla.clasifican_por_ronda}</span>
      <table className="tabla tabla-compacta">
        <thead>
          <tr>
            <th>#</th>
            <th>Competidor</th>
            {numeros.map((n) => (
              <th key={n}>{n}</th>
            ))}
            <th>Mejor</th>
            <th>Promedio</th>
          </tr>
        </thead>
        <tbody>
          {tabla.filas.map((fila) => {
            const porNumero = Object.fromEntries(fila.intentos.map((i) => [i.numero, i.texto]));
            const clasifica = fila.completo && fila.posicion <= tabla.clasifican_por_ronda;
            return (
              <tr key={fila.inscripcion} className={clasifica ? "fila-clasifica" : ""}>
                <td>{fila.posicion}</td>
                <td>{fila.participante_nombre}</td>
                {numeros.map((n) => (
                  <td key={n} className="tiempo">
                    {porNumero[n] || "·"}
                  </td>
                ))}
                <td className="tiempo">{fila.mejor || "—"}</td>
                <td className="tiempo">
                  <strong>{fila.promedio || "—"}</strong>
                </td>
              </tr>
            );
          })}
        </tbody>
      </table>
    </>
  );
}
