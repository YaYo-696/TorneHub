import { useEffect, useMemo, useState } from "react";
import { Link, useSearchParams } from "react-router-dom";
import { api } from "../api.js";
import { Aviso, EstadoCarga, Etiqueta } from "../componentes/Basicos.jsx";
import Formulario from "../componentes/Formulario.jsx";
import { hora } from "../formato.js";
import { ESTADOS_EVENTO, ESTADOS_PARTIDA, ESTADOS_TORNEO, FORMATOS_TORNEO, etiqueta } from "../textos.js";
import { useDatos } from "../useDatos.js";
import { camposTorneo } from "./Torneos.jsx";

const CADA_MS = 5000; // el centro de control se actualiza solo cada 5 s

/** Lo que hace cada botón del "siguiente paso" de un torneo (ver logica.siguiente_paso). */
const ACCIONES = {
  abrir_inscripciones: (id) => api.editar("torneos", id, { estado: "inscripciones_abiertas" }),
  iniciar: (id) => api.accion("torneos", id, "iniciar"),
  siguiente_ronda: (id) => api.accion("torneos", id, "siguiente_ronda"),
  generar_pareos: (id) => api.accion("torneos", id, "generar_pareos"),
  finalizar: (id) => api.accion("torneos", id, "finalizar"),
};

/**
 * Centro de control de la jornada: la pantalla principal del organizador.
 *
 * Una sola petición (GET /eventos/{id}/panel/) trae todo:
 * - cuántos llegaron, cuántas partidas se juegan y cuántas mesas hay libres;
 * - cada torneo con su avance y su SIGUIENTE PASO en un botón;
 * - las mesas (libres u ocupadas) y la cola de partidas con el motivo de espera.
 * Con el despacho automático, las partidas se llaman solas cuando se libera una mesa.
 */
export default function Jornada() {
  const [parametros, setParametros] = useSearchParams();
  const eventoId = parametros.get("evento") || "";
  const [aviso, setAviso] = useState(null);
  const [creandoTorneo, setCreandoTorneo] = useState(false);
  const [ocupado, setOcupado] = useState(false);

  const eventos = useDatos(() => api.listar("eventos"), []);

  // Sin evento en la URL: se abre el que está en curso (o el más reciente)
  useEffect(() => {
    if (!eventoId && eventos.datos && eventos.datos.length > 0) {
      const elegido = eventos.datos.find((e) => e.estado === "en_curso") || eventos.datos[0];
      setParametros({ evento: String(elegido.id) }, { replace: true });
    }
  }, [eventos.datos, eventoId, setParametros]);

  const panel = useDatos(
    () => (eventoId ? api.consultar(`/eventos/${eventoId}/panel/`) : Promise.resolve(null)),
    [eventoId],
  );
  const { recargar } = panel;
  useEffect(() => {
    const intervalo = setInterval(recargar, CADA_MS);
    return () => clearInterval(intervalo);
  }, [recargar]);

  const campos = useMemo(() => camposTorneo(eventoId), [eventoId]);

  async function ejecutar(operacion, textoOk, pregunta) {
    if (pregunta && !window.confirm(pregunta)) return;
    setOcupado(true);
    setAviso(null);
    try {
      const respuesta = await operacion();
      setAviso({ tipo: "ok", texto: typeof textoOk === "function" ? textoOk(respuesta) : textoOk });
    } catch (e) {
      setAviso({ tipo: "error", texto: e.detalle });
    } finally {
      setOcupado(false);
      recargar();
    }
  }

  const datos = panel.datos;
  const evento = datos?.evento;

  return (
    <section>
      <header className="encabezado-pagina">
        <div>
          <h1>Jornada</h1>
          <label className="filtro selector-evento">
            <select value={eventoId} onChange={(e) => setParametros({ evento: e.target.value })}>
              {(eventos.datos || []).map((e) => (
                <option key={e.id} value={e.id}>
                  {e.nombre} · {etiqueta(ESTADOS_EVENTO, e.estado)}
                </option>
              ))}
            </select>
          </label>
          {datos && <p className="secundario">Actualizado a las {hora(datos.generado_en)} · se refresca solo</p>}
        </div>
        {evento && (
          <div className="botones-accion">
            <a className="boton" href={`/tablero/${evento.id}`} target="_blank" rel="noreferrer">
              Tablero del hall ↗
            </a>
            <button
              type="button"
              disabled={ocupado}
              onClick={() =>
                ejecutar(
                  () => api.accion("eventos", evento.id, "despachar"),
                  (r) =>
                    r.llamadas.length
                      ? `Se llamaron ${r.llamadas.length} partida(s) a sus mesas.`
                      : "No hay partidas que se puedan llamar ahora (revisa la cola).",
                )
              }
            >
              Llamar siguientes
            </button>
            <button
              type="button"
              className={evento.despacho_automatico ? "interruptor encendido" : "interruptor"}
              disabled={ocupado}
              title="Cuando una mesa se libera, la API llama sola a la siguiente partida"
              onClick={() =>
                ejecutar(
                  () => api.editar("eventos", evento.id, { despacho_automatico: !evento.despacho_automatico }),
                  evento.despacho_automatico
                    ? "Despacho automático apagado: las partidas se llaman a mano."
                    : "Despacho automático encendido.",
                )
              }
            >
              Despacho automático: {evento.despacho_automatico ? "Sí" : "No"}
            </button>
          </div>
        )}
      </header>

      <Aviso aviso={aviso} alCerrar={() => setAviso(null)} />
      <EstadoCarga {...panel} />

      {datos && (
        <>
          <Indicadores resumen={datos.resumen} />

          <div className="jornada-grilla">
            <div>
              <div className="titulo-seccion">
                <h2>Torneos</h2>
                <button type="button" onClick={() => setCreandoTorneo((v) => !v)}>
                  {creandoTorneo ? "Cerrar" : "+ Torneo"}
                </button>
              </div>
              {creandoTorneo && (
                <div className="panel">
                  <Formulario
                    campos={campos}
                    inicial={null}
                    textoBoton="Crear torneo"
                    enviar={(valores) => api.crear("torneos", valores)}
                    alTerminar={(torneo) => {
                      setCreandoTorneo(false);
                      setAviso({ tipo: "ok", texto: `Torneo "${torneo.nombre}" creado con las inscripciones abiertas.` });
                      recargar();
                    }}
                    alCancelar={() => setCreandoTorneo(false)}
                  />
                </div>
              )}
              {datos.torneos.length === 0 && <p className="vacio">Este evento todavía no tiene torneos.</p>}
              <div className="tarjetas-torneo">
                {datos.torneos.map((torneo) => (
                  <TarjetaTorneo key={torneo.id} torneo={torneo} ocupado={ocupado} ejecutar={ejecutar} />
                ))}
              </div>
            </div>

            <div>
              <h2>Mesas</h2>
              <Mesas mesas={datos.mesas} />
              <h2>Cola de partidas</h2>
              <Cola cola={datos.cola} />
            </div>
          </div>
        </>
      )}
    </section>
  );
}

function Indicadores({ resumen }) {
  const porcentaje = resumen.jugadores ? Math.round((100 * resumen.ingresados) / resumen.jugadores) : 0;
  return (
    <div className="indicadores">
      <div className="indicador">
        <span className="indicador-numero">
          {resumen.ingresados}
          <small> / {resumen.jugadores}</small>
        </span>
        <span className="indicador-texto">jugadores llegaron</span>
        <div className="barra-progreso">
          <div style={{ width: `${porcentaje}%` }} />
        </div>
      </div>
      <div className="indicador">
        <span className="indicador-numero">{resumen.en_juego}</span>
        <span className="indicador-texto">partidas en juego</span>
      </div>
      <div className="indicador">
        <span className="indicador-numero">{resumen.llamadas}</span>
        <span className="indicador-texto">llamadas a mesa</span>
      </div>
      <div className="indicador">
        <span className="indicador-numero">{resumen.pendientes}</span>
        <span className="indicador-texto">en la cola</span>
      </div>
      <div className="indicador">
        <span className="indicador-numero">
          {resumen.mesas_libres}
          <small> / {resumen.mesas_total}</small>
        </span>
        <span className="indicador-texto">mesas libres</span>
      </div>
    </div>
  );
}

function TarjetaTorneo({ torneo, ocupado, ejecutar }) {
  const { siguiente, progreso } = torneo;
  const porcentaje = progreso && progreso.total ? Math.round((100 * progreso.terminadas) / progreso.total) : 0;
  const accion = siguiente.accion ? ACCIONES[siguiente.accion] : null;
  const preguntas = {
    iniciar: `¿Iniciar "${torneo.nombre}"? Se cierran las inscripciones y se arma la ronda 1.`,
    siguiente_ronda: `¿Cerrar la ronda ${torneo.ronda_actual} de "${torneo.nombre}"?`,
    finalizar: `¿Terminar "${torneo.nombre}" ahora? El campeón será el primero de la tabla.`,
  };

  return (
    <article className={`tarjeta-torneo estado-${torneo.estado}`}>
      <header>
        <Link to={`/torneos/${torneo.id}`}>
          <strong>{torneo.nombre}</strong>
        </Link>
        <Etiqueta valor={torneo.estado} pares={ESTADOS_TORNEO} />
      </header>
      <p className="secundario">
        {torneo.disciplina_nombre} · {etiqueta(FORMATOS_TORNEO, torneo.formato)} · {torneo.inscritos_confirmados}/
        {torneo.cupo_maximo} confirmados
        {torneo.ronda_actual > 0 &&
          ` · ronda ${torneo.ronda_actual}${torneo.rondas_totales ? ` de ${torneo.rondas_totales}` : ""}`}
      </p>

      {progreso && progreso.total > 0 && (
        <div className="barra-progreso" title={`${progreso.terminadas} de ${progreso.total}`}>
          <div style={{ width: `${porcentaje}%` }} />
        </div>
      )}
      {torneo.campeon && <p className="campeon">🏆 {torneo.campeon}</p>}

      <div className="tarjeta-pie">
        <span className="siguiente-texto">{accion ? "Siguiente paso:" : siguiente.texto}</span>
        {accion && (
          <button
            type="button"
            className="primario"
            disabled={ocupado}
            onClick={() =>
              ejecutar(() => accion(torneo.id), `${torneo.nombre}: listo.`, preguntas[siguiente.accion])
            }
          >
            {siguiente.texto}
          </button>
        )}
        {siguiente.alternativa && ACCIONES[siguiente.alternativa] && (
          <button
            type="button"
            disabled={ocupado}
            onClick={() =>
              ejecutar(
                () => ACCIONES[siguiente.alternativa](torneo.id),
                `${torneo.nombre}: terminado.`,
                preguntas[siguiente.alternativa],
              )
            }
          >
            Terminar aquí
          </button>
        )}
      </div>
    </article>
  );
}

function Mesas({ mesas }) {
  if (mesas.length === 0) return <p className="vacio">No hay mesas activas. Créalas en Configuración › Mesas.</p>;
  return (
    <div className="mesas-grilla">
      {mesas.map((mesa) => (
        <div key={mesa.id} className={`mesa-tarjeta ${mesa.partida ? `ocupada estado-${mesa.partida.estado}` : "libre"}`}>
          <strong>{mesa.nombre}</strong>
          {mesa.partida ? (
            <>
              <span>
                {mesa.partida.jugador_a_nombre} <em>vs</em> {mesa.partida.jugador_b_nombre}
              </span>
              <small>
                {etiqueta(ESTADOS_PARTIDA, mesa.partida.estado)} · {mesa.partida.torneo_nombre}
                {mesa.partida.hora_inicio && ` · desde ${hora(mesa.partida.hora_inicio)}`}
              </small>
            </>
          ) : (
            <small>Libre · {mesa.disciplinas_nombres.join(", ")}</small>
          )}
        </div>
      ))}
    </div>
  );
}

function Cola({ cola }) {
  if (cola.length === 0) return <p className="vacio">No hay partidas esperando.</p>;
  return (
    <ul className="cola">
      {cola.map((partida) => (
        <li key={partida.id} className={partida.lista ? "lista" : ""}>
          <span>
            <strong>{partida.jugador_a_nombre}</strong> vs <strong>{partida.jugador_b_nombre}</strong>
          </span>
          <small>
            {partida.torneo_nombre} · ronda {partida.ronda}
          </small>
          <small className={partida.lista ? "texto-ok" : "secundario"}>{partida.motivo}</small>
        </li>
      ))}
    </ul>
  );
}
