// Piezas de interfaz compartidas: pensadas para usarse de pie, con una mano.
import { useEffect, useState } from "react";
import { Alert, Pressable, StyleSheet, Text, View } from "react-native";
import { escucharConexion, estaConectado } from "./api";

export const colores = {
  fondo: "#f2f4f7",
  tarjeta: "#ffffff",
  texto: "#1f2328",
  suave: "#5b6470",
  primario: "#1f5fbf",
  peligro: "#b42318",
  ok: "#1a7f37",
  aviso: "#ffd54a",
  menu: "#1d2733",
  borde: "#d8dde3",
};

/** Botón grande. tipo: "normal" | "primario" | "peligro" | "ok" */
export function Boton({ texto, alPresionar, tipo = "normal", deshabilitado = false, chico = false }) {
  return (
    <Pressable
      onPress={alPresionar}
      disabled={deshabilitado}
      style={({ pressed }) => [
        estilos.boton,
        chico && estilos.botonChico,
        estilos[`boton_${tipo}`],
        (pressed || deshabilitado) && estilos.botonApretado,
      ]}
      accessibilityRole="button"
    >
      <Text style={[estilos.botonTexto, chico && estilos.botonTextoChico, tipo !== "normal" && estilos.botonTextoClaro]}>
        {texto}
      </Text>
    </Pressable>
  );
}

/** Opción que se puede elegir (evento, torneo, competidor, penalización...). */
export function Opcion({ texto, elegida, alPresionar }) {
  return (
    <Pressable
      onPress={alPresionar}
      style={[estilos.opcion, elegida && estilos.opcionElegida]}
      accessibilityRole="button"
      accessibilityState={{ selected: elegida }}
    >
      <Text style={[estilos.opcionTexto, elegida && estilos.opcionTextoElegida]}>{texto}</Text>
    </Pressable>
  );
}

export function Tarjeta({ children, destacada = false }) {
  return <View style={[estilos.tarjeta, destacada && estilos.tarjetaDestacada]}>{children}</View>;
}

/** Mensaje de éxito o error. aviso = { tipo: "ok" | "error", texto } */
export function Aviso({ aviso }) {
  if (!aviso) return null;
  return (
    <View style={[estilos.aviso, aviso.tipo === "ok" ? estilos.avisoOk : estilos.avisoError]}>
      <Text style={aviso.tipo === "ok" ? estilos.avisoTextoOk : estilos.avisoTextoError}>{aviso.texto}</Text>
    </View>
  );
}

/** Franja roja mientras no hay conexión con la API. */
export function SinConexion() {
  const [hayConexion, setHayConexion] = useState(estaConectado());
  useEffect(() => escucharConexion(setHayConexion), []);
  if (hayConexion) return null;
  return (
    <View style={estilos.sinConexion} accessibilityRole="alert">
      <Text style={estilos.sinConexionTexto}>Sin conexión con el sistema</Text>
      <Text style={estilos.sinConexionAyuda}>Revisa el Wi-Fi y el servidor (en la entrada). Se reintenta solo.</Text>
    </View>
  );
}

/** Pide confirmación antes de enviar. Devuelve una promesa con true/false. */
export function confirmar(titulo, mensaje) {
  return new Promise((resolver) => {
    Alert.alert(
      titulo,
      mensaje,
      [
        { text: "Cancelar", style: "cancel", onPress: () => resolver(false) },
        { text: "Confirmar", onPress: () => resolver(true) },
      ],
      { cancelable: true, onDismiss: () => resolver(false) },
    );
  });
}

export const estilos = StyleSheet.create({
  pantalla: { flex: 1, backgroundColor: colores.fondo },
  contenido: { padding: 16, paddingBottom: 48, gap: 12 },
  titulo: { fontSize: 22, fontWeight: "700", color: colores.texto },
  subtitulo: { fontSize: 17, fontWeight: "700", color: colores.texto, marginTop: 8 },
  texto: { fontSize: 16, color: colores.texto },
  suave: { fontSize: 14, color: colores.suave },
  etiqueta: { fontSize: 14, fontWeight: "600", color: colores.suave, marginBottom: 4 },
  entrada: {
    backgroundColor: "#fff",
    borderWidth: 1,
    borderColor: colores.borde,
    borderRadius: 10,
    paddingHorizontal: 14,
    paddingVertical: 12,
    fontSize: 18,
    color: colores.texto,
  },
  fila: { flexDirection: "row", gap: 10, alignItems: "center" },
  filaEnvuelta: { flexDirection: "row", flexWrap: "wrap", gap: 8 },

  boton: {
    minHeight: 54,
    borderRadius: 12,
    paddingHorizontal: 18,
    alignItems: "center",
    justifyContent: "center",
    backgroundColor: "#fff",
    borderWidth: 1,
    borderColor: colores.borde,
    flexGrow: 1,
  },
  botonChico: { minHeight: 40, paddingHorizontal: 12, flexGrow: 0 },
  boton_primario: { backgroundColor: colores.primario, borderColor: colores.primario },
  boton_peligro: { backgroundColor: colores.peligro, borderColor: colores.peligro },
  boton_ok: { backgroundColor: colores.ok, borderColor: colores.ok },
  botonApretado: { opacity: 0.6 },
  botonTexto: { fontSize: 18, fontWeight: "700", color: colores.texto, textAlign: "center" },
  botonTextoChico: { fontSize: 15 },
  botonTextoClaro: { color: "#fff" },

  opcion: {
    paddingHorizontal: 14,
    paddingVertical: 10,
    borderRadius: 999,
    borderWidth: 1,
    borderColor: colores.borde,
    backgroundColor: "#fff",
  },
  opcionElegida: { backgroundColor: colores.primario, borderColor: colores.primario },
  opcionTexto: { fontSize: 15, color: colores.texto },
  opcionTextoElegida: { color: "#fff", fontWeight: "700" },

  tarjeta: {
    backgroundColor: colores.tarjeta,
    borderRadius: 14,
    padding: 16,
    gap: 8,
    borderWidth: 1,
    borderColor: colores.borde,
  },
  tarjetaDestacada: { backgroundColor: colores.aviso, borderColor: "#e0b400" },

  aviso: { borderRadius: 10, padding: 12 },
  avisoOk: { backgroundColor: "#e7f5ec" },
  avisoError: { backgroundColor: "#fdecea" },
  avisoTextoOk: { color: colores.ok, fontSize: 16, fontWeight: "600" },
  avisoTextoError: { color: colores.peligro, fontSize: 16, fontWeight: "600" },

  sinConexion: { backgroundColor: colores.peligro, padding: 14, borderRadius: 10 },
  sinConexionTexto: { color: "#fff", fontSize: 18, fontWeight: "800" },
  sinConexionAyuda: { color: "#fff", fontSize: 14 },
});
