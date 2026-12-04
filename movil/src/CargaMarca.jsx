import { useState } from "react";
import { Text, View } from "react-native";
import { conUnidad, digitosAMarca, marcaATexto } from "./formato";
import Teclado from "./Teclado";
import { Boton, colores, estilos, Opcion } from "./ui";

/**
 * Carga de UN intento con el teclado grande. La usan la estación (ranking por
 * marca) y la partida (duelo por marcas).
 *
 * marca: cómo se mide (decimales, unidad, penalización) — viene de la API.
 * numero: qué intento se carga (1..N).
 * alGuardar({ valor, nulo, penalizado }): hace la petición; devuelve una promesa.
 * El juez escribe solo dígitos y la coma la pone la disciplina: con 2 decimales, 1234 = 12.34.
 */
export default function CargaMarca({ marca, numero, alGuardar, enviando }) {
  const [digitos, setDigitos] = useState("");
  const [tipo, setTipo] = useState("normal"); // "normal" | "penalizado" | "nulo"

  const valor = digitosAMarca(digitos);
  const listo = tipo === "nulo" || valor !== null;
  const texto =
    tipo === "nulo"
      ? "Nulo"
      : `${marcaATexto(valor ?? 0, marca.decimales)}${tipo === "penalizado" ? ` +${marca.penalizacion_texto}` : ""}`;

  async function guardar() {
    const ok = await alGuardar({ valor: tipo === "nulo" ? null : valor, nulo: tipo === "nulo", penalizado: tipo === "penalizado" });
    if (ok) {
      setDigitos("");
      setTipo("normal");
    }
  }

  return (
    <View style={{ gap: 10 }}>
      <Text style={[estilos.etiqueta, { textAlign: "center" }]}>Intento {numero}</Text>
      <Text
        style={{
          fontSize: 54,
          fontWeight: "900",
          textAlign: "center",
          color: tipo === "nulo" ? colores.peligro : valor === null ? colores.borde : colores.texto,
        }}
      >
        {texto}
        {tipo !== "nulo" && marca.unidad ? <Text style={{ fontSize: 24 }}> {marca.unidad}</Text> : null}
      </Text>
      <View style={[estilos.filaEnvuelta, { justifyContent: "center" }]}>
        <Opcion texto="Normal" elegida={tipo === "normal"} alPresionar={() => setTipo("normal")} />
        {marca.penalizacion > 0 && (
          <Opcion
            texto={`+${conUnidad(marca.penalizacion_texto, marca.unidad)}`}
            elegida={tipo === "penalizado"}
            alPresionar={() => setTipo("penalizado")}
          />
        )}
        <Opcion texto="Nulo" elegida={tipo === "nulo"} alPresionar={() => setTipo("nulo")} />
      </View>
      <Teclado
        alDigito={(d) => digitos.length < 9 && setDigitos(digitos + d)}
        alBorrar={() => setDigitos(digitos.slice(0, -1))}
        deshabilitado={enviando || tipo === "nulo"}
      />
      <Boton
        texto={enviando ? "Guardando…" : `Guardar intento ${numero}`}
        tipo="primario"
        alPresionar={guardar}
        deshabilitado={enviando || !listo}
      />
    </View>
  );
}

/** Los intentos ya cargados, como fichas. Tocar una permite borrarla (para corregir). */
export function Intentos({ intentos, cantidad, unidad, alTocar }) {
  return (
    <View style={[estilos.filaEnvuelta, { justifyContent: "center" }]}>
      {Array.from({ length: cantidad }, (_, i) => {
        const intento = intentos.find((x) => x.numero === i + 1);
        return (
          <Opcion
            key={i}
            texto={intento ? conUnidad(intento.texto, unidad) : `${i + 1}: —`}
            elegida={Boolean(intento)}
            alPresionar={() => intento && alTocar(intento)}
          />
        );
      })}
    </View>
  );
}
