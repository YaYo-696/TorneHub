import LayoutRol from "../../LayoutRol";

/** Pantallas del jugador: solo las ve quien entró con rol "jugador". */
export default function LayoutJugador() {
  return <LayoutRol rol="jugador" titulo="Mi jornada" />;
}
