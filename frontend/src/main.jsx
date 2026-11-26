import { StrictMode } from "react";
import { createRoot } from "react-dom/client";
import { BrowserRouter, Navigate, Route, Routes } from "react-router-dom";
import Layout from "./componentes/Layout.jsx";
import DetalleTorneo from "./paginas/DetalleTorneo.jsx";
import Disciplinas from "./paginas/Disciplinas.jsx";
import Espacios from "./paginas/Espacios.jsx";
import Eventos from "./paginas/Eventos.jsx";
import Intentos from "./paginas/Intentos.jsx";
import NoEncontrada from "./paginas/NoEncontrada.jsx";
import Participantes from "./paginas/Participantes.jsx";
import Partidas from "./paginas/Partidas.jsx";
import Tablero from "./paginas/Tablero.jsx";
import Torneos from "./paginas/Torneos.jsx";
import "./estilos.css";

createRoot(document.getElementById("root")).render(
  <StrictMode>
    <BrowserRouter>
      <Routes>
        {/* El tablero va sin menú lateral: es la pantalla del proyector */}
        <Route path="/tablero/:eventoId" element={<Tablero />} />

        <Route element={<Layout />}>
          <Route index element={<Navigate to="/torneos" replace />} />
          <Route path="eventos" element={<Eventos />} />
          <Route path="torneos" element={<Torneos />} />
          <Route path="torneos/:id" element={<DetalleTorneo />} />
          <Route path="partidas" element={<Partidas />} />
          <Route path="intentos" element={<Intentos />} />
          <Route path="participantes" element={<Participantes />} />
          <Route path="disciplinas" element={<Disciplinas />} />
          <Route path="espacios" element={<Espacios />} />
          <Route path="*" element={<NoEncontrada />} />
        </Route>
      </Routes>
    </BrowserRouter>
  </StrictMode>,
);
