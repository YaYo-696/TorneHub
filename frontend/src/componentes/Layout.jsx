import { useEffect } from "react";
import { NavLink, Outlet } from "react-router-dom";
import { api } from "../api.js";
import BannerConexion from "./BannerConexion.jsx";

const MENU = [
  ["/eventos", "Eventos"],
  ["/torneos", "Torneos"],
  ["/partidas", "Partidas"],
  ["/intentos", "Intentos del cubo"],
  ["/participantes", "Participantes"],
  ["/disciplinas", "Disciplinas"],
  ["/espacios", "Espacios"],
];

/** Panel del organizador: navegación lateral + banner de conexión + la página. */
export default function Layout() {
  // Cada 10 s se pregunta a la API si sigue viva, aunque nadie esté haciendo clic:
  // así el banner aparece (y los datos se vacían) apenas se apaga Django.
  useEffect(() => {
    const intervalo = setInterval(() => {
      api.ping().catch(() => {});
    }, 10000);
    return () => clearInterval(intervalo);
  }, []);

  return (
    <div className="aplicacion">
      <aside className="menu-lateral">
        <div className="marca">
          <span className="marca-nombre">TorneoHub</span>
          <span className="marca-sede">Campus · INACAP Puerto Montt</span>
        </div>
        <nav>
          {MENU.map(([ruta, texto]) => (
            <NavLink key={ruta} to={ruta} className={({ isActive }) => (isActive ? "activo" : "")}>
              {texto}
            </NavLink>
          ))}
        </nav>
        <p className="menu-nota">El tablero público se abre desde Eventos.</p>
      </aside>
      <main className="contenido">
        <BannerConexion />
        <Outlet />
      </main>
    </div>
  );
}
