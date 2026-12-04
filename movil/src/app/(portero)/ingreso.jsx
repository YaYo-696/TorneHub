import { useCallback, useEffect, useState } from "react";
import { Pressable, RefreshControl, ScrollView, Text, TextInput, View } from "react-native";
import { api } from "../../api";
import { Aviso, Boton, colores, confirmar, estilos, Opcion, SinConexion, Tarjeta } from "../../ui";

const CADA_MS = 10000; // polling: por si hay dos porteros en dos puertas

/** "José Muñoz" -> "jose munoz" (para buscar sin fijarse en tildes ni mayúsculas). */
const SIN_TILDE = { á: "a", é: "e", í: "i", ó: "o", ú: "u", ü: "u", ñ: "n" };
function normalizar(texto) {
  return texto
    .toLowerCase()
    .replace(/[áéíóúüñ]/g, (letra) => SIN_TILDE[letra])
    .trim();
}

/** "12.345.678-5" -> "123456785" */
function soloDigitos(texto) {
  return texto.replace(/[^0-9kK]/g, "").toLowerCase();
}

/** ¿La persona calza con lo que escribió el portero? Por nombre, alias o RUT. */
function calza(persona, busqueda) {
  const texto = normalizar(busqueda);
  if (!texto) return true;
  const nombre = normalizar(`${persona.nombre_completo} ${persona.alias || ""}`);
  // Cada palabra escrita tiene que aparecer en el nombre: "cami rojas" encuentra a "Camila Rojas Soto"
  if (texto.split(/\s+/).every((palabra) => nombre.includes(palabra))) return true;
  const digitos = soloDigitos(busqueda);
  return digitos.length >= 3 && soloDigitos(persona.rut).includes(digitos);
}

/**
 * Pantalla del portero: control de ingreso a la jornada.
 *
 * - Lista completa de los jugadores inscritos en el evento (GET eventos/{id}/asistencia/).
 * - La persona dice su nombre (o su RUT) en la puerta, el portero la busca y la
 *   toca: la tarjeta se abre con sus torneos y un botón grande "Marcar ingreso"
 *   (esa es la confirmación). POST eventos/{id}/registrar_ingreso/ hace el
 *   check-in de todos sus torneos de la jornada (la API respeta el cupo).
 * - Si se equivocó de persona, "Deshacer" llama a eventos/{id}/anular_ingreso/.
 */
export default function Ingreso() {
  const [eventos, setEventos] = useState(null);
  const [eventoId, setEventoId] = useState(null);
  const [lista, setLista] = useState(null);
  const [filtro, setFiltro] = useState("pendientes"); // "pendientes" | "ingresados"
  const [busqueda, setBusqueda] = useState("");
  const [elegida, setElegida] = useState(null); // id de la persona abierta para marcar
  const [ultimo, setUltimo] = useState(null); // el último ingreso marcado (para deshacer)
  const [aviso, setAviso] = useState(null);
  const [enviando, setEnviando] = useState(false);
  const [refrescando, setRefrescando] = useState(false);

  // Eventos en curso: si hay uno solo, queda elegido
  const cargarEventos = useCallback(async () => {
    try {
      const datos = await api.listar("eventos", { estado: "en_curso" });
      setEventos(datos);
      if (datos.length > 0) setEventoId((actual) => actual ?? datos[0].id);
    } catch (e) {
      setAviso({ tipo: "error", texto: e.detalle });
    }
  }, []);

  const cargarLista = useCallback(async () => {
    if (!eventoId) return;
    try {
      setLista(await api.consultar(`/eventos/${eventoId}/asistencia/`));
    } catch (e) {
      if (e.tipo === "conexion") setLista(null); // sin conexión no se muestran datos viejos
      setAviso({ tipo: "error", texto: e.detalle });
    }
  }, [eventoId]);

  useEffect(() => {
    cargarEventos();
  }, [cargarEventos]);

  // Si la app se abrió sin conexión, reintenta los eventos cada 10 s
  useEffect(() => {
    if (eventos !== null) return undefined;
    const intervalo = setInterval(cargarEventos, CADA_MS);
    return () => clearInterval(intervalo);
  }, [eventos, cargarEventos]);

  useEffect(() => {
    setLista(null);
    cargarLista();
    const intervalo = setInterval(cargarLista, CADA_MS);
    return () => clearInterval(intervalo);
  }, [cargarLista]);

  async function refrescar() {
    setRefrescando(true);
    await Promise.all([cargarEventos(), cargarLista()]);
    setRefrescando(false);
  }

  async function marcarIngreso(persona) {
    setEnviando(true);
    setAviso(null);
    try {
      const respuesta = await api.accion("eventos", eventoId, "registrar_ingreso", {
        participante: persona.id,
      });
      const fallidos = respuesta.torneos.filter((t) => !t.ok);
      const detalle = fallidos.map((t) => `✖ ${t.torneo_nombre}: ${t.detalle}`).join("\n");
      setAviso({
        tipo: fallidos.length ? "error" : "ok",
        texto: `✔ Ingresó ${respuesta.nombre_completo}${detalle ? `\n${detalle}` : ""}`,
      });
      setUltimo({ id: persona.id, nombre: persona.nombre_completo });
      setElegida(null);
      setBusqueda(""); // listo para el siguiente
      await cargarLista();
    } catch (e) {
      setAviso({ tipo: "error", texto: e.detalle });
    } finally {
      setEnviando(false);
    }
  }

  /** Quita un ingreso marcado por error (el último o uno de la lista "Ingresaron"). */
  async function deshacer(persona) {
    const ok = await confirmar("Quitar ingreso", `¿Quitar el ingreso de ${persona.nombre}?`);
    if (!ok) return;
    try {
      await api.accion("eventos", eventoId, "anular_ingreso", { participante: persona.id });
      setAviso({ tipo: "ok", texto: `Se quitó el ingreso de ${persona.nombre}.` });
      setUltimo(null);
      setElegida(null);
      await cargarLista();
    } catch (e) {
      setAviso({ tipo: "error", texto: e.detalle });
    }
  }

  const total = lista ? lista.length : 0;
  const ingresados = lista ? lista.filter((p) => p.ingresado).length : 0;
  const visibles = (lista || [])
    .filter((p) => (filtro === "ingresados" ? p.ingresado : !p.ingresado))
    .filter((p) => calza(p, busqueda));

  return (
    <ScrollView
      style={estilos.pantalla}
      contentContainerStyle={estilos.contenido}
      refreshControl={<RefreshControl refreshing={refrescando} onRefresh={refrescar} />}
      keyboardShouldPersistTaps="handled"
    >
      <SinConexion />

      {eventos && eventos.length === 0 && <Text style={estilos.texto}>No hay eventos en curso.</Text>}
      {eventos && eventos.length > 1 && (
        <View style={estilos.filaEnvuelta}>
          {eventos.map((evento) => (
            <Opcion
              key={evento.id}
              texto={evento.nombre}
              elegida={evento.id === eventoId}
              alPresionar={() => {
                setEventoId(evento.id);
                setElegida(null);
                setUltimo(null);
              }}
            />
          ))}
        </View>
      )}
      {eventos && eventos.length === 1 && <Text style={estilos.subtitulo}>{eventos[0].nombre}</Text>}

      {lista && (
        <Tarjeta>
          <Text style={{ fontSize: 40, fontWeight: "900", textAlign: "center", color: colores.primario }}>
            {ingresados} / {total}
          </Text>
          <Text style={[estilos.suave, { textAlign: "center" }]}>jugadores ingresaron</Text>
        </Tarjeta>
      )}

      <Aviso aviso={aviso} />

      {ultimo && (
        <Boton texto={`Deshacer el ingreso de ${ultimo.nombre.split(" ")[0]}`} chico alPresionar={() => deshacer(ultimo)} />
      )}

      {lista && (
        <>
          <TextInput
            style={estilos.entrada}
            value={busqueda}
            onChangeText={setBusqueda}
            placeholder="Nombre o RUT…"
            autoCorrect={false}
            autoCapitalize="none"
            clearButtonMode="while-editing"
          />

          <View style={estilos.fila}>
            <Boton
              texto={`Por ingresar (${total - ingresados})`}
              chico
              tipo={filtro === "pendientes" ? "primario" : "normal"}
              alPresionar={() => setFiltro("pendientes")}
            />
            <Boton
              texto={`Ingresaron (${ingresados})`}
              chico
              tipo={filtro === "ingresados" ? "primario" : "normal"}
              alPresionar={() => setFiltro("ingresados")}
            />
          </View>

          {visibles.length === 0 && (
            <Text style={estilos.suave}>
              {busqueda
                ? "Nadie calza con esa búsqueda. Prueba en la otra lista o con el RUT."
                : filtro === "pendientes"
                  ? "Ya ingresaron todos."
                  : "Todavía no ingresa nadie."}
            </Text>
          )}

          {visibles.map((persona) => {
            const abierta = elegida === persona.id;
            return (
              <Pressable
                key={persona.id}
                onPress={() => {
                  setAviso(null);
                  setElegida(abierta ? null : persona.id);
                }}
                disabled={!persona.activo}
                accessibilityRole="button"
              >
                <Tarjeta destacada={abierta}>
                  <Text style={{ fontSize: abierta ? 24 : 19, fontWeight: abierta ? "900" : "700" }}>
                    {persona.nombre_completo}
                    {persona.alias ? <Text style={estilos.suave}> ({persona.alias})</Text> : null}
                  </Text>
                  <Text style={estilos.suave}>
                    {persona.rut} · {persona.torneos.map((t) => t.torneo_nombre).join(", ")}
                  </Text>
                  {persona.ingresado && (
                    <Text style={{ color: colores.ok, fontSize: 16, fontWeight: "700" }}>✔ Ingresó</Text>
                  )}
                  {!persona.activo && <Text style={{ color: colores.peligro }}>Acceso desactivado</Text>}
                  {abierta && persona.ingresado && (
                    <Boton
                      texto="Quitar ingreso"
                      tipo="peligro"
                      alPresionar={() => deshacer({ id: persona.id, nombre: persona.nombre_completo })}
                    />
                  )}
                  {abierta && !persona.ingresado && (
                    <Boton
                      texto={enviando ? "Marcando…" : "✔ Marcar ingreso"}
                      tipo="ok"
                      deshabilitado={enviando}
                      alPresionar={() => marcarIngreso(persona)}
                    />
                  )}
                </Tarjeta>
              </Pressable>
            );
          })}
        </>
      )}
    </ScrollView>
  );
}
