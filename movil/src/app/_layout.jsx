import { Tabs } from "expo-router";
import { Text } from "react-native";
import { colores } from "../ui";

/** Ícono de la pestaña: un emoji (sin librerías de íconos extra). */
function Icono({ emoji, focused }) {
  return <Text style={{ fontSize: 22, opacity: focused ? 1 : 0.45 }}>{emoji}</Text>;
}

/**
 * Tres pestañas (Expo Router: cada archivo de src/app/ es una pantalla).
 * No es el front achicado: es la herramienta de quien está de pie al lado de la mesa.
 */
export default function Layout() {
  return (
    <Tabs
      screenOptions={{
        headerStyle: { backgroundColor: colores.menu },
        headerTintColor: "#fff",
        headerTitleStyle: { fontWeight: "700" },
        tabBarActiveTintColor: colores.primario,
        tabBarLabelStyle: { fontSize: 13, fontWeight: "600" },
      }}
    >
      <Tabs.Screen
        name="index"
        options={{ title: "Jugador", tabBarIcon: ({ focused }) => <Icono emoji="👤" focused={focused} /> }}
      />
      <Tabs.Screen
        name="juez"
        options={{ title: "Juez", tabBarIcon: ({ focused }) => <Icono emoji="⏱️" focused={focused} /> }}
      />
      <Tabs.Screen
        name="checkin"
        options={{ title: "Check-in", tabBarIcon: ({ focused }) => <Icono emoji="✅" focused={focused} /> }}
      />
    </Tabs>
  );
}
