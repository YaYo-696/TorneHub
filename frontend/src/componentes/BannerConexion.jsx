import { useEffect, useState } from "react";
import { escucharConexion, estaConectado } from "../api.js";
import { API_URL } from "../config.js";

/** Banner rojo que aparece apenas una petición a la API no obtiene respuesta. */
export default function BannerConexion() {
  const [hayConexion, setHayConexion] = useState(estaConectado());

  useEffect(() => escucharConexion(setHayConexion), []);

  if (hayConexion) return null;
  return (
    <div className="banner-error" role="alert">
      <strong>No hay conexión con la API.</strong> Revisa que Django esté corriendo en {API_URL}.
      Los datos se vuelven a cargar solos cuando vuelva.
    </div>
  );
}
