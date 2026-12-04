"""
Lógica de negocio de TorneoHub: lo que hacen las acciones de la API.

Aquí no hay HTTP ni JSON: son funciones que reciben modelos y los cambian.
Las usan los serializers (al guardar) y las vistas (en las @action).
Cuando una regla impide la operación, lanzan ErrorNegocio (la API responde 400).

Índice:
1. Ayudas generales (cupo, empate, marcas de una partida)
2. Ocupación de mesas y jugadores (nadie juega dos partidas a la vez)
3. Check-in
4. Armado de rondas: eliminación directa, pareos por puntos y byes
5. Tablas: puntos, ranking por marca y campeón
6. Partidas por marcas: la API decide el duelo
7. Despacho: llamar sola a la siguiente partida cuando se libera una mesa
8. Siguiente paso de cada torneo (para el panel del organizador)
"""
from django.db.models import F, Q
from django.utils import timezone

from .excepciones import ErrorNegocio
from .marcas import comparar, describir, formatear, ordenar_ranking, resumen_competidor
from .models import Espacio, Inscripcion, Intento, Partida, ResultadoPartida, Torneo

ESTADOS_ACTIVOS = [Partida.Estado.LLAMADA, Partida.Estado.EN_JUEGO]
TEXTO_DECIDIDO = "Decidido por marcas"
TEXTO_BYE = "Pase libre"


# ---------------------------------------------------------------------------
# 1. Ayudas generales
# ---------------------------------------------------------------------------

def confirmados_en(torneo, excluir_id=None):
    """Cantidad de inscripciones confirmadas de un torneo (opcionalmente sin una)."""
    consulta = torneo.inscripciones.filter(estado=Inscripcion.Estado.CONFIRMADA)
    if excluir_id is not None:
        consulta = consulta.exclude(pk=excluir_id)
    return consulta.count()


def admite_empate(torneo):
    """El empate solo vale si la disciplina lo permite y el torneo es por puntos."""
    return torneo.disciplina.permite_empate and torneo.formato == Torneo.Formato.POR_PUNTOS


def datos_marca(torneo):
    """
    Cómo se mide y se calcula la marca de un torneo (None si se decide por
    resultado). La usan el front y la app para mostrar y para cargar intentos.
    """
    regla = torneo.regla
    if regla is None:
        return None
    disciplina = torneo.disciplina
    return {
        "intentos": regla.intentos,
        "descartar_mejores": regla.descartar_mejores,
        "descartar_peores": regla.descartar_peores,
        "gana_menor": regla.gana_menor,
        "unidad": disciplina.unidad,
        "decimales": regla.decimales,
        "penalizacion": regla.penalizacion,
        "penalizacion_texto": formatear(regla.penalizacion, regla) if regla.penalizacion else "",
        "descripcion": describir(regla),
    }


def intento_a_dict(intento):
    """Lo que necesita marcas.py de un Intento (más su id, para corregirlo)."""
    return {
        "id": intento.pk,
        "numero": intento.numero,
        "valor": intento.valor,
        "penalizado": intento.penalizado,
        "nulo": intento.nulo,
    }


def resumen_en_partida(partida, inscripcion_id, regla):
    """Resumen de las marcas de un jugador dentro de una partida."""
    intentos = [
        intento_a_dict(i) for i in partida.intentos.all() if i.inscripcion_id == inscripcion_id
    ]
    return resumen_competidor(intentos, regla)


def jugadores_de(partida):
    """Las inscripciones que juegan la partida (una sola si es un bye)."""
    return [i for i in (partida.jugador_a, partida.jugador_b) if i is not None]


# ---------------------------------------------------------------------------
# 2. Ocupación: una mesa y una persona, una sola partida activa a la vez
# ---------------------------------------------------------------------------

def _activas(excluir_partida_id=None):
    otras = Partida.objects.filter(estado__in=ESTADOS_ACTIVOS)
    if excluir_partida_id is not None:
        otras = otras.exclude(pk=excluir_partida_id)
    return otras


def mesa_ocupada_por(espacio, excluir_partida_id=None):
    """La partida llamada o en juego que ocupa el espacio, o None."""
    return (
        _activas(excluir_partida_id)
        .filter(espacio=espacio)
        .select_related("torneo")
        .first()
    )


def partida_activa_de(participante_id, excluir_partida_id=None):
    """La partida llamada o en juego de esa persona, en CUALQUIER torneo, o None."""
    return (
        _activas(excluir_partida_id)
        .filter(
            Q(jugador_a__participante_id=participante_id)
            | Q(jugador_b__participante_id=participante_id)
        )
        .select_related("torneo", "espacio")
        .first()
    )


def describir_partida(partida):
    mesa = partida.espacio.nombre if partida.espacio else "sin mesa"
    return f"{partida.torneo.nombre}, ronda {partida.ronda} ({mesa})"


def reabrir_partida(partida):
    """
    Una partida finalizada vuelve a jugarse (se borró su resultado o le falta
    un intento). Antes se revisa que su mesa y sus jugadores sigan libres:
    mientras tanto pudieron haber empezado otra partida.
    """
    if partida.espacio_id is None:
        # Perdió su mesa (se borró el espacio): vuelve a la cola para que la llamen de nuevo
        partida.estado = Partida.Estado.PENDIENTE
        partida.hora_inicio = None
    else:
        ocupada = mesa_ocupada_por(partida.espacio, partida.pk)
        if ocupada is not None:
            raise ErrorNegocio(
                f"No se puede reabrir la partida: {partida.espacio.nombre} ya está ocupada "
                f"por otra ({describir_partida(ocupada)})."
            )
        for inscripcion in jugadores_de(partida):
            choque = partida_activa_de(inscripcion.participante_id, partida.pk)
            if choque is not None:
                raise ErrorNegocio(
                    f"No se puede reabrir la partida: {inscripcion.participante.nombre_completo} "
                    f"ya está jugando otra ({describir_partida(choque)})."
                )
        partida.estado = Partida.Estado.EN_JUEGO
    partida.hora_fin = None
    partida.save(update_fields=["estado", "hora_inicio", "hora_fin"])


# ---------------------------------------------------------------------------
# 3. Check-in
# ---------------------------------------------------------------------------

def hacer_check_in(inscripcion):
    """
    Marca la asistencia de una inscripción (check_in=True) y la deja confirmada,
    respetando el cupo del torneo. La usan check_in (un torneo) y
    registrar_ingreso (todos los torneos de la jornada).

    Devuelve None si se pudo, o el motivo (texto) si no. Si no se pudo, no guarda nada.
    """
    torneo = inscripcion.torneo
    persona = inscripcion.participante

    if inscripcion.estado == Inscripcion.Estado.CANCELADA:
        return "La inscripción está cancelada."
    if persona.rol != persona.Rol.JUGADOR:
        return f"{persona.nombre_completo} es {persona.get_rol_display().lower()}: solo juegan los jugadores."
    if not persona.activo:
        return f"{persona.nombre_completo} está inactivo."

    if inscripcion.estado != Inscripcion.Estado.CONFIRMADA:
        if torneo.estado != Torneo.Estado.INSCRIPCIONES_ABIERTAS:
            return "Solo se confirman inscripciones mientras el torneo tiene las inscripciones abiertas."
        if confirmados_en(torneo, excluir_id=inscripcion.pk) >= torneo.cupo_maximo:
            return f"El torneo ya completó su cupo de {torneo.cupo_maximo} inscritos confirmados."
        inscripcion.estado = Inscripcion.Estado.CONFIRMADA

    inscripcion.check_in = True
    inscripcion.save(update_fields=["estado", "check_in"])
    return None


# ---------------------------------------------------------------------------
# 4. Armado de rondas
# ---------------------------------------------------------------------------

def crear_bye(torneo, ronda, inscripcion):
    """
    Pase libre: una partida ya finalizada, sin rival, que gana jugador_a.
    Es la única partida que se crea saltándose las validaciones del serializer.
    """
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
        registrado_por="Sistema",
        observaciones=TEXTO_BYE,
    )
    return partida


def ordenar_por_semilla(inscripciones):
    """Semilla 1, 2, 3… y, sin semilla, por orden de inscripción (id)."""
    return sorted(inscripciones, key=lambda i: (i.semilla is None, i.semilla or 0, i.pk))


def crear_ronda_eliminacion(torneo, ronda, jugadores):
    """
    Crea las partidas de una ronda de eliminación directa.

    jugadores: lista de Inscripcion ordenada de mejor a peor (en la ronda 1,
    por semilla; después, en el orden del cuadro).
    - Si son impares, el mejor (el primero) recibe el bye.
    - El resto se empareja mejor contra peor: 2 vs último, 3 vs penúltimo...

    El bye se crea primero: así las partidas quedan en el orden del cuadro y en
    la ronda siguiente los ganadores (ordenados por id de partida) vuelven a
    cruzarse mejor contra peor.
    """
    restantes = list(jugadores)
    creadas = []
    if len(restantes) % 2 == 1:
        creadas.append(crear_bye(torneo, ronda, restantes.pop(0)))
    while restantes:
        mejor = restantes.pop(0)
        peor = restantes.pop()
        creadas.append(
            Partida.objects.create(torneo=torneo, ronda=ronda, jugador_a=mejor, jugador_b=peor)
        )
    return creadas


def pareos_por_puntos(torneo):
    """
    Arma los pareos de la ronda actual de un torneo por puntos, para los
    confirmados que todavía no tienen partida en esa ronda (así el organizador
    puede crear algunos a mano y dejar el resto a la API).

    - Ronda 1: por semilla, la mitad de arriba contra la de abajo (1 vs 5, 2 vs 6...).
    - Desde la ronda 2 (sistema suizo simple): se ordena por la tabla y cada
      uno juega con el más cercano en la tabla que no haya enfrentado antes
      (ver emparejar_sin_revancha). Si eso es imposible, se repite algún cruce.
    - Si son impares, el bye es para el peor ubicado que no haya tenido uno.

    Devuelve las partidas creadas (incluido el bye).
    """
    ronda = torneo.ronda_actual
    confirmados = list(
        torneo.inscripciones.filter(estado=Inscripcion.Estado.CONFIRMADA).select_related("participante")
    )
    ya_juegan = set()
    for jugador_a_id, jugador_b_id in torneo.partidas.filter(ronda=ronda).values_list(
        "jugador_a_id", "jugador_b_id"
    ):
        ya_juegan.update({jugador_a_id, jugador_b_id})
    libres = [i for i in confirmados if i.pk not in ya_juegan]
    if not libres:
        return []

    if ronda == 1:
        orden = ordenar_por_semilla(libres)
    else:
        tabla = {fila["inscripcion"]: fila for fila in tabla_por_puntos(torneo)}
        orden = sorted(
            libres,
            key=lambda i: (-tabla[i.pk]["pts"], -tabla[i.pk]["g"], i.participante.nombre_completo),
        )

    creadas = []
    if len(orden) % 2 == 1:
        con_bye = set(
            torneo.partidas.filter(jugador_b__isnull=True).values_list("jugador_a_id", flat=True)
        )
        elegido = next((i for i in reversed(orden) if i.pk not in con_bye), orden[-1])
        orden.remove(elegido)
        creadas.append(crear_bye(torneo, ronda, elegido))

    if ronda == 1:
        mitad = len(orden) // 2
        pares = list(zip(orden[:mitad], orden[mitad:]))
    else:
        jugados = {
            frozenset(par)
            for par in torneo.partidas.exclude(jugador_b=None).values_list("jugador_a_id", "jugador_b_id")
        }
        pares = emparejar_sin_revancha(orden, jugados)
        if pares is None:
            # No hay forma de evitar todas las revanchas: de a dos, en el orden de la tabla
            pares = [(orden[i], orden[i + 1]) for i in range(0, len(orden), 2)]

    for jugador_a, jugador_b in pares:
        creadas.append(
            Partida.objects.create(torneo=torneo, ronda=ronda, jugador_a=jugador_a, jugador_b=jugador_b)
        )
    return creadas


def emparejar_sin_revancha(orden, jugados, limite=None):
    """
    Busca pareos para la lista `orden` (de mejor a peor) sin repetir ningún
    cruce de `jugados`. Prueba primero al rival más cercano en la tabla y, si
    más abajo no queda salida, vuelve atrás y prueba el siguiente
    (búsqueda con retroceso). Devuelve la lista de pares o None si no hay
    forma. `limite` corta la búsqueda si se alarga demasiado.
    """
    if limite is None:
        limite = [20000]  # una lista para poder descontar dentro de la recursión
    if not orden:
        return []
    limite[0] -= 1
    if limite[0] < 0:
        return None
    primero, resto = orden[0], orden[1:]
    for indice, rival in enumerate(resto):
        if frozenset((primero.pk, rival.pk)) in jugados:
            continue
        demas = emparejar_sin_revancha(resto[:indice] + resto[indice + 1:], jugados, limite)
        if demas is not None:
            return [(primero, rival)] + demas
    return None


# ---------------------------------------------------------------------------
# 5. Tablas
# ---------------------------------------------------------------------------

def tabla_por_puntos(torneo):
    """Tabla de posiciones: victoria 1, empate 0,5, bye 1."""
    filas = {}

    def fila_de(inscripcion):
        if inscripcion.pk not in filas:
            filas[inscripcion.pk] = {
                "inscripcion": inscripcion.pk,
                "participante_nombre": inscripcion.participante.nombre_completo,
                "pj": 0, "g": 0, "e": 0, "p": 0, "pts": 0.0,
            }
        return filas[inscripcion.pk]

    # Todos los confirmados aparecen, aunque todavía no jueguen
    for inscripcion in torneo.inscripciones.filter(
        estado=Inscripcion.Estado.CONFIRMADA
    ).select_related("participante"):
        fila_de(inscripcion)

    partidas = torneo.partidas.filter(estado=Partida.Estado.FINALIZADA).select_related(
        "resultado", "jugador_a__participante", "jugador_b__participante"
    )
    for partida in partidas:
        resultado = getattr(partida, "resultado", None)
        if resultado is None:
            continue
        for inscripcion in jugadores_de(partida):
            fila = fila_de(inscripcion)
            fila["pj"] += 1
            if resultado.ganador_id is None:
                fila["e"] += 1
                fila["pts"] += 0.5
            elif resultado.ganador_id == inscripcion.pk:
                fila["g"] += 1
                fila["pts"] += 1
            else:
                fila["p"] += 1

    ordenadas = sorted(filas.values(), key=lambda f: (-f["pts"], -f["g"], f["participante_nombre"]))
    for posicion, fila in enumerate(ordenadas, start=1):
        fila["posicion"] = posicion
    return ordenadas


def ranking_marca(torneo, ronda):
    """Ranking de una ronda de un torneo por marca (lo usan tabla, tablero y la app del juez)."""
    regla = torneo.regla
    competidores = torneo.inscripciones.filter(
        estado=Inscripcion.Estado.CONFIRMADA, ronda_alcanzada__gte=ronda
    ).select_related("participante")

    intentos_por_inscripcion = {}
    sueltos = Intento.objects.filter(inscripcion__torneo=torneo, ronda=ronda, partida__isnull=True)
    for intento in sueltos:
        intentos_por_inscripcion.setdefault(intento.inscripcion_id, []).append(intento_a_dict(intento))

    filas = []
    for inscripcion in competidores:
        fila = resumen_competidor(intentos_por_inscripcion.get(inscripcion.pk, []), regla)
        fila["inscripcion"] = inscripcion.pk
        fila["participante_nombre"] = inscripcion.participante.nombre_completo
        fila["alias"] = inscripcion.participante.alias
        fila["check_in"] = inscripcion.check_in
        filas.append(fila)
    return ordenar_ranking(filas, regla)


def campeon_de(torneo):
    """
    Nombre del campeón de un torneo finalizado (None si no ha terminado).
    - Eliminación: el ganador de la final.
    - Por puntos: el primero de la tabla.
    - Por marca: el primero del ranking de la última ronda.
    """
    if torneo.estado != Torneo.Estado.FINALIZADO:
        return None

    if torneo.formato == Torneo.Formato.POR_PUNTOS:
        filas = tabla_por_puntos(torneo)
        return filas[0]["participante_nombre"] if filas else None

    if torneo.formato == Torneo.Formato.POR_MARCA:
        filas = ranking_marca(torneo, torneo.ronda_actual)
        return filas[0]["participante_nombre"] if filas else None

    final = (
        torneo.partidas.filter(ronda=torneo.ronda_actual)
        .select_related("resultado__ganador__participante")
        .first()
    )
    resultado = getattr(final, "resultado", None) if final else None
    if resultado is None or resultado.ganador is None:
        return None
    return resultado.ganador.participante.nombre_completo


# ---------------------------------------------------------------------------
# 6. Partidas de una disciplina por marcas
# ---------------------------------------------------------------------------

def empate_de_marcas(partida):
    """True si los dos completaron sus intentos y empatan en todo."""
    regla = partida.torneo.regla
    resumen_a = resumen_en_partida(partida, partida.jugador_a_id, regla)
    resumen_b = resumen_en_partida(partida, partida.jugador_b_id, regla)
    if not (resumen_a["completo"] and resumen_b["completo"]):
        return False
    return comparar(resumen_a, resumen_b, regla) is None


def decidir_por_marcas(partida, registrado_por):
    """
    Recalcula el resultado de una partida de una disciplina por marcas.
    Se llama cada vez que se crea, corrige o borra uno de sus intentos.

    - Los dos completaron sus intentos y hay mejor marca: la API registra el
      resultado y la partida queda finalizada.
    - Empate total de marcas: si el torneo admite empates queda empate; si no,
      la partida sigue en juego y el juez registra a mano quién gana.
      Un resultado puesto a mano por empate se respeta mientras siga el empate.
    - Falta algún intento: si tenía resultado, se borra y vuelve a en juego.
    """
    torneo = partida.torneo
    regla = torneo.regla
    if regla is None or partida.jugador_b_id is None:
        return

    resultado = ResultadoPartida.objects.filter(partida=partida).first()
    resumen_a = resumen_en_partida(partida, partida.jugador_a_id, regla)
    resumen_b = resumen_en_partida(partida, partida.jugador_b_id, regla)

    def reabrir():
        if resultado is not None:
            resultado.delete()
        if partida.estado == Partida.Estado.FINALIZADA:
            reabrir_partida(partida)

    if not (resumen_a["completo"] and resumen_b["completo"]):
        reabrir()
        return

    lado = comparar(resumen_a, resumen_b, regla)
    observaciones = f'{TEXTO_DECIDIDO}: {resumen_a["resultado"]} contra {resumen_b["resultado"]}.'

    if lado is None:
        if not admite_empate(torneo):
            # Empate sin desempate automático: lo decide el juez
            puesto_a_mano = resultado is not None and not resultado.observaciones.startswith(TEXTO_DECIDIDO)
            if not puesto_a_mano:
                reabrir()
            return
        ganador = None
    else:
        ganador = partida.jugador_a if lado == "a" else partida.jugador_b

    if resultado is None:
        resultado = ResultadoPartida(partida=partida)
    resultado.ganador = ganador
    resultado.puntaje_a = None
    resultado.puntaje_b = None
    resultado.registrado_por = registrado_por
    resultado.observaciones = observaciones
    resultado.save()

    if partida.estado != Partida.Estado.FINALIZADA:
        partida.estado = Partida.Estado.FINALIZADA
        partida.hora_fin = timezone.now()
        partida.save(update_fields=["estado", "hora_fin"])
        # Se liberó la mesa: que pase el siguiente
        despachar_si_corresponde(torneo.evento)


# ---------------------------------------------------------------------------
# 7. Despacho de partidas a las mesas
# ---------------------------------------------------------------------------

def despachar(evento, simular=False):
    """
    Llama a la mesa las partidas pendientes de la ronda actual de los torneos
    en curso del evento, en orden (hora programada y después id), si:
    - los dos jugadores ya registraron su ingreso (check_in),
    - ninguno de los dos está llamado o jugando otra partida (de cualquier torneo),
    - hay una mesa activa y libre que acepta la disciplina (se respeta la mesa
      que ya tenía asignada, si está libre).

    Devuelve (llamadas, en_espera): las partidas que se llamaron y, para las
    que no, una tupla (partida, motivo) que el panel muestra al organizador.
    Con simular=True no guarda nada: el panel lo usa para mostrar la cola.
    """
    pendientes = list(
        Partida.objects.filter(
            torneo__evento=evento,
            torneo__estado=Torneo.Estado.EN_CURSO,
            estado=Partida.Estado.PENDIENTE,
            jugador_b__isnull=False,
            ronda=F("torneo__ronda_actual"),
        )
        .select_related("torneo__disciplina", "espacio", "jugador_a__participante", "jugador_b__participante")
        .order_by(F("hora_programada").asc(nulls_last=True), "id")
    )
    if not pendientes:
        return [], []

    activas = Partida.objects.filter(estado__in=ESTADOS_ACTIVOS)
    mesas_ocupadas = set(activas.exclude(espacio=None).values_list("espacio_id", flat=True))
    personas_ocupadas = set(activas.values_list("jugador_a__participante_id", flat=True))
    personas_ocupadas |= set(
        activas.exclude(jugador_b=None).values_list("jugador_b__participante_id", flat=True)
    )
    mesas = list(Espacio.objects.filter(activo=True).prefetch_related("disciplinas").order_by("id"))
    acepta = {mesa.pk: {d.pk for d in mesa.disciplinas.all()} for mesa in mesas}

    llamadas, en_espera = [], []
    for partida in pendientes:
        a, b = partida.jugador_a, partida.jugador_b
        sin_ingreso = [i.participante.nombre_completo for i in (a, b) if not i.check_in]
        if sin_ingreso:
            en_espera.append((partida, f"Falta el ingreso de {' y '.join(sin_ingreso)}."))
            continue
        ocupados = [i.participante.nombre_completo for i in (a, b) if i.participante_id in personas_ocupadas]
        if ocupados:
            en_espera.append((partida, f"{' y '.join(ocupados)} está jugando otra partida."))
            continue

        disciplina_id = partida.torneo.disciplina_id

        def sirve(mesa_id):
            return mesa_id in acepta and mesa_id not in mesas_ocupadas and disciplina_id in acepta[mesa_id]

        if partida.espacio_id and sirve(partida.espacio_id):
            mesa = partida.espacio
        else:
            mesa = next((m for m in mesas if sirve(m.pk)), None)
        if mesa is None:
            en_espera.append((partida, f"No hay mesa libre para {partida.torneo.disciplina.nombre}."))
            continue

        if not simular:
            partida.espacio = mesa
            partida.estado = Partida.Estado.LLAMADA
            partida.save(update_fields=["espacio", "estado"])
        mesas_ocupadas.add(mesa.pk)
        personas_ocupadas.update({a.participante_id, b.participante_id})
        llamadas.append(partida)
    return llamadas, en_espera


def despachar_si_corresponde(evento):
    """Despacha solo si el evento tiene el despacho automático activo."""
    if evento.despacho_automatico:
        return despachar(evento)[0]
    return []


# ---------------------------------------------------------------------------
# 8. Siguiente paso de cada torneo (panel del organizador)
# ---------------------------------------------------------------------------

def progreso_ronda(torneo):
    """Cuántas partidas (o competidores, en por_marca) de la ronda actual van terminadas."""
    if torneo.estado != Torneo.Estado.EN_CURSO:
        return None
    if torneo.formato == Torneo.Formato.POR_MARCA:
        filas = ranking_marca(torneo, torneo.ronda_actual)
        return {"total": len(filas), "terminadas": sum(1 for f in filas if f["completo"]),
                "en_juego": 0, "llamadas": 0}
    estados = list(torneo.partidas.filter(ronda=torneo.ronda_actual).values_list("estado", flat=True))
    return {
        "total": len(estados),
        "terminadas": estados.count(Partida.Estado.FINALIZADA),
        "en_juego": estados.count(Partida.Estado.EN_JUEGO),
        "llamadas": estados.count(Partida.Estado.LLAMADA),
    }


def siguiente_paso(torneo, progreso):
    """
    Qué tiene que hacer el organizador con el torneo, en un botón:
    {"accion": nombre de la acción o None, "texto": lo que dice el botón o el aviso}.
    """
    estado = torneo.estado
    if estado == Torneo.Estado.BORRADOR:
        return {"accion": "abrir_inscripciones", "texto": "Abrir inscripciones"}
    if estado == Torneo.Estado.INSCRIPCIONES_ABIERTAS:
        confirmados = confirmados_en(torneo)
        if confirmados < 2:
            return {"accion": None, "texto": f"Faltan confirmados para iniciar ({confirmados} de 2)."}
        return {"accion": "iniciar", "texto": f"Iniciar con {confirmados} jugadores"}
    if estado == Torneo.Estado.FINALIZADO:
        return {"accion": None, "texto": "Torneo terminado."}

    ronda = torneo.ronda_actual
    if progreso["total"] == 0:
        if torneo.formato == Torneo.Formato.POR_PUNTOS:
            return {"accion": "generar_pareos", "texto": f"Armar pareos de la ronda {ronda}"}
        return {"accion": None, "texto": f"La ronda {ronda} no tiene competidores."}
    if progreso["terminadas"] < progreso["total"]:
        que = "competidores completos" if torneo.formato == Torneo.Formato.POR_MARCA else "partidas terminadas"
        return {"accion": None, "texto": f"Ronda {ronda}: {progreso['terminadas']} de {progreso['total']} {que}."}

    if torneo.formato == Torneo.Formato.POR_PUNTOS and torneo.rondas_totales is None:
        return {"accion": "siguiente_ronda", "texto": f"Cerrar ronda {ronda} y armar la siguiente",
                "alternativa": "finalizar"}
    return {"accion": "siguiente_ronda", "texto": f"Cerrar ronda {ronda}"}
