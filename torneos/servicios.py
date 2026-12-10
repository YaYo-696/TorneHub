"""Operaciones de negocio que usan las acciones de la API (views.py).

Aquí van los pasos que tocan varios modelos a la vez: check-in, iniciar un
torneo, armar rondas de eliminación, pasar de ronda, rankings por marca,
tabla de puntos y la decisión de duelos por marcas.
"""

from django.db import transaction
from django.db.models import Q
from django.utils import timezone

from . import marcas
from .models import Inscripcion, Intento, Partida, ResultadoPartida, Torneo

SISTEMA = "Sistema"
SISTEMA_MARCAS = "Sistema (marcas)"


class ErrorNegocio(Exception):
    """Error de una acción: la vista lo responde como 400 {"detail": ...}."""


# --- Check-in ----------------------------------------------------------------

def hacer_check_in(inscripcion):
    """Marca el check-in de una inscripción y la confirma si hace falta.

    Devuelve (ok, detalle). Respeta el cupo del torneo. La usan la acción
    ``check_in`` (un torneo) y ``registrar_ingreso`` (toda la jornada).
    """
    with transaction.atomic():
        # Bloquea el torneo para que dos porteros no superen el cupo a la vez.
        torneo = Torneo.objects.select_for_update().get(pk=inscripcion.torneo_id)
        inscripcion.refresh_from_db()
        if inscripcion.estado == Inscripcion.Estado.CANCELADA:
            return False, "La inscripción está cancelada."
        if inscripcion.check_in:
            return False, "Ya tenía check-in."
        if inscripcion.estado == Inscripcion.Estado.CONFIRMADA:
            inscripcion.check_in = True
            inscripcion.save(update_fields=["check_in"])
            return True, "Confirmada"
        # Está pendiente: hay que confirmarla.
        if torneo.estado != Torneo.Estado.INSCRIPCIONES:
            return False, f"El torneo está {torneo.get_estado_display().lower()}: ya no confirma inscripciones."
        confirmadas = torneo.inscripciones.filter(estado=Inscripcion.Estado.CONFIRMADA).count()
        if confirmadas >= torneo.cupo_maximo:
            return False, f"Cupo lleno ({torneo.cupo_maximo} confirmados)."
        inscripcion.estado = Inscripcion.Estado.CONFIRMADA
        inscripcion.check_in = True
        inscripcion.save(update_fields=["estado", "check_in"])
        return True, "Confirmada"


# --- Eliminación directa -------------------------------------------------------

def ordenar_por_semilla(inscripciones):
    """Orden del cuadro: por semilla y, sin semilla, por id (al final)."""
    return sorted(inscripciones, key=lambda i: (i.semilla is None, i.semilla or 0, i.id))


def crear_bye(torneo, ronda, inscripcion):
    """Pase libre: partida ya finalizada con resultado a favor de jugador_a."""
    ahora = timezone.now()
    partida = Partida.objects.create(
        torneo=torneo,
        ronda=ronda,
        jugador_a=inscripcion,
        jugador_b=None,
        estado=Partida.Estado.FINALIZADA,
        hora_inicio=ahora,
        hora_fin=ahora,
    )
    ResultadoPartida.objects.create(
        partida=partida,
        ganador=inscripcion,
        registrado_por=SISTEMA,
        observaciones="Pase libre",
    )
    return partida


def generar_ronda_eliminacion(torneo, ronda, jugadores):
    """Arma una ronda: el primero contra el último, el segundo contra el penúltimo...

    ``jugadores`` ya viene en el orden del cuadro (mejor primero). Si son
    impares, el pase libre es para el mejor (el primero de la lista).
    """
    lista = list(jugadores)
    partidas = []
    if len(lista) % 2 == 1:
        partidas.append(crear_bye(torneo, ronda, lista.pop(0)))
    while lista:
        mejor = lista.pop(0)
        peor = lista.pop()
        partidas.append(
            Partida.objects.create(torneo=torneo, ronda=ronda, jugador_a=mejor, jugador_b=peor)
        )
    return partidas


# --- Iniciar y pasar de ronda ------------------------------------------------------

def iniciar_torneo(torneo):
    if torneo.estado != Torneo.Estado.INSCRIPCIONES:
        raise ErrorNegocio("Solo se puede iniciar un torneo con las inscripciones abiertas.")
    confirmadas = list(torneo.inscripciones.filter(estado=Inscripcion.Estado.CONFIRMADA))
    if len(confirmadas) < 2:
        raise ErrorNegocio("Se necesitan al menos 2 inscritos confirmados para iniciar.")
    with transaction.atomic():
        torneo.estado = Torneo.Estado.EN_CURSO
        torneo.ronda_actual = 1
        torneo.save(update_fields=["estado", "ronda_actual"])
        if torneo.formato == Torneo.Formato.ELIMINACION:
            generar_ronda_eliminacion(torneo, 1, ordenar_por_semilla(confirmadas))
    return torneo


def siguiente_ronda(torneo):
    """Cierra la ronda actual y arma la siguiente (o termina el torneo)."""
    if torneo.estado != Torneo.Estado.EN_CURSO:
        raise ErrorNegocio("El torneo no está en curso.")
    if torneo.formato == Torneo.Formato.ELIMINACION:
        return siguiente_ronda_eliminacion(torneo)
    if torneo.formato == Torneo.Formato.MARCA:
        return siguiente_ronda_marca(torneo)
    # Por puntos: solo avanza la ronda; los pareos los crea el organizador.
    exigir_ronda_terminada(torneo)
    torneo.ronda_actual += 1
    torneo.save(update_fields=["ronda_actual"])
    return torneo


def exigir_ronda_terminada(torneo):
    pendientes = torneo.partidas.filter(ronda=torneo.ronda_actual).exclude(estado=Partida.Estado.FINALIZADA)
    if pendientes.exists():
        raise ErrorNegocio(
            f"Quedan {pendientes.count()} partidas sin finalizar en la ronda {torneo.ronda_actual}."
        )


def siguiente_ronda_eliminacion(torneo):
    exigir_ronda_terminada(torneo)
    partidas = list(
        torneo.partidas.filter(ronda=torneo.ronda_actual)
        .select_related("resultado__ganador")
        .order_by("id")
    )
    if not partidas:
        raise ErrorNegocio("La ronda actual no tiene partidas.")
    ganadores = []
    for partida in partidas:
        resultado = getattr(partida, "resultado", None)
        if resultado is None or resultado.ganador is None:
            raise ErrorNegocio(f"La partida {partida.id} no tiene ganador: en eliminación no hay empates.")
        ganadores.append(resultado.ganador)
    with transaction.atomic():
        nueva_ronda = torneo.ronda_actual + 1
        for ganador in ganadores:
            ganador.ronda_alcanzada = nueva_ronda
            ganador.save(update_fields=["ronda_alcanzada"])
        if len(ganadores) == 1:
            torneo.estado = Torneo.Estado.FINALIZADO
            torneo.save(update_fields=["estado"])
            return torneo
        torneo.ronda_actual = nueva_ronda
        torneo.save(update_fields=["ronda_actual"])
        # Los ganadores ya vienen en el orden del cuadro: mejor contra peor.
        generar_ronda_eliminacion(torneo, nueva_ronda, ganadores)
    return torneo


def siguiente_ronda_marca(torneo):
    regla = marcas.Regla.de_torneo(torneo)
    filas = ranking_marca(torneo, torneo.ronda_actual)
    incompletos = [f["participante_nombre"] for f in filas if not f["completo"]]
    if incompletos:
        raise ErrorNegocio(
            f"Faltan intentos de: {', '.join(incompletos)} ({regla.intentos} por competidor)."
        )
    with transaction.atomic():
        if len(filas) <= (torneo.clasifican_por_ronda or 0):
            # Corrieron los que clasificaban o menos: esta era la final.
            torneo.estado = Torneo.Estado.FINALIZADO
            torneo.save(update_fields=["estado"])
            return torneo
        nueva_ronda = torneo.ronda_actual + 1
        for fila in filas[: torneo.clasifican_por_ronda]:
            Inscripcion.objects.filter(pk=fila["inscripcion"]).update(ronda_alcanzada=nueva_ronda)
        torneo.ronda_actual = nueva_ronda
        torneo.save(update_fields=["ronda_actual"])
    return torneo


def finalizar_por_puntos(torneo):
    if torneo.formato != Torneo.Formato.PUNTOS:
        raise ErrorNegocio("Solo los torneos por puntos se cierran con 'finalizar'. Usa 'siguiente_ronda'.")
    if torneo.estado != Torneo.Estado.EN_CURSO:
        raise ErrorNegocio("El torneo no está en curso.")
    exigir_ronda_terminada(torneo)
    torneo.estado = Torneo.Estado.FINALIZADO
    torneo.save(update_fields=["estado"])
    return torneo


# --- Tablas y rankings --------------------------------------------------------

def nombre_de(inscripcion):
    return inscripcion.participante.nombre_completo if inscripcion else None


def ranking_marca(torneo, ronda):
    """Ranking de una ronda de un torneo por marca (intentos sin partida)."""
    regla = marcas.Regla.de_torneo(torneo)
    inscripciones = (
        torneo.inscripciones.filter(estado=Inscripcion.Estado.CONFIRMADA, ronda_alcanzada__gte=ronda)
        .select_related("participante")
    )
    intentos = Intento.objects.filter(
        inscripcion__torneo=torneo, ronda=ronda, partida__isnull=True
    ).order_by("numero")
    por_inscripcion = {}
    for intento in intentos:
        por_inscripcion.setdefault(intento.inscripcion_id, []).append(intento)
    filas = []
    for insc in inscripciones:
        propios = por_inscripcion.get(insc.id, [])
        datos = marcas.resumen(propios, regla)
        filas.append(
            {
                "inscripcion": insc.id,
                "participante": insc.participante_id,
                "participante_nombre": insc.participante.nombre_completo,
                "alias": insc.participante.alias,
                "intentos": [
                    {
                        "id": i.id,
                        "numero": i.numero,
                        "valor": i.valor,
                        "penalizado": i.penalizado,
                        "nulo": i.nulo,
                        "texto": marcas.texto_intento(i, regla),
                    }
                    for i in propios
                ],
                "completo": datos["completo"],
                "marca_valor": datos["marca"],
                "mejor_valor": datos["mejor"],
                "mejor": marcas.formatear(datos["mejor"], regla.decimales) if datos["mejor"] is not None else "-",
                "resultado": texto_resultado(datos, regla),
                "sigue_en_carrera": insc.ronda_alcanzada > ronda or torneo.ronda_actual == ronda,
                "_clave": marcas.clave_ranking(datos, regla),
            }
        )
    filas.sort(key=lambda f: f["_clave"])
    for posicion, fila in enumerate(filas, start=1):
        fila["posicion"] = posicion
        del fila["_clave"]
    return filas


def texto_resultado(datos, regla):
    if not datos["completo"]:
        return "Incompleto"
    return marcas.formatear(datos["marca"], regla.decimales)


def descripcion_marca(torneo):
    """La regla del torneo para el JSON (o None si la disciplina no es por marcas)."""
    if not torneo.disciplina.es_por_marcas:
        return None
    regla = marcas.Regla.de_torneo(torneo)
    return {
        "intentos": regla.intentos,
        "descartar_mejores": regla.descartar_mejores,
        "descartar_peores": regla.descartar_peores,
        "gana_menor": regla.gana_menor,
        "unidad": torneo.disciplina.unidad,
        "decimales": regla.decimales,
        "penalizacion": regla.penalizacion,
        "penalizacion_texto": marcas.formatear(regla.penalizacion, regla.decimales) if regla.penalizacion else "",
        "descripcion": marcas.describir_regla(regla),
    }


def tabla_puntos(torneo):
    """PJ, G, E, P y Pts por jugador (victoria 1, empate 0,5, pase libre 1)."""
    filas = {}
    inscripciones = torneo.inscripciones.filter(estado=Inscripcion.Estado.CONFIRMADA).select_related("participante")
    for insc in inscripciones:
        filas[insc.id] = {
            "inscripcion": insc.id,
            "participante": insc.participante_id,
            "participante_nombre": insc.participante.nombre_completo,
            "alias": insc.participante.alias,
            "pj": 0,
            "g": 0,
            "e": 0,
            "p": 0,
            "pts": 0.0,
        }
    resultados = ResultadoPartida.objects.filter(partida__torneo=torneo).select_related("partida")
    for res in resultados:
        partida = res.partida
        jugadores = [partida.jugador_a_id, partida.jugador_b_id]
        for jugador in jugadores:
            if jugador is None or jugador not in filas:
                continue
            fila = filas[jugador]
            fila["pj"] += 1
            if res.ganador_id is None:
                fila["e"] += 1
                fila["pts"] += 0.5
            elif res.ganador_id == jugador:
                fila["g"] += 1
                fila["pts"] += 1
            else:
                fila["p"] += 1
    ordenadas = sorted(filas.values(), key=lambda f: (-f["pts"], -f["g"], f["participante_nombre"]))
    for posicion, fila in enumerate(ordenadas, start=1):
        fila["posicion"] = posicion
    return ordenadas


def campeon(torneo):
    """El campeón de un torneo finalizado, o None mientras no termina."""
    if torneo.estado != Torneo.Estado.FINALIZADO:
        return None
    if torneo.formato == Torneo.Formato.PUNTOS:
        tabla = tabla_puntos(torneo)
        if not tabla:
            return None
        return {"inscripcion": tabla[0]["inscripcion"], "participante_nombre": tabla[0]["participante_nombre"]}
    if torneo.formato == Torneo.Formato.MARCA:
        filas = ranking_marca(torneo, torneo.ronda_actual)
        if not filas:
            return None
        return {"inscripcion": filas[0]["inscripcion"], "participante_nombre": filas[0]["participante_nombre"]}
    # Eliminación: el ganador de la última partida de la última ronda.
    ultima = (
        torneo.partidas.filter(ronda=torneo.ronda_actual, resultado__isnull=False)
        .select_related("resultado__ganador__participante")
        .order_by("-id")
        .first()
    )
    if ultima is None or ultima.resultado.ganador is None:
        return None
    ganador = ultima.resultado.ganador
    return {"inscripcion": ganador.id, "participante_nombre": ganador.participante.nombre_completo}


# --- Duelos por marcas ------------------------------------------------------------

def marcas_de_partida(partida):
    """Intentos y marca de cada jugador en un duelo por marcas (o None)."""
    torneo = partida.torneo
    if not torneo.disciplina.es_por_marcas:
        return None
    regla = marcas.Regla.de_torneo(torneo)
    datos = {"regla": descripcion_marca(torneo)}
    for lado, insc_id in (("a", partida.jugador_a_id), ("b", partida.jugador_b_id)):
        if insc_id is None:
            continue
        propios = list(partida.intentos.filter(inscripcion_id=insc_id).order_by("numero"))
        res = marcas.resumen(propios, regla)
        datos[lado] = {
            "intentos": [
                {"id": i.id, "numero": i.numero, "valor": i.valor, "penalizado": i.penalizado,
                 "nulo": i.nulo, "texto": marcas.texto_intento(i, regla)}
                for i in propios
            ],
            "completo": res["completo"],
            "resultado": texto_resultado(res, regla),
        }
    return datos


def decidir_por_marcas(partida):
    """Pone (o quita) el resultado de un duelo por marcas según sus intentos.

    Se llama cada vez que se crea, corrige o borra un intento de la partida.
    Si empatan en todo, no hace nada: el juez registra el desempate a mano.
    """
    torneo = partida.torneo
    regla = marcas.Regla.de_torneo(torneo)
    intentos_a = list(partida.intentos.filter(inscripcion_id=partida.jugador_a_id))
    intentos_b = list(partida.intentos.filter(inscripcion_id=partida.jugador_b_id))
    decision = marcas.decidir_duelo(intentos_a, intentos_b, regla)
    resultado = ResultadoPartida.objects.filter(partida=partida).first()

    if decision in ("a", "b"):
        ganador = partida.jugador_a if decision == "a" else partida.jugador_b
        if resultado is None:
            ResultadoPartida.objects.create(
                partida=partida, ganador=ganador, registrado_por=SISTEMA_MARCAS,
                observaciones="Decidido por marcas",
            )
        else:
            resultado.ganador = ganador
            resultado.registrado_por = SISTEMA_MARCAS
            resultado.observaciones = "Decidido por marcas"
            resultado.save(update_fields=["ganador", "registrado_por", "observaciones"])
        partida.estado = Partida.Estado.FINALIZADA
        if partida.hora_fin is None:
            partida.hora_fin = timezone.now()
        partida.save(update_fields=["estado", "hora_fin"])
        return

    # Empate total: se borra solo un resultado automático (el del juez se respeta).
    # Incompleto: se borra cualquier resultado y la partida vuelve a jugarse.
    borrar = resultado is not None and (decision is None or resultado.registrado_por == SISTEMA_MARCAS)
    if borrar:
        resultado.delete()
        partida.estado = Partida.Estado.EN_JUEGO
        partida.hora_fin = None
        partida.save(update_fields=["estado", "hora_fin"])


def partidas_activas_de(participante_id):
    """Partidas llamadas o en juego de una persona, en cualquier torneo."""
    return Partida.objects.filter(
        estado__in=[Partida.Estado.LLAMADA, Partida.Estado.EN_JUEGO]
    ).filter(Q(jugador_a__participante_id=participante_id) | Q(jugador_b__participante_id=participante_id))
