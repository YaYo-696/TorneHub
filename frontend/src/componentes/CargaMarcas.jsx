import { useState } from "react";
import { api } from "../api.js";
import { conUnidad, marcaATexto, textoAMarca } from "../formato.js";
import { useDatos } from "../useDatos.js";
import { Aviso, EstadoCarga } from "./Basicos.jsx";

/**
 * Carga y corrección de marcas (intentos) de un torneo de una disciplina por marcas.
 *
 * - Sin "partida": intentos sueltos de la ronda actual (torneo por_marca, ranking).
 * - Con "partida": los intentos de ese duelo (eliminación o por puntos). Al
 *   completarse los dos, la API decide la partida sola.
 *
 * torneo.marca dice cuántos intentos hay, cuántos decimales, la unidad y si hay
 * penalización: aquí no hay nada fijo de ninguna disciplina.
 * competidores: [{ inscripcion, nombre }]
 * plegada: la lista de intentos parte oculta (en el ranking ya se ven todos).
 */
export default function CargaMarcas({ torneo, partida = null, competidores, alCambiar, plegada = false }) {
  const marca = torneo.marca;
  const filtro = partida ? { partida: partida.id } : { torneo: torneo.id, ronda: torneo.ronda_actual };
  const intentos = useDatos(() => api.listar("intentos", filtro), [JSON.stringify(filtro)]);

  const [nuevo, setNuevo] = useState({ inscripcion: "", valor: "", penalizado: false, nulo: false });
  const [editando, setEditando] = useState(null); // { id, valor, penalizado, nulo }
  const [aviso, setAviso] = useState(null);
  const [verLista, setVerLista] = useState(!plegada);

  const lista = intentos.datos || [];
  const hechos = (inscripcion) => lista.filter((i) => i.inscripcion === Number(inscripcion)).map((i) => i.numero);
  const siguienteNumero = (inscripcion) => {
    const usados = new Set(hechos(inscripcion));
    for (let n = 1; n <= marca.intentos; n += 1) if (!usados.has(n)) return n;
    return null;
  };

  /** Convierte lo escrito y avisa si no calza con los decimales de la disciplina. */
  function leerValor(texto, nulo) {
    if (nulo) return { ok: true, valor: null };
    const valor = textoAMarca(texto, marca.decimales);
    if (valor === null || Number.isNaN(valor)) {
      const ejemplo = marca.decimales ? marcaATexto(1234, marca.decimales) : "12";
      setAviso({
        tipo: "error",
        texto: `Escribe la marca con ${marca.decimales} decimal(es) como máximo, por ejemplo ${ejemplo}.`,
      });
      return { ok: false };
    }
    return { ok: true, valor };
  }

  async function operar(operacion, textoOk) {
    setAviso(null);
    try {
      await operacion();
      setAviso({ tipo: "ok", texto: textoOk });
      intentos.recargar();
      alCambiar?.();
      return true;
    } catch (e) {
      setAviso({ tipo: "error", texto: e.detalle });
      return false;
    }
  }

  async function registrar(evento) {
    evento.preventDefault();
    if (!nuevo.inscripcion) return;
    const numero = siguienteNumero(nuevo.inscripcion);
    if (!numero) {
      setAviso({ tipo: "error", texto: "Ese competidor ya hizo todos sus intentos." });
      return;
    }
    const lectura = leerValor(nuevo.valor, nuevo.nulo);
    if (!lectura.ok) return;
    const datos = {
      inscripcion: Number(nuevo.inscripcion),
      numero,
      registrado_por: "Organizador (web)",
      nulo: nuevo.nulo,
      penalizado: nuevo.penalizado,
    };
    if (partida) datos.partida = partida.id;
    if (!nuevo.nulo) datos.valor = lectura.valor;
    const ok = await operar(() => api.crear("intentos", datos), `Intento ${numero} registrado.`);
    if (ok) setNuevo({ ...nuevo, valor: "", penalizado: false, nulo: false });
  }

  async function guardar(intento) {
    const lectura = leerValor(editando.valor, editando.nulo);
    if (!lectura.ok) return;
    const datos = { nulo: editando.nulo, penalizado: editando.penalizado };
    if (!editando.nulo) datos.valor = lectura.valor;
    const ok = await operar(() => api.editar("intentos", intento.id, datos), "Intento corregido.");
    if (ok) setEditando(null);
  }

  const borrar = (intento) => {
    if (!window.confirm(`¿Borrar el intento ${intento.numero} de ${intento.participante_nombre}?`)) return;
    operar(() => api.borrar("intentos", intento.id), "Intento borrado.");
  };

  const casillas = (estado, cambiar) => (
    <>
      {marca.penalizacion > 0 && (
        <label className="casilla-chica">
          <input
            type="checkbox"
            checked={estado.penalizado}
            disabled={estado.nulo}
            onChange={(e) => cambiar({ ...estado, penalizado: e.target.checked })}
          />{" "}
          +{conUnidad(marca.penalizacion_texto, marca.unidad)}
        </label>
      )}
      <label className="casilla-chica">
        <input
          type="checkbox"
          checked={estado.nulo}
          onChange={(e) => cambiar({ ...estado, nulo: e.target.checked, penalizado: false })}
        />{" "}
        Nulo
      </label>
    </>
  );

  return (
    <div className="carga-marcas">
      <p className="secundario">
        {marca.descripcion}
        {marca.unidad && ` Marcas en ${marca.unidad}.`}
      </p>

      <form className="fila-formulario" onSubmit={registrar}>
        <select
          value={nuevo.inscripcion}
          onChange={(e) => setNuevo({ ...nuevo, inscripcion: e.target.value })}
          aria-label="Competidor"
        >
          <option value="">— Competidor —</option>
          {competidores.map((c) => (
            <option key={c.inscripcion} value={c.inscripcion}>
              {c.nombre} ({hechos(c.inscripcion).length}/{marca.intentos})
            </option>
          ))}
        </select>
        <input
          type="text"
          inputMode="decimal"
          placeholder={marca.decimales ? marcaATexto(0, marca.decimales) : "0"}
          value={nuevo.valor}
          disabled={nuevo.nulo}
          onChange={(e) => setNuevo({ ...nuevo, valor: e.target.value })}
          aria-label="Marca"
        />
        {casillas(nuevo, setNuevo)}
        <button type="submit" className="primario">
          Registrar
        </button>
      </form>

      <Aviso aviso={aviso} alCerrar={() => setAviso(null)} />
      <EstadoCarga {...intentos} />

      {plegada && lista.length > 0 && (
        <button type="button" onClick={() => setVerLista(!verLista)}>
          {verLista ? "Ocultar intentos" : `Corregir o borrar intentos (${lista.length})`}
        </button>
      )}
      {verLista && lista.length > 0 && (
        <table className="tabla tabla-compacta">
          <thead>
            <tr>
              <th>Competidor</th>
              <th>Intento</th>
              <th>Marca</th>
              <th>Juez</th>
              <th className="columna-acciones">Acciones</th>
            </tr>
          </thead>
          <tbody>
            {lista.map((intento) =>
              editando?.id === intento.id ? (
                <tr key={intento.id} className="fila-editando">
                  <td>{intento.participante_nombre}</td>
                  <td>{intento.numero}</td>
                  <td>
                    <input
                      type="text"
                      inputMode="decimal"
                      value={editando.valor}
                      disabled={editando.nulo}
                      onChange={(e) => setEditando({ ...editando, valor: e.target.value })}
                      aria-label="Marca"
                    />{" "}
                    {casillas(editando, setEditando)}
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
                    <strong>{conUnidad(intento.texto, marca.unidad)}</strong>
                  </td>
                  <td>{intento.registrado_por}</td>
                  <td className="acciones">
                    <button
                      type="button"
                      onClick={() => {
                        setAviso(null);
                        setEditando({
                          id: intento.id,
                          valor: marcaATexto(intento.valor, marca.decimales),
                          penalizado: intento.penalizado,
                          nulo: intento.nulo,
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
    </div>
  );
}
