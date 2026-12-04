import { useState } from "react";
import { Pressable, Text, TextInput, View } from "react-native";
import { guardarServidor, normalizarServidor, probarServidor, servidorCorto, urlApi } from "./servidor";
import { Aviso, Boton, estilos } from "./ui";

/**
 * "Servidor: 192.168.1.50:8000 · Cambiar" en la pantalla de entrada.
 * Se escribe la IP del PC donde corre Django; la app prueba que responda y la
 * guarda en el teléfono. Así la misma APK sirve en cualquier red.
 */
export default function Servidor() {
  const [editando, setEditando] = useState(false);
  const [texto, setTexto] = useState("");
  const [aviso, setAviso] = useState(null);
  const [probando, setProbando] = useState(false);
  const [actual, setActual] = useState(servidorCorto(urlApi()));

  async function probarYGuardar() {
    const url = normalizarServidor(texto);
    if (!url) return;
    setProbando(true);
    setAviso(null);
    const responde = await probarServidor(url);
    setProbando(false);
    if (!responde) {
      setAviso({
        tipo: "error",
        texto: `No responde ${servidorCorto(url)}. Revisa que Django esté en 0.0.0.0:8000, la IP en ALLOWED_HOSTS y que estén en la misma Wi-Fi.`,
      });
      return;
    }
    await guardarServidor(url);
    setActual(servidorCorto(url));
    setAviso({ tipo: "ok", texto: "Servidor guardado." });
    setEditando(false);
  }

  if (!editando) {
    return (
      <View style={{ gap: 8 }}>
        <Pressable
          onPress={() => {
            setTexto(actual);
            setAviso(null);
            setEditando(true);
          }}
          accessibilityRole="button"
          hitSlop={10}
        >
          <Text style={[estilos.suave, { textAlign: "center" }]}>Servidor: {actual} · Cambiar</Text>
        </Pressable>
        <Aviso aviso={aviso} />
      </View>
    );
  }

  return (
    <View style={{ gap: 8 }}>
      <Text style={estilos.etiqueta}>IP del PC donde corre Django</Text>
      <TextInput
        style={estilos.entrada}
        value={texto}
        onChangeText={setTexto}
        placeholder="192.168.1.50"
        keyboardType="numbers-and-punctuation"
        autoCapitalize="none"
        autoCorrect={false}
      />
      <Aviso aviso={aviso} />
      <View style={estilos.fila}>
        <Boton texto={probando ? "Probando…" : "Probar y guardar"} tipo="primario" alPresionar={probarYGuardar} deshabilitado={probando} />
        <Boton texto="Cancelar" alPresionar={() => setEditando(false)} deshabilitado={probando} />
      </View>
    </View>
  );
}
