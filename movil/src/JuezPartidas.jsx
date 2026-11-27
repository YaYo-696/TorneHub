import { useCallback, useEffect, useState } from "react";
import { Text, TextInput, View } from "react-native";
import { api } from "./api";
import { hora } from "./formato";
import { Aviso, Boton, confirmar, estilos, Tarjeta } from "./ui";

const CADA_MS = 10000;

/**
 * Modo partidas del juez: ve las partidas llamadas o en juego del evento,
 * pasa una llamada a "en juego" y carga el resultado con botones grandes.
 */
export default function JuezPartidas({ eventoId, juez, version }) {
  const [partidas, setPartidas] = useState(null);
  const [admiteEmpate, setAdmiteEmpate] = useState({}); // id torneo -> true/false
  const [puntajes, setPuntajes] = useState({}); // id partida -> { a, b }
  const [aviso, setAviso] = useState(null);
  const [enviando, setEnviando] = useState(false);

  const cargar = useCallback(async () => {
    try {
      const [enJuego, llamadas, torneos, disciplinas] = await Promise.all([
        api.listar("partidas", { evento: eventoId, estado: "en_juego" }),
        api.listar("partidas", { evento: eventoId, estado: "llamada" }),
        api.listar("torneos", { evento: eventoId }),
        api.listar("disciplinas"),
      ]);
      // El empate solo vale si la disciplina lo permite y el torneo es por puntos
      const empatePorDisciplina = Object.fromEntries(disciplinas.map((d) => [d.id, d.permite_empate]));
      setAdmiteEmpate(
        Object.fromEntries(
          torneos.map((t) => [t.id, Boolean(empatePorDisciplina[t.disciplina]) && t.formato === "por_puntos"]),
        ),
      );
      setPartidas([...enJuego, ...llamadas]);
    } catch (e) {
      if (e.tipo === "conexion") setPartidas(null);
      setAviso({ tipo: "error", texto: e.detalle });
    }
  }, [eventoId]);

  useEffect(() => {
    cargar();
    const intervalo = setInterval(cargar, CADA_MS);
    return () => clearInterval(intervalo);
  }, [cargar, version]);

  async function enviar(operacion, textoOk) {
    setEnviando(true);
    setAviso(null);
    try {
      await operacion();
      setAviso({ tipo: "ok", texto: textoOk });
      await cargar();
    } catch (e) {
      setAviso({ tipo: "error", texto: e.detalle });
    } finally {
      setEnviando(false);
    }
  }

  async function empezar(p) {
    const ok = await confirmar("Empezar partida", `${p.jugador_a_nombre} vs ${p.jugador_b_nombre}\n${p.espacio_nombre}`);
    if (ok) await enviar(() => api.editar("partidas", p.id, { estado: "en_juego" }), "Partida en juego.");
  }

  async function registrar(p, ganador, textoGanador) {
    const puntaje = puntajes[p.id] || {};
    const conPuntaje = puntaje.a !== undefined && puntaje.a !== "" && puntaje.b !== undefined && puntaje.b !== "";
    const detalle = conPuntaje ? ` (${puntaje.a}-${puntaje.b})` : "";
    const ok = await confirmar("Registrar resultado", `${textoGanador}${detalle}\n${p.torneo_nombre} · ${p.espacio_nombre}`);
    if (!ok) return;

    const datos = { partida: p.id, ganador, registrado_por: juez };
    if (conPuntaje) {
      datos.puntaje_a = Number(puntaje.a);
      datos.puntaje_b = Number(puntaje.b);
    }
    await enviar(() => api.crear("resultados", datos), "Resultado enviado: en segundos aparece en el tablero.");
    setPuntajes((previos) => ({ ...previos, [p.id]: {} }));
  }

  function cambiarPuntaje(partidaId, lado, texto) {
    const limpio = texto.replace(/\D/g, "");
    setPuntajes((previos) => ({ ...previos, [partidaId]: { ...previos[partidaId], [lado]: limpio } }));
  }

  return (
    <View style={{ gap: 12 }}>
      <Aviso aviso={aviso} />
      {partidas && partidas.length === 0 && (
        <Text style={estilos.texto}>No hay partidas llamadas ni en juego en este evento.</Text>
      )}

      {(partidas || []).map((p) => (
        <Tarjeta key={p.id}>
          <Text style={estilos.suave}>
            {p.torneo_nombre} · Ronda {p.ronda} · {p.estado === "en_juego" ? `en juego desde las ${hora(p.hora_inicio)}` : "llamada"}
          </Text>
          <Text style={{ fontSize: 24, fontWeight: "900" }}>{p.espacio_nombre}</Text>
          <Text style={{ fontSize: 18, fontWeight: "700" }}>
            {p.jugador_a_nombre} <Text style={estilos.suave}>vs</Text> {p.jugador_b_nombre}
          </Text>

          {p.estado === "llamada" && (
            <Boton texto="Empezar partida" tipo="primario" deshabilitado={enviando} alPresionar={() => empezar(p)} />
          )}

          {p.estado === "en_juego" && (
            <>
              <Text style={estilos.etiqueta}>Puntaje (opcional)</Text>
              <View style={estilos.fila}>
                <TextInput
                  style={[estilos.entrada, { flex: 1, textAlign: "center" }]}
                  keyboardType="number-pad"
                  placeholder="A"
                  value={puntajes[p.id]?.a ?? ""}
                  onChangeText={(t) => cambiarPuntaje(p.id, "a", t)}
                />
                <Text style={estilos.texto}>–</Text>
                <TextInput
                  style={[estilos.entrada, { flex: 1, textAlign: "center" }]}
                  keyboardType="number-pad"
                  placeholder="B"
                  value={puntajes[p.id]?.b ?? ""}
                  onChangeText={(t) => cambiarPuntaje(p.id, "b", t)}
                />
              </View>
              <Boton
                texto={`Gana ${p.jugador_a_nombre}`}
                tipo="ok"
                deshabilitado={enviando}
                alPresionar={() => registrar(p, p.jugador_a, `Gana ${p.jugador_a_nombre}`)}
              />
              <Boton
                texto={`Gana ${p.jugador_b_nombre}`}
                tipo="ok"
                deshabilitado={enviando}
                alPresionar={() => registrar(p, p.jugador_b, `Gana ${p.jugador_b_nombre}`)}
              />
              {admiteEmpate[p.torneo] && (
                <Boton texto="Empate" deshabilitado={enviando} alPresionar={() => registrar(p, null, "Empate")} />
              )}
            </>
          )}
        </Tarjeta>
      ))}
    </View>
  );
}
