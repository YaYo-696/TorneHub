import { Stack } from "expo-router";
import { useEffect, useState } from "react";
import { cargarServidor } from "../servidor";
import { SesionProvider } from "../sesion";

/**
 * Raíz de la app (Expo Router: cada archivo de src/app/ es una pantalla).
 *
 * Ya no hay pestañas fijas: la primera pantalla pide el RUT (index.jsx) y,
 * según el rol de la persona, la app la lleva a SUS pantallas:
 *   (jugador)/agenda.jsx   (juez)/arbitraje.jsx   (portero)/ingreso.jsx
 * Las carpetas entre paréntesis son "grupos": ordenan los archivos pero no
 * aparecen en la ruta (la agenda es "/agenda", no "/(jugador)/agenda").
 */
export default function Layout() {
  // Antes de la primera petición se lee la dirección del servidor guardada en el teléfono
  const [listo, setListo] = useState(false);
  useEffect(() => {
    cargarServidor().finally(() => setListo(true));
  }, []);
  if (!listo) return null;

  return (
    <SesionProvider>
      <Stack screenOptions={{ headerShown: false }} />
    </SesionProvider>
  );
}
