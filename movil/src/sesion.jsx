import { createContext, useCallback, useContext, useMemo, useState } from "react";
import { usarToken } from "./api";

/**
 * Sesión de la app: quién entró y su token.
 *
 * - entrar(participante, token): lo llama la pantalla de entrada después de
 *   POST /participantes/acceso/ (RUT, y PIN si es juez o portero).
 * - El token viaja en cada petición (api.js) y vence a las 12 horas; si la API
 *   responde 401, la sesión se cierra sola y se vuelve a la entrada.
 * - Vive en memoria (useState): si se cierra la app, se vuelve a pedir el RUT.
 *   No usa AsyncStorage para no sumar dependencias.
 */
const SesionContext = createContext(null);

export function SesionProvider({ children }) {
  const [participante, setParticipante] = useState(null);

  const salir = useCallback(() => {
    usarToken(null);
    setParticipante(null);
  }, []);

  const entrar = useCallback(
    (persona, token) => {
      usarToken(token, salir);
      setParticipante(persona);
    },
    [salir],
  );

  const valor = useMemo(() => ({ participante, entrar, salir }), [participante, entrar, salir]);
  return <SesionContext.Provider value={valor}>{children}</SesionContext.Provider>;
}

export function useSesion() {
  return useContext(SesionContext);
}

/** Pantalla de cada rol (las rutas viven en src/app/(rol)/). */
export const RUTA_POR_ROL = {
  jugador: "/agenda",
  juez: "/arbitraje",
  portero: "/ingreso",
};

export const NOMBRE_ROL = {
  jugador: "Jugador",
  juez: "Juez",
  portero: "Portero",
};
