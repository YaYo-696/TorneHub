import { useEffect, useState } from "react";
import { RefreshControl, ScrollView, Text, TextInput, View } from "react-native";
import { api } from "../api";
import JuezCubo from "../JuezCubo";
import JuezPartidas from "../JuezPartidas";
import { Aviso, Boton, estilos, Opcion, SinConexion } from "../ui";

/**
 * Pestaña Juez: elige el evento y trabaja en uno de dos modos.
 * - Partidas: pasa las partidas llamadas a "en juego" y carga los resultados.
 * - Cubo: carga los intentos cronometrados de cada competidor.
 */
export default function Juez() {
  const [eventos, setEventos] = useState(null);
  const [eventoId, setEventoId] = useState(null);
  const [modo, setModo] = useState("partidas");
  const [juez, setJuez] = useState("");
  const [aviso, setAviso] = useState(null);
  const [version, setVersion] = useState(0); // al deslizar hacia abajo, todo se recarga
  const [refrescando, setRefrescando] = useState(false);

  useEffect(() => {
    let vigente = true;
    api
      .listar("eventos", { estado: "en_curso" })
      .then((lista) => {
        if (!vigente) return;
        setEventos(lista);
        setAviso(null);
        if (lista.length > 0) setEventoId((actual) => actual ?? lista[0].id);
      })
      .catch((e) => vigente && setAviso({ tipo: "error", texto: e.detalle }));
    return () => {
      vigente = false;
    };
  }, [version]);

  // Si la app se abrió sin conexión, reintenta cada 10 s hasta tener los eventos
  useEffect(() => {
    if (eventos !== null) return undefined;
    const intervalo = setInterval(() => setVersion((v) => v + 1), 10000);
    return () => clearInterval(intervalo);
  }, [eventos]);

  async function refrescar() {
    setRefrescando(true);
    setVersion((v) => v + 1);
    setTimeout(() => setRefrescando(false), 600);
  }

  return (
    <ScrollView
      style={estilos.pantalla}
      contentContainerStyle={estilos.contenido}
      refreshControl={<RefreshControl refreshing={refrescando} onRefresh={refrescar} />}
      keyboardShouldPersistTaps="handled"
    >
      <SinConexion />
      <Aviso aviso={aviso} />

      <View>
        <Text style={estilos.etiqueta}>Tu nombre (queda registrado en cada resultado)</Text>
        <TextInput style={estilos.entrada} value={juez} onChangeText={setJuez} placeholder="Juez de mesa" />
      </View>

      <Text style={estilos.etiqueta}>Evento en curso</Text>
      {eventos && eventos.length === 0 && <Text style={estilos.texto}>No hay eventos en curso.</Text>}
      <View style={estilos.filaEnvuelta}>
        {(eventos || []).map((evento) => (
          <Opcion
            key={evento.id}
            texto={evento.nombre}
            elegida={evento.id === eventoId}
            alPresionar={() => setEventoId(evento.id)}
          />
        ))}
      </View>

      <View style={estilos.fila}>
        <Boton texto="Partidas" tipo={modo === "partidas" ? "primario" : "normal"} alPresionar={() => setModo("partidas")} />
        <Boton texto="Cubo" tipo={modo === "cubo" ? "primario" : "normal"} alPresionar={() => setModo("cubo")} />
      </View>

      {eventoId && modo === "partidas" && (
        <JuezPartidas eventoId={eventoId} juez={juez.trim() || "Juez (app)"} version={version} />
      )}
      {eventoId && modo === "cubo" && (
        <JuezCubo eventoId={eventoId} juez={juez.trim() || "Juez (app)"} version={version} />
      )}
    </ScrollView>
  );
}
