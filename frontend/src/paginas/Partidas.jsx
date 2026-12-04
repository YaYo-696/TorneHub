import { useEffect, useState } from "react";
import { Link } from "react-router-dom";
import { api } from "../api.js";
import { Aviso, EstadoCarga } from "../componentes/Basicos.jsx";
import { conUnidad, hora } from "../formato.js";
import { useDatos } from "../useDatos.js";
import { ESTADOS_PARTIDA } from "../textos.js";

/**
 * Partidas de un evento en vista kanban por estado.
 * Desde aquí se asigna la mesa, se avanza el estado y, si hace falta,
 * se carga el resultado (lo normal es hacerlo desde la app del juez).
 * En las disciplinas por marcas el resultado lo pone la API con las marcas:
 * aquí solo se ven, y se decide a mano un empate de marcas.
 */
export default function Partidas() {
  const eventos = useDatos(() => api.listar("eventos"), []);
  const disciplinas = useDatos(() => api.listar("disciplinas"), []);
  const espacios = useDatos(() => api.listar("espacios", { activo: true }), []);
  const [eventoId, setEventoId] = useState("");
  const [torneoId, setTorneoId] = useState("");
  const [aviso, setAviso] = useState(null);

  // Por defecto se abre el evento que está en curso
  useEffect(() => {
    if (!eventoId && eventos.datos && eventos.datos.length > 0) {
      const enCurso = eventos.datos.find((e) => e.estado === "en_curso") || eventos.datos[0];
      setEventoId(String(enCurso.id));
    }
  }, [eventos.datos, eventoId]);

  const torneos = useDatos(
    () => (eventoId ? api.listar("torneos", { evento: eventoId }) : Promise.resolve([])),
    [eventoId],
  );
  const partidas = useDatos(
    () => (eventoId ? api.listar("partidas", { evento: eventoId, torneo: torneoId }) : Promise.resolve([])),
    [eventoId, torneoId],
  );

  const torneosPorId = Object.fromEntries((torneos.datos || []).map((t) => [t.id, t]));
  const disciplinasPorId = Object.fromEntries((disciplinas.datos || []).map((d) => [d.id, d]));
  // Los torneos por marca son un ranking: no tienen partidas
  const torneosConPartidas = (torneos.datos || []).filter((t) => t.formato !== "por_marca");

  async function ejecutar(partida, operacion, textoOk) {
    setAviso(null);
    try {
      await operacion();
      setAviso({ tipo: "ok", texto: textoOk });
    } catch (e) {
      setAviso({ tipo: "error", texto: `Partida ${partida.id}: ${e.detalle}` });
    }
    partidas.recargar();
  }

  const cambiar = (partida, datos, textoOk) =>
    ejecutar(partida, () => api.editar("partidas", partida.id, datos), textoOk);

  const registrarResultado = (partida, ganador) =>
    ejecutar(
      partida,
      () =>
        api.crear("resultados", {
          partida: partida.id,
          ganador,
          registrado_por: "Organizador (web)",
        }),
      "Resultado registrado.",
    );

  return (
    <section>
      <header className="encabezado-pagina">
        <div>
          <h1>Partidas</h1>
          <p className="descripcion">
            Un jugador no puede estar llamado o jugando en dos partidas a la vez, aunque sean de
            torneos distintos: la API lo impide.
          </p>
        </div>
        <div className="botones-accion">
          <button
            type="button"
            className="primario"
            disabled={!eventoId}
            onClick={async () => {
              setAviso(null);
              try {
                const r = await api.accion("eventos", eventoId, "despachar");
                setAviso({
                  tipo: "ok",
                  texto: r.llamadas.length
                    ? `Se llamaron ${r.llamadas.length} partida(s) a sus mesas.`
                    : `Nada que llamar ahora${r.en_espera[0] ? `: ${r.en_espera[0].motivo}` : "."}`,
                });
              } catch (e) {
                setAviso({ tipo: "error", texto: e.detalle });
              }
              partidas.recargar();
            }}
          >
            Llamar siguientes
          </button>
          <button type="button" onClick={() => partidas.recargar()}>
            Actualizar
          </button>
        </div>
      </header>

      <div className="barra-filtros">
        <label className="filtro">
          Evento:{" "}
          <select
            value={eventoId}
            onChange={(e) => {
              setEventoId(e.target.value);
              setTorneoId("");
            }}
          >
            {(eventos.datos || []).map((evento) => (
              <option key={evento.id} value={evento.id}>
                {evento.nombre}
              </option>
            ))}
          </select>
        </label>
        <label className="filtro">
          Torneo:{" "}
          <select value={torneoId} onChange={(e) => setTorneoId(e.target.value)}>
            <option value="">Todos</option>
            {torneosConPartidas.map((torneo) => (
              <option key={torneo.id} value={torneo.id}>
                {torneo.nombre}
              </option>
            ))}
          </select>
        </label>
      </div>

      <Aviso aviso={aviso} alCerrar={() => setAviso(null)} />
      <EstadoCarga {...partidas} />

      {partidas.datos && (
        <div className="kanban">
          {ESTADOS_PARTIDA.map(([estado, titulo]) => {
            const columna = partidas.datos.filter((p) => p.estado === estado);
            return (
              <div key={estado} className={`kanban-columna columna-${estado}`}>
                <h2>
                  {titulo} <span className="contador">{columna.length}</span>
                </h2>
                {columna.length === 0 && <p className="vacio">—</p>}
                {columna.map((partida) => {
                  const torneo = torneosPorId[partida.torneo];
                  const disciplina = torneo ? disciplinasPorId[torneo.disciplina] : null;
                  const espaciosValidos = (espacios.datos || []).filter(
                    (e) => !torneo || e.disciplinas.includes(torneo.disciplina),
                  );
                  return (
                    <TarjetaKanban
                      key={partida.id}
                      partida={partida}
                      unidad={torneo?.marca?.unidad}
                      admiteEmpate={Boolean(disciplina?.permite_empate && torneo?.formato === "por_puntos")}
                      espacios={espaciosValidos}
                      cambiar={cambiar}
                      registrarResultado={registrarResultado}
                    />
                  );
                })}
              </div>
            );
          })}
        </div>
      )}
    </section>
  );
}

function TarjetaKanban({ partida: p, unidad, admiteEmpate, espacios, cambiar, registrarResultado }) {
  const finalizada = p.estado === "finalizada";
  const porMarcas = p.tipo_competencia === "marca" && !p.es_bye;
  // Los dos completaron y la partida sigue en juego: empataron en todo
  const empateDeMarcas = porMarcas && p.estado === "en_juego" && p.marcas?.a.completo && p.marcas?.b.completo;

  return (
    <article className="tarjeta-kanban">
      <header>
        <strong>{p.torneo_nombre}</strong> · Ronda {p.ronda}
      </header>
      <p className="jugadores">
        {p.jugador_a_nombre}
        <span className="versus">vs</span>
        {p.es_bye ? <em>Pase libre</em> : p.jugador_b_nombre}
      </p>
      {porMarcas && (p.marcas.a.intentos.length > 0 || p.marcas.b.intentos.length > 0) && (
        <p className="marcas-partida">
          <span>{conUnidad(p.marcas.a.resultado, unidad) || `${p.marcas.a.intentos.length} intento(s)`}</span>
          <span className="versus">·</span>
          <span>{conUnidad(p.marcas.b.resultado, unidad) || `${p.marcas.b.intentos.length} intento(s)`}</span>
        </p>
      )}

      {!finalizada && (
        <label className="mesa">
          Mesa:{" "}
          <select
            value={p.espacio ?? ""}
            onChange={(e) =>
              cambiar(p, { espacio: e.target.value ? Number(e.target.value) : null }, "Mesa asignada.")
            }
          >
            <option value="">Sin mesa</option>
            {espacios.map((espacio) => (
              <option key={espacio.id} value={espacio.id}>
                {espacio.nombre}
              </option>
            ))}
          </select>
        </label>
      )}

      {p.hora_programada && !finalizada && <p className="secundario">Programada: {hora(p.hora_programada)}</p>}
      {p.hora_inicio && p.estado === "en_juego" && <p className="secundario">Desde las {hora(p.hora_inicio)}</p>}

      <div className="acciones">
        {p.estado === "pendiente" && (
          <button type="button" onClick={() => cambiar(p, { estado: "llamada" }, "Partida llamada a mesa.")}>
            Llamar a mesa
          </button>
        )}
        {p.estado === "llamada" && (
          <button type="button" className="primario" onClick={() => cambiar(p, { estado: "en_juego" }, "Partida en juego.")}>
            Empezar
          </button>
        )}
        {p.estado === "en_juego" && porMarcas && !empateDeMarcas && (
          <Link className="boton" to={`/torneos/${p.torneo}`}>
            Cargar marcas
          </Link>
        )}
        {empateDeMarcas && <span className="secundario">Empate de marcas: ¿quién gana?</span>}
        {p.estado === "en_juego" && (!porMarcas || empateDeMarcas) && (
          <>
            <button type="button" onClick={() => registrarResultado(p, p.jugador_a)}>
              Gana A
            </button>
            <button type="button" onClick={() => registrarResultado(p, p.jugador_b)}>
              Gana B
            </button>
            {admiteEmpate && !porMarcas && (
              <button type="button" onClick={() => registrarResultado(p, null)}>
                Empate
              </button>
            )}
          </>
        )}
        {finalizada && (
          <span className="resultado">
            {p.es_bye ? "Avanza por pase libre" : p.ganador_nombre === "Empate" ? "Empate" : `Ganó ${p.ganador_nombre}`}
          </span>
        )}
      </div>
    </article>
  );
}
