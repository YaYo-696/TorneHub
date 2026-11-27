import { useCallback, useEffect, useState } from "react";
import { ScrollView, Text, View } from "react-native";
import { api } from "../api";
import BuscarRut from "../BuscarRut";
import { Aviso, Boton, confirmar, estilos, SinConexion, Tarjeta } from "../ui";

/**
 * Pestaña Check-in: en la puerta, se busca el RUT y se confirma la asistencia
 * a cada torneo (POST /inscripciones/{id}/check_in/). La API respeta el cupo.
 */
export default function CheckIn() {
  const [participante, setParticipante] = useState(null);
  const [inscripciones, setInscripciones] = useState(null);
  const [aviso, setAviso] = useState(null);
  const [enviando, setEnviando] = useState(null); // id de la inscripción que se está confirmando

  const cargar = useCallback(async () => {
    if (!participante) return;
    try {
      const agenda = await api.consultar(`/participantes/${participante.id}/agenda/`);
      setInscripciones(agenda.inscripciones);
    } catch (e) {
      if (e.tipo === "conexion") setInscripciones(null);
      setAviso({ tipo: "error", texto: e.detalle });
    }
  }, [participante]);

  useEffect(() => {
    cargar();
  }, [cargar]);

  async function confirmarAsistencia(inscripcion) {
    const ok = await confirmar(
      "Confirmar asistencia",
      `${participante.nombre_completo}\n${inscripcion.torneo_nombre}`,
    );
    if (!ok) return;
    setEnviando(inscripcion.inscripcion);
    setAviso(null);
    try {
      await api.accion("inscripciones", inscripcion.inscripcion, "check_in");
      setAviso({ tipo: "ok", texto: `Asistencia confirmada en ${inscripcion.torneo_nombre}.` });
      await cargar();
    } catch (e) {
      setAviso({ tipo: "error", texto: e.detalle });
    } finally {
      setEnviando(null);
    }
  }

  function siguiente() {
    setParticipante(null);
    setInscripciones(null);
    setAviso(null);
  }

  return (
    <ScrollView style={estilos.pantalla} contentContainerStyle={estilos.contenido} keyboardShouldPersistTaps="handled">
      <SinConexion />

      {!participante && <BuscarRut titulo="Check-in de participantes" alEncontrar={setParticipante} />}

      {participante && (
        <>
          <Text style={estilos.titulo}>{participante.nombre_completo}</Text>
          <Text style={estilos.suave}>{participante.rut}</Text>
          <Aviso aviso={aviso} />

          {inscripciones && inscripciones.length === 0 && (
            <Text style={estilos.texto}>No tiene inscripciones. Pídele que se inscriba con la organización.</Text>
          )}

          {(inscripciones || []).map((i) => {
            const puedeConfirmar = !i.check_in && i.estado !== "cancelada";
            return (
              <Tarjeta key={i.inscripcion}>
                <Text style={{ fontSize: 18, fontWeight: "700" }}>{i.torneo_nombre}</Text>
                <Text style={estilos.suave}>
                  {i.disciplina_nombre} · {i.evento_nombre}
                </Text>
                <Text style={estilos.texto}>
                  Inscripción {i.estado}
                  {i.check_in ? " · asistencia confirmada ✔" : ""}
                </Text>
                {puedeConfirmar && (
                  <View style={{ marginTop: 6 }}>
                    <Boton
                      texto={enviando === i.inscripcion ? "Enviando…" : "Confirmar asistencia"}
                      tipo="ok"
                      deshabilitado={enviando !== null}
                      alPresionar={() => confirmarAsistencia(i)}
                    />
                  </View>
                )}
              </Tarjeta>
            );
          })}

          <Boton texto="Siguiente persona" tipo="primario" alPresionar={siguiente} />
        </>
      )}
    </ScrollView>
  );
}
