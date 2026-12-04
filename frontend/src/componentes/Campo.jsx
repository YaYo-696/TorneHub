/**
 * Un campo de formulario con su etiqueta y, debajo, el error que devolvió la API.
 *
 * campo = { nombre, etiqueta, tipo, requerido }
 * tipo: "texto" | "correo" | "clave" | "area" | "numero" | "marca" | "fecha" | "casilla" | "seleccion" | "multiple"
 * ayuda: texto bajo el campo (ya resuelto por el Formulario).
 */
export default function Campo({ campo, valor, alCambiar, error, ayuda, opciones = [] }) {
  const id = `campo-${campo.nombre}`;
  let control;

  switch (campo.tipo) {
    case "area":
      control = <textarea id={id} rows={3} value={valor} onChange={(e) => alCambiar(e.target.value)} />;
      break;
    case "numero":
      control = (
        <input id={id} type="number" min="0" value={valor} onChange={(e) => alCambiar(e.target.value)} />
      );
      break;
    case "marca":
      // Texto, para escribir con punto o coma decimal: "12.34" o "12,34"
      control = (
        <input id={id} type="text" inputMode="decimal" value={valor} onChange={(e) => alCambiar(e.target.value)} />
      );
      break;
    case "fecha":
      control = (
        <input id={id} type="datetime-local" value={valor} onChange={(e) => alCambiar(e.target.value)} />
      );
      break;
    case "clave":
      // PIN: solo dígitos, oculto mientras se escribe
      control = (
        <input
          id={id}
          type="password"
          inputMode="numeric"
          autoComplete="new-password"
          maxLength={6}
          value={valor}
          onChange={(e) => alCambiar(e.target.value.replace(/\D/g, ""))}
        />
      );
      break;
    case "correo":
      control = <input id={id} type="email" value={valor} onChange={(e) => alCambiar(e.target.value)} />;
      break;
    case "casilla":
      control = (
        <input id={id} type="checkbox" checked={valor} onChange={(e) => alCambiar(e.target.checked)} />
      );
      break;
    case "seleccion":
      control = (
        <select id={id} value={valor} onChange={(e) => alCambiar(e.target.value)}>
          <option value="">— Elegir —</option>
          {opciones.map((opcion) => (
            <option key={opcion.valor} value={opcion.valor}>
              {opcion.texto}
            </option>
          ))}
        </select>
      );
      break;
    case "multiple":
      control = (
        <div className="opciones-multiples" id={id}>
          {opciones.map((opcion) => (
            <label key={opcion.valor}>
              <input
                type="checkbox"
                checked={valor.includes(opcion.valor)}
                onChange={(e) =>
                  alCambiar(
                    e.target.checked
                      ? [...valor, opcion.valor]
                      : valor.filter((v) => v !== opcion.valor),
                  )
                }
              />{" "}
              {opcion.texto}
            </label>
          ))}
        </div>
      );
      break;
    default:
      control = <input id={id} type="text" value={valor} onChange={(e) => alCambiar(e.target.value)} />;
  }

  return (
    <div className={`campo campo-${campo.tipo} ${error ? "campo-con-error" : ""}`}>
      <label htmlFor={id}>
        {campo.etiqueta}
        {campo.requerido && <span className="obligatorio"> *</span>}
      </label>
      {control}
      {ayuda && <small className="ayuda">{ayuda}</small>}
      {error && <small className="error-campo">{error}</small>}
    </div>
  );
}
