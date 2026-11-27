import { useState } from "react";
import { Text, TextInput, View } from "react-native";
import { api } from "./api";
import { Aviso, Boton, estilos } from "./ui";

/**
 * Busca a un participante por su RUT (GET /participantes/por_rut/?rut=).
 * Es la puerta de entrada de la app: acepta el RUT con o sin puntos.
 */
export default function BuscarRut({ titulo, alEncontrar }) {
  const [rut, setRut] = useState("");
  const [buscando, setBuscando] = useState(false);
  const [aviso, setAviso] = useState(null);

  async function buscar() {
    if (!rut.trim()) return;
    setBuscando(true);
    setAviso(null);
    try {
      const participante = await api.consultar("/participantes/por_rut/", { rut: rut.trim() });
      setRut("");
      alEncontrar(participante);
    } catch (e) {
      const texto =
        e.tipo === "no_encontrado" ? "No encontramos ese RUT. ¿Ya te inscribiste con la organización?" : e.detalle;
      setAviso({ tipo: "error", texto });
    } finally {
      setBuscando(false);
    }
  }

  return (
    <View style={{ gap: 12 }}>
      <Text style={estilos.titulo}>{titulo}</Text>
      <View>
        <Text style={estilos.etiqueta}>RUT</Text>
        <TextInput
          style={estilos.entrada}
          value={rut}
          onChangeText={setRut}
          placeholder="12.345.678-5"
          autoCapitalize="characters"
          autoCorrect={false}
          returnKeyType="search"
          onSubmitEditing={buscar}
        />
      </View>
      <Boton texto={buscando ? "Buscando…" : "Buscar"} tipo="primario" alPresionar={buscar} deshabilitado={buscando} />
      <Aviso aviso={aviso} />
    </View>
  );
}
