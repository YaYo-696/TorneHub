"""
Vistas de la API: un ModelViewSet por modelo (CRUD completo).

- Los filtros por query param van en get_queryset().
- Las reglas al borrar van en perform_destroy().
- Las acciones de negocio (@action) y TableroView se agregan en la fase 2.
"""
from django.db import transaction
from django.db.models import Count, Q
from rest_framework import viewsets
from rest_framework.exceptions import ValidationError

from .excepciones import ErrorNegocio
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

    El estado solo cambia por edición entre borrador e inscripciones_abiertas;
    para iniciar y avanzar rondas se usan las acciones (fase 2).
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
