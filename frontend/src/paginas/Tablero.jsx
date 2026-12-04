import { useEffect, useState } from "react";
import { useParams } from "react-router-dom";
import { api } from "../api.js";
import { conUnidad, hora } from "../formato.js";

const CADA_MS = 5000; // polling: se pide el tablero cada 5 segundos

/**
 * Tablero público del hall (pantalla completa para el proyector).
 * Una sola petición, GET /tablero/?evento=<id>, trae todo lo que se muestra.
 * No necesita recargar la página: se actualiza solo.
 */
export default function Tablero() {
  const { eventoId } = useParams();
  const [datos, setDatos] = useState(null);
  const [problema, setProblema] = useState(null); // null | "conexion" | texto del error

  useEffect(() => {
    let vigente = true;

    async function cargar() {
      try {
        const respuesta = await api.consultar("/tablero/", { evento: eventoId });
        if (!vigente) return;
        setDatos(respuesta);
        setProblema(null);
      } catch (e) {
        if (!vigente) return;
        setDatos(null); // sin conexión no se muestran datos viejos
        setProblema(e.tipo === "conexion" ? "conexion" : e.message);
      }
    }

    cargar();
    const intervalo = setInterval(cargar, CADA_MS);
    return () => {
      vigente = false;
      clearInterval(intervalo);
    };
  }, [eventoId]);

  return (
    <div className="tablero">
      {problema === "conexion" && (
        <div className="tablero-sin-conexion" role="alert">
          Sin conexión con el sistema. Reintentando…
        </div>
      )}
      {problema && problema !== "conexion" && <div className="tablero-sin-conexion">{problema}</div>}

      {datos && <ContenidoTablero datos={datos} />}
    </div>
  );
}

function ContenidoTablero({ datos }) {
  const {
    evento,
    llamados,
    en_juego: enJuego,
    proximas = [],
    ultimos_resultados: resultados,
    rankings_marca: rankings,
    campeones = [],
  } = datos;

  return (
    <>
      <header className="tablero-encabezado">
        <div>
          <h1>{evento.nombre}</h1>
          <p>{evento.sede}</p>
        </div>
        <p className="tablero-hora">Actualizado {hora(datos.generado_en)}</p>
      </header>

      <section className="tablero-llamados">
        <h2>📣 Llamados a mesa</h2>
        {llamados.length === 0 && <p className="tablero-vacio">Nadie llamado por ahora.</p>}
        <div className="tablero-tarjetas">
          {llamados.map((p) => (
            <div key={p.id} className="tablero-llamado">
              <div className="tablero-mesa">{p.espacio_nombre}</div>
              <div className="tablero-jugadores">
                {p.jugador_a_nombre} <span>vs</span> {p.jugador_b_nombre}
              </div>
              <div className="tablero-torneo">
                {p.torneo_nombre} · Ronda {p.ronda}
              </div>
            </div>
          ))}
        </div>
      </section>

      {campeones.length > 0 && (
        <section className="tablero-campeones">
          {campeones.map((c) => (
            <div key={c.torneo} className="tablero-campeon">
              🏆 <strong>{c.campeon || "—"}</strong> <span>{c.torneo_nombre}</span>
            </div>
          ))}
        </section>
      )}

      <div className="tablero-grilla">
        <section>
          <h2>▶ En juego</h2>
          {enJuego.length === 0 && <p className="tablero-vacio">No hay partidas en juego.</p>}
          <ul className="tablero-lista">
            {enJuego.map((p) => (
              <li key={p.id}>
                <span className="tablero-mesa-chica">{p.espacio_nombre}</span>
                <span>
                  {p.jugador_a_nombre} <em>vs</em> {p.jugador_b_nombre}
                </span>
                <small>
                  {p.torneo_nombre} · desde las {hora(p.hora_inicio)}
                  {p.marcas && ` · ${p.marcas.a.intentos.length + p.marcas.b.intentos.length} intento(s) cargados`}
                </small>
              </li>
            ))}
          </ul>
        </section>

        <section>
          <h2>⏭ Próximas</h2>
          {proximas.length === 0 && <p className="tablero-vacio">No hay partidas en espera.</p>}
          <ul className="tablero-lista">
            {proximas.map((p) => (
              <li key={p.id}>
                <span>
                  {p.jugador_a_nombre} <em>vs</em> {p.jugador_b_nombre}
                </span>
                <small>
                  {p.torneo_nombre} · Ronda {p.ronda}
                  {p.hora_programada && ` · ${hora(p.hora_programada)}`}
                </small>
              </li>
            ))}
          </ul>
        </section>

        <section>
          <h2>✔ Últimos resultados</h2>
          {resultados.length === 0 && <p className="tablero-vacio">Todavía no hay resultados.</p>}
          <ul className="tablero-lista">
            {resultados.map((r) => (
              <li key={r.id}>
                <span>
                  {r.ganador_nombre ? (
                    <>
                      Gana <strong>{r.ganador_nombre}</strong>
                    </>
                  ) : (
                    <strong>Empate</strong>
                  )}
                  {r.puntaje_a !== null && r.puntaje_b !== null && ` (${r.puntaje_a}-${r.puntaje_b})`}
                  {r.observaciones?.startsWith("Decidido por marcas") && (
                    <small> · {r.observaciones.replace("Decidido por marcas: ", "").replace(/\.$/, "")}</small>
                  )}
                </span>
                <small>
                  {r.jugador_a_nombre} vs {r.jugador_b_nombre} · {r.torneo_nombre}
                </small>
              </li>
            ))}
          </ul>
        </section>
      </div>

      {rankings.length > 0 && (
        <section className="tablero-rankings">
          {rankings.map((ranking) => (
            <div key={ranking.torneo} className="tablero-ranking">
              <h2>
                🏅 {ranking.torneo_nombre} <small>· Ronda {ranking.ronda}</small>
              </h2>
              <table>
                <tbody>
                  {ranking.top.map((fila) => (
                    <tr key={fila.inscripcion}>
                      <td className="tablero-posicion">{fila.posicion}</td>
                      <td>{fila.participante_nombre}</td>
                      <td className="tablero-tiempo">{conUnidad(fila.resultado, ranking.marca?.unidad) || "…"}</td>
                      <td className="tablero-mejor">mejor {conUnidad(fila.mejor, ranking.marca?.unidad) || "—"}</td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          ))}
        </section>
      )}
    </>
  );
}
