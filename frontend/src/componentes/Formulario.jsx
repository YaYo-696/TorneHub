import { useEffect, useState } from "react";
import { api } from "../api.js";
import { aInputFecha, marcaATexto, textoAMarca } from "../formato.js";
import Campo from "./Campo.jsx";

/**
 * Formulario genérico para crear (POST) o editar (PATCH).
 *
 * campos: lista de definiciones (ver Campo.jsx). Una "fuente" carga las opciones
 *   desde la API: { recurso: "disciplinas", texto: (fila) => fila.nombre }.
 *   Opcionales en cada campo:
 *   - visible(valores, filas): si devuelve false el campo no se muestra.
 *     "filas" son los registros que trajeron las fuentes (filas.disciplina...).
 *   - opciones y ayuda también pueden ser funciones (valores, filas).
 *   - vacio: lo que se envía si el campo queda vacío u oculto (si no tiene,
 *     un campo oculto no se envía).
 *   - tipo "marca": un número con decimales que la API guarda como entero;
 *     decimales(registro) dice cuántos (1234 con 2 decimales = "12.34").
 * inicial: el registro a editar, o null para crear.
 * enviar(datos): hace la petición (devuelve una promesa).
 *
 * Al editar solo se envían los campos que cambiaron: eso es justamente PATCH.
 * Si la API responde 400, cada error queda al lado de su campo.
 */
export default function Formulario({ campos, inicial, enviar, alTerminar, alCancelar, textoBoton = "Guardar" }) {
  const [valores, setValores] = useState(() =>
    Object.fromEntries(campos.map((campo) => [campo.nombre, valorInicial(campo, inicial)])),
  );
  const [errores, setErrores] = useState({ general: "", campos: {} });
  const [enviando, setEnviando] = useState(false);
  const { opciones, filas } = useOpciones(campos);
  const esVisible = (campo) => !campo.visible || campo.visible(valores, filas);

  async function manejarEnvio(evento) {
    evento.preventDefault();

    const datos = {};
    const invalidos = {};
    for (const campo of campos) {
      let actual;
      if (esVisible(campo)) {
        actual = aDato(campo, valores[campo.nombre], valores);
      } else if ("vacio" in campo) {
        actual = campo.vacio;
      } else {
        continue; // oculto y sin valor vacío: no se envía
      }
      if (Number.isNaN(actual)) {
        invalidos[campo.nombre] = "No es un número válido.";
        continue;
      }
      if (inicial) {
        // Las marcas se comparan con el entero guardado (los decimales pueden haber cambiado)
        const antes =
          campo.tipo === "marca" ? inicial[campo.nombre] : aDato(campo, valorInicial(campo, inicial), inicial);
        if (JSON.stringify(actual) === JSON.stringify(antes)) continue; // no cambió
      }
      datos[campo.nombre] = actual;
    }
    if (Object.keys(invalidos).length) {
      setErrores({ general: "Revisa los campos marcados.", campos: invalidos });
      return;
    }
    if (inicial && Object.keys(datos).length === 0) {
      alCancelar(); // no hay nada que guardar
      return;
    }

    setEnviando(true);
    try {
      const resultado = await enviar(datos);
      alTerminar(resultado);
    } catch (error) {
      // Errores de campos que no están en el formulario: van arriba, con el general
      const nombres = new Set(campos.map((campo) => campo.nombre));
      const sueltos = Object.entries(error.campos || {})
        .filter(([nombre]) => !nombres.has(nombre))
        .map(([nombre, texto]) => `${nombre}: ${texto}`);
      setErrores({ general: [error.message, ...sueltos].join(" "), campos: error.campos || {} });
      setEnviando(false);
    }
  }

  return (
    <form className="formulario" onSubmit={manejarEnvio} noValidate>
      {errores.general && (
        <div className="aviso aviso-error" role="alert">
          {errores.general}
        </div>
      )}
      <div className="formulario-campos">
        {campos.filter(esVisible).map((campo) => (
          <Campo
            key={campo.nombre}
            campo={campo}
            ayuda={typeof campo.ayuda === "function" ? campo.ayuda(valores, filas) : campo.ayuda}
            valor={valores[campo.nombre]}
            alCambiar={(valor) => setValores((previos) => ({ ...previos, [campo.nombre]: valor }))}
            error={errores.campos[campo.nombre]}
            opciones={
              typeof campo.opciones === "function"
                ? campo.opciones(valores, filas)
                : campo.opciones || opciones[campo.nombre]
            }
          />
        ))}
      </div>
      <div className="formulario-botones">
        <button type="submit" className="primario" disabled={enviando}>
          {enviando ? "Guardando…" : textoBoton}
        </button>
        <button type="button" onClick={alCancelar} disabled={enviando}>
          Cancelar
        </button>
      </div>
    </form>
  );
}

// --- Conversión entre lo que muestra el formulario y lo que espera la API ---

function valorInicial(campo, inicial) {
  const valor = inicial ? inicial[campo.nombre] : undefined;
  switch (campo.tipo) {
    case "casilla":
      return valor ?? campo.defecto ?? false;
    case "multiple":
      return valor ?? [];
    case "fecha":
      return aInputFecha(valor);
    case "marca":
      if (valor === null || valor === undefined) return campo.defecto ?? "";
      return marcaATexto(valor, campo.decimales(inicial));
    default:
      if (valor === null || valor === undefined) return campo.defecto ?? "";
      return String(valor);
  }
}

/** registro: de donde se leen otros campos (los decimales de una marca). */
function aDato(campo, valor, registro) {
  const vacio = "vacio" in campo ? campo.vacio : null;
  switch (campo.tipo) {
    case "casilla":
    case "multiple":
      return valor;
    case "numero":
      return valor === "" ? vacio : Number(valor);
    case "marca": {
      const entero = textoAMarca(valor, campo.decimales(registro));
      return entero === null ? vacio : entero;
    }
    case "fecha":
      return valor === "" ? null : valor;
    case "seleccion":
      if (valor === "") return null;
      return campo.fuente ? Number(valor) : valor; // las fuentes son ids
    default:
      return valor;
  }
}

/** Carga desde la API las opciones (y los registros) de los campos que tienen "fuente". */
function useOpciones(campos) {
  const [opciones, setOpciones] = useState({});
  const [filas, setFilas] = useState({});

  useEffect(() => {
    let vigente = true;
    campos
      .filter((campo) => campo.fuente)
      .forEach((campo) => {
        api
          .listar(campo.fuente.recurso, campo.fuente.params)
          .then((lista) => {
            if (!vigente) return;
            const convertidas = lista.map((fila) => ({
              valor: campo.tipo === "multiple" ? fila.id : String(fila.id),
              texto: campo.fuente.texto(fila),
            }));
            setOpciones((previas) => ({ ...previas, [campo.nombre]: convertidas }));
            setFilas((previas) => ({ ...previas, [campo.nombre]: lista }));
          })
          .catch(() => {}); // sin conexión: el banner ya lo avisa
      });
    return () => {
      vigente = false;
    };
  }, [campos]);

  return { opciones, filas };
}
