import { useCallback, useEffect, useRef, useState } from "react";
import { RefreshControl, ScrollView, Text, Vibration, View } from "react-native";
import { api } from "../../api";
import { conUnidad, hora } from "../../formato";
import { useSesion } from "../../sesion";
import { Aviso, colores, estilos, SinConexion, Tarjeta } from "../../ui";

const CADA_MS = 10000; // polling: la agenda se actualiza cada 10 s

const ESTADOS = { pendiente: "Pendiente", llamada: "¡Llamada a mesa!", en_juego: "En juego" };

/**
 * Pantalla del jugador: su agenda de TODOS los torneos, con su llamado a mesa
 * resaltado y los rankings por marca en que compite. Ya no pide el RUT:
 * usa el de la sesión (lo escribió en la entrada).
 * Cuando lo llaman a una mesa, el teléfono vibra (una vez por partida).
 */
export default function Agenda() {
  const { participante } = useSesion();
  const [agenda, setAgenda] = useState(null);
  const [rankings, setRankings] = useState([]);
  const [aviso, setAviso] = useState(null);
  const [refrescando, setRefrescando] = useState(false);
  const ultimoLlamado = useRef(null); // para vibrar una sola vez por llamado

  const cargar = useCallback(async () => {
    if (!participante) return;
    try {
      const datos = await api.consultar(`/participantes/${participante.id}/agenda/`);
      // Rankings de los torneos por marca en curso o terminados donde compite
      const torneosRanking = datos.inscripciones.filter(
        (i) => i.formato === "por_marca" && i.estado === "confirmada" && ["en_curso", "finalizado"].includes(i.estado_torneo),
      );
      const tablas = await Promise.all(torneosRanking.map((i) => api.consultar(`/torneos/${i.torneo}/tabla/`)));
      setAgenda(datos);
      setRankings(tablas);
      const llamado = datos.llamado;
      if (llamado && llamado.estado === "llamada" && ultimoLlamado.current !== llamado.partida) {
        ultimoLlamado.current = llamado.partida;
        Vibration.vibrate([0, 500, 200, 500]);
      }
      setAviso(null);
    } catch (e) {
      if (e.tipo === "conexion") {
        // sin conexión no se muestran datos viejos
        setAgenda(null);
        setRankings([]);
      }
      setAviso({ tipo: "error", texto: e.detalle });
    }
  }, [participante]);

  useEffect(() => {
    if (!participante) return undefined;
    cargar();
    const intervalo = setInterval(cargar, CADA_MS);
    return () => clearInterval(intervalo);
  }, [participante, cargar]);

  async function refrescar() {
    setRefrescando(true);
    await cargar();
    setRefrescando(false);
  }

  return (
    <ScrollView
      style={estilos.pantalla}
      contentContainerStyle={estilos.contenido}
      refreshControl={<RefreshControl refreshing={refrescando} onRefresh={refrescar} />}
      keyboardShouldPersistTaps="handled"
    >
      <SinConexion />

      {participante && (
        <>
          <View>
            <Text style={estilos.titulo}>{participante.nombre_completo}</Text>
            <Text style={estilos.suave}>
              {participante.rut} · desliza hacia abajo para actualizar
            </Text>
          </View>

          <Aviso aviso={aviso} />

          {agenda?.llamado && (
            <Tarjeta destacada>
              <Text style={{ fontSize: 16, fontWeight: "800" }}>
                {agenda.llamado.estado === "llamada" ? "📣 ¡TE LLAMAN A LA MESA!" : "▶ ESTÁS JUGANDO EN"}
              </Text>
              <Text style={{ fontSize: 30, fontWeight: "900" }}>{agenda.llamado.espacio_nombre}</Text>
              <Text style={{ fontSize: 16 }}>{agenda.llamado.espacio_ubicacion}</Text>
              <Text style={{ fontSize: 18, fontWeight: "700" }}>vs {agenda.llamado.rival_nombre}</Text>
              <Text style={{ fontSize: 15 }}>
                {agenda.llamado.torneo_nombre} · Ronda {agenda.llamado.ronda}
              </Text>
            </Tarjeta>
          )}

          {agenda && (
            <>
              <Text style={estilos.subtitulo}>Mis partidas</Text>
              {agenda.partidas.length === 0 && <Text style={estilos.suave}>No tienes partidas pendientes.</Text>}
              {agenda.partidas
                .filter((p) => p.partida !== agenda.llamado?.partida)
                .map((p) => (
                  <Tarjeta key={p.partida}>
                    <Text style={estilos.suave}>
                      {p.torneo_nombre} · Ronda {p.ronda}
                    </Text>
                    <Text style={{ fontSize: 18, fontWeight: "700" }}>vs {p.rival_nombre}</Text>
                    <Text style={estilos.texto}>
                      {ESTADOS[p.estado] || p.estado}
                      {p.espacio_nombre ? ` · ${p.espacio_nombre}` : ""}
                      {p.hora_programada ? ` · ${hora(p.hora_programada)}` : ""}
                    </Text>
                  </Tarjeta>
                ))}

              <Text style={estilos.subtitulo}>Mis torneos</Text>
              {agenda.inscripciones.map((i) => (
                <Tarjeta key={i.inscripcion}>
                  <Text style={{ fontSize: 17, fontWeight: "700" }}>{i.torneo_nombre}</Text>
                  <Text style={estilos.suave}>
                    {i.disciplina_nombre} · {i.evento_nombre}
                  </Text>
                  <Text style={estilos.texto}>
                    Inscripción {i.estado}
                    {i.check_in ? " · ingreso registrado ✔" : " · falta registrar tu ingreso en la puerta"}
                  </Text>
                  {i.campeon && <Text style={{ fontSize: 16, fontWeight: "800" }}>🏆 Campeón: {i.campeon}</Text>}
                </Tarjeta>
              ))}

              {rankings.map((tabla) => (
                <Ranking key={tabla.torneo} tabla={tabla} misInscripciones={agenda.inscripciones} />
              ))}
            </>
          )}
        </>
      )}
    </ScrollView>
  );
}

function Ranking({ tabla, misInscripciones }) {
  const mias = new Set(misInscripciones.map((i) => i.inscripcion));
  return (
    <>
      <Text style={estilos.subtitulo}>
        🏅 {tabla.torneo_nombre} · Ronda {tabla.ronda}
      </Text>
      <Tarjeta>
        {tabla.filas.map((fila) => {
          const soyYo = mias.has(fila.inscripcion);
          return (
            <View
              key={fila.inscripcion}
              style={[estilos.fila, { paddingVertical: 4 }, soyYo && { backgroundColor: "#eef6ff", borderRadius: 6 }]}
            >
              <Text style={{ width: 28, fontSize: 16, fontWeight: "800", color: colores.primario }}>{fila.posicion}</Text>
              <Text style={[estilos.texto, { flex: 1 }, soyYo && { fontWeight: "800" }]}>{fila.participante_nombre}</Text>
              <Text style={{ fontSize: 16, fontWeight: "700" }}>{conUnidad(fila.resultado, tabla.marca?.unidad) || `${fila.intentos.length} int.`}</Text>
            </View>
          );
        })}
      </Tarjeta>
    </>
  );
}
