import { Redirect, Stack } from "expo-router";
import { Pressable, Text } from "react-native";
import { useSesion } from "./sesion";
import { colores, confirmar } from "./ui";

/**
 * Layout de un grupo de pantallas de un rol: src/app/(jugador)/, (juez)/ y (portero)/.
 *
 * - Si nadie entró, o entró alguien con otro rol, vuelve a la entrada (RUT).
 * - En el encabezado va el nombre de la persona y el botón "Salir".
 */
export default function LayoutRol({ rol, titulo }) {
  const { participante, salir } = useSesion();

  if (!participante || participante.rol !== rol) {
    return <Redirect href="/" />;
  }

  async function preguntarSalir() {
    const ok = await confirmar("Salir", `¿Cerrar la sesión de ${participante.nombre_completo}?`);
    if (ok) salir(); // al quedar sin sesión, este layout redirige a la entrada
  }

  const primerNombre = participante.nombre_completo.split(" ")[0];

  return (
    <Stack
      screenOptions={{
        title: `${titulo} · ${primerNombre}`,
        headerStyle: { backgroundColor: colores.menu },
        headerTintColor: "#fff",
        headerTitleStyle: { fontWeight: "700" },
        headerRight: () => (
          <Pressable onPress={preguntarSalir} accessibilityRole="button" hitSlop={12}>
            <Text style={{ color: "#fff", fontSize: 16, fontWeight: "700" }}>Salir</Text>
          </Pressable>
        ),
      }}
    />
  );
}
