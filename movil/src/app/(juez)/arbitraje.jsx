import { useFocusEffect, useRouter } from "expo-router";
import { useCallback, useEffect, useState } from "react";
import { Pressable, RefreshControl, ScrollView, Text, View } from "react-native";
import { api } from "../../api";
import { hora } from "../../formato";
import { Aviso, Boton, colores, confirmar, estilos, Opcion, SinConexion, Tarjeta } from "../../ui";

const CADA_MS = 5000;

/**
 * Cola del juez: TODO lo que tiene que cargar, en una sola lista.
 * Una petición (GET /eventos/{id}/trabajo_juez/) trae:
 * - las partidas en juego (tocar → pantalla de la partida),
 * - las llamadas a mesa (botón "Empezar"),
 * - las estaciones de marcas de los torneos por marca (tocar → estación).
 * Se actualiza cada 5 s mientras la pantalla está a la vista.
 */
export default function Arbitraje() {
  const router = useRouter();
  const [eventos, setEventos] = useState(null);
  const [eventoId, setEventoId] = useState(null);
  const [trabajo, setTrabajo] = useState(null);
  const [aviso, setAviso] = useState(null);
  const [refrescando, setRefrescando] = useState(false);

  const cargarEventos = useCallback(async () => {
    try {
      const lista = await api.listar("eventos", { estado: "en_curso" });
      setEventos(lista);
      if (lista.length > 0) setEventoId((actual) => actual ?? lista[0].id);
    } catch (e) {
      setAviso({ tipo: "error", texto: e.detalle });
    }
  }, []);

  const cargar = useCallback(async () => {
    if (!eventoId) return;
    try {
      setTrabajo(await api.consultar(`/eventos/${eventoId}/trabajo_juez/`));
      setAviso(null);
    } catch (e) {
      if (e.tipo === "conexion") setTrabajo(null); // sin conexión no se muestran datos viejos
      setAviso({ tipo: "error", texto: e.detalle });
    }
  }, [eventoId]);

  useEffect(() => {
    cargarEventos();
  }, [cargarEventos]);

  // Si se abrió sin conexión, reintenta los eventos
  useEffect(() => {
    if (eventos !== null) return undefined;
    const intervalo = setInterval(cargarEventos, CADA_MS);
    return () => clearInterval(intervalo);
  }, [eventos, cargarEventos]);

  // Polling solo mientras la cola está a la vista (al volver de una partida se recarga)
  useFocusEffect(
    useCallback(() => {
      cargar();
      const intervalo = setInterval(cargar, CADA_MS);
      return () => clearInterval(intervalo);
    }, [cargar]),
  );

  async function refrescar() {
    setRefrescando(true);
    await Promise.all([cargarEventos(), cargar()]);
    setRefrescando(false);
  }

  async function empezar(partida) {
    const ok = await confirmar("Empezar partida", `${partida.jugador_a_nombre} vs ${partida.jugador_b_nombre}\n${partida.espacio_nombre}`);
    if (!ok) return;
    try {
      await api.editar("partidas", partida.id, { estado: "en_juego" });
      router.push(`/partida/${partida.id}`);
    } catch (e) {
      setAviso({ tipo: "error", texto: e.detalle });
    }
  }

  const enJuego = (trabajo?.partidas || []).filter((p) => p.estado === "en_juego");
  const llamadas = (trabajo?.partidas || []).filter((p) => p.estado === "llamada");
  const estaciones = trabajo?.estaciones || [];
  const nada = trabajo && enJuego.length === 0 && llamadas.length === 0 && estaciones.length === 0;

  return (
    <ScrollView
      style={estilos.pantalla}
      contentContainerStyle={estilos.contenido}
      refreshControl={<RefreshControl refreshing={refrescando} onRefresh={refrescar} />}
    >
      <SinConexion />
      <Aviso aviso={aviso} />

      {eventos && eventos.length === 0 && <Text style={estilos.texto}>No hay eventos en curso.</Text>}
      {eventos && eventos.length > 1 && (
        <View style={estilos.filaEnvuelta}>
          {eventos.map((evento) => (
            <Opcion
              key={evento.id}
              texto={evento.nombre}
              elegida={evento.id === eventoId}
              alPresionar={() => setEventoId(evento.id)}
            />
          ))}
        </View>
      )}

      {nada && (
        <Tarjeta>
          <Text style={estilos.texto}>Nada pendiente por ahora.</Text>
          <Text style={estilos.suave}>Las partidas aparecen aquí cuando las llaman a una mesa.</Text>
        </Tarjeta>
      )}

      {enJuego.length > 0 && <Text style={estilos.subtitulo}>En juego · toca para cargar</Text>}
      {enJuego.map((p) => (
        <Pressable key={p.id} onPress={() => router.push(`/partida/${p.id}`)} accessibilityRole="button">
          <Tarjeta>
            <View style={[estilos.fila, { justifyContent: "space-between" }]}>
              <Text style={{ fontSize: 22, fontWeight: "900" }}>{p.espacio_nombre}</Text>
              <Text style={estilos.suave}>desde las {hora(p.hora_inicio)}</Text>
            </View>
            <Text style={{ fontSize: 18, fontWeight: "700" }}>
              {p.jugador_a_nombre} <Text style={estilos.suave}>vs</Text> {p.jugador_b_nombre}
            </Text>
            <Text style={estilos.suave}>
              {p.torneo_nombre} · Ronda {p.ronda}
              {p.marcas ? ` · marcas ${p.marcas.a.intentos.length} y ${p.marcas.b.intentos.length}` : ""}
            </Text>
            <Text style={{ color: colores.primario, fontWeight: "700", fontSize: 16 }}>
              {p.marcas ? "Cargar marcas ›" : "Cargar resultado ›"}
            </Text>
          </Tarjeta>
        </Pressable>
      ))}

      {llamadas.length > 0 && <Text style={estilos.subtitulo}>Llamadas a mesa</Text>}
      {llamadas.map((p) => (
        <Tarjeta key={p.id}>
          <Text style={{ fontSize: 22, fontWeight: "900" }}>{p.espacio_nombre}</Text>
          <Text style={{ fontSize: 18, fontWeight: "700" }}>
            {p.jugador_a_nombre} <Text style={estilos.suave}>vs</Text> {p.jugador_b_nombre}
          </Text>
          <Text style={estilos.suave}>
            {p.torneo_nombre} · Ronda {p.ronda}
          </Text>
          <Boton texto="Empezar" tipo="primario" alPresionar={() => empezar(p)} />
        </Tarjeta>
      ))}

      {estaciones.length > 0 && <Text style={estilos.subtitulo}>Estaciones de marcas</Text>}
      {estaciones.map((estacion) => {
        const completos = estacion.competidores.filter((c) => c.completo).length;
        const siguiente = estacion.competidores.find((c) => !c.completo);
        return (
          <Pressable
            key={estacion.torneo}
            onPress={() => router.push(`/estacion/${estacion.torneo}`)}
            accessibilityRole="button"
          >
            <Tarjeta>
              <Text style={{ fontSize: 18, fontWeight: "800" }}>{estacion.torneo_nombre}</Text>
              <Text style={estilos.suave}>
                Ronda {estacion.ronda} · {completos} de {estacion.competidores.length} completos ·{" "}
                {estacion.marca.descripcion}
              </Text>
              <Text style={{ color: colores.primario, fontWeight: "700", fontSize: 16 }}>
                {siguiente ? `Sigue: ${siguiente.participante_nombre} ›` : "Ronda completa ✔"}
              </Text>
            </Tarjeta>
          </Pressable>
        );
      })}
    </ScrollView>
  );
}
