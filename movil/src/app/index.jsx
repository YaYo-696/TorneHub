import { Redirect } from "expo-router";
import { useState } from "react";
import { Pressable, ScrollView, Text, View } from "react-native";
import { api } from "../api";
import { formatearRut } from "../formato";
import { RUTA_POR_ROL, useSesion } from "../sesion";
import Servidor from "../Servidor";
import Teclado from "../Teclado";
import { Aviso, Boton, colores, estilos, SinConexion } from "../ui";

/**
 * Pantalla de entrada: el RUT con un teclado grande y, si la persona es juez
 * o portero, su PIN.
 *
 * POST /participantes/acceso/ con el RUT: si es jugador, entra; si es juez o
 * portero, la API responde 400 con el error en "pin" y la app muestra el
 * teclado del PIN. Con el PIN correcto, la API entrega el token y el rol, y
 * la app lleva a la persona a sus pantallas (RUTA_POR_ROL en sesion.jsx).
 */
export default function Entrada() {
  const { participante, entrar } = useSesion();
  const [rut, setRut] = useState(""); // solo dígitos y K
  const [pin, setPin] = useState("");
  const [paso, setPaso] = useState("rut"); // "rut" | "pin"
  const [aviso, setAviso] = useState(null);
  const [enviando, setEnviando] = useState(false);

  // Ya entró: a las pantallas de su rol
  if (participante) {
    return <Redirect href={RUTA_POR_ROL[participante.rol] || "/"} />;
  }

  async function enviar() {
    setEnviando(true);
    setAviso(null);
    try {
      const datos = paso === "pin" ? { rut, pin } : { rut };
      const respuesta = await api.acceso(datos);
      if (!RUTA_POR_ROL[respuesta.participante.rol]) {
        setAviso({ tipo: "error", texto: `El rol "${respuesta.participante.rol}" no tiene pantallas en la app.` });
        return;
      }
      entrar(respuesta.participante, respuesta.token);
    } catch (e) {
      if (e.tipo === "validacion" && e.campos.pin) {
        // Es juez o portero: falta el PIN o no es correcto
        if (paso === "pin") setAviso({ tipo: "error", texto: e.campos.pin });
        setPaso("pin");
        setPin("");
      } else if (e.tipo === "no_encontrado") {
        setAviso({ tipo: "error", texto: "RUT no registrado. Acércate a la organización." });
      } else {
        setAviso({ tipo: "error", texto: e.detalle });
      }
    } finally {
      setEnviando(false);
    }
  }

  const volverAlRut = () => {
    setPaso("rut");
    setPin("");
    setAviso(null);
  };

  return (
    <ScrollView
      style={estilos.pantalla}
      contentContainerStyle={[estilos.contenido, { paddingTop: 56 }]}
      keyboardShouldPersistTaps="handled"
    >
      <SinConexion />
      <Text style={{ fontSize: 34, fontWeight: "900", textAlign: "center" }}>TorneoHub</Text>
      <Text style={[estilos.suave, { textAlign: "center" }]}>INACAP Puerto Montt</Text>

      {paso === "rut" ? (
        <>
          <Text style={[estilos.subtitulo, { textAlign: "center" }]}>Escribe tu RUT</Text>
          <View style={pantallaNumero}>
            <Text style={[numeroGrande, !rut && { color: colores.borde }]}>{rut ? formatearRut(rut) : "12.345.678-5"}</Text>
          </View>
          <Aviso aviso={aviso} />
          <Teclado
            extra="K"
            alDigito={(d) => rut.length < 9 && setRut(rut + d)}
            alExtra={() => rut.length < 9 && setRut(rut + "K")}
            alBorrar={() => setRut(rut.slice(0, -1))}
            deshabilitado={enviando}
          />
          <Boton
            texto={enviando ? "Entrando…" : "Entrar"}
            tipo="primario"
            alPresionar={enviar}
            deshabilitado={enviando || rut.length < 8}
          />
        </>
      ) : (
        <>
          <Text style={[estilos.subtitulo, { textAlign: "center" }]}>Tu PIN de juez o portero</Text>
          <Text style={[estilos.suave, { textAlign: "center" }]}>RUT {formatearRut(rut)}</Text>
          <View style={[estilos.fila, { justifyContent: "center", marginVertical: 8 }]}>
            {Array.from({ length: Math.max(4, pin.length) }, (_, i) => (
              <View key={i} style={[punto, i < pin.length && puntoLleno]} />
            ))}
          </View>
          <Aviso aviso={aviso} />
          <Teclado
            alDigito={(d) => pin.length < 6 && setPin(pin + d)}
            alBorrar={() => setPin(pin.slice(0, -1))}
            deshabilitado={enviando}
          />
          <Boton
            texto={enviando ? "Entrando…" : "Entrar"}
            tipo="primario"
            alPresionar={enviar}
            deshabilitado={enviando || pin.length < 4}
          />
          <Pressable onPress={volverAlRut} accessibilityRole="button" hitSlop={10}>
            <Text style={[estilos.suave, { textAlign: "center", fontSize: 16 }]}>← Cambiar RUT</Text>
          </Pressable>
        </>
      )}

      <Servidor />
    </ScrollView>
  );
}

const pantallaNumero = {
  backgroundColor: "#fff",
  borderRadius: 12,
  borderWidth: 1,
  borderColor: colores.borde,
  paddingVertical: 14,
  alignItems: "center",
};
const numeroGrande = { fontSize: 32, fontWeight: "800", letterSpacing: 1, color: colores.texto };
const punto = { width: 18, height: 18, borderRadius: 9, borderWidth: 2, borderColor: colores.primario };
const puntoLleno = { backgroundColor: colores.primario };
