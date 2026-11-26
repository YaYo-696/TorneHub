"""
Cálculo de marcas de speedcubing (formato WCA). Funciones puras: no tocan la
base de datos, así que se pueden probar solas (ver tests/test_marcas.py).

Convenciones:
- Los tiempos van en centésimas de segundo (int): 1234 = 12.34 s.
- Un DNF se representa con None.
"""

PENALIZACION_MAS_DOS = "mas_dos"
PENALIZACION_DNF = "dnf"

INTENTOS_POR_FORMATO = {"ao5": 5, "mo3": 3}


def tiempo_efectivo(tiempo_cs, penalizacion):
    """Tiempo que cuenta para el ranking: +2 suma 200 cs; DNF devuelve None."""
    if penalizacion == PENALIZACION_DNF or tiempo_cs is None:
        return None
    if penalizacion == PENALIZACION_MAS_DOS:
        return tiempo_cs + 200
    return tiempo_cs


def _como_numero(tiempo):
    """Para ordenar: un DNF (None) vale infinito."""
    return float("inf") if tiempo is None else tiempo


def mejor_single(tiempos):
    """Mejor tiempo válido de la lista, o None si todos son DNF (o no hay)."""
    validos = [t for t in tiempos if t is not None]
    return min(validos) if validos else None


def calcular_promedio(tiempos, formato):
    """
    Promedio oficial de una ronda.

    - ao5: con 5 tiempos, se descartan el mejor y el peor y se promedian los
      3 del medio. Con 2 o más DNF el promedio es DNF.
    - mo3: media de los 3 tiempos. Cualquier DNF da DNF.

    Recibe tiempos efectivos (ya con +2 aplicado; None = DNF).
    Devuelve centésimas redondeadas (int) o None si el promedio es DNF.
    Lanza ValueError si la cantidad de tiempos no calza con el formato.
    """
    esperados = INTENTOS_POR_FORMATO.get(formato)
    if esperados is None:
        raise ValueError(f"Formato de marca desconocido: {formato}")
    if len(tiempos) != esperados:
        raise ValueError(
            f"El formato {formato} necesita {esperados} tiempos y llegaron {len(tiempos)}."
        )

    cantidad_dnf = sum(1 for t in tiempos if t is None)

    if formato == "ao5":
        if cantidad_dnf >= 2:
            return None
        ordenados = sorted(tiempos, key=_como_numero)
        del_medio = ordenados[1:4]  # sin el mejor ni el peor (el peor puede ser el DNF)
    else:  # mo3
        if cantidad_dnf >= 1:
            return None
        del_medio = tiempos

    # La suma de 3 enteros dividida en 3 nunca queda justo en ,5: round() basta.
    return round(sum(del_medio) / 3)


def formatear_tiempo(centesimas):
    """1234 -> '12.34'; 6521 -> '1:05.21'; None -> 'DNF'."""
    if centesimas is None:
        return "DNF"
    minutos, resto = divmod(centesimas, 6000)
    segundos, cent = divmod(resto, 100)
    if minutos:
        return f"{minutos}:{segundos:02d}.{cent:02d}"
    return f"{segundos}.{cent:02d}"


def texto_intento(tiempo_cs, penalizacion):
    """Texto de un intento tal como se muestra en la planilla: '12.34', '14.34+', 'DNF'."""
    efectivo = tiempo_efectivo(tiempo_cs, penalizacion)
    texto = formatear_tiempo(efectivo)
    if penalizacion == PENALIZACION_MAS_DOS and efectivo is not None:
        texto += "+"
    return texto


def resumen_competidor(intentos, formato):
    """
    Resume los intentos de UN competidor en UNA ronda.

    intentos: lista de dicts con 'numero', 'tiempo_cs' y 'penalizacion'.
    Devuelve un dict con los textos de cada intento, el mejor single y el
    promedio (este último solo si ya hizo todos los intentos).
    """
    esperados = INTENTOS_POR_FORMATO[formato]
    ordenados = sorted(intentos, key=lambda i: i["numero"])
    efectivos = [tiempo_efectivo(i["tiempo_cs"], i["penalizacion"]) for i in ordenados]
    completo = len(ordenados) == esperados

    promedio = calcular_promedio(efectivos, formato) if completo else None
    mejor = mejor_single(efectivos)

    return {
        "intentos": [
            {
                "numero": i["numero"],
                "texto": texto_intento(i["tiempo_cs"], i["penalizacion"]),
            }
            for i in ordenados
        ],
        "completo": completo,
        "mejor_cs": mejor,
        "mejor": formatear_tiempo(mejor) if ordenados else "",
        "promedio_cs": promedio,
        # Si falta algún intento, el promedio todavía no existe: se muestra vacío
        "promedio": formatear_tiempo(promedio) if completo else "",
    }


def ordenar_ranking(filas):
    """
    Ordena las filas que devuelve resumen_competidor (con datos extra).

    1) Los que completaron la ronda con promedio, de menor a mayor.
    2) Los que completaron con promedio DNF.
    3) Los que todavía no completan.
    El desempate, en cada grupo, es el mejor single (un DNF vale infinito).
    Agrega 'posicion' (1, 2, 3...) a cada fila y devuelve la lista nueva.
    """
    def clave(fila):
        if fila["completo"] and fila["promedio_cs"] is not None:
            grupo = 0
        elif fila["completo"]:
            grupo = 1
        else:
            grupo = 2
        return (grupo, _como_numero(fila["promedio_cs"]), _como_numero(fila["mejor_cs"]))

    ordenadas = sorted(filas, key=clave)
    for posicion, fila in enumerate(ordenadas, start=1):
        fila["posicion"] = posicion
    return ordenadas
