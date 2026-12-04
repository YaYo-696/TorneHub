import { useEffect } from "react";
import { NavLink, Outlet } from "react-router-dom";
import { api } from "../api.js";
import BannerConexion from "./BannerConexion.jsx";

// El menú está agrupado por momento: lo que se usa durante la jornada va primero
const MENU = [
  {
    grupo: "En vivo",
    enlaces: [
      ["/jornada", "Jornada"],
      ["/partidas", "Partidas"],
    ],
  },
  {
    grupo: "Organizar",
    enlaces: [
      ["/torneos", "Torneos"],
      ["/participantes", "Personas"],
    ],
  },
  {
    grupo: "Configuración",
    enlaces: [
      ["/eventos", "Eventos"],
      ["/disciplinas", "Disciplinas"],
      ["/espacios", "Mesas y espacios"],
    ],
  },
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
          {MENU.map(({ grupo, enlaces }) => (
            <div key={grupo} className="menu-grupo">
              <span className="menu-grupo-titulo">{grupo}</span>
              {enlaces.map(([ruta, texto]) => (
                <NavLink key={ruta} to={ruta} className={({ isActive }) => (isActive ? "activo" : "")}>
                  {texto}
                </NavLink>
              ))}
            </div>
          ))}
        </nav>
        <p className="menu-nota">El tablero del hall se abre desde Jornada.</p>
      </aside>
      <main className="contenido">
        <BannerConexion />
        <Outlet />
      </main>
    </div>
  );
}
