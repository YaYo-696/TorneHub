"""Vistas de la API REST.

Un ModelViewSet por modelo (CRUD completo: list, retrieve, create, update,
partial_update y destroy). Los filtros van en get_queryset() con
request.query_params. Las operaciones de negocio van con @action.
Además hay una APIView (TableroView) conectada a mano con path().
"""

from django.db import transaction
from django.db.models import Q
from django.shortcuts import get_object_or_404
from django.utils import timezone
from rest_framework import status, viewsets
from rest_framework.decorators import action
from rest_framework.exceptions import ValidationError
from rest_framework.response import Response
from rest_framework.views import APIView

from . import servicios
from .models import (
    Disciplina,
    Espacio,
    Evento,
    Inscripcion,
    Intento,
    Pantalla,
    Participante,
    Partida,
    ResultadoPartida,
    Torneo,
)
from .rut import normalizar_rut
from .serializers import (
    DisciplinaSerializer,
    EspacioSerializer,
    EventoSerializer,
    InscripcionSerializer,
    IntentoSerializer,
    PantallaSerializer,
    ParticipanteSerializer,
    PartidaSerializer,
    ResultadoPartidaSerializer,
    TorneoSerializer,
)


# --- Ayudas para leer filtros sin provocar un 500 ---------------------------------

def filtro_entero(request, nombre):
    """Lee ?nombre=<entero>. Un texto que no es número responde 400, no 500."""
    texto = request.query_params.get(nombre)
    if texto in (None, ""):
        return None
    try:
        return int(texto)
    except ValueError:
        raise ValidationError({nombre: "Tiene que ser un número entero."})


def filtro_booleano(request, nombre):
    texto = request.query_params.get(nombre)
    if texto in (None, ""):
        return None
    return texto.lower() in ("1", "true", "si", "sí")


def error_accion(mensaje):
    return Response({"detail": mensaje}, status=status.HTTP_400_BAD_REQUEST)


def datos_tabla(torneo, ronda=None):
    """La tabla de un torneo según su formato. La usan /tabla/ y las pantallas por juego."""
    datos = {
        "torneo": torneo.id,
        "torneo_nombre": torneo.nombre,
        "formato": torneo.formato,
        "estado": torneo.estado,
        "ronda_actual": torneo.ronda_actual,
        "marca": servicios.descripcion_marca(torneo),
        "campeon": servicios.campeon(torneo),
    }
    if torneo.formato == Torneo.Formato.PUNTOS:
        datos["filas"] = servicios.tabla_puntos(torneo)
    elif torneo.formato == Torneo.Formato.ELIMINACION:
        partidas = torneo.partidas.select_related(
            "espacio", "jugador_a__participante", "jugador_b__participante", "torneo__disciplina"
        ).order_by("ronda", "id")
        rondas = {}
        for partida in partidas:
            rondas.setdefault(partida.ronda, []).append(PartidaSerializer(partida).data)
        datos["rondas"] = [{"ronda": r, "partidas": lista} for r, lista in sorted(rondas.items())]
    else:
        ronda = ronda or torneo.ronda_actual or 1
        datos["ronda"] = ronda
        datos["clasifican_por_ronda"] = torneo.clasifican_por_ronda
        datos["filas"] = servicios.ranking_marca(torneo, ronda)
    return datos


# --- Evento -------------------------------------------------------------------------

class EventoViewSet(viewsets.ModelViewSet):
    """Jornadas que agrupan torneos paralelos.

    Filtro: ?estado=planificado|en_curso|finalizado
    Acciones: GET {id}/asistencia/ (lista del portero) y POST {id}/registrar_ingreso/.
    """

    queryset = Evento.objects.all()
    serializer_class = EventoSerializer

    def get_queryset(self):
        queryset = Evento.objects.all()
        estado = self.request.query_params.get("estado")
        if estado:
            queryset = queryset.filter(estado=estado)
        return queryset

    @action(detail=True, methods=["get"])
    def asistencia(self, request, pk=None):
        """Lista del portero: jugadores inscritos en torneos de este evento."""
        evento = self.get_object()
        inscripciones = (
            Inscripcion.objects.filter(torneo__evento=evento, participante__rol=Participante.Rol.JUGADOR)
            .exclude(estado=Inscripcion.Estado.CANCELADA)
            .select_related("participante", "torneo")
            .order_by("participante__nombre_completo", "torneo__nombre")
        )
        personas = {}
        for insc in inscripciones:
            p = insc.participante
            if p.id not in personas:
                personas[p.id] = {
                    "id": p.id,
                    "nombre_completo": p.nombre_completo,
                    "rut": p.rut,
                    "alias": p.alias,
                    "activo": p.activo,
                    "ingresado": False,
                    "torneos": [],
                }
            if insc.check_in:
                personas[p.id]["ingresado"] = True
            personas[p.id]["torneos"].append(
                {
                    "inscripcion_id": insc.id,
                    "torneo": insc.torneo_id,
                    "torneo_nombre": insc.torneo.nombre,
                    "estado": insc.estado,
                    "check_in": insc.check_in,
                }
            )
        return Response(list(personas.values()))

    @action(detail=True, methods=["post"])
    def registrar_ingreso(self, request, pk=None):
        """Registra la llegada de un jugador: check-in en todos sus torneos del evento.

        Cuerpo: {"participante": <id>}
        """
        evento = self.get_object()
        participante_id = request.data.get("participante")
        try:
            participante = Participante.objects.get(pk=int(participante_id))
        except (TypeError, ValueError):
            return error_accion("Indica el participante con {\"participante\": <id>}.")
        except Participante.DoesNotExist:
            return error_accion("El participante no existe.")

        if participante.rol != Participante.Rol.JUGADOR:
            return error_accion(f"{participante.nombre_completo} no es jugador: es {participante.get_rol_display().lower()}.")
        if not participante.activo:
            return error_accion(f"{participante.nombre_completo} está inactivo.")
        inscripciones = list(
            Inscripcion.objects.filter(torneo__evento=evento, participante=participante)
            .exclude(estado=Inscripcion.Estado.CANCELADA)
            .select_related("torneo")
            .order_by("torneo__nombre")
        )
        if not inscripciones:
            return error_accion(f"{participante.nombre_completo} no tiene inscripciones en este evento.")
        if any(insc.check_in for insc in inscripciones):
            return error_accion(f"{participante.nombre_completo} ya había ingresado.")

        torneos = []
        with transaction.atomic():
            for insc in inscripciones:
                ok, detalle = servicios.hacer_check_in(insc)
                torneos.append(
                    {
                        "inscripcion_id": insc.id,
                        "torneo": insc.torneo_id,
                        "torneo_nombre": insc.torneo.nombre,
                        "ok": ok,
                        "detalle": detalle,
                    }
                )
        respuesta = {
            "participante": participante.id,
            "nombre_completo": participante.nombre_completo,
            "rut": participante.rut,
            "torneos": torneos,
        }
        if not any(t["ok"] for t in torneos):
            respuesta["detail"] = "No se pudo registrar el ingreso en ningún torneo."
            return Response(respuesta, status=status.HTTP_400_BAD_REQUEST)
        return Response(respuesta, status=status.HTTP_200_OK)


# --- Disciplina ---------------------------------------------------------------------

class DisciplinaViewSet(viewsets.ModelViewSet):
    """Catálogo de disciplinas: por resultado o por marcas, con sus reglas.

    Filtros: ?tipo=enfrentamiento|marca  ?activa=true|false
    """

    queryset = Disciplina.objects.all()
    serializer_class = DisciplinaSerializer

    def get_queryset(self):
        queryset = Disciplina.objects.all()
        tipo = self.request.query_params.get("tipo")
        if tipo:
            queryset = queryset.filter(tipo_competencia=tipo)
        activa = filtro_booleano(self.request, "activa")
        if activa is not None:
            queryset = queryset.filter(activa=activa)
        return queryset


# --- Torneo -----------------------------------------------------------------------------

class TorneoViewSet(viewsets.ModelViewSet):
    """Torneos de un evento.

    Filtros: ?evento=<id>&estado=<estado>&disciplina=<id>
    Acciones: POST {id}/iniciar/, POST {id}/siguiente_ronda/, POST {id}/finalizar/,
    GET {id}/tabla/ (tabla de puntos, cuadro o ranking según el formato).
    """

    queryset = Torneo.objects.all()
    serializer_class = TorneoSerializer

    def get_queryset(self):
        queryset = Torneo.objects.select_related("evento", "disciplina")
        evento = filtro_entero(self.request, "evento")
        if evento is not None:
            queryset = queryset.filter(evento_id=evento)
        disciplina = filtro_entero(self.request, "disciplina")
        if disciplina is not None:
            queryset = queryset.filter(disciplina_id=disciplina)
        estado = self.request.query_params.get("estado")
        if estado:
            queryset = queryset.filter(estado=estado)
        return queryset

    def ejecutar(self, operacion):
        torneo = self.get_object()
        try:
            operacion(torneo)
        except servicios.ErrorNegocio as error:
            return error_accion(str(error))
        torneo.refresh_from_db()
        return Response(self.get_serializer(torneo).data, status=status.HTTP_200_OK)

    @action(detail=True, methods=["post"])
    def iniciar(self, request, pk=None):
        """Pasa el torneo a en curso (ronda 1). En eliminación arma el cuadro."""
        return self.ejecutar(servicios.iniciar_torneo)

    @action(detail=True, methods=["post"])
    def siguiente_ronda(self, request, pk=None):
        """Cierra la ronda actual y arma la siguiente, o termina el torneo."""
        return self.ejecutar(servicios.siguiente_ronda)

    @action(detail=True, methods=["post"])
    def finalizar(self, request, pk=None):
        """Cierra un torneo por puntos. El campeón es el primero de la tabla."""
        return self.ejecutar(servicios.finalizar_por_puntos)

    @action(detail=True, methods=["get"])
    def tabla(self, request, pk=None):
        """Tabla de puntos, cuadro de eliminación o ranking por marca (?ronda=)."""
        return Response(datos_tabla(self.get_object(), filtro_entero(request, "ronda")))


# --- Participante -----------------------------------------------------------------------

class ParticipanteViewSet(viewsets.ModelViewSet):
    """Todas las personas de la jornada, con su rol (jugador, juez o portero).

    Filtros: ?search=<nombre o rut>&rol=<rol>&activo=true|false
    Acciones: GET por_rut/?rut= (entrada de la app) y GET {id}/agenda/.
    """

    queryset = Participante.objects.all()
    serializer_class = ParticipanteSerializer

    def get_queryset(self):
        queryset = Participante.objects.all()
        buscar = self.request.query_params.get("search")
        if buscar:
            rut_limpio = buscar.replace(".", "").strip()
            queryset = queryset.filter(Q(nombre_completo__icontains=buscar) | Q(rut__icontains=rut_limpio))
        rol = self.request.query_params.get("rol")
        if rol:
            queryset = queryset.filter(rol=rol)
        activo = filtro_booleano(self.request, "activo")
        if activo is not None:
            queryset = queryset.filter(activo=activo)
        return queryset

    @action(detail=False, methods=["get"])
    def por_rut(self, request):
        """Busca una persona por RUT (acepta puntos y guion). Con su rol, la app elige pantallas."""
        try:
            rut = normalizar_rut(request.query_params.get("rut"))
        except ValueError as error:
            return Response({"rut": [str(error)]}, status=status.HTTP_400_BAD_REQUEST)
        participante = Participante.objects.filter(rut=rut).first()
        if participante is None:
            return Response({"detail": "RUT no registrado."}, status=status.HTTP_404_NOT_FOUND)
        return Response(self.get_serializer(participante).data)

    @action(detail=True, methods=["get"])
    def agenda(self, request, pk=None):
        """Inscripciones y partidas por jugar de una persona, en todos los torneos."""
        participante = self.get_object()
        inscripciones = participante.inscripciones.exclude(estado=Inscripcion.Estado.CANCELADA).select_related(
            "torneo__evento", "torneo__disciplina"
        )
        partidas = (
            Partida.objects.filter(
                Q(jugador_a__participante=participante) | Q(jugador_b__participante=participante),
                estado__in=[Partida.Estado.PENDIENTE, Partida.Estado.LLAMADA, Partida.Estado.EN_JUEGO],
            )
            .select_related("torneo__disciplina", "espacio", "jugador_a__participante", "jugador_b__participante")
            .order_by("hora_programada", "id")
        )
        prioridad = {Partida.Estado.EN_JUEGO: 0, Partida.Estado.LLAMADA: 1, Partida.Estado.PENDIENTE: 2}
        partidas = sorted(partidas, key=lambda p: prioridad[p.estado])

        rankings = []
        for insc in inscripciones:
            torneo = insc.torneo
            if torneo.formato != Torneo.Formato.MARCA or torneo.estado not in (Torneo.Estado.EN_CURSO, Torneo.Estado.FINALIZADO):
                continue
            filas = servicios.ranking_marca(torneo, torneo.ronda_actual)
            propia = next((f for f in filas if f["inscripcion"] == insc.id), None)
            rankings.append(
                {
                    "torneo": torneo.id,
                    "torneo_nombre": torneo.nombre,
                    "ronda": torneo.ronda_actual,
                    "estado": torneo.estado,
                    "competidores": len(filas),
                    "posicion": propia["posicion"] if propia else None,
                    "resultado": propia["resultado"] if propia else "Fuera de carrera",
                    "intentos": propia["intentos"] if propia else [],
                    "intentos_totales": torneo.intentos,
                }
            )

        return Response(
            {
                "participante": self.get_serializer(participante).data,
                "inscripciones": InscripcionSerializer(inscripciones, many=True).data,
                "partidas": PartidaSerializer(partidas, many=True).data,
                "rankings": rankings,
            }
        )


# --- Inscripción ----------------------------------------------------------------------------

class InscripcionViewSet(viewsets.ModelViewSet):
    """Inscripciones de jugadores en torneos.

    Filtros: ?torneo=<id>&participante=<id>&estado=<estado>
    Acción: POST {id}/check_in/ (confirma respetando el cupo).
    """

    queryset = Inscripcion.objects.all()
    serializer_class = InscripcionSerializer

    def get_queryset(self):
        queryset = Inscripcion.objects.select_related("torneo", "participante")
        torneo = filtro_entero(self.request, "torneo")
        if torneo is not None:
            queryset = queryset.filter(torneo_id=torneo)
        participante = filtro_entero(self.request, "participante")
        if participante is not None:
            queryset = queryset.filter(participante_id=participante)
        estado = self.request.query_params.get("estado")
        if estado:
            queryset = queryset.filter(estado=estado)
        return queryset

    @action(detail=True, methods=["post"])
    def check_in(self, request, pk=None):
        """Check-in en un torneo puntual: confirma la inscripción si hay cupo."""
        inscripcion = self.get_object()
        ok, detalle = servicios.hacer_check_in(inscripcion)
        if not ok:
            return error_accion(detalle)
        inscripcion.refresh_from_db()
        return Response(self.get_serializer(inscripcion).data, status=status.HTTP_200_OK)


# --- Espacio ----------------------------------------------------------------------------------

class EspacioViewSet(viewsets.ModelViewSet):
    """Mesas, consolas y estaciones donde se juega.

    Filtros: ?activo=true|false&disciplina=<id>
    """

    queryset = Espacio.objects.all()
    serializer_class = EspacioSerializer

    def get_queryset(self):
        queryset = Espacio.objects.prefetch_related("disciplinas")
        activo = filtro_booleano(self.request, "activo")
        if activo is not None:
            queryset = queryset.filter(activo=activo)
        disciplina = filtro_entero(self.request, "disciplina")
        if disciplina is not None:
            queryset = queryset.filter(disciplinas__id=disciplina)
        return queryset


# --- Partida ------------------------------------------------------------------------------------

class PartidaViewSet(viewsets.ModelViewSet):
    """Partidas 1 vs 1 de torneos por eliminación o por puntos.

    Filtros: ?torneo=&evento=&ronda=&estado=&espacio=
    El estado avanza pendiente -> llamada -> en_juego; 'finalizada' la pone el resultado.
    """

    queryset = Partida.objects.all()
    serializer_class = PartidaSerializer

    def get_queryset(self):
        queryset = Partida.objects.select_related(
            "torneo__disciplina", "espacio", "jugador_a__participante", "jugador_b__participante",
            "resultado__ganador__participante",
        )
        for nombre, campo in (("torneo", "torneo_id"), ("evento", "torneo__evento_id"),
                              ("ronda", "ronda"), ("espacio", "espacio_id")):
            numero = filtro_entero(self.request, nombre)
            if numero is not None:
                queryset = queryset.filter(**{campo: numero})
        estado = self.request.query_params.get("estado")
        if estado:
            queryset = queryset.filter(estado__in=estado.split(","))
        return queryset


# --- Resultado ---------------------------------------------------------------------------------------

class ResultadoPartidaViewSet(viewsets.ModelViewSet):
    """Resultados de partidas. Al crearlo, la partida pasa a finalizada.

    Filtro: ?torneo=<id>
    Solo se edita o borra mientras la ronda de la partida sea la actual.
    """

    queryset = ResultadoPartida.objects.all()
    serializer_class = ResultadoPartidaSerializer

    def get_queryset(self):
        queryset = ResultadoPartida.objects.select_related(
            "partida__torneo", "partida__jugador_a__participante", "partida__jugador_b__participante",
            "ganador__participante",
        )
        torneo = filtro_entero(self.request, "torneo")
        if torneo is not None:
            queryset = queryset.filter(partida__torneo_id=torneo)
        return queryset

    def destroy(self, request, *args, **kwargs):
        resultado = self.get_object()
        partida = resultado.partida
        torneo = partida.torneo
        if partida.jugador_b_id is None:
            return error_accion("El resultado de un pase libre no se borra.")
        if torneo.estado != Torneo.Estado.EN_CURSO or partida.ronda != torneo.ronda_actual:
            return error_accion("Solo se borran resultados de la ronda actual.")
        with transaction.atomic():
            resultado.delete()
            partida.estado = Partida.Estado.EN_JUEGO
            partida.hora_fin = None
            partida.save(update_fields=["estado", "hora_fin"])
        return Response(status=status.HTTP_204_NO_CONTENT)


# --- Intento -------------------------------------------------------------------------------------------

class IntentoViewSet(viewsets.ModelViewSet):
    """Intentos con marca (disciplinas por marcas).

    Filtros: ?torneo=&ronda=&inscripcion=&partida=
    En un duelo, cada cambio vuelve a decidir la partida con decidir_por_marcas().
    """

    queryset = Intento.objects.all()
    serializer_class = IntentoSerializer

    def get_queryset(self):
        queryset = Intento.objects.select_related("inscripcion__participante", "inscripcion__torneo__disciplina")
        for nombre, campo in (("torneo", "inscripcion__torneo_id"), ("ronda", "ronda"),
                              ("inscripcion", "inscripcion_id"), ("partida", "partida_id")):
            numero = filtro_entero(self.request, nombre)
            if numero is not None:
                queryset = queryset.filter(**{campo: numero})
        return queryset

    def destroy(self, request, *args, **kwargs):
        intento = self.get_object()
        torneo = intento.inscripcion.torneo
        if torneo.estado != Torneo.Estado.EN_CURSO or intento.ronda != torneo.ronda_actual:
            return error_accion("Solo se borran intentos de la ronda actual de un torneo en curso.")
        partida = intento.partida
        with transaction.atomic():
            intento.delete()
            if partida is not None:
                servicios.decidir_por_marcas(partida)
        return Response(status=status.HTTP_204_NO_CONTENT)


# --- Pantalla ----------------------------------------------------------------------------------------------

class PantallaViewSet(viewsets.ModelViewSet):
    """Pantallas físicas (TV o monitor) del evento.

    La TV se registra sola con POST registrar/ {"nombre": "Pantalla 01"} y queda
    sin asignar. El organizador le asigna una mesa, un juego o el tablero del evento.
    Filtro: ?activa=true|false
    Acciones: POST registrar/, POST ordenar/ {"orden": [ids]} y GET {id}/vista/.
    """

    queryset = Pantalla.objects.all()
    serializer_class = PantallaSerializer

    def get_queryset(self):
        queryset = Pantalla.objects.select_related("espacio", "torneo__evento", "evento")
        activa = filtro_booleano(self.request, "activa")
        if activa is not None:
            queryset = queryset.filter(activa=activa)
        return queryset

    @action(detail=False, methods=["post"])
    def registrar(self, request):
        """La TV se presenta con su nombre. Si ya existe, se reconecta a la misma (200).

        Si no existe, se crea "sin asignar" al final de la lista (201).
        """
        nombre = str(request.data.get("nombre") or "").strip()
        if not nombre:
            return Response({"nombre": ["Escribe un nombre para esta pantalla, por ejemplo Pantalla 01."]},
                            status=status.HTTP_400_BAD_REQUEST)
        if len(nombre) > 80:
            return Response({"nombre": ["El nombre puede tener hasta 80 caracteres."]},
                            status=status.HTTP_400_BAD_REQUEST)
        existente = Pantalla.objects.filter(nombre__iexact=nombre).first()
        if existente is not None:
            return Response(self.get_serializer(existente).data, status=status.HTTP_200_OK)
        serializer = self.get_serializer(data={"nombre": nombre, "tipo": Pantalla.Tipo.SIN_ASIGNAR})
        serializer.is_valid(raise_exception=True)
        serializer.save()
        return Response(serializer.data, status=status.HTTP_201_CREATED)

    @action(detail=False, methods=["post"])
    def ordenar(self, request):
        """Guarda el orden de las pantallas: {"orden": [3, 1, 2]} -> la 3 queda primera."""
        ids = request.data.get("orden")
        if not isinstance(ids, list) or not ids:
            return Response({"orden": ["Envía la lista de ids en el orden deseado."]}, status=status.HTTP_400_BAD_REQUEST)
        try:
            ids = [int(i) for i in ids]
        except (TypeError, ValueError):
            return Response({"orden": ["La lista solo puede tener ids numéricos."]}, status=status.HTTP_400_BAD_REQUEST)
        existentes = set(Pantalla.objects.filter(pk__in=ids).values_list("id", flat=True))
        faltan = [i for i in ids if i not in existentes]
        if faltan or len(set(ids)) != len(ids):
            return Response({"orden": [f"Ids repetidos o que no existen: {faltan or 'repetidos'}."]},
                            status=status.HTTP_400_BAD_REQUEST)
        with transaction.atomic():
            for posicion, pantalla_id in enumerate(ids, start=1):
                Pantalla.objects.filter(pk=pantalla_id).update(orden=posicion)
        return Response(self.get_serializer(self.get_queryset(), many=True).data)

    @action(detail=True, methods=["get"])
    def vista(self, request, pk=None):
        """Lo que se proyecta en esta pantalla. La página /pantalla/{id}/ lo consulta cada 5 s."""
        pantalla = self.get_object()
        # Marca que la TV está encendida (la gestión lo muestra como "en línea").
        Pantalla.objects.filter(pk=pantalla.pk).update(ultima_conexion=timezone.now())
        pantalla.refresh_from_db()
        datos = {"pantalla": self.get_serializer(pantalla).data, "generado_en": timezone.now(), "sin_asignar": False}
        if pantalla.tipo == Pantalla.Tipo.SIN_ASIGNAR:
            datos["sin_asignar"] = True
            return Response(datos)
        if pantalla.tipo == Pantalla.Tipo.EVENTO:
            if pantalla.evento is None:
                datos["sin_asignar"] = True
            else:
                datos["tablero"] = datos_tablero(pantalla.evento)
            return Response(datos)
        relacionados = ("torneo__disciplina", "espacio", "jugador_a__participante",
                        "jugador_b__participante", "resultado__ganador__participante")

        if pantalla.tipo == Pantalla.Tipo.MESA:
            espacio = pantalla.espacio
            if espacio is None:
                datos["sin_asignar"] = True
                return Response(datos)
            # Solo lo de eventos en curso: lo que está pasando hoy en esta mesa.
            partidas = Partida.objects.filter(
                espacio=espacio, torneo__evento__estado=Evento.Estado.EN_CURSO
            ).select_related(*relacionados)
            # Primero la que está en juego; si no hay, la que está llamada.
            activas = sorted(
                partidas.filter(estado__in=[Partida.Estado.EN_JUEGO, Partida.Estado.LLAMADA]),
                key=lambda p: (p.estado != Partida.Estado.EN_JUEGO, p.id),
            )
            siguientes = partidas.filter(estado=Partida.Estado.PENDIENTE).order_by("hora_programada", "id")[:5]
            ultimas = (
                partidas.filter(estado=Partida.Estado.FINALIZADA, jugador_b__isnull=False)
                .order_by("-hora_fin", "-id")[:5]
            )
            datos.update(
                espacio={"id": espacio.id, "nombre": espacio.nombre, "ubicacion": espacio.ubicacion, "tipo": espacio.tipo},
                actual=PartidaSerializer(activas[0]).data if activas else None,
                otras_activas=PartidaSerializer(activas[1:], many=True).data,
                siguientes=PartidaSerializer(siguientes, many=True).data,
                ultimas=PartidaSerializer(ultimas, many=True).data,
            )
            return Response(datos)

        torneo = pantalla.torneo
        if torneo is None:
            datos["sin_asignar"] = True
            return Response(datos)
        partidas = (
            torneo.partidas.filter(ronda=torneo.ronda_actual, jugador_b__isnull=False)
            .select_related(*relacionados)
            .order_by("hora_programada", "id")
        )
        datos.update(
            torneo=TorneoSerializer(torneo).data,
            tabla=datos_tabla(torneo),
            partidas=PartidaSerializer(partidas, many=True).data,
        )
        return Response(datos)


# --- Tablero (APIView conectada a mano con path) ---------------------------------------------------------

def datos_tablero(evento):
    """Todo lo del hall de un evento. Lo usan /tablero/ y las pantallas de tipo evento."""
    partidas = Partida.objects.filter(torneo__evento=evento).select_related(
        "torneo__disciplina", "espacio", "jugador_a__participante", "jugador_b__participante"
    )
    en_juego = partidas.filter(estado=Partida.Estado.EN_JUEGO).order_by("hora_inicio", "id")
    llamados = partidas.filter(estado=Partida.Estado.LLAMADA).order_by("hora_programada", "id")
    resultados = (
        ResultadoPartida.objects.filter(partida__torneo__evento=evento)
        .exclude(observaciones="Pase libre")
        .select_related("partida__torneo", "partida__jugador_a__participante",
                        "partida__jugador_b__participante", "ganador__participante")
        .order_by("-registrado_en", "-id")[:10]
    )
    rankings = []
    torneos_marca = evento.torneos.filter(
        formato=Torneo.Formato.MARCA, estado__in=[Torneo.Estado.EN_CURSO, Torneo.Estado.FINALIZADO]
    ).select_related("disciplina")
    for torneo in torneos_marca:
        rankings.append(
            {
                "torneo": torneo.id,
                "torneo_nombre": torneo.nombre,
                "estado": torneo.estado,
                "ronda": torneo.ronda_actual,
                "marca": servicios.descripcion_marca(torneo),
                "top": servicios.ranking_marca(torneo, torneo.ronda_actual)[:5],
            }
        )
    torneos = [
        {
            "id": t.id,
            "nombre": t.nombre,
            "estado": t.estado,
            "estado_nombre": t.get_estado_display(),
            "ronda_actual": t.ronda_actual,
            "campeon": servicios.campeon(t),
        }
        for t in evento.torneos.all()
    ]
    return {
        "evento": {"id": evento.id, "nombre": evento.nombre, "estado": evento.estado, "sede": evento.sede},
        "generado_en": timezone.now(),
        "en_juego": PartidaSerializer(en_juego, many=True).data,
        "llamados": PartidaSerializer(llamados, many=True).data,
        "ultimos_resultados": ResultadoPartidaSerializer(resultados, many=True).data,
        "rankings": rankings,
        "torneos": torneos,
    }


class TableroView(APIView):
    """Tablero del hall: todo lo que se proyecta, en una sola respuesta.

    GET /api/tablero/?evento=<id>
    Partidas en juego, llamados a mesa, últimos 10 resultados y el top 5 de
    cada torneo por marca. El front lo consulta cada 5 segundos.
    """

    def get(self, request):
        evento_id = filtro_entero(request, "evento")
        if evento_id is None:
            return Response({"evento": ["Indica el evento con ?evento=<id>."]}, status=status.HTTP_400_BAD_REQUEST)
        evento = get_object_or_404(Evento, pk=evento_id)
        return Response(datos_tablero(evento))
