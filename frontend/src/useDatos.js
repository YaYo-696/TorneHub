import { useCallback, useEffect, useState } from "react";
import { escucharConexion } from "./api.js";

/**
 * Carga datos de la API y los mantiene al día.
 *
 * - Si se cae la conexión, los datos se VACÍAN (nada de mostrar datos viejos).
 * - Cuando vuelve la conexión, se cargan de nuevo solos.
 *
 * cargar: función que devuelve una promesa (por ejemplo () => api.listar("eventos")).
 * dependencias: cuándo hay que volver a cargar (como en useEffect).
 */
export function useDatos(cargar, dependencias = []) {
  const [datos, setDatos] = useState(null);
  const [error, setError] = useState(null);
  const [cargando, setCargando] = useState(true);

  // eslint-disable-next-line react-hooks/exhaustive-deps
  const recargar = useCallback(async () => {
    setCargando(true);
    try {
      const resultado = await cargar();
      setDatos(resultado);
      setError(null);
    } catch (e) {
      setError(e);
      if (e.tipo === "conexion") setDatos(null);
    } finally {
      setCargando(false);
    }
  }, dependencias);

  useEffect(() => {
    recargar();
  }, [recargar]);

  useEffect(
    () =>
      escucharConexion((hayConexion) => {
        if (hayConexion) {
          recargar();
        } else {
          setDatos(null);
          setError({ tipo: "conexion", message: "No hay conexión con la API." });
        }
      }),
    [recargar],
  );

  return { datos, error, cargando, recargar };
}
