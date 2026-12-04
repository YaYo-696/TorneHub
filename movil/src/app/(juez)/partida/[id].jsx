import { useLocalSearchParams, useRouter } from "expo-router";
import { useCallback, useEffect, useState } from "react";
import { Pressable, ScrollView, Text, View } from "react-native";
import { api } from "../../../api";
import CargaMarca, { Intentos } from "../../../CargaMarca";
import { conUnidad } from "../../../formato";
import { Aviso, Boton, colores, confirmar, estilos, SinConexion, Tarjeta } from "../../../ui";

/**
 * Una partida, a pantalla completa (ruta /partida/<id>).
 *
 * - Por resultado: dos botones gigantes "Gana A" / "Gana B" (y "Empate" si el
 *   torneo lo admite), con puntaje opcional.
 * - Por marcas (duelo): se cargan los intentos de A y B con el teclado; la app
 *   va alternando de lado y, cuando los dos completan, la API decide sola.
 *   Si empatan en todo, el juez elige quién gana el desempate.
 * registrado_por lo pone la API con el nombre del juez que entró (token).
 */
export default function PantallaPartida() {
  const { id } = useLocalSearchParams();
  const router = useRouter();
  const [partida, setPartida] = useState(null);
  const [marca, setMarca] = useState(null); // regla de la marca del torneo (null = por resultado)
  const [lado, setLado] = useState(null); // "a" | "b": a quién se le carga el intento
  const [puntaje, setPuntaje] = useState({ a: null, b: null });
  const [aviso, setAviso] = useState(null);
  const [enviando, setEnviando] = useState(false);

  const cargar = useCallback(async () => {
    try {
      const datos = await api.consultar(`/partidas/${id}/`);
      setPartida(datos);
      if (datos.tipo_competencia === "marca") {
        const torneo = await api.consultar(`/torneos/${datos.torneo}/`);
        setMarca(torneo.marca);
      }
    } catch (e) {
      setAviso({ tipo: "error", texto: e.detalle });
    }
  }, [id]);

  useEffect(() => {
    cargar();
  }, [cargar]);

  async function enviar(operacion, textoOk) {
    setEnviando(true);
    setAviso(null);
    try {
      await operacion();
      if (textoOk) setAviso({ tipo: "ok", texto: textoOk });
      await cargar();
      return true;
    } catch (e) {
      setAviso({ tipo: "error", texto: e.detalle });
      return false;
    } finally {
      setEnviando(false);
    }
  }

  async function registrar(ganador, texto) {
    const conPuntaje = puntaje.a !== null && puntaje.b !== null;
    const detalle = conPuntaje ? ` (${puntaje.a}-${puntaje.b})` : "";
    const ok = await confirmar("Registrar resultado", `${texto}${detalle}\n${partida.torneo_nombre} · ${partida.espacio_nombre}`);
    if (!ok) return;
    const datos = { partida: partida.id, ganador };
    if (conPuntaje) {
      datos.puntaje_a = puntaje.a;
      datos.puntaje_b = puntaje.b;
    }
    const listo = await enviar(() => api.crear("resultados", datos));
    if (listo) router.back(); // a la cola: en segundos aparece en el tablero
  }

  if (!partida) {
    return (
      <ScrollView style={estilos.pantalla} contentContainerStyle={estilos.contenido}>
        <SinConexion />
        <Aviso aviso={aviso} />
        {!aviso && <Text style={estilos.suave}>Cargando…</Text>}
      </ScrollView>
    );
  }

  const porMarcas = partida.tipo_competencia === "marca" && partida.marcas;
  const encabezado = (
    <Tarjeta>
      <Text style={estilos.suave}>
        {partida.torneo_nombre} · Ronda {partida.ronda}
      </Text>
      <Text style={{ fontSize: 26, fontWeight: "900" }}>{partida.espacio_nombre || "Sin mesa"}</Text>
      <Text style={{ fontSize: 19, fontWeight: "700" }}>
        {partida.jugador_a_nombre} <Text style={estilos.suave}>vs</Text> {partida.jugador_b_nombre}
      </Text>
    </Tarjeta>
  );

  // --- Terminada ---------------------------------------------------------------
  if (partida.estado === "finalizada") {
    return (
      <ScrollView style={estilos.pantalla} contentContainerStyle={estilos.contenido}>
        {encabezado}
        <Aviso aviso={aviso} />
        <Tarjeta destacada>
          <Text style={{ fontSize: 22, fontWeight: "900" }}>
            {partida.ganador_nombre === "Empate" ? "Empate" : `Ganó ${partida.ganador_nombre}`}
          </Text>
          {porMarcas && marca && (
            <Text style={estilos.texto}>
              {conUnidad(partida.marcas.a.resultado, marca.unidad)} contra {conUnidad(partida.marcas.b.resultado, marca.unidad)}
            </Text>
          )}
        </Tarjeta>
        <Boton texto="Volver a la cola" tipo="primario" alPresionar={() => router.back()} />
      </ScrollView>
    );
  }

  // --- Llamada: falta empezarla -----------------------------------------------
  if (partida.estado !== "en_juego") {
    return (
      <ScrollView style={estilos.pantalla} contentContainerStyle={estilos.contenido}>
        <SinConexion />
        {encabezado}
        <Aviso aviso={aviso} />
        <Boton
          texto="Empezar partida"
          tipo="primario"
          deshabilitado={enviando}
          alPresionar={() => enviar(() => api.editar("partidas", partida.id, { estado: "en_juego" }))}
        />
      </ScrollView>
    );
  }

  // --- Por resultado -------------------------------------------------------------
  if (!porMarcas) {
    return (
      <ScrollView style={estilos.pantalla} contentContainerStyle={estilos.contenido}>
        <SinConexion />
        {encabezado}
        <Aviso aviso={aviso} />
        <Text style={estilos.etiqueta}>Puntaje (opcional)</Text>
        <View style={[estilos.fila, { justifyContent: "space-around" }]}>
          <Contador valor={puntaje.a} alCambiar={(v) => setPuntaje({ ...puntaje, a: v })} nombre={partida.jugador_a_nombre} />
          <Text style={{ fontSize: 28, fontWeight: "800" }}>–</Text>
          <Contador valor={puntaje.b} alCambiar={(v) => setPuntaje({ ...puntaje, b: v })} nombre={partida.jugador_b_nombre} />
        </View>
        <BotonGigante
          texto={`Gana ${partida.jugador_a_nombre}`}
          deshabilitado={enviando}
          alPresionar={() => registrar(partida.jugador_a, `Gana ${partida.jugador_a_nombre}`)}
        />
        <BotonGigante
          texto={`Gana ${partida.jugador_b_nombre}`}
          deshabilitado={enviando}
          alPresionar={() => registrar(partida.jugador_b, `Gana ${partida.jugador_b_nombre}`)}
        />
        {partida.admite_empate && (
          <Boton texto="Empate" deshabilitado={enviando} alPresionar={() => registrar(null, "Empate")} />
        )}
      </ScrollView>
    );
  }

  // --- Duelo por marcas -------------------------------------------------------------
  if (!marca) {
    return (
      <ScrollView style={estilos.pantalla} contentContainerStyle={estilos.contenido}>
        {encabezado}
        <Aviso aviso={aviso} />
      </ScrollView>
    );
  }

  const { a, b } = partida.marcas;
  const empate = a.completo && b.completo; // los dos completaron y sigue en juego: empate total
  // Por defecto se carga al que lleva menos intentos (A si van iguales)
  const activo = lado && !partida.marcas[lado].completo ? lado : a.intentos.length <= b.intentos.length ? "a" : "b";
  const resumen = partida.marcas[activo];
  const usados = new Set(resumen.intentos.map((i) => i.numero));
  const numero = Array.from({ length: marca.intentos }, (_, i) => i + 1).find((n) => !usados.has(n));
  const inscripcion = activo === "a" ? partida.jugador_a : partida.jugador_b;

  async function guardarIntento(datos) {
    const ok = await enviar(() =>
      api.crear("intentos", { ...datos, inscripcion, partida: partida.id, numero }),
    );
    if (ok) setLado(activo === "a" ? "b" : "a"); // alterna: A, B, A, B...
    return ok;
  }

  async function borrarIntento(intento) {
    const ok = await confirmar("Borrar intento", `Intento ${intento.numero}: ${intento.texto}\nDespués vuelve a cargarlo.`);
    if (ok) await enviar(() => api.borrar("intentos", intento.id), `Intento ${intento.numero} borrado.`);
  }

  return (
    <ScrollView style={estilos.pantalla} contentContainerStyle={estilos.contenido}>
      <SinConexion />
      {encabezado}
      <Text style={[estilos.suave, { textAlign: "center" }]}>{marca.descripcion}</Text>
      <View style={estilos.fila}>
        {[
          ["a", partida.jugador_a_nombre, a],
          ["b", partida.jugador_b_nombre, b],
        ].map(([clave, nombre, resumenLado]) => (
          <Pressable
            key={clave}
            onPress={() => setLado(clave)}
            style={[lado_estilo, clave === activo && !empate && lado_activo]}
            accessibilityRole="button"
          >
            <Text style={{ fontSize: 17, fontWeight: "800" }} numberOfLines={1}>
              {nombre}
            </Text>
            <Text style={estilos.suave}>
              {resumenLado.intentos.length}/{marca.intentos}
              {resumenLado.resultado ? ` · ${conUnidad(resumenLado.resultado, marca.unidad)}` : ""}
            </Text>
          </Pressable>
        ))}
      </View>
      <Intentos intentos={resumen.intentos} cantidad={marca.intentos} unidad={marca.unidad} alTocar={borrarIntento} />
      <Aviso aviso={aviso} />

      {empate ? (
        <>
          <Text style={[estilos.subtitulo, { textAlign: "center" }]}>Empate total de marcas: ¿quién gana?</Text>
          <BotonGigante
            texto={`Gana ${partida.jugador_a_nombre}`}
            deshabilitado={enviando}
            alPresionar={() => registrar(partida.jugador_a, `Gana ${partida.jugador_a_nombre} (desempate)`)}
          />
          <BotonGigante
            texto={`Gana ${partida.jugador_b_nombre}`}
            deshabilitado={enviando}
            alPresionar={() => registrar(partida.jugador_b, `Gana ${partida.jugador_b_nombre} (desempate)`)}
          />
        </>
      ) : (
        numero && <CargaMarca key={`${activo}-${numero}`} marca={marca} numero={numero} enviando={enviando} alGuardar={guardarIntento} />
      )}
    </ScrollView>
  );
}

/** Botón enorme para el resultado: se toca sin mirar. */
function BotonGigante({ texto, alPresionar, deshabilitado }) {
  return (
    <Pressable
      onPress={alPresionar}
      disabled={deshabilitado}
      style={({ pressed }) => [gigante, (pressed || deshabilitado) && { opacity: 0.6 }]}
      accessibilityRole="button"
    >
      <Text style={{ color: "#fff", fontSize: 24, fontWeight: "900", textAlign: "center" }}>{texto}</Text>
    </Pressable>
  );
}

/** − 3 + (vacío = sin puntaje) */
function Contador({ valor, alCambiar, nombre }) {
  return (
    <View style={{ alignItems: "center", gap: 6, flex: 1 }}>
      <Text style={estilos.suave} numberOfLines={1}>
        {nombre}
      </Text>
      <View style={estilos.fila}>
        <Boton texto="−" chico alPresionar={() => alCambiar(valor ? valor - 1 : null)} />
        <Text style={{ fontSize: 30, fontWeight: "900", minWidth: 36, textAlign: "center" }}>{valor ?? "–"}</Text>
        <Boton texto="+" chico alPresionar={() => alCambiar((valor ?? 0) + 1)} />
      </View>
    </View>
  );
}

const gigante = {
  backgroundColor: colores.ok,
  borderRadius: 16,
  minHeight: 96,
  alignItems: "center",
  justifyContent: "center",
  paddingHorizontal: 16,
};
const lado_estilo = {
  flex: 1,
  borderRadius: 12,
  borderWidth: 2,
  borderColor: colores.borde,
  backgroundColor: "#fff",
  padding: 12,
  gap: 2,
};
const lado_activo = { borderColor: colores.primario, backgroundColor: "#eef4fd" };
