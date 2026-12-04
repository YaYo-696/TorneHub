import { Pressable, StyleSheet, Text, View } from "react-native";
import { colores } from "./ui";

/**
 * Teclado numérico grande, dibujado por la app (no el del sistema): no tapa la
 * pantalla, se usa con el pulgar y siempre está en el mismo lugar.
 *
 * - alDigito("7"), alBorrar(), y una tecla extra opcional (por ejemplo "K"
 *   para el RUT) que llama a alExtra.
 */
export default function Teclado({ alDigito, alBorrar, extra = null, alExtra, deshabilitado = false }) {
  const filas = [
    ["1", "2", "3"],
    ["4", "5", "6"],
    ["7", "8", "9"],
    [extra, "0", "⌫"],
  ];
  return (
    <View style={estilos.teclado}>
      {filas.map((fila, i) => (
        <View key={i} style={estilos.fila}>
          {fila.map((tecla, j) => {
            if (tecla === null) return <View key={j} style={estilos.vacia} />;
            const presionar = tecla === "⌫" ? alBorrar : tecla === extra ? alExtra : () => alDigito(tecla);
            return (
              <Pressable
                key={j}
                onPress={presionar}
                disabled={deshabilitado}
                style={({ pressed }) => [estilos.tecla, pressed && estilos.apretada]}
                accessibilityRole="button"
                accessibilityLabel={tecla === "⌫" ? "Borrar" : tecla}
              >
                <Text style={estilos.texto}>{tecla}</Text>
              </Pressable>
            );
          })}
        </View>
      ))}
    </View>
  );
}

const estilos = StyleSheet.create({
  teclado: { gap: 8 },
  fila: { flexDirection: "row", gap: 8 },
  tecla: {
    flex: 1,
    height: 62,
    borderRadius: 12,
    backgroundColor: "#fff",
    borderWidth: 1,
    borderColor: colores.borde,
    alignItems: "center",
    justifyContent: "center",
  },
  apretada: { backgroundColor: "#dbe7fb" },
  vacia: { flex: 1 },
  texto: { fontSize: 28, fontWeight: "700", color: colores.texto },
});
