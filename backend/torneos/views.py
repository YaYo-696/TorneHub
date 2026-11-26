"""
Vistas de la API: un ModelViewSet por modelo (CRUD completo).

- Los filtros por query param van en get_queryset().
- Las reglas al borrar van en perform_destroy().
- Las operaciones de negocio van con @action (iniciar, siguiente_ronda, tabla,
  check_in, por_rut, agenda).
- TableroView es una APIView conectada a mano con path() en urls.py.
"""
from django.db import transaction
from django.db.models import Count, F, Q
from django.shortcuts import get_object_or_404
from django.utils import timezone
from rest_framework import status, viewsets
from rest_framework.decorators import action
from rest_framework.exceptions import NotFound, ValidationError
from rest_framework.response import Response
from rest_framework.views import APIView

from .excepciones import ErrorNegocio
from .marcas import ordenar_ranking, resumen_competidor
from .models import (
    Disciplina,
    Espacio,
    Evento,
    Inscripcion,
    Intento,
    Participante,
    Partida,
    ResultadoPartida,
    Torneo,
)
from .serializers import (
    DisciplinaSerializer,
    EspacioSerializer,
    EventoSerializer,
    InscripcionSerializer,
    IntentoSerializer,
    ParticipanteSerializer,
    PartidaSerializer,
    ResultadoPartidaSerializer,
    TorneoSerializer,
    confirmados_en,
    normalizar_rut,
    verificar_intento_editable,
    verificar_resultado_editable,
)


# ---------------------------------------------------------------------------
# Lectura de query params (un filtro mal escrito responde 400, no 500)
# ---------------------------------------------------------------------------

def param_entero(request, nombre):
    """?torneo=3 -> 3. Vacío -> None. Algo que no es número -> 400."""
    valor = request.query_params.get(nombre, "").strip()
    if not valor:
        return None
    if not valor.isdigit():
        raise ValidationError({nombre: [f"El filtro {nombre} tiene que ser un número entero."]})
    return int(valor)


def param_booleano(request, nombre):
    """?activo=true -> True; ?activo=false -> False. Vacío -> None."""
    valor = request.query_params.get(nombre, "").strip().lower()
    if not valor:
        return None
    if valor in ("true", "1", "si", "sí"):
        return True
    if valor in ("false", "0", "no"):
        return False
    raise ValidationError({nombre: [f"El filtro {nombre} tiene que ser true o false."]})


def param_texto(request, nombre):
    valor = request.query_params.get(nombre, "").strip()
    return valor or None


def fecha_local(fecha):
    """Fecha en hora de Chile y en texto ISO (igual que en los serializers)."""
    return timezone.localtime(fecha).isoformat() if fecha else None


# ---------------------------------------------------------------------------
# Lógica de torneos (la usan las acciones y el tablero)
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
        observaciones="Pase libre",
    )
    return partida


def crear_ronda_eliminacion(torneo, ronda, jugadores):
    """
    Crea las partidas de una ronda de eliminación directa.

    jugadores: lista de Inscripcion ordenada de mejor a peor (en la ronda 1,
    por semilla; después, en el orden del cuadro).
    - Si son impares, el mejor (el primero) recibe el bye: no se castiga al
      mejor sembrado.
    - El resto se empareja mejor contra peor: 2 vs último, 3 vs penúltimo...

    El bye se crea primero, así las partidas quedan en el orden del cuadro y
    en la ronda siguiente los ganadores (ordenados por id de partida) vuelven
    a cruzarse mejor contra peor: 1/8 contra 4/5 y 2/7 contra 3/6.
    """
    restantes = list(jugadores)
    if len(restantes) % 2 == 1:
        crear_bye(torneo, ronda, restantes.pop(0))
    while restantes:
        mejor = restantes.pop(0)
        peor = restantes.pop()
        Partida.objects.create(torneo=torneo, ronda=ronda, jugador_a=mejor, jugador_b=peor)


def ranking_marca(torneo, ronda):
    """Ranking de una ronda de un torneo por marca (lo usan tabla y tablero)."""
    formato = torneo.disciplina.formato_marca
    competidores = (
        torneo.inscripciones.filter(
            estado=Inscripcion.Estado.CONFIRMADA, ronda_alcanzada__gte=ronda
        )
        .select_related("participante")
    )

    intentos_por_inscripcion = {}
    for intento in Intento.objects.filter(inscripcion__torneo=torneo, ronda=ronda):
        intentos_por_inscripcion.setdefault(intento.inscripcion_id, []).append(
            {
                "numero": intento.numero,
                "tiempo_cs": intento.tiempo_cs,
                "penalizacion": intento.penalizacion,
            }
        )

    filas = []
    for inscripcion in competidores:
        fila = resumen_competidor(intentos_por_inscripcion.get(inscripcion.pk, []), formato)
        fila["inscripcion"] = inscripcion.pk
        fila["participante_nombre"] = inscripcion.participante.nombre_completo
        fila["alias"] = inscripcion.participante.alias
        filas.append(fila)
    return ordenar_ranking(filas)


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
        jugadores = [partida.jugador_a]
        if partida.jugador_b is not None:
            jugadores.append(partida.jugador_b)
        for inscripcion in jugadores:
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

    ordenadas = sorted(
        filas.values(), key=lambda f: (-f["pts"], -f["g"], f["participante_nombre"])
    )
    for posicion, fila in enumerate(ordenadas, start=1):
        fila["posicion"] = posicion
    return ordenadas


PARTIDAS_CON_NOMBRES = (
    "torneo",
    "espacio",
    "jugador_a__participante",
    "jugador_b__participante",
    "resultado__ganador__participante",
)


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
# ViewSets
# ---------------------------------------------------------------------------

class EventoViewSet(viewsets.ModelViewSet):
    """
    Eventos: la jornada que agrupa varios torneos en paralelo.

    Filtros: ?estado=planificado|en_curso|finalizado

    No se puede borrar un evento que tiene torneos (409).
    """

    queryset = Evento.objects.all()
    serializer_class = EventoSerializer

    def get_queryset(self):
        consulta = super().get_queryset()
        estado = param_texto(self.request, "estado")
        if estado:
            consulta = consulta.filter(estado=estado)
        return consulta


class DisciplinaViewSet(viewsets.ModelViewSet):
    """
    Disciplinas: catálogo de reglas (ajedrez, Magic, cubo 3x3...).

    Filtros: ?tipo=enfrentamiento|marca  ?activa=true|false

    No se puede borrar una disciplina que tiene torneos (409):
    para sacarla de circulación se marca activa=false.
    """

    queryset = Disciplina.objects.all()
    serializer_class = DisciplinaSerializer

    def get_queryset(self):
        consulta = super().get_queryset()
        tipo = param_texto(self.request, "tipo")
        activa = param_booleano(self.request, "activa")
        if tipo:
            consulta = consulta.filter(tipo_competencia=tipo)
        if activa is not None:
            consulta = consulta.filter(activa=activa)
        return consulta


class TorneoViewSet(viewsets.ModelViewSet):
    """
    Torneos de un evento.

    Filtros: ?evento=<id>  ?estado=<estado>  ?disciplina=<id>

    El estado solo cambia por edición entre borrador e inscripciones_abiertas.
    Acciones: POST iniciar/, POST siguiente_ronda/, POST finalizar/ (solo por
    puntos) y GET tabla/.
    """

    queryset = Torneo.objects.all()
    serializer_class = TorneoSerializer

    def get_queryset(self):
        consulta = (
            super()
            .get_queryset()
            .select_related("evento", "disciplina")
            .annotate(
                total_confirmados=Count(
                    "inscripciones",
                    filter=Q(inscripciones__estado=Inscripcion.Estado.CONFIRMADA),
                )
            )
        )
        evento = param_entero(self.request, "evento")
        estado = param_texto(self.request, "estado")
        disciplina = param_entero(self.request, "disciplina")
        if evento is not None:
            consulta = consulta.filter(evento_id=evento)
        if estado:
            consulta = consulta.filter(estado=estado)
        if disciplina is not None:
            consulta = consulta.filter(disciplina_id=disciplina)
        return consulta

    def _respuesta(self, torneo):
        """Respuesta de las acciones: el torneo y, si ya terminó, su campeón."""
        datos = dict(self.get_serializer(torneo).data)
        datos["campeon"] = campeon_de(torneo)
        return Response(datos)

    @action(detail=True, methods=["post"])
    def iniciar(self, request, pk=None):
        """
        POST /api/torneos/{id}/iniciar/

        Pide inscripciones abiertas y al menos 2 confirmados. Deja el torneo
        en curso, en la ronda 1. En eliminación directa crea las partidas de
        la ronda 1, ordenando por semilla (y, sin semilla, por id): la
        semilla 1 juega contra la última, la 2 contra la penúltima... Si son
        impares, la semilla 1 recibe el bye.
        """
        torneo = self.get_object()
        if torneo.estado != Torneo.Estado.INSCRIPCIONES_ABIERTAS:
            raise ErrorNegocio(
                f"Solo se inicia un torneo con las inscripciones abiertas "
                f"(está {torneo.get_estado_display().lower()})."
            )

        confirmados = list(
            torneo.inscripciones.filter(estado=Inscripcion.Estado.CONFIRMADA)
            .select_related("participante")
            .order_by(F("semilla").asc(nulls_last=True), "id")
        )
        if len(confirmados) < 2:
            raise ErrorNegocio(
                f"Hacen falta al menos 2 inscritos confirmados (hay {len(confirmados)})."
            )

        with transaction.atomic():
            torneo.estado = Torneo.Estado.EN_CURSO
            torneo.ronda_actual = 1
            torneo.save(update_fields=["estado", "ronda_actual"])
            if torneo.formato == Torneo.Formato.ELIMINACION_DIRECTA:
                crear_ronda_eliminacion(torneo, 1, confirmados)

        return self._respuesta(torneo)

    @action(detail=True, methods=["post"])
    def siguiente_ronda(self, request, pk=None):
        """
        POST /api/torneos/{id}/siguiente_ronda/

        - Eliminación: todas las partidas de la ronda finalizadas. Los ganadores
          se vuelven a cruzar mejor contra peor (bye al mejor si son impares).
          Si queda uno solo, el torneo se finaliza y ese es el campeón.
        - Por marca: todos los que siguen en carrera tienen que tener sus N
          intentos. Pasan los mejores `clasifican_por_ronda`. Si los que
          corrieron la ronda eran `clasifican_por_ronda` o menos (también desde
          la ronda 1), esa era la final: el torneo se finaliza y el campeón es
          el primero del ranking.
        - Por puntos: solo avanza la ronda (los pareos se crean a mano con
          POST /partidas/). Para cerrarlo se usa la acción finalizar.
        """
        torneo = self.get_object()
        if torneo.estado != Torneo.Estado.EN_CURSO:
            raise ErrorNegocio("El torneo no está en curso.")

        if torneo.formato == Torneo.Formato.POR_MARCA:
            self._avanzar_marca(torneo)
        else:
            self._avanzar_enfrentamiento(torneo)

        return self._respuesta(torneo)

    @action(detail=True, methods=["post"])
    def finalizar(self, request, pk=None):
        """
        POST /api/torneos/{id}/finalizar/

        Cierra un torneo por puntos. Solo vale para el formato por_puntos y
        exige que no quede ninguna partida de la ronda actual sin finalizar.
        El campeón es el primero de la tabla.
        (Los torneos de eliminación y por marca se cierran solos en siguiente_ronda.)
        """
        torneo = self.get_object()
        if torneo.formato != Torneo.Formato.POR_PUNTOS:
            raise ErrorNegocio(
                "Solo los torneos por puntos se cierran con finalizar; los de eliminación "
                "y por marca se cierran solos con siguiente_ronda."
            )
        if torneo.estado != Torneo.Estado.EN_CURSO:
            raise ErrorNegocio("El torneo no está en curso.")

        sin_terminar = torneo.partidas.filter(ronda=torneo.ronda_actual).exclude(
            estado=Partida.Estado.FINALIZADA
        ).count()
        if sin_terminar:
            raise ErrorNegocio(
                f"Faltan {sin_terminar} partida(s) por terminar en la ronda {torneo.ronda_actual}."
            )

        torneo.estado = Torneo.Estado.FINALIZADO
        torneo.save(update_fields=["estado"])
        return self._respuesta(torneo)

    def _avanzar_enfrentamiento(self, torneo):
        ronda = torneo.ronda_actual
        partidas = list(
            torneo.partidas.filter(ronda=ronda)
            .select_related("resultado__ganador")
            .order_by("id")
        )
        if not partidas:
            raise ErrorNegocio(f"La ronda {ronda} no tiene partidas.")
        pendientes = [p for p in partidas if p.estado != Partida.Estado.FINALIZADA]
        if pendientes:
            raise ErrorNegocio(
                f"Faltan {len(pendientes)} partida(s) por terminar en la ronda {ronda}."
            )

        if torneo.formato == Torneo.Formato.POR_PUNTOS:
            torneo.ronda_actual = ronda + 1
            torneo.save(update_fields=["ronda_actual"])
            return

        # Eliminación directa: pasan los ganadores, en el orden del cuadro
        ganadores = [p.resultado.ganador for p in partidas]
        if any(g is None for g in ganadores):
            raise ErrorNegocio(
                "Hay una partida de eliminación sin ganador (empate): corrige su resultado."
            )

        with transaction.atomic():
            if len(ganadores) == 1:
                torneo.estado = Torneo.Estado.FINALIZADO
                torneo.save(update_fields=["estado"])
                return

            nueva = ronda + 1
            Inscripcion.objects.filter(pk__in=[g.pk for g in ganadores]).update(
                ronda_alcanzada=nueva
            )
            crear_ronda_eliminacion(torneo, nueva, ganadores)
            torneo.ronda_actual = nueva
            torneo.save(update_fields=["ronda_actual"])

    def _avanzar_marca(self, torneo):
        ronda = torneo.ronda_actual
        necesarios = torneo.disciplina.intentos_por_ronda
        ranking = ranking_marca(torneo, ronda)

        # Primero: todos los que siguen en carrera completaron sus intentos
        faltan = [
            f'{fila["participante_nombre"]} ({len(fila["intentos"])}/{necesarios})'
            for fila in ranking
            if not fila["completo"]
        ]
        if faltan:
            raise ErrorNegocio("Faltan intentos de: " + ", ".join(faltan) + ".")

        with transaction.atomic():
            # Era la final: corrieron clasifican_por_ronda o menos
            if len(ranking) <= torneo.clasifican_por_ronda:
                torneo.estado = Torneo.Estado.FINALIZADO
                torneo.save(update_fields=["estado"])
                return

            nueva = ronda + 1
            clasificados = [fila["inscripcion"] for fila in ranking[: torneo.clasifican_por_ronda]]
            Inscripcion.objects.filter(pk__in=clasificados).update(ronda_alcanzada=nueva)
            torneo.ronda_actual = nueva
            torneo.save(update_fields=["ronda_actual"])

    @action(detail=True, methods=["get"])
    def tabla(self, request, pk=None):
        """
        GET /api/torneos/{id}/tabla/

        - Por puntos: posiciones con PJ, G, E, P y Pts.
        - Eliminación: partidas agrupadas por ronda (para dibujar el cuadro).
        - Por marca: ranking de la ronda (?ronda=, por defecto la actual).
        En todos viene "campeon" (null mientras el torneo no termina).
        """
        torneo = self.get_object()
        base = {
            "torneo": torneo.pk,
            "torneo_nombre": torneo.nombre,
            "formato": torneo.formato,
            "estado": torneo.estado,
            "ronda_actual": torneo.ronda_actual,
            "campeon": campeon_de(torneo),
        }

        if torneo.formato == Torneo.Formato.POR_PUNTOS:
            base["filas"] = tabla_por_puntos(torneo)
            return Response(base)

        if torneo.formato == Torneo.Formato.ELIMINACION_DIRECTA:
            partidas = torneo.partidas.select_related(*PARTIDAS_CON_NOMBRES).order_by("ronda", "id")
            rondas = {}
            for partida in partidas:
                rondas.setdefault(partida.ronda, []).append(partida)
            base["rondas"] = [
                {"ronda": numero, "partidas": PartidaSerializer(lista, many=True).data}
                for numero, lista in sorted(rondas.items())
            ]
            return Response(base)

        # Por marca
        base["formato_marca"] = torneo.disciplina.formato_marca
        base["clasifican_por_ronda"] = torneo.clasifican_por_ronda
        if torneo.ronda_actual == 0:
            base.update({"ronda": 0, "filas": []})
            return Response(base)
        ronda = param_entero(request, "ronda") or torneo.ronda_actual
        if ronda < 1 or ronda > torneo.ronda_actual:
            raise ValidationError({"ronda": [f"La ronda va de 1 a {torneo.ronda_actual}."]})
        base["ronda"] = ronda
        base["filas"] = ranking_marca(torneo, ronda)
        return Response(base)

class ParticipanteViewSet(viewsets.ModelViewSet):
    """
    Participantes (personas que compiten).

    Filtros: ?search=<texto> busca en el nombre o en el RUT (con o sin puntos).

    No se puede borrar a alguien con inscripciones (409): se marca activo=false.
    """

    queryset = Participante.objects.all()
    serializer_class = ParticipanteSerializer

    def get_queryset(self):
        consulta = super().get_queryset()
        buscar = param_texto(self.request, "search")
        if buscar:
            rut_sin_puntos = buscar.replace(".", "")
            consulta = consulta.filter(
                Q(nombre_completo__icontains=buscar) | Q(rut__icontains=rut_sin_puntos)
            )
        return consulta

    @action(detail=False, methods=["get"])
    def por_rut(self, request):
        """
        GET /api/participantes/por_rut/?rut=12.345.678-5

        Devuelve el participante con ese RUT (con o sin puntos), o 404.
        Es la puerta de entrada de la app móvil.
        """
        texto = param_texto(request, "rut")
        if not texto:
            raise ValidationError({"rut": ["Indica el RUT: ?rut=12.345.678-5"]})
        try:
            rut = normalizar_rut(texto)
        except ValueError as error:
            raise ValidationError({"rut": [str(error)]})

        participante = Participante.objects.filter(rut=rut).first()
        if participante is None:
            raise NotFound(f"No hay un participante con el RUT {rut}.")
        return Response(self.get_serializer(participante).data)

    @action(detail=True, methods=["get"])
    def agenda(self, request, pk=None):
        """
        GET /api/participantes/{id}/agenda/

        Sus inscripciones y sus partidas pendientes, llamadas o en juego de
        TODOS los torneos, con mesa y hora. Primero lo llamado, después lo que
        está en juego y al final lo pendiente.
        """
        participante = self.get_object()

        inscripciones = participante.inscripciones.select_related(
            "torneo__evento", "torneo__disciplina"
        ).order_by("-torneo__evento__fecha_inicio", "torneo__nombre")

        partidas = Partida.objects.filter(
            Q(jugador_a__participante=participante) | Q(jugador_b__participante=participante),
            estado__in=[
                Partida.Estado.PENDIENTE,
                Partida.Estado.LLAMADA,
                Partida.Estado.EN_JUEGO,
            ],
        ).select_related(
            "torneo__evento",
            "espacio",
            "jugador_a__participante",
            "jugador_b__participante",
        )

        prioridad = {
            Partida.Estado.LLAMADA: 0,
            Partida.Estado.EN_JUEGO: 1,
            Partida.Estado.PENDIENTE: 2,
        }
        partidas = sorted(
            partidas, key=lambda p: (prioridad[p.estado], p.hora_programada or p.torneo.evento.fecha_inicio, p.pk)
        )

        lista_partidas = []
        for partida in partidas:
            soy_jugador_a = partida.jugador_a.participante_id == participante.pk
            rival = partida.jugador_b if soy_jugador_a else partida.jugador_a
            lista_partidas.append(
                {
                    "partida": partida.pk,
                    "torneo": partida.torneo_id,
                    "torneo_nombre": partida.torneo.nombre,
                    "evento_nombre": partida.torneo.evento.nombre,
                    "ronda": partida.ronda,
                    "estado": partida.estado,
                    "espacio_nombre": partida.espacio.nombre if partida.espacio else None,
                    "espacio_ubicacion": partida.espacio.ubicacion if partida.espacio else None,
                    "hora_programada": fecha_local(partida.hora_programada),
                    "rival_nombre": rival.participante.nombre_completo if rival else "Pase libre",
                }
            )

        llamado = next(
            (p for p in lista_partidas if p["estado"] == Partida.Estado.LLAMADA), None
        )

        return Response(
            {
                "participante": self.get_serializer(participante).data,
                "llamado": llamado,
                "partidas": lista_partidas,
                "inscripciones": [
                    {
                        "inscripcion": inscripcion.pk,
                        "torneo": inscripcion.torneo_id,
                        "torneo_nombre": inscripcion.torneo.nombre,
                        "evento_nombre": inscripcion.torneo.evento.nombre,
                        "disciplina_nombre": inscripcion.torneo.disciplina.nombre,
                        "formato": inscripcion.torneo.formato,
                        "estado_torneo": inscripcion.torneo.estado,
                        "estado": inscripcion.estado,
                        "check_in": inscripcion.check_in,
                        "ronda_alcanzada": inscripcion.ronda_alcanzada,
                    }
                    for inscripcion in inscripciones
                ],
            }
        )


class InscripcionViewSet(viewsets.ModelViewSet):
    """
    Inscripciones de participantes en torneos.

    Filtros: ?torneo=<id>  ?participante=<id>  ?estado=pendiente|confirmada|cancelada

    No se puede borrar una inscripción que ya jugó partidas (409).
    """

    queryset = Inscripcion.objects.all()
    serializer_class = InscripcionSerializer

    def get_queryset(self):
        consulta = super().get_queryset().select_related("torneo", "participante")
        torneo = param_entero(self.request, "torneo")
        participante = param_entero(self.request, "participante")
        estado = param_texto(self.request, "estado")
        if torneo is not None:
            consulta = consulta.filter(torneo_id=torneo)
        if participante is not None:
            consulta = consulta.filter(participante_id=participante)
        if estado:
            consulta = consulta.filter(estado=estado)
        return consulta

    @action(detail=True, methods=["post"])
    def check_in(self, request, pk=None):
        """
        POST /api/inscripciones/{id}/check_in/

        Marca la asistencia (check_in=True) y deja la inscripción confirmada,
        respetando el cupo del torneo.
        """
        inscripcion = self.get_object()
        torneo = inscripcion.torneo

        if inscripcion.estado == Inscripcion.Estado.CANCELADA:
            raise ErrorNegocio("La inscripción está cancelada.")

        if inscripcion.estado != Inscripcion.Estado.CONFIRMADA:
            if torneo.estado != Torneo.Estado.INSCRIPCIONES_ABIERTAS:
                raise ErrorNegocio(
                    "Solo se confirman inscripciones mientras el torneo tiene las inscripciones abiertas."
                )
            if confirmados_en(torneo, excluir_id=inscripcion.pk) >= torneo.cupo_maximo:
                raise ErrorNegocio(
                    f"El torneo ya completó su cupo de {torneo.cupo_maximo} inscritos confirmados."
                )
            inscripcion.estado = Inscripcion.Estado.CONFIRMADA

        inscripcion.check_in = True
        inscripcion.save(update_fields=["estado", "check_in"])
        return Response(self.get_serializer(inscripcion).data)


class EspacioViewSet(viewsets.ModelViewSet):
    """
    Espacios: mesas, estaciones de cubo, consolas y tableros.

    Filtros: ?activo=true|false  ?disciplina=<id> (espacios donde se juega esa disciplina)
    """

    queryset = Espacio.objects.all()
    serializer_class = EspacioSerializer

    def get_queryset(self):
        consulta = super().get_queryset().prefetch_related("disciplinas")
        activo = param_booleano(self.request, "activo")
        disciplina = param_entero(self.request, "disciplina")
        if activo is not None:
            consulta = consulta.filter(activo=activo)
        if disciplina is not None:
            consulta = consulta.filter(disciplinas__id=disciplina).distinct()
        return consulta


class PartidaViewSet(viewsets.ModelViewSet):
    """
    Partidas 1 vs 1 de los torneos de enfrentamiento.

    Filtros: ?torneo=<id>  ?evento=<id>  ?ronda=<n>  ?estado=<estado>  ?espacio=<id>

    Estados: pendiente → llamada → en_juego → finalizada (esta última la pone
    el resultado). Un jugador no puede estar llamado o jugando en dos partidas
    a la vez, aunque sean de torneos distintos.
    """

    queryset = Partida.objects.all()
    serializer_class = PartidaSerializer

    def get_queryset(self):
        consulta = super().get_queryset().select_related(
            "torneo",
            "espacio",
            "jugador_a__participante",
            "jugador_b__participante",
            "resultado__ganador__participante",
        )
        torneo = param_entero(self.request, "torneo")
        evento = param_entero(self.request, "evento")
        ronda = param_entero(self.request, "ronda")
        estado = param_texto(self.request, "estado")
        espacio = param_entero(self.request, "espacio")
        if torneo is not None:
            consulta = consulta.filter(torneo_id=torneo)
        if evento is not None:
            consulta = consulta.filter(torneo__evento_id=evento)
        if ronda is not None:
            consulta = consulta.filter(ronda=ronda)
        if estado:
            consulta = consulta.filter(estado=estado)
        if espacio is not None:
            consulta = consulta.filter(espacio_id=espacio)
        return consulta

    def perform_destroy(self, instance):
        if instance.estado == Partida.Estado.FINALIZADA:
            raise ErrorNegocio(
                "No se puede borrar una partida finalizada: primero borra su resultado."
            )
        instance.delete()


class ResultadoPartidaViewSet(viewsets.ModelViewSet):
    """
    Resultados de las partidas.

    Filtros: ?torneo=<id>

    Al crear el resultado la partida pasa a finalizada. Solo se corrige o
    borra durante la ronda actual; al borrarlo, la partida vuelve a en_juego.
    """

    queryset = ResultadoPartida.objects.all()
    serializer_class = ResultadoPartidaSerializer

    def get_queryset(self):
        consulta = super().get_queryset().select_related(
            "partida__torneo__disciplina",
            "partida__jugador_a__participante",
            "partida__jugador_b__participante",
            "ganador__participante",
        )
        torneo = param_entero(self.request, "torneo")
        if torneo is not None:
            consulta = consulta.filter(partida__torneo_id=torneo)
        return consulta

    def perform_destroy(self, instance):
        verificar_resultado_editable(instance)
        with transaction.atomic():
            partida = instance.partida
            instance.delete()
            partida.estado = Partida.Estado.EN_JUEGO
            partida.hora_fin = None
            partida.save(update_fields=["estado", "hora_fin"])


class IntentoViewSet(viewsets.ModelViewSet):
    """
    Intentos cronometrados (solves) de los torneos por marca.

    Filtros: ?torneo=<id>  ?ronda=<n>  ?inscripcion=<id>

    tiempo_cs va en centésimas (1234 = 12.34 s). Con DNF va null.
    Solo se corrigen o borran durante la ronda actual.
    """

    queryset = Intento.objects.all()
    serializer_class = IntentoSerializer

    def get_queryset(self):
        consulta = super().get_queryset().select_related(
            "inscripcion__participante", "inscripcion__torneo__disciplina"
        )
        torneo = param_entero(self.request, "torneo")
        ronda = param_entero(self.request, "ronda")
        inscripcion = param_entero(self.request, "inscripcion")
        if torneo is not None:
            consulta = consulta.filter(inscripcion__torneo_id=torneo)
        if ronda is not None:
            consulta = consulta.filter(ronda=ronda)
        if inscripcion is not None:
            consulta = consulta.filter(inscripcion_id=inscripcion)
        return consulta

    def perform_destroy(self, instance):
        verificar_intento_editable(instance)
        instance.delete()


# ---------------------------------------------------------------------------
# Tablero público (APIView conectada a mano con path(), no con el router)
# ---------------------------------------------------------------------------

class TableroView(APIView):
    """
    GET /api/tablero/?evento=<id>

    Todo lo que muestra la pantalla del hall, en una sola respuesta, para
    consultarlo cada 5 segundos (polling):
    - en_juego: partidas que se están jugando.
    - llamados: partidas llamadas a mesa (los jugadores tienen que acercarse).
    - ultimos_resultados: los 10 últimos resultados (sin pases libres).
    - rankings_marca: top 5 de cada torneo por marca, en su ronda actual.

    Es una APIView y no un ViewSet porque no corresponde a un modelo: junta
    datos de Partida, ResultadoPartida, Inscripcion e Intento.
    """

    def get(self, request):
        evento_id = param_entero(request, "evento")
        if evento_id is None:
            raise ValidationError({"evento": ["Indica el evento: /api/tablero/?evento=<id>"]})
        evento = get_object_or_404(Evento, pk=evento_id)

        partidas = Partida.objects.filter(torneo__evento=evento).select_related(
            *PARTIDAS_CON_NOMBRES
        )
        en_juego = partidas.filter(estado=Partida.Estado.EN_JUEGO).order_by("hora_inicio", "id")
        llamados = partidas.filter(estado=Partida.Estado.LLAMADA).order_by("id")

        ultimos = (
            ResultadoPartida.objects.filter(
                partida__torneo__evento=evento, partida__jugador_b__isnull=False
            )
            .select_related(
                "partida__torneo",
                "partida__jugador_a__participante",
                "partida__jugador_b__participante",
                "ganador__participante",
            )
            .order_by("-registrado_en", "-id")[:10]
        )

        rankings = []
        torneos_marca = evento.torneos.filter(
            formato=Torneo.Formato.POR_MARCA,
            estado__in=[Torneo.Estado.EN_CURSO, Torneo.Estado.FINALIZADO],
        ).select_related("disciplina")
        for torneo in torneos_marca:
            rankings.append(
                {
                    "torneo": torneo.pk,
                    "torneo_nombre": torneo.nombre,
                    "disciplina_nombre": torneo.disciplina.nombre,
                    "formato_marca": torneo.disciplina.formato_marca,
                    "estado": torneo.estado,
                    "ronda": torneo.ronda_actual,
                    "top": ranking_marca(torneo, torneo.ronda_actual)[:5],
                }
            )

        return Response(
            {
                "evento": {
                    "id": evento.pk,
                    "nombre": evento.nombre,
                    "sede": evento.sede,
                    "estado": evento.estado,
                },
                "generado_en": fecha_local(timezone.now()),
                "en_juego": PartidaSerializer(en_juego, many=True).data,
                "llamados": PartidaSerializer(llamados, many=True).data,
                "ultimos_resultados": ResultadoPartidaSerializer(ultimos, many=True).data,
                "rankings_marca": rankings,
            },
            status=status.HTTP_200_OK,
        )
