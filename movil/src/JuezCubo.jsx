import { useCallback, useEffect, useState } from "react";
import { Text, TextInput, View } from "react-native";
import { api } from "./api";
import { centesimasATexto, digitosACentesimas } from "./formato";
import { Aviso, Boton, colores, confirmar, estilos, Opcion, Tarjeta } from "./ui";

const PENALIZACIONES = [
  ["ninguna", "Sin penalización"],
  ["mas_dos", "+2"],
  ["dnf", "DNF"],
];

/**
 * Modo cubo del juez: elige el torneo y el competidor, y carga los intentos
 * 1..N (5 en Ao5, 3 en Mo3) con el teclado numérico. También corrige o borra.
 */
export default function JuezCubo({ eventoId, juez, version }) {
  const [torneos, setTorneos] = useState(null);
  const [torneoId, setTorneoId] = useState(null);
  const [tabla, setTabla] = useState(null); // ranking de la ronda actual (trae a los competidores)
  const [inscripcionId, setInscripcionId] = useState(null);
  const [intentos, setIntentos] = useState([]);
  const [digitos, setDigitos] = useState("");
  const [penalizacion, setPenalizacion] = useState("ninguna");
  const [corrigiendo, setCorrigiendo] = useState(null); // intento que se está corrigiendo
  const [aviso, setAviso] = useState(null);
  const [enviando, setEnviando] = useState(false);

  // Torneos por marca en curso del evento
  useEffect(() => {
    let vigente = true;
    api
      .listar("torneos", { evento: eventoId, estado: "en_curso" })
      .then((lista) => {
        if (!vigente) return;
        const deCubo = lista.filter((t) => t.formato === "por_marca");
        setTorneos(deCubo);
        setTorneoId((actual) => (deCubo.some((t) => t.id === actual) ? actual : deCubo[0]?.id ?? null));
      })
      .catch((e) => vigente && setAviso({ tipo: "error", texto: e.detalle }));
    return () => {
      vigente = false;
    };
  }, [eventoId, version]);

  const cargarTabla = useCallback(async () => {
    if (!torneoId) return;
    try {
      setTabla(await api.consultar(`/torneos/${torneoId}/tabla/`));
    } catch (e) {
      if (e.tipo === "conexion") setTabla(null);
      setAviso({ tipo: "error", texto: e.detalle });
    }
  }, [torneoId]);

  const cargarIntentos = useCallback(async () => {
    if (!inscripcionId || !tabla) return;
    try {
      setIntentos(await api.listar("intentos", { inscripcion: inscripcionId, ronda: tabla.ronda }));
    } catch (e) {
      if (e.tipo === "conexion") setIntentos([]);
      setAviso({ tipo: "error", texto: e.detalle });
    }
  }, [inscripcionId, tabla]);

  useEffect(() => {
    cargarTabla();
  }, [cargarTabla, version]);

  useEffect(() => {
    cargarIntentos();
  }, [cargarIntentos]);

  function limpiarEntrada() {
    setDigitos("");
    setPenalizacion("ninguna");
    setCorrigiendo(null);
  }

  function elegirCompetidor(id) {
    setInscripcionId(id);
    setIntentos([]);
    setAviso(null);
    limpiarEntrada();
  }

  const cantidad = tabla?.formato_marca === "mo3" ? 3 : 5;
  const competidor = tabla?.filas.find((f) => f.inscripcion === inscripcionId);
  const usados = new Set(intentos.map((i) => i.numero));
  const siguienteNumero = [1, 2, 3, 4, 5].slice(0, cantidad).find((n) => !usados.has(n));
  const numero = corrigiendo ? corrigiendo.numero : siguienteNumero;
  const centesimas = digitosACentesimas(digitos);
  const textoTiempo =
    penalizacion === "dnf" ? "DNF" : centesimas ? centesimasATexto(centesimas) + (penalizacion === "mas_dos" ? " +2" : "") : "0.00";

  async function guardar() {
    if (!numero) {
      setAviso({ tipo: "error", texto: `Ya tiene sus ${cantidad} intentos de esta ronda.` });
      return;
    }
    if (penalizacion !== "dnf" && !centesimas) {
      setAviso({ tipo: "error", texto: "Escribe el tiempo: 1234 = 12.34 s." });
      return;
    }
    const ok = await confirmar(
      corrigiendo ? `Corregir intento ${numero}` : `Guardar intento ${numero}`,
      `${competidor.participante_nombre}\n${textoTiempo}`,
    );
    if (!ok) return;

    const datos = { penalizacion, tiempo_cs: penalizacion === "dnf" ? null : centesimas };
    setEnviando(true);
    setAviso(null);
    try {
      if (corrigiendo) {
        await api.editar("intentos", corrigiendo.id, datos);
      } else {
        await api.crear("intentos", { ...datos, inscripcion: inscripcionId, numero, registrado_por: juez });
      }
      setAviso({ tipo: "ok", texto: `Intento ${numero} guardado: ${textoTiempo}.` });
      limpiarEntrada();
      await Promise.all([cargarIntentos(), cargarTabla()]);
    } catch (e) {
      setAviso({ tipo: "error", texto: e.detalle });
    } finally {
      setEnviando(false);
    }
  }

  async function borrar(intento) {
    const ok = await confirmar("Borrar intento", `Intento ${intento.numero}: ${intento.tiempo_texto}`);
    if (!ok) return;
    try {
      await api.borrar("intentos", intento.id);
      setAviso({ tipo: "ok", texto: `Intento ${intento.numero} borrado.` });
      limpiarEntrada();
      await Promise.all([cargarIntentos(), cargarTabla()]);
    } catch (e) {
      setAviso({ tipo: "error", texto: e.detalle });
    }
  }

  function corregir(intento) {
    setCorrigiendo(intento);
    setDigitos(intento.tiempo_cs ? String(intento.tiempo_cs) : "");
    setPenalizacion(intento.penalizacion);
  }

  return (
    <View style={{ gap: 12 }}>
      <Aviso aviso={aviso} />

      <Text style={estilos.etiqueta}>Torneo de cubo</Text>
      {torneos && torneos.length === 0 && <Text style={estilos.texto}>No hay torneos de cubo en curso.</Text>}
      <View style={estilos.filaEnvuelta}>
        {(torneos || []).map((t) => (
          <Opcion
            key={t.id}
            texto={t.nombre}
            elegida={t.id === torneoId}
            alPresionar={() => {
              setTorneoId(t.id);
              elegirCompetidor(null);
            }}
          />
        ))}
      </View>

      {tabla && (
        <>
          <Text style={estilos.etiqueta}>
            Competidor · ronda {tabla.ronda} ({cantidad} intentos)
          </Text>
          <View style={estilos.filaEnvuelta}>
            {tabla.filas.map((fila) => (
              <Opcion
                key={fila.inscripcion}
                texto={`${fila.participante_nombre} (${fila.intentos.length}/${cantidad})`}
                elegida={fila.inscripcion === inscripcionId}
                alPresionar={() => elegirCompetidor(fila.inscripcion)}
              />
            ))}
          </View>
        </>
      )}

      {competidor && (
        <Tarjeta>
          <Text style={{ fontSize: 20, fontWeight: "800" }}>{competidor.participante_nombre}</Text>

          {intentos.map((intento) => (
            <View key={intento.id} style={[estilos.fila, { justifyContent: "space-between" }]}>
              <Text style={{ fontSize: 18, width: 34, fontWeight: "700" }}>#{intento.numero}</Text>
              <Text style={{ fontSize: 20, fontWeight: "800", flex: 1 }}>{intento.tiempo_texto}</Text>
              <Boton texto="Corregir" chico alPresionar={() => corregir(intento)} />
              <Boton texto="Borrar" chico alPresionar={() => borrar(intento)} />
            </View>
          ))}

          {numero ? (
            <>
              <Text style={[estilos.subtitulo, { marginTop: 12 }]}>
                {corrigiendo ? `Corrigiendo el intento ${numero}` : `Intento ${numero}`}
              </Text>
              <Text
                style={{ fontSize: 56, fontWeight: "900", textAlign: "center", color: penalizacion === "dnf" ? colores.peligro : colores.texto }}
              >
                {textoTiempo}
              </Text>
              <TextInput
                style={[estilos.entrada, { textAlign: "center", fontSize: 24 }]}
                keyboardType="number-pad"
                placeholder="1234 = 12.34 s"
                value={digitos}
                editable={penalizacion !== "dnf"}
                onChangeText={(texto) => setDigitos(texto.replace(/\D/g, "").slice(0, 6))}
              />
              <View style={estilos.filaEnvuelta}>
                {PENALIZACIONES.map(([valor, texto]) => (
                  <Opcion key={valor} texto={texto} elegida={penalizacion === valor} alPresionar={() => setPenalizacion(valor)} />
                ))}
              </View>
              <Boton
                texto={enviando ? "Guardando…" : corrigiendo ? "Guardar corrección" : `Guardar intento ${numero}`}
                tipo="primario"
                deshabilitado={enviando}
                alPresionar={guardar}
              />
              {corrigiendo && <Boton texto="Cancelar corrección" alPresionar={limpiarEntrada} />}
            </>
          ) : (
            <Text style={estilos.texto}>Completó sus {cantidad} intentos de esta ronda ✔</Text>
          )}
        </Tarjeta>
      )}
    </View>
  );
}
