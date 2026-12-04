import { useLocalSearchParams } from "expo-router";
import { useCallback, useEffect, useState } from "react";
import { ScrollView, Text, View } from "react-native";
import { api } from "../../../api";
import CargaMarca, { Intentos } from "../../../CargaMarca";
import { conUnidad } from "../../../formato";
import { Aviso, Boton, confirmar, estilos, Opcion, SinConexion, Tarjeta } from "../../../ui";

/**
 * Estación de marcas de un torneo por marca (ruta /estacion/<id del torneo>).
 *
 * El juez carga los intentos del competidor que tiene enfrente; cuando
 * completa los N intentos, la app pasa sola al siguiente que le faltan
 * (primero el que lleva menos). Tocar un intento ya cargado permite borrarlo.
 * Abajo se ve el ranking de la ronda en vivo.
 */
export default function Estacion() {
  const { id } = useLocalSearchParams();
  const [tabla, setTabla] = useState(null);
  const [elegido, setElegido] = useState(null); // id de inscripción elegida a mano
  const [aviso, setAviso] = useState(null);
  const [enviando, setEnviando] = useState(false);

  const cargar = useCallback(async () => {
    try {
      setTabla(await api.consultar(`/torneos/${id}/tabla/`));
    } catch (e) {
      if (e.tipo === "conexion") setTabla(null);
      setAviso({ tipo: "error", texto: e.detalle });
    }
  }, [id]);

  useEffect(() => {
    cargar();
  }, [cargar]);

  if (!tabla || !tabla.marca) {
    return (
      <ScrollView style={estilos.pantalla} contentContainerStyle={estilos.contenido}>
        <SinConexion />
        <Aviso aviso={aviso} />
        {!aviso && <Text style={estilos.suave}>Cargando…</Text>}
      </ScrollView>
    );
  }

  const marca = tabla.marca;
  // La cola: primero el que lleva menos intentos; a igualdad, el orden del ranking
  const cola = [...tabla.filas].sort((x, y) => x.intentos.length - y.intentos.length || x.posicion - y.posicion);
  const elegidoSigue = cola.find((f) => f.inscripcion === elegido && !f.completo);
  const actual = elegidoSigue || cola.find((f) => !f.completo);
  const usados = new Set((actual?.intentos || []).map((i) => i.numero));
  const numero = Array.from({ length: marca.intentos }, (_, i) => i + 1).find((n) => !usados.has(n));
  const enCurso = tabla.estado === "en_curso" && tabla.ronda === tabla.ronda_actual;

  async function guardar(datos) {
    setEnviando(true);
    setAviso(null);
    try {
      await api.crear("intentos", { ...datos, inscripcion: actual.inscripcion, numero });
      setAviso({ tipo: "ok", texto: `${actual.participante_nombre}: intento ${numero} guardado.` });
      if (numero === marca.intentos) setElegido(null); // completo: pasa al siguiente
      else setElegido(actual.inscripcion);
      await cargar();
      return true;
    } catch (e) {
      setAviso({ tipo: "error", texto: e.detalle });
      return false;
    } finally {
      setEnviando(false);
    }
  }

  async function borrar(intento, nombre) {
    const ok = await confirmar("Borrar intento", `${nombre}, intento ${intento.numero}: ${intento.texto}\nDespués vuelve a cargarlo.`);
    if (!ok) return;
    try {
      await api.borrar("intentos", intento.id);
      setAviso({ tipo: "ok", texto: `Intento ${intento.numero} borrado.` });
      await cargar();
    } catch (e) {
      setAviso({ tipo: "error", texto: e.detalle });
    }
  }

  return (
    <ScrollView style={estilos.pantalla} contentContainerStyle={estilos.contenido} keyboardShouldPersistTaps="handled">
      <SinConexion />
      <Text style={estilos.titulo}>{tabla.torneo_nombre}</Text>
      <Text style={estilos.suave}>
        Ronda {tabla.ronda} · {marca.descripcion}
      </Text>

      {!enCurso && <Text style={estilos.texto}>La ronda ya se cerró: los intentos no se pueden cambiar.</Text>}

      {enCurso && actual && (
        <Tarjeta>
          <Text style={estilos.suave}>Compite ahora</Text>
          <Text style={{ fontSize: 26, fontWeight: "900" }}>
            {actual.participante_nombre}
            {actual.alias ? <Text style={estilos.suave}> ({actual.alias})</Text> : null}
          </Text>
          <Intentos
            intentos={actual.intentos}
            cantidad={marca.intentos}
            unidad={marca.unidad}
            alTocar={(intento) => borrar(intento, actual.participante_nombre)}
          />
          <Aviso aviso={aviso} />
          {numero && (
            <CargaMarca
              key={`${actual.inscripcion}-${numero}`}
              marca={marca}
              numero={numero}
              enviando={enviando}
              alGuardar={guardar}
            />
          )}
        </Tarjeta>
      )}
      {enCurso && !actual && (
        <Tarjeta destacada>
          <Text style={{ fontSize: 20, fontWeight: "800" }}>Ronda completa ✔</Text>
          <Text style={estilos.texto}>Avisa a la organización para cerrar la ronda.</Text>
        </Tarjeta>
      )}

      {enCurso && (
        <>
          <Text style={estilos.etiqueta}>Cambiar de competidor</Text>
          <View style={estilos.filaEnvuelta}>
            {cola.map((f) => (
              <Opcion
                key={f.inscripcion}
                texto={`${f.participante_nombre.split(" ")[0]} ${f.intentos.length}/${marca.intentos}`}
                elegida={actual?.inscripcion === f.inscripcion}
                alPresionar={() => setElegido(f.inscripcion)}
              />
            ))}
          </View>
        </>
      )}

      <Text style={estilos.subtitulo}>Ranking de la ronda</Text>
      <Tarjeta>
        {tabla.filas.map((f) => (
          <View key={f.inscripcion} style={[estilos.fila, { justifyContent: "space-between" }]}>
            <Text style={[estilos.texto, { flex: 1 }]} numberOfLines={1}>
              {f.posicion}. {f.participante_nombre}
            </Text>
            <Text style={{ fontSize: 16, fontWeight: "700" }}>
              {conUnidad(f.resultado, marca.unidad) || `${f.intentos.length}/${marca.intentos}`}
            </Text>
          </View>
        ))}
      </Tarjeta>
      <Boton texto="Actualizar" chico alPresionar={cargar} />
    </ScrollView>
  );
}
