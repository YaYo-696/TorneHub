import { useState } from "react";
import { Link, useParams } from "react-router-dom";
import { api } from "../api.js";
import { Aviso, EstadoCarga, Etiqueta } from "../componentes/Basicos.jsx";
import CargaMarcas from "../componentes/CargaMarcas.jsx";
import { conUnidad, puntos } from "../formato.js";
import { useDatos } from "../useDatos.js";
import {
  ESTADOS_INSCRIPCION,
  ESTADOS_PARTIDA,
  ESTADOS_TORNEO,
  etiqueta,
  FORMATOS_TORNEO,
} from "../textos.js";

/**
 * Detalle de un torneo: datos, botones de las acciones (iniciar, siguiente
 * ronda, finalizar), inscripciones con check-in y, según el formato, el
 * cuadro de eliminación, la tabla de puntos o el ranking por marca.
 * Si la disciplina es por marcas, también la carga de marcas: del ranking
 * (formato por_marca) o de cada duelo (eliminación y por puntos).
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
            {t.disciplina_nombre} · {etiqueta(FORMATOS_TORNEO, t.formato)} · {t.evento_nombre}
          </p>
          {t.marca && <p className="secundario">{t.marca.descripcion}</p>}
          <p>
            <Etiqueta valor={t.estado} pares={ESTADOS_TORNEO} />{" "}
            {t.ronda_actual > 0 && (
              <span className="secundario">
                Ronda {t.ronda_actual}
                {t.rondas_totales ? ` de ${t.rondas_totales}` : ""}
              </span>
            )}{" "}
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
              onClick={() =>
                ejecutar(
                  () => api.accion("torneos", t.id, "generar_pareos"),
                  "Pareos armados para los que no tenían partida en esta ronda.",
                )
              }
            >
              Armar pareos faltantes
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
            {tabla.datos && <Cuadro rondas={tabla.datos.rondas} unidad={t.marca?.unidad} />}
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
            {enCurso && tabla.datos && tabla.datos.ronda === t.ronda_actual && (
              <>
                <h3>Marcas de la ronda {t.ronda_actual}</h3>
                <CargaMarcas
                  torneo={t}
                  plegada
                  competidores={tabla.datos.filas.map((f) => ({
                    inscripcion: f.inscripcion,
                    nombre: f.participante_nombre,
                  }))}
                  alCambiar={tabla.recargar}
                />
              </>
            )}
          </>
        )}
      </div>
      {t.marca && t.formato !== "por_marca" && enCurso && (
        <div className="panel">
          <h2>Marcas de los duelos · ronda {t.ronda_actual}</h2>
          <DuelosPorMarcas torneo={t} alCambiar={recargarTodo} />
        </div>
      )}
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
  const lista = inscripciones.datos;

  return (
    <>
      {abiertas && (
        <InscribirVarios
          torneo={torneo}
          yaInscritos={new Set((lista || []).map((i) => i.participante))}
          alTerminar={inscripciones.recargar}
        />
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

function Cuadro({ rondas, unidad }) {
  if (!rondas || rondas.length === 0) {
    return <p className="vacio">Las partidas se crean al iniciar el torneo.</p>;
  }
  return (
    <div className="cuadro">
      {rondas.map((ronda) => (
        <div key={ronda.ronda} className="cuadro-ronda">
          <h3>Ronda {ronda.ronda}</h3>
          {ronda.partidas.map((partida) => (
            <TarjetaPartida key={partida.id} partida={partida} unidad={unidad} />
          ))}
        </div>
      ))}
    </div>
  );
}

function TarjetaPartida({ partida, unidad }) {
  const ganador = partida.ganador_nombre;
  // En las disciplinas por marcas se ve la marca de cada uno
  const marca = (lado) =>
    partida.marcas?.[lado].resultado ? (
      <span className="marca-chica"> {conUnidad(partida.marcas[lado].resultado, unidad)}</span>
    ) : null;
  return (
    <div className={`tarjeta-cuadro estado-${partida.estado}`}>
      <div className={ganador && ganador === partida.jugador_a_nombre ? "ganador" : ""}>
        {partida.jugador_a_nombre}
        {marca("a")}
      </div>
      <div className={ganador && ganador === partida.jugador_b_nombre ? "ganador" : ""}>
        {partida.es_bye ? <em>Pase libre</em> : partida.jugador_b_nombre}
        {marca("b")}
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
      <p className="secundario">
        La API arma los pareos sola al iniciar y al cerrar cada ronda (sistema suizo, sin revanchas). Aquí puedes
        agregar uno a mano si hace falta.
      </p>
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
  const cantidad = tabla.marca?.intentos || 0;
  const unidad = tabla.marca?.unidad;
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
      <span className="secundario">
        {" "}
        · Clasifican {tabla.clasifican_por_ronda} · {tabla.marca?.descripcion}
      </span>
      <table className="tabla tabla-compacta">
        <thead>
          <tr>
            <th>#</th>
            <th>Competidor</th>
            {numeros.map((n) => (
              <th key={n}>{n}</th>
            ))}
            <th>Mejor</th>
            <th>Marca</th>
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
                <td className="tiempo">{conUnidad(fila.mejor, unidad) || "—"}</td>
                <td className="tiempo">
                  <strong>{conUnidad(fila.resultado, unidad) || "—"}</strong>
                </td>
              </tr>
            );
          })}
        </tbody>
      </table>
    </>
  );
}

// --- Duelos de una disciplina por marcas (eliminación o por puntos) -----------

function DuelosPorMarcas({ torneo, alCambiar }) {
  const partidas = useDatos(
    () => api.listar("partidas", { torneo: torneo.id, ronda: torneo.ronda_actual }),
    [torneo.id, torneo.ronda_actual],
  );
  const [abierta, setAbierta] = useState(null); // id de la partida que se está cargando

  const duelos = (partidas.datos || []).filter((p) => !p.es_bye);
  const unidad = torneo.marca.unidad;

  return (
    <>
      <p className="secundario">
        Cada duelo lo gana la mejor marca: al completar los intentos de los dos, la API registra el
        resultado. Si empatan en todo, el juez decide en Partidas o en la app.
      </p>
      <EstadoCarga {...partidas} />
      {partidas.datos && duelos.length === 0 && <p className="vacio">No hay duelos en esta ronda.</p>}
      <ul className="lista-duelos">
        {duelos.map((p) => {
          const listo = p.estado === "en_juego" || p.estado === "finalizada";
          return (
            <li key={p.id}>
              <div className="duelo-resumen">
                <span>
                  {p.jugador_a_nombre} <strong>{conUnidad(p.marcas?.a.resultado, unidad) || "·"}</strong>{" "}
                  <span className="versus">vs</span> {p.jugador_b_nombre}{" "}
                  <strong>{conUnidad(p.marcas?.b.resultado, unidad) || "·"}</strong>
                </span>
                <Etiqueta valor={p.estado} pares={ESTADOS_PARTIDA} />
                {p.ganador_nombre && <span className="secundario">Gana {p.ganador_nombre}</span>}
                {listo ? (
                  <button type="button" onClick={() => setAbierta(abierta === p.id ? null : p.id)}>
                    {abierta === p.id ? "Cerrar" : "Marcas"}
                  </button>
                ) : (
                  <span className="secundario">Ponla en juego (Partidas o la app) para cargar marcas.</span>
                )}
              </div>
              {abierta === p.id && (
                <CargaMarcas
                  torneo={torneo}
                  partida={p}
                  competidores={[
                    { inscripcion: p.jugador_a, nombre: p.jugador_a_nombre },
                    { inscripcion: p.jugador_b, nombre: p.jugador_b_nombre },
                  ]}
                  alCambiar={() => {
                    partidas.recargar();
                    alCambiar();
                  }}
                />
              )}
            </li>
          );
        })}
      </ul>
    </>
  );
}

// --- Inscribir a varios jugadores de una vez -----------------------------------

/**
 * Lista de jugadores activos con casillas y buscador: se marcan varios y se
 * inscriben con una sola petición (POST /torneos/{id}/inscribir/). La API
 * responde qué pasó con cada uno (por ejemplo, si se llenó el cupo).
 */
function InscribirVarios({ torneo, yaInscritos, alTerminar }) {
  const jugadores = useDatos(() => api.listar("participantes", { rol: "jugador", activo: true }), []);
  const [buscar, setBuscar] = useState("");
  const [elegidos, setElegidos] = useState(new Set());
  const [confirmar, setConfirmar] = useState(true);
  const [resultado, setResultado] = useState(null);
  const [enviando, setEnviando] = useState(false);

  const texto = sinTildes(buscar);
  const disponibles = (jugadores.datos || []).filter(
    (p) => !yaInscritos.has(p.id) && (!texto || sinTildes(`${p.nombre_completo} ${p.alias} ${p.rut}`).includes(texto)),
  );

  function alternar(id) {
    setElegidos((previos) => {
      const nuevos = new Set(previos);
      if (nuevos.has(id)) nuevos.delete(id);
      else nuevos.add(id);
      return nuevos;
    });
  }

  async function inscribir() {
    setEnviando(true);
    setResultado(null);
    try {
      const respuesta = await api.accion("torneos", torneo.id, "inscribir", {
        participantes: [...elegidos],
        confirmar,
      });
      const nombres = Object.fromEntries((jugadores.datos || []).map((p) => [p.id, p.nombre_completo]));
      const fallidos = respuesta.detalle.filter((fila) => !fila.ok);
      setResultado({
        tipo: fallidos.length ? "error" : "ok",
        texto:
          `${respuesta.inscritos} inscrito(s).` +
          fallidos.map((fila) => ` ${nombres[fila.participante] || fila.participante}: ${fila.detalle}`).join(""),
      });
      setElegidos(new Set());
      alTerminar();
    } catch (e) {
      setResultado({ tipo: "error", texto: e.detalle });
    } finally {
      setEnviando(false);
    }
  }

  return (
    <div className="inscribir-varios">
      <div className="fila-formulario">
        <input
          type="search"
          placeholder="Buscar jugador por nombre, alias o RUT…"
          value={buscar}
          onChange={(e) => setBuscar(e.target.value)}
        />
        <button type="button" onClick={() => setElegidos(new Set(disponibles.map((p) => p.id)))}>
          Marcar los {disponibles.length}
        </button>
        <label className="filtro">
          <input type="checkbox" checked={confirmar} onChange={(e) => setConfirmar(e.target.checked)} /> Dejar
          confirmados
        </label>
        <button type="button" className="primario" disabled={enviando || elegidos.size === 0} onClick={inscribir}>
          {enviando ? "Inscribiendo…" : `Inscribir ${elegidos.size}`}
        </button>
      </div>
      <Aviso aviso={resultado} alCerrar={() => setResultado(null)} />
      <EstadoCarga {...jugadores} />
      <div className="lista-elegible">
        {disponibles.map((p) => (
          <label key={p.id} className={elegidos.has(p.id) ? "elegido" : ""}>
            <input type="checkbox" checked={elegidos.has(p.id)} onChange={() => alternar(p.id)} />
            {p.nombre_completo}
            {p.alias && <span className="secundario"> ({p.alias})</span>}
          </label>
        ))}
        {jugadores.datos && disponibles.length === 0 && <p className="vacio">No quedan jugadores por inscribir.</p>}
      </div>
    </div>
  );
}

/** "José Muñoz" -> "jose munoz" (para buscar sin fijarse en tildes ni mayúsculas). */
function sinTildes(texto) {
  return String(texto || "")
    .toLowerCase()
    .normalize("NFD")
    .replace(/[\u0300-\u036f]/g, "");
}
