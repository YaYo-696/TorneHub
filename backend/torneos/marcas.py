"""
Cálculo de marcas: funciones puras, sin base de datos (ver tests/test_marcas.py).

No hay nada fijo de ninguna disciplina. Cómo se calcula la marca de una ronda
o de una partida lo dice una Regla, que se arma con:
- del torneo: cuántos intentos se hacen y cuántos de los mejores y de los
  peores se descartan antes de promediar;
- de la disciplina: si gana la marca menor (tiempo) o la mayor (puntos,
  distancia), cuánto suma una penalización y cuántos decimales tiene.

Ejemplos:
- "Ao5" del cubo:  Regla(intentos=5, descartar_mejores=1, descartar_peores=1)
- "Mo3":           Regla(intentos=3)
- Mejor de 3 saltos (gana el mayor): Regla(intentos=3, descartar_peores=2, gana_menor=False)

Convenciones:
- Las marcas son enteros en la unidad más chica: con 2 decimales, 1234 = 12.34.
- Un intento nulo se representa con None y cuenta como el peor posible.
- Si hay más nulos que peores descartados, la marca de la ronda es nula.
"""
from dataclasses import dataclass

TEXTO_NULO = "Nulo"


@dataclass(frozen=True)
class Regla:
    intentos: int
    descartar_mejores: int = 0
    descartar_peores: int = 0
    gana_menor: bool = True
    penalizacion: int = 0
    decimales: int = 0


def valor_efectivo(valor, penalizado, nulo, regla):
    """Marca que cuenta: la penalización se suma; un nulo devuelve None."""
    if nulo or valor is None:
        return None
    return valor + regla.penalizacion if penalizado else valor


def clave(valor, regla):
    """Para ordenar de mejor a peor. Un nulo siempre queda al final."""
    if valor is None:
        return (1, 0)
    return (0, valor if regla.gana_menor else -valor)


def _redondear(suma, cantidad):
    """suma / cantidad redondeado a la unidad, con las mitades hacia arriba."""
    return (2 * suma + cantidad) // (2 * cantidad)


def calcular_resultado(valores, regla):
    """
    Marca de la ronda: se ordenan los intentos de mejor a peor, se descartan
    los primeros `descartar_mejores` y los últimos `descartar_peores`, y se
    promedia el resto. Devuelve un entero, o None si el resultado es nulo.
    Lanza ValueError si la cantidad de intentos no calza con la regla.
    """
    if len(valores) != regla.intentos:
        raise ValueError(f"Se esperaban {regla.intentos} intentos y llegaron {len(valores)}.")

    nulos = sum(1 for v in valores if v is None)
    if nulos > regla.descartar_peores:
        return None

    ordenados = sorted(valores, key=lambda v: clave(v, regla))
    cuentan = ordenados[regla.descartar_mejores : len(ordenados) - regla.descartar_peores]
    # Los nulos quedaron al final y se descartaron: aquí solo hay números
    return _redondear(sum(cuentan), len(cuentan))


def mejor_marca(valores, regla):
    """Mejor intento válido, o None si todos son nulos (o no hay)."""
    validos = [v for v in valores if v is not None]
    if not validos:
        return None
    return min(validos) if regla.gana_menor else max(validos)


def formatear(valor, regla):
    """1234 con 2 decimales -> "12.34"; 7 con 0 decimales -> "7"; None -> "Nulo"."""
    if valor is None:
        return TEXTO_NULO
    if regla.decimales == 0:
        return str(valor)
    escala = 10 ** regla.decimales
    return f"{valor // escala}.{valor % escala:0{regla.decimales}d}"


def texto_intento(valor, penalizado, nulo, regla):
    """Texto de un intento: "12.34", "14.34+" (con penalización) o "Nulo"."""
    efectivo = valor_efectivo(valor, penalizado, nulo, regla)
    texto = formatear(efectivo, regla)
    if penalizado and efectivo is not None:
        texto += "+"
    return texto


def resumen_competidor(intentos, regla):
    """
    Resume los intentos de UN competidor (en una ronda o en una partida).

    intentos: lista de dicts con 'numero', 'valor', 'penalizado' y 'nulo'.
    La marca ("resultado") solo existe cuando ya hizo todos los intentos.
    """
    ordenados = sorted(intentos, key=lambda i: i["numero"])
    efectivos = [valor_efectivo(i["valor"], i["penalizado"], i["nulo"], regla) for i in ordenados]
    completo = len(ordenados) == regla.intentos
    resultado = calcular_resultado(efectivos, regla) if completo else None
    mejor = mejor_marca(efectivos, regla)

    return {
        # Cada intento con su texto y sus datos (el id sirve para corregirlo)
        "intentos": [
            {
                "id": i.get("id"),
                "numero": i["numero"],
                "valor": i["valor"],
                "penalizado": i["penalizado"],
                "nulo": i["nulo"],
                "texto": texto_intento(i["valor"], i["penalizado"], i["nulo"], regla),
            }
            for i in ordenados
        ],
        "completo": completo,
        "mejor_valor": mejor,
        "mejor": formatear(mejor, regla) if ordenados else "",
        "resultado_valor": resultado,
        # Si falta algún intento, la marca todavía no existe: se muestra vacía
        "resultado": formatear(resultado, regla) if completo else "",
    }


def _clave_resumen(resumen, regla):
    if resumen["completo"] and resumen["resultado_valor"] is not None:
        grupo = 0
    elif resumen["completo"]:
        grupo = 1  # completó, pero su marca es nula
    else:
        grupo = 2  # todavía no completa
    return (grupo, clave(resumen["resultado_valor"], regla), clave(resumen["mejor_valor"], regla))


def ordenar_ranking(filas, regla):
    """
    Ordena resúmenes de competidores: primero los que tienen marca (de mejor a
    peor), después las marcas nulas y al final los que no completan. El
    desempate es el mejor intento. Agrega 'posicion' (1, 2, 3…).
    """
    ordenadas = sorted(filas, key=lambda fila: _clave_resumen(fila, regla))
    for posicion, fila in enumerate(ordenadas, start=1):
        fila["posicion"] = posicion
    return ordenadas


def _cantidad(n, singular, plural):
    return f"el {singular}" if n == 1 else f"los {n} {plural}"


def describir(regla):
    """
    La regla en palabras, para mostrarla en el torneo:
    - Regla(5, 1, 1) -> "Promedio de 3 de 5 intentos (sin el mejor y el peor). Gana la marca menor."
    - Regla(3)       -> "Promedio de 3 intentos. Gana la marca menor."
    - Regla(3, 0, 2, gana_menor=False) -> "Mejor de 3 intentos. Gana la marca mayor."
    """
    n = regla.intentos
    cuentan = n - regla.descartar_mejores - regla.descartar_peores
    if n == 1:
        texto = "1 intento"
    elif cuentan == 1 and regla.descartar_mejores == 0:
        texto = f"Mejor de {n} intentos"
    elif cuentan == n:
        texto = f"Promedio de {n} intentos"
    else:
        sin = []
        if regla.descartar_mejores:
            sin.append(_cantidad(regla.descartar_mejores, "mejor", "mejores"))
        if regla.descartar_peores:
            sin.append(_cantidad(regla.descartar_peores, "peor", "peores"))
        texto = f"Promedio de {cuentan} de {n} intentos (sin {' y '.join(sin)})"
    gana = "menor" if regla.gana_menor else "mayor"
    return f"{texto}. Gana la marca {gana}."


def comparar(resumen_a, resumen_b, regla):
    """
    Decide un duelo por marcas: "a", "b" o None (empate total).
    Los dos tienen que haber completado sus intentos.
    """
    if not (resumen_a["completo"] and resumen_b["completo"]):
        raise ValueError("Los dos competidores tienen que completar sus intentos.")
    clave_a = _clave_resumen(resumen_a, regla)
    clave_b = _clave_resumen(resumen_b, regla)
    if clave_a == clave_b:
        return None
    return "a" if clave_a < clave_b else "b"
