"""Cálculo de marcas: funciones puras, sin consultas a la base de datos.

Nada es fijo de ninguna disciplina. Una ``Regla`` junta:
- lo del torneo: cuántos intentos y cuántos mejores/peores se descartan;
- lo de la disciplina: si gana la menor, la penalización y los decimales.

Ejemplos con cubo: "Ao5" = 5 intentos sin el mejor ni el peor;
"Mo3" = 3 intentos sin descartes.

Los intentos que reciben estas funciones solo necesitan los atributos
``numero``, ``valor``, ``penalizado`` y ``nulo`` (sirve el modelo Intento).
"""

from dataclasses import dataclass


@dataclass
class Regla:
    intentos: int
    descartar_mejores: int = 0
    descartar_peores: int = 0
    gana_menor: bool = True
    penalizacion: int = 0
    decimales: int = 0

    @classmethod
    def de_torneo(cls, torneo):
        """Arma la regla con los datos del torneo y de su disciplina."""
        disciplina = torneo.disciplina
        return cls(
            intentos=torneo.intentos or 0,
            descartar_mejores=torneo.descartar_mejores,
            descartar_peores=torneo.descartar_peores,
            gana_menor=disciplina.gana_menor,
            penalizacion=disciplina.penalizacion,
            decimales=disciplina.decimales,
        )


def valor_efectivo(intento, regla):
    """Valor que cuenta: el valor más la penalización. Un nulo devuelve None."""
    if intento.nulo or intento.valor is None:
        return None
    if intento.penalizado:
        return intento.valor + regla.penalizacion
    return intento.valor


def clave_valor(valor, regla):
    """Clave para ordenar de mejor a peor. Un nulo (None) siempre va al final."""
    if valor is None:
        return (1, 0)
    return (0, valor if regla.gana_menor else -valor)


def promedio_redondeado(valores):
    """Promedio redondeado a la unidad (0.5 sube), solo con enteros."""
    total = sum(valores)
    cantidad = len(valores)
    return (2 * total + cantidad) // (2 * cantidad)


def calcular_marca(intentos, regla):
    """Marca de un competidor, o None si está incompleto o si su marca es nula.

    Se ordenan los intentos de mejor a peor, se descartan los mejores y peores
    indicados y se promedia el resto. Un nulo cuenta como el peor: si hay más
    nulos que peores descartados, la marca es nula.
    """
    if regla.intentos <= 0 or len(intentos) < regla.intentos:
        return None
    valores = [valor_efectivo(i, regla) for i in intentos]
    nulos = sum(1 for v in valores if v is None)
    if nulos > regla.descartar_peores:
        return None
    ordenados = sorted(valores, key=lambda v: clave_valor(v, regla))
    hasta = len(ordenados) - regla.descartar_peores
    resto = ordenados[regla.descartar_mejores:hasta]
    return promedio_redondeado(resto)


def mejor_intento(intentos, regla):
    """El mejor valor efectivo, o None si no hay ninguno válido."""
    valores = [valor_efectivo(i, regla) for i in intentos]
    validos = [v for v in valores if v is not None]
    if not validos:
        return None
    return sorted(validos, key=lambda v: clave_valor(v, regla))[0]


def resumen(intentos, regla):
    """Resumen de un competidor: completo, marca y mejor intento."""
    completo = regla.intentos > 0 and len(intentos) >= regla.intentos
    return {
        "completo": completo,
        "marca": calcular_marca(intentos, regla) if completo else None,
        "mejor": mejor_intento(intentos, regla),
    }


def clave_ranking(datos, regla):
    """Clave para ordenar un ranking.

    Primero los completos con marca, luego los completos con marca nula y al
    final los incompletos. El desempate es el mejor intento.
    """
    if datos["completo"] and datos["marca"] is not None:
        grupo = 0
    elif datos["completo"]:
        grupo = 1
    else:
        grupo = 2
    return (grupo, clave_valor(datos["marca"], regla), clave_valor(datos["mejor"], regla))


def decidir_duelo(intentos_a, intentos_b, regla):
    """Decide un duelo 1 vs 1 por marcas.

    Devuelve "a", "b", "empate" (decide el juez) o None si falta algún intento.
    """
    datos_a = resumen(intentos_a, regla)
    datos_b = resumen(intentos_b, regla)
    if not datos_a["completo"] or not datos_b["completo"]:
        return None
    clave_a = clave_ranking(datos_a, regla)
    clave_b = clave_ranking(datos_b, regla)
    if clave_a < clave_b:
        return "a"
    if clave_b < clave_a:
        return "b"
    return "empate"


def formatear(valor, decimales):
    """1234 con 2 decimales -> "12.34". None -> "Nulo"."""
    if valor is None:
        return "Nulo"
    if decimales == 0:
        return str(valor)
    base = 10 ** decimales
    return f"{valor // base}.{valor % base:0{decimales}d}"


def texto_intento(intento, regla):
    """Texto de un intento: "9.87", "14.34+" si está penalizado o "Nulo"."""
    valor = valor_efectivo(intento, regla)
    if valor is None:
        return "Nulo"
    texto = formatear(valor, regla.decimales)
    return texto + "+" if intento.penalizado else texto


def describir_regla(regla):
    """La regla en palabras, para mostrarla en el front y en la app."""
    n = regla.intentos
    mejores = regla.descartar_mejores
    peores = regla.descartar_peores
    cuentan = n - mejores - peores
    if mejores == 0 and peores == 0:
        calculo = f"{n} intentos sin descartes (promedio de los {n})"
    else:
        partes = []
        if mejores:
            partes.append("el mejor" if mejores == 1 else f"los {mejores} mejores")
        if peores:
            partes.append("el peor" if peores == 1 else f"los {peores} peores")
        calculo = f"{n} intentos sin {' ni '.join(partes)} (promedio de {cuentan})"
    criterio = "gana la marca menor" if regla.gana_menor else "gana la marca mayor"
    return f"{calculo}; {criterio}."
