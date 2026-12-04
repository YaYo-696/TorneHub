"""
Vistas de la API: un ModelViewSet por modelo (CRUD completo).

- Los filtros por query param van en get_queryset().
- Las reglas al borrar van en perform_destroy().
- Las operaciones de negocio van con @action. Lo que hacen por dentro
  (armar rondas, llamar partidas, calcular tablas) está en logica.py.
- TableroView es una APIView conectada a mano con path() en urls.py.

Mapa de acciones:
- eventos/{id}/panel/            centro de control del organizador (una sola petición)
- eventos/{id}/trabajo_juez/     todo lo que el juez tiene que cargar
- eventos/{id}/despachar/        llama a la mesa las partidas que pueden jugarse
- eventos/{id}/asistencia/       lista del portero
- eventos/{id}/registrar_ingreso/ y anular_ingreso/
- torneos/{id}/iniciar/, siguiente_ronda/, finalizar/, generar_pareos/, inscribir/, tabla/
- participantes/acceso/ (entrada a la app), por_rut/, {id}/agenda/
- inscripciones/{id}/check_in/
"""
from django.db import transaction
from django.db.models import Count, F, Q
from django.shortcuts import get_object_or_404
from django.utils import timezone
from rest_framework import status, viewsets
from rest_framework.decorators import action
from rest_framework.exceptions import NotFound, ValidationError
from rest_framework.response import Response
from rest_framework.throttling import ScopedRateThrottle
from rest_framework.views import APIView

from . import logica
from .acceso import crear_token, exigir_staff, pin_correcto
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
    AccesoSerializer,
    DisciplinaSerializer,
    EspacioSerializer,
    EventoSerializer,
    IngresoSerializer,
    InscripcionMasivaSerializer,
    InscripcionSerializer,
    IntentoSerializer,
    ParticipanteSerializer,
    PartidaSerializer,
    ResultadoPartidaSerializer,
    TorneoSerializer,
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


PARTIDAS_CON_NOMBRES = (
    "torneo__disciplina",
    "torneo__evento",
    "espacio",
    "jugador_a__participante",
    "jugador_b__participante",
    "resultado__ganador__participante",
)


def partida_corta(partida):
    """Una partida en pocas palabras (para el panel y la cola de espera)."""
    return {
        "id": partida.pk,
        "torneo": partida.torneo_id,
        "torneo_nombre": partida.torneo.nombre,
        "ronda": partida.ronda,
        "estado": partida.estado,
        "espacio_nombre": partida.espacio.nombre if partida.espacio else None,
        "jugador_a_nombre": partida.jugador_a.participante.nombre_completo,
        "jugador_b_nombre": partida.jugador_b.participante.nombre_completo if partida.jugador_b else None,
        "hora_inicio": fecha_local(partida.hora_inicio),
    }


# ---------------------------------------------------------------------------
# Eventos
# ---------------------------------------------------------------------------

class EventoViewSet(viewsets.ModelViewSet):
    """
    Eventos: la jornada que agrupa varios torneos en paralelo.

    Filtros: ?estado=planificado|en_curso|finalizado

    No se puede borrar un evento que tiene torneos (409).
    Acciones:
    - GET panel/: el centro de control del organizador en una sola petición.
    - GET trabajo_juez/: lo que el juez tiene que cargar (partidas y estaciones).
    - POST despachar/: llama a la mesa todo lo que se puede jugar ahora.
    - GET asistencia/, POST registrar_ingreso/ y POST anular_ingreso/: el portero.
    """

    queryset = Evento.objects.all()
    serializer_class = EventoSerializer

    def get_queryset(self):
        consulta = super().get_queryset()
        estado = param_texto(self.request, "estado")
        if estado:
            consulta = consulta.filter(estado=estado)
        return consulta

    # --- Organizador -------------------------------------------------------

    @action(detail=True, methods=["get"])
    def panel(self, request, pk=None):
        """
        GET /api/eventos/{id}/panel/

        Todo lo que necesita el organizador para dirigir la jornada:
        - resumen: jugadores que ingresaron, partidas en juego, mesas libres.
        - torneos: estado, avance de la ronda y el SIGUIENTE PASO en un botón.
        - mesas: cada mesa libre u ocupada, y por qué partida.
        - cola: partidas pendientes, las listas para llamar y el motivo de las que esperan.
        """
        evento = self.get_object()
        torneos = list(
            evento.torneos.select_related("disciplina")
            .annotate(
                total_confirmados=Count(
                    "inscripciones", filter=Q(inscripciones__estado=Inscripcion.Estado.CONFIRMADA)
                )
            )
            .order_by("nombre")
        )
        filas_torneos = []
        for torneo in torneos:
            progreso = logica.progreso_ronda(torneo)
            filas_torneos.append(
                {
                    "id": torneo.pk,
                    "nombre": torneo.nombre,
                    "disciplina_nombre": torneo.disciplina.nombre,
                    "tipo_competencia": torneo.disciplina.tipo_competencia,
                    "formato": torneo.formato,
                    "estado": torneo.estado,
                    "ronda_actual": torneo.ronda_actual,
                    "rondas_totales": torneo.rondas_totales,
                    "inscritos_confirmados": torneo.total_confirmados,
                    "cupo_maximo": torneo.cupo_maximo,
                    "progreso": progreso,
                    "siguiente": logica.siguiente_paso(torneo, progreso),
                    "campeon": logica.campeon_de(torneo),
                }
            )

        # Mesas: libres u ocupadas (una mesa se comparte entre eventos y torneos)
        activas = Partida.objects.filter(
            estado__in=logica.ESTADOS_ACTIVOS, espacio__isnull=False
        ).select_related(*PARTIDAS_CON_NOMBRES)
        por_mesa = {partida.espacio_id: partida for partida in activas}
        mesas = []
        for espacio in Espacio.objects.filter(activo=True).prefetch_related("disciplinas").order_by("nombre"):
            ocupada = por_mesa.get(espacio.pk)
            mesas.append(
                {
                    "id": espacio.pk,
                    "nombre": espacio.nombre,
                    "ubicacion": espacio.ubicacion,
                    "tipo": espacio.tipo,
                    "disciplinas_nombres": [d.nombre for d in espacio.disciplinas.all()],
                    "partida": partida_corta(ocupada) if ocupada else None,
                }
            )

        # Cola: lo que el despacho llamaría ahora y lo que espera (sin guardar nada)
        listas, en_espera = logica.despachar(evento, simular=True)
        cola = [{**partida_corta(p), "lista": True, "motivo": "Lista para llamar."} for p in listas]
        cola += [{**partida_corta(p), "lista": False, "motivo": motivo} for p, motivo in en_espera]

        # Asistencia: jugadores con alguna inscripción vigente en el evento
        vigentes = Inscripcion.objects.filter(
            torneo__evento=evento, participante__rol=Participante.Rol.JUGADOR
        ).exclude(estado=Inscripcion.Estado.CANCELADA)
        jugadores = set(vigentes.values_list("participante_id", flat=True))
        ingresados = set(vigentes.filter(check_in=True).values_list("participante_id", flat=True))

        partidas_evento = Partida.objects.filter(torneo__evento=evento)
        return Response(
            {
                "evento": EventoSerializer(evento).data,
                "generado_en": fecha_local(timezone.now()),
                "resumen": {
                    "jugadores": len(jugadores),
                    "ingresados": len(ingresados),
                    "en_juego": partidas_evento.filter(estado=Partida.Estado.EN_JUEGO).count(),
                    "llamadas": partidas_evento.filter(estado=Partida.Estado.LLAMADA).count(),
                    "pendientes": len(cola),
                    "mesas_libres": sum(1 for m in mesas if m["partida"] is None),
                    "mesas_total": len(mesas),
                },
                "torneos": filas_torneos,
                "mesas": mesas,
                "cola": cola,
            }
        )

    @action(detail=True, methods=["post"])
    def despachar(self, request, pk=None):
        """
        POST /api/eventos/{id}/despachar/

        Llama a la mesa las partidas pendientes que se pueden jugar ahora
        (los dos ingresaron, ninguno juega otra partida y hay mesa libre que
        acepta la disciplina). Responde las llamadas y las que siguen esperando.
        Con despacho_automatico=true esto ocurre solo cada vez que se libera una mesa.
        """
        evento = self.get_object()
        with transaction.atomic():
            llamadas, en_espera = logica.despachar(evento)
        return Response(
            {
                "llamadas": [partida_corta(p) for p in llamadas],
                "en_espera": [{**partida_corta(p), "motivo": motivo} for p, motivo in en_espera],
            }
        )

    # --- Juez --------------------------------------------------------------

    @action(detail=True, methods=["get"])
    def trabajo_juez(self, request, pk=None):
        """
        GET /api/eventos/{id}/trabajo_juez/

        Lo que el juez tiene que cargar, en una sola petición:
        - partidas: llamadas o en juego (con sus marcas, si son por marcas).
        - estaciones: torneos por marca en curso, con cada competidor y sus intentos
          (primero los que tienen menos intentos: el siguiente que tiene que pasar).
        - reglas: cómo se mide la marca de cada torneo (decimales, unidad, intentos...).
        """
        evento = self.get_object()
        partidas = (
            Partida.objects.filter(
                torneo__evento=evento, estado__in=logica.ESTADOS_ACTIVOS, jugador_b__isnull=False
            )
            .select_related(*PARTIDAS_CON_NOMBRES)
            .prefetch_related("intentos")
            .order_by("estado", "id")  # "en_juego" antes que "llamada" (orden alfabético)
        )
        torneos_en_curso = evento.torneos.filter(estado=Torneo.Estado.EN_CURSO).select_related("disciplina")

        estaciones = []
        reglas = {}
        for torneo in torneos_en_curso:
            marca = logica.datos_marca(torneo)
            if marca is None:
                continue
            reglas[torneo.pk] = marca
            if torneo.formato != Torneo.Formato.POR_MARCA:
                continue
            competidores = logica.ranking_marca(torneo, torneo.ronda_actual)
            # El que menos intentos lleva va primero; a igualdad, el orden del ranking
            competidores.sort(key=lambda fila: (len(fila["intentos"]), fila["posicion"]))
            estaciones.append(
                {
                    "torneo": torneo.pk,
                    "torneo_nombre": torneo.nombre,
                    "disciplina_nombre": torneo.disciplina.nombre,
                    "ronda": torneo.ronda_actual,
                    "marca": marca,
                    "competidores": competidores,
                }
            )

        return Response(
            {
                "evento": {"id": evento.pk, "nombre": evento.nombre},
                "partidas": PartidaSerializer(partidas, many=True).data,
                "estaciones": estaciones,
                "reglas": reglas,
            }
        )

    # --- Portero -----------------------------------------------------------

    @action(detail=True, methods=["get"])
    def asistencia(self, request, pk=None):
        """
        GET /api/eventos/{id}/asistencia/

        La lista del portero: los jugadores con inscripciones vigentes (no
        canceladas) en torneos de este evento, ordenados por nombre.
        "ingresado" es true si alguna de sus inscripciones ya tiene check_in.
        """
        evento = self.get_object()
        inscripciones = (
            Inscripcion.objects.filter(
                torneo__evento=evento, participante__rol=Participante.Rol.JUGADOR
            )
            .exclude(estado=Inscripcion.Estado.CANCELADA)
            .select_related("participante", "torneo")
            .order_by("participante__nombre_completo", "participante_id", "torneo__nombre")
        )

        # Un dict por persona; el orden de inserción ya viene por nombre
        personas = {}
        for inscripcion in inscripciones:
            participante = inscripcion.participante
            fila = personas.get(participante.pk)
            if fila is None:
                fila = {
                    "id": participante.pk,
                    "nombre_completo": participante.nombre_completo,
                    "rut": participante.rut,
                    "alias": participante.alias,
                    "activo": participante.activo,
                    "ingresado": False,
                    "torneos": [],
                }
                personas[participante.pk] = fila
            fila["torneos"].append(
                {
                    "inscripcion_id": inscripcion.pk,
                    "torneo": inscripcion.torneo_id,
                    "torneo_nombre": inscripcion.torneo.nombre,
                    "estado": inscripcion.estado,
                    "check_in": inscripcion.check_in,
                }
            )
            if inscripcion.check_in:
                fila["ingresado"] = True

        return Response(list(personas.values()))

    def _participante_de_la_peticion(self, request):
        """Lee {"participante": <id>} (cualquier otro cuerpo responde 400, nunca 500)."""
        exigir_staff(request, "registrar ingresos")
        entrada = IngresoSerializer(data=request.data)
        entrada.is_valid(raise_exception=True)
        participante = entrada.validated_data["participante"]
        if participante.rol != Participante.Rol.JUGADOR:
            raise ErrorNegocio(
                f"{participante.nombre_completo} es {participante.get_rol_display().lower()}: "
                "solo los jugadores registran ingreso."
            )
        return participante

    @action(detail=True, methods=["post"])
    def registrar_ingreso(self, request, pk=None):
        """
        POST /api/eventos/{id}/registrar_ingreso/   cuerpo: {"participante": <id>}

        El portero registra la llegada de un jugador a la jornada: se hace el
        check-in de todas sus inscripciones vigentes de este evento (se
        confirman las de torneos con inscripciones abiertas, respetando el cupo).
        Responde el detalle por torneo. Si no se pudo marcar ninguna, 400.
        Si el evento tiene despacho automático, sus partidas pendientes pueden
        ser llamadas a la mesa en ese mismo momento.
        """
        evento = self.get_object()
        participante = self._participante_de_la_peticion(request)
        if not participante.activo:
            raise ErrorNegocio(f"{participante.nombre_completo} está inactivo.")

        inscripciones = list(
            participante.inscripciones.filter(torneo__evento=evento)
            .exclude(estado=Inscripcion.Estado.CANCELADA)
            .select_related("torneo", "participante")
            .order_by("torneo__nombre")
        )
        if not inscripciones:
            raise ErrorNegocio(
                f'{participante.nombre_completo} no tiene inscripciones en "{evento.nombre}".'
            )
        if any(inscripcion.check_in for inscripcion in inscripciones):
            raise ErrorNegocio(f"{participante.nombre_completo} ya registró su ingreso.")

        detalle = []
        with transaction.atomic():
            for inscripcion in inscripciones:
                motivo = logica.hacer_check_in(inscripcion)
                detalle.append(
                    {
                        "inscripcion_id": inscripcion.pk,
                        "torneo": inscripcion.torneo_id,
                        "torneo_nombre": inscripcion.torneo.nombre,
                        "ok": motivo is None,
                        "detalle": motivo or "Confirmada",
                    }
                )
            if not any(fila["ok"] for fila in detalle):
                # hacer_check_in no guardó nada, así que no hay que deshacer
                motivos = "; ".join(f'{fila["torneo_nombre"]}: {fila["detalle"]}' for fila in detalle)
                raise ErrorNegocio(f"No se pudo registrar el ingreso. {motivos}")
            llamadas = logica.despachar_si_corresponde(evento)

        return Response(
            {
                "participante": participante.pk,
                "nombre_completo": participante.nombre_completo,
                "rut": participante.rut,
                "torneos": detalle,
                "llamadas": [partida_corta(p) for p in llamadas],
            }
        )

    @action(detail=True, methods=["post"])
    def anular_ingreso(self, request, pk=None):
        """
        POST /api/eventos/{id}/anular_ingreso/   cuerpo: {"participante": <id>}

        Deshace un ingreso marcado por error: quita el check_in de sus
        inscripciones del evento (siguen confirmadas). No se puede si ya está
        llamado o jugando una partida.
        """
        evento = self.get_object()
        participante = self._participante_de_la_peticion(request)
        inscripciones = participante.inscripciones.filter(torneo__evento=evento, check_in=True)
        if not inscripciones.exists():
            raise ErrorNegocio(f"{participante.nombre_completo} no tiene un ingreso registrado.")
        activa = logica.partida_activa_de(participante.pk)
        if activa is not None:
            raise ErrorNegocio(
                f"{participante.nombre_completo} ya está en una partida ({logica.describir_partida(activa)})."
            )
        cantidad = inscripciones.update(check_in=False)
        return Response(
            {
                "participante": participante.pk,
                "nombre_completo": participante.nombre_completo,
                "inscripciones": cantidad,
            }
        )


# ---------------------------------------------------------------------------
# Disciplinas
# ---------------------------------------------------------------------------

class DisciplinaViewSet(viewsets.ModelViewSet):
    """
    Disciplinas: qué se juega y cómo se decide. No hay ninguna fija: se
    decide por resultado (alguien gana la partida) o por marcas (cada uno
    registra intentos y gana la marca menor o la mayor, según gana_menor).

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


# ---------------------------------------------------------------------------
# Torneos
# ---------------------------------------------------------------------------

class TorneoViewSet(viewsets.ModelViewSet):
    """
    Torneos de un evento.

    Filtros: ?evento=<id>  ?estado=<estado>  ?disciplina=<id>

    El estado solo cambia por edición entre borrador e inscripciones_abiertas.
    Acciones: POST iniciar/, siguiente_ronda/, finalizar/ (solo por puntos),
    generar_pareos/ (solo por puntos), inscribir/ (varios a la vez) y GET tabla/.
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

    def _respuesta(self, torneo, creadas=None):
        """Respuesta de las acciones: el torneo, su campeón y las partidas que se crearon."""
        torneo.refresh_from_db()
        datos = dict(TorneoSerializer(torneo).data)
        datos["campeon"] = logica.campeon_de(torneo)
        datos["partidas_creadas"] = [partida.pk for partida in creadas or []]
        return Response(datos)

    @action(detail=True, methods=["post"])
    def iniciar(self, request, pk=None):
        """
        POST /api/torneos/{id}/iniciar/

        Pide inscripciones abiertas y al menos 2 confirmados. Deja el torneo
        en curso, en la ronda 1, y arma la ronda:
        - Eliminación directa: la semilla 1 juega contra la última, la 2 contra
          la penúltima... Si son impares, la semilla 1 recibe el bye.
        - Por puntos: la mitad de arriba contra la de abajo (ver logica.pareos_por_puntos).
        - Por marca: no hay partidas; cada uno carga sus intentos.
        Si el evento tiene despacho automático, las partidas salen llamadas a las mesas libres.
        """
        torneo = self.get_object()
        if torneo.estado != Torneo.Estado.INSCRIPCIONES_ABIERTAS:
            raise ErrorNegocio(
                f"Solo se inicia un torneo con las inscripciones abiertas "
                f"(está {torneo.get_estado_display().lower()})."
            )

        confirmados = logica.ordenar_por_semilla(
            torneo.inscripciones.filter(estado=Inscripcion.Estado.CONFIRMADA).select_related("participante")
        )
        if len(confirmados) < 2:
            raise ErrorNegocio(
                f"Hacen falta al menos 2 inscritos confirmados (hay {len(confirmados)})."
            )

        creadas = []
        with transaction.atomic():
            torneo.estado = Torneo.Estado.EN_CURSO
            torneo.ronda_actual = 1
            torneo.save(update_fields=["estado", "ronda_actual"])
            if torneo.formato == Torneo.Formato.ELIMINACION_DIRECTA:
                creadas = logica.crear_ronda_eliminacion(torneo, 1, confirmados)
            elif torneo.formato == Torneo.Formato.POR_PUNTOS:
                creadas = logica.pareos_por_puntos(torneo)
            logica.despachar_si_corresponde(torneo.evento)

        return self._respuesta(torneo, creadas)

    @action(detail=True, methods=["post"])
    def siguiente_ronda(self, request, pk=None):
        """
        POST /api/torneos/{id}/siguiente_ronda/

        - Eliminación: todas las partidas de la ronda finalizadas. Los ganadores
          se vuelven a cruzar mejor contra peor (bye al mejor si son impares).
          Si queda uno solo, el torneo se finaliza y ese es el campeón.
        - Por puntos: todas las partidas finalizadas. Si era la última ronda
          (rondas_totales), el torneo termina; si no, se arman los pareos de
          la siguiente según la tabla.
        - Por marca: todos los que siguen en carrera tienen sus N intentos.
          Pasan los mejores `clasifican_por_ronda`. Si los que corrieron la
          ronda eran `clasifican_por_ronda` o menos, esa era la final.
        """
        torneo = self.get_object()
        if torneo.estado != Torneo.Estado.EN_CURSO:
            raise ErrorNegocio("El torneo no está en curso.")

        with transaction.atomic():
            if torneo.formato == Torneo.Formato.POR_MARCA:
                creadas = self._avanzar_marca(torneo)
            else:
                creadas = self._avanzar_enfrentamiento(torneo)
            logica.despachar_si_corresponde(torneo.evento)

        return self._respuesta(torneo, creadas)

    @action(detail=True, methods=["post"])
    def finalizar(self, request, pk=None):
        """
        POST /api/torneos/{id}/finalizar/

        Cierra un torneo por puntos antes de tiempo (o uno sin rondas_totales).
        Exige que no quede ninguna partida de la ronda actual sin terminar.
        El campeón es el primero de la tabla. Los torneos de eliminación y por
        marca se cierran solos con siguiente_ronda.
        """
        torneo = self.get_object()
        if torneo.formato != Torneo.Formato.POR_PUNTOS:
            raise ErrorNegocio(
                "Solo los torneos por puntos se cierran con finalizar; los de eliminación "
                "y por marca se cierran solos con siguiente_ronda."
            )
        if torneo.estado != Torneo.Estado.EN_CURSO:
            raise ErrorNegocio("El torneo no está en curso.")
        self._exigir_ronda_terminada(torneo)

        torneo.estado = Torneo.Estado.FINALIZADO
        torneo.save(update_fields=["estado"])
        return self._respuesta(torneo)

    @action(detail=True, methods=["post"])
    def generar_pareos(self, request, pk=None):
        """
        POST /api/torneos/{id}/generar_pareos/

        Solo por puntos: arma las partidas de la ronda actual para los
        confirmados que todavía no tienen una (por ejemplo, después de borrar
        un pareo o de crear algunos a mano). Responde 400 si no queda nadie.
        """
        torneo = self.get_object()
        if torneo.formato != Torneo.Formato.POR_PUNTOS:
            raise ErrorNegocio("Los pareos automáticos son de los torneos por puntos.")
        if torneo.estado != Torneo.Estado.EN_CURSO:
            raise ErrorNegocio("El torneo no está en curso.")
        with transaction.atomic():
            creadas = logica.pareos_por_puntos(torneo)
            if not creadas:
                raise ErrorNegocio(f"Todos los confirmados ya tienen partida en la ronda {torneo.ronda_actual}.")
            logica.despachar_si_corresponde(torneo.evento)
        return self._respuesta(torneo, creadas)

    @action(detail=True, methods=["post"])
    def inscribir(self, request, pk=None):
        """
        POST /api/torneos/{id}/inscribir/   cuerpo: {"participantes": [1, 2, 3], "confirmar": true}

        Inscribe a varios de una vez. Cada uno pasa por las mismas reglas que
        POST /inscripciones/ (jugador activo, sin repetir, con cupo). Responde
        el resultado de cada uno; los que fallan no impiden a los demás.
        """
        torneo = self.get_object()
        entrada = InscripcionMasivaSerializer(data=request.data)
        entrada.is_valid(raise_exception=True)
        estado = (
            Inscripcion.Estado.CONFIRMADA if entrada.validated_data["confirmar"] else Inscripcion.Estado.PENDIENTE
        )

        detalle = []
        for participante_id in dict.fromkeys(entrada.validated_data["participantes"]):  # sin repetidos
            serializer = InscripcionSerializer(
                data={"torneo": torneo.pk, "participante": participante_id, "estado": estado}
            )
            if serializer.is_valid():
                inscripcion = serializer.save()
                detalle.append({"participante": participante_id, "ok": True,
                                "inscripcion_id": inscripcion.pk, "detalle": "Inscrito"})
            else:
                textos = [str(m) for mensajes in serializer.errors.values() for m in mensajes]
                detalle.append({"participante": participante_id, "ok": False,
                                "inscripcion_id": None, "detalle": " ".join(textos)})

        return Response(
            {
                "torneo": torneo.pk,
                "inscritos": sum(1 for fila in detalle if fila["ok"]),
                "detalle": detalle,
            }
        )

    # --- Avance de ronda ---------------------------------------------------

    def _exigir_ronda_terminada(self, torneo):
        sin_terminar = torneo.partidas.filter(ronda=torneo.ronda_actual).exclude(
            estado=Partida.Estado.FINALIZADA
        ).count()
        if sin_terminar:
            raise ErrorNegocio(
                f"Faltan {sin_terminar} partida(s) por terminar en la ronda {torneo.ronda_actual}."
            )

    def _avanzar_enfrentamiento(self, torneo):
        ronda = torneo.ronda_actual
        partidas = list(
            torneo.partidas.filter(ronda=ronda).select_related("resultado__ganador").order_by("id")
        )
        if not partidas:
            raise ErrorNegocio(f"La ronda {ronda} no tiene partidas.")
        self._exigir_ronda_terminada(torneo)

        if torneo.formato == Torneo.Formato.POR_PUNTOS:
            if torneo.rondas_totales and ronda >= torneo.rondas_totales:
                torneo.estado = Torneo.Estado.FINALIZADO
                torneo.save(update_fields=["estado"])
                return []
            torneo.ronda_actual = ronda + 1
            torneo.save(update_fields=["ronda_actual"])
            return logica.pareos_por_puntos(torneo)

        # Eliminación directa: pasan los ganadores, en el orden del cuadro
        ganadores = [p.resultado.ganador for p in partidas]
        if any(g is None for g in ganadores):
            raise ErrorNegocio(
                "Hay una partida de eliminación sin ganador (empate): corrige su resultado."
            )
        if len(ganadores) == 1:
            torneo.estado = Torneo.Estado.FINALIZADO
            torneo.save(update_fields=["estado"])
            return []

        nueva = ronda + 1
        Inscripcion.objects.filter(pk__in=[g.pk for g in ganadores]).update(ronda_alcanzada=nueva)
        torneo.ronda_actual = nueva
        torneo.save(update_fields=["ronda_actual"])
        return logica.crear_ronda_eliminacion(torneo, nueva, ganadores)

    def _avanzar_marca(self, torneo):
        ronda = torneo.ronda_actual
        necesarios = torneo.intentos
        ranking = logica.ranking_marca(torneo, ronda)

        # Primero: todos los que siguen en carrera completaron sus intentos
        faltan = [
            f'{fila["participante_nombre"]} ({len(fila["intentos"])}/{necesarios})'
            for fila in ranking
            if not fila["completo"]
        ]
        if faltan:
            raise ErrorNegocio("Faltan intentos de: " + ", ".join(faltan) + ".")

        # Era la final: corrieron clasifican_por_ronda o menos
        if len(ranking) <= torneo.clasifican_por_ronda:
            torneo.estado = Torneo.Estado.FINALIZADO
            torneo.save(update_fields=["estado"])
            return []

        nueva = ronda + 1
        clasificados = [fila["inscripcion"] for fila in ranking[: torneo.clasifican_por_ronda]]
        Inscripcion.objects.filter(pk__in=clasificados).update(ronda_alcanzada=nueva)
        torneo.ronda_actual = nueva
        torneo.save(update_fields=["ronda_actual"])
        return []

    @action(detail=True, methods=["get"])
    def tabla(self, request, pk=None):
        """
        GET /api/torneos/{id}/tabla/

        - Por puntos: posiciones con PJ, G, E, P y Pts.
        - Eliminación: partidas agrupadas por ronda (para dibujar el cuadro).
        - Por marca: ranking de la ronda (?ronda=, por defecto la actual).
        En todos viene "campeon" (null mientras el torneo no termina). En las
        disciplinas por marcas viene también "marca": cómo se calcula.
        """
        torneo = self.get_object()
        base = {
            "torneo": torneo.pk,
            "torneo_nombre": torneo.nombre,
            "tipo_competencia": torneo.disciplina.tipo_competencia,
            "formato": torneo.formato,
            "estado": torneo.estado,
            "ronda_actual": torneo.ronda_actual,
            "rondas_totales": torneo.rondas_totales,
            "campeon": logica.campeon_de(torneo),
            "marca": logica.datos_marca(torneo),
        }

        if torneo.formato == Torneo.Formato.POR_PUNTOS:
            base["filas"] = logica.tabla_por_puntos(torneo)
            return Response(base)

        if torneo.formato == Torneo.Formato.ELIMINACION_DIRECTA:
            partidas = (
                torneo.partidas.select_related(*PARTIDAS_CON_NOMBRES)
                .prefetch_related("intentos")
                .order_by("ronda", "id")
            )
            rondas = {}
            for partida in partidas:
                rondas.setdefault(partida.ronda, []).append(partida)
            base["rondas"] = [
                {"ronda": numero, "partidas": PartidaSerializer(lista, many=True).data}
                for numero, lista in sorted(rondas.items())
            ]
            return Response(base)

        # Por marca
        base["clasifican_por_ronda"] = torneo.clasifican_por_ronda
        if torneo.ronda_actual == 0:
            base.update({"ronda": 0, "filas": []})
            return Response(base)
        ronda = param_entero(request, "ronda") or torneo.ronda_actual
        if ronda < 1 or ronda > torneo.ronda_actual:
            raise ValidationError({"ronda": [f"La ronda va de 1 a {torneo.ronda_actual}."]})
        base["ronda"] = ronda
        base["filas"] = logica.ranking_marca(torneo, ronda)
        return Response(base)


# ---------------------------------------------------------------------------
# Participantes
# ---------------------------------------------------------------------------

class ParticipanteViewSet(viewsets.ModelViewSet):
    """
    Participantes: toda persona de la jornada (jugador, juez o portero).

    Filtros: ?search=<texto> busca en el nombre, el alias o el RUT (con o sin puntos).
             ?rol=jugador|juez|portero  ?activo=true|false

    No se puede borrar a alguien con inscripciones (409): se marca activo=false.
    Acciones: POST acceso/ (entrar a la app), GET por_rut/ y GET {id}/agenda/.
    """

    queryset = Participante.objects.all()
    serializer_class = ParticipanteSerializer
    # Lo usa ScopedRateThrottle solo en la acción acceso (ver el @action)
    throttle_scope = None

    def get_queryset(self):
        consulta = super().get_queryset()
        buscar = param_texto(self.request, "search")
        if buscar:
            rut_sin_puntos = buscar.replace(".", "")
            consulta = consulta.filter(
                Q(nombre_completo__icontains=buscar)
                | Q(alias__icontains=buscar)
                | Q(rut__icontains=rut_sin_puntos)
            )
        rol = param_texto(self.request, "rol")
        if rol:
            consulta = consulta.filter(rol=rol)
        activo = param_booleano(self.request, "activo")
        if activo is not None:
            consulta = consulta.filter(activo=activo)
        return consulta

    @action(
        detail=False,
        methods=["post"],
        throttle_classes=[ScopedRateThrottle],
        throttle_scope="acceso",
    )
    def acceso(self, request):
        """
        POST /api/participantes/acceso/   cuerpo: {"rut": "12.345.678-5", "pin": "1234"}

        La entrada a la app móvil. Los jugadores entran solo con el RUT; los
        jueces y porteros, además, con su PIN. Responde el participante (con su
        rol, que decide qué pantallas ve) y un token para las siguientes
        peticiones (ver acceso.py). Si falta el PIN responde 400 con el error en
        "pin": así la app sabe que tiene que pedirlo. Máximo 20 intentos por minuto.
        """
        entrada = AccesoSerializer(data=request.data)
        entrada.is_valid(raise_exception=True)
        rut = entrada.validated_data["rut"]
        participante = Participante.objects.filter(rut=rut).first()
        if participante is None:
            raise NotFound("RUT no registrado. Acércate a la organización.")
        if not participante.activo:
            raise ErrorNegocio("Tu acceso está desactivado. Acércate a la organización.")

        if participante.es_staff:
            pin = entrada.validated_data.get("pin", "")
            if not pin:
                raise ValidationError({"pin": [f"Ingresa tu PIN de {participante.get_rol_display().lower()}."]})
            if not pin_correcto(participante, pin):
                raise ValidationError({"pin": ["PIN incorrecto."]})

        return Response(
            {
                "participante": ParticipanteSerializer(participante).data,
                "token": crear_token(participante),
            }
        )

    @action(detail=False, methods=["get"])
    def por_rut(self, request):
        """
        GET /api/participantes/por_rut/?rut=12.345.678-5

        Devuelve el participante con ese RUT (con o sin puntos), o 404.
        Lo usa el front para buscar rápido; la app entra con POST acceso/.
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
            partidas,
            key=lambda p: (prioridad[p.estado], p.hora_programada or p.torneo.evento.fecha_inicio, p.pk),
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

        llamado = next((p for p in lista_partidas if p["estado"] != Partida.Estado.PENDIENTE), None)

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
                        "ronda_torneo": inscripcion.torneo.ronda_actual,
                        "estado": inscripcion.estado,
                        "check_in": inscripcion.check_in,
                        "ronda_alcanzada": inscripcion.ronda_alcanzada,
                        "campeon": logica.campeon_de(inscripcion.torneo),
                    }
                    for inscripcion in inscripciones
                ],
            }
        )


# ---------------------------------------------------------------------------
# Inscripciones
# ---------------------------------------------------------------------------

class InscripcionViewSet(viewsets.ModelViewSet):
    """
    Inscripciones de participantes en torneos.

    Filtros: ?torneo=<id>  ?participante=<id>  ?estado=pendiente|confirmada|cancelada

    No se puede borrar una inscripción que ya jugó partidas (409).
    Para inscribir a varios de una vez: POST /torneos/{id}/inscribir/.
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

        Check-in de UN torneo (lo usa el front): marca la asistencia y deja la
        inscripción confirmada, respetando el cupo. El portero de la app usa
        eventos/{id}/registrar_ingreso/, que hace lo mismo con todos los
        torneos de la jornada.
        """
        inscripcion = self.get_object()
        with transaction.atomic():
            motivo = logica.hacer_check_in(inscripcion)
            if motivo:
                raise ErrorNegocio(motivo)
            logica.despachar_si_corresponde(inscripcion.torneo.evento)
        return Response(self.get_serializer(inscripcion).data)


# ---------------------------------------------------------------------------
# Espacios
# ---------------------------------------------------------------------------

class EspacioViewSet(viewsets.ModelViewSet):
    """
    Espacios: donde se juega (mesas, estaciones, consolas...). El tipo es texto libre.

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


# ---------------------------------------------------------------------------
# Partidas, resultados e intentos
# ---------------------------------------------------------------------------

class PartidaViewSet(viewsets.ModelViewSet):
    """
    Partidas 1 vs 1 de los torneos de eliminación y por puntos.

    Filtros: ?torneo=<id>  ?evento=<id>  ?ronda=<n>  ?estado=<estado>  ?espacio=<id>

    Estados: pendiente → llamada → en_juego → finalizada (esta última la pone
    el resultado). Un jugador no puede estar llamado o jugando en dos partidas
    a la vez, aunque sean de torneos distintos, y juega una sola partida por ronda.
    Las acciones iniciar, siguiente_ronda y generar_pareos crean las partidas
    solas; con el despacho automático, también las llaman a las mesas libres.
    """

    queryset = Partida.objects.all()
    serializer_class = PartidaSerializer

    def get_queryset(self):
        consulta = (
            super()
            .get_queryset()
            .select_related(*PARTIDAS_CON_NOMBRES)
            .prefetch_related("intentos")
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

    Al crear el resultado la partida pasa a finalizada (y, con despacho
    automático, se llama a la siguiente). Solo se corrige o borra durante la
    ronda actual; al borrarlo, la partida vuelve a en_juego si su mesa y sus
    jugadores siguen libres. En las disciplinas por marcas el resultado lo pone
    la API al completar los intentos; a mano solo se registra un desempate.
    Con sesión de la app, registrado_por es el juez que entró (los jugadores no pueden).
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

    def perform_create(self, serializer):
        exigir_staff(self.request, "registrar resultados")
        serializer.save()

    def perform_update(self, serializer):
        exigir_staff(self.request, "corregir resultados")
        serializer.save()

    def perform_destroy(self, instance):
        exigir_staff(self.request, "borrar resultados")
        verificar_resultado_editable(instance)
        partida = instance.partida
        if partida.torneo.disciplina.es_marca and not logica.empate_de_marcas(partida):
            raise ErrorNegocio(
                "Este resultado lo calculó la API con las marcas: para cambiarlo, "
                "corrige o borra los intentos de la partida."
            )
        with transaction.atomic():
            instance.delete()
            logica.reabrir_partida(partida)


class IntentoViewSet(viewsets.ModelViewSet):
    """
    Intentos con marca (solo disciplinas por marcas).

    Filtros: ?torneo=<id>  ?ronda=<n>  ?inscripcion=<id>  ?partida=<id>

    - Torneo por_marca: van sin partida y arman el ranking de la ronda.
    - Eliminación o por puntos: van con su partida y la deciden.
    valor va en la escala de la disciplina (con 2 decimales, 1234 = 12.34);
    un intento nulo va sin valor. Solo se corrigen o borran en la ronda actual.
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
        partida = param_entero(self.request, "partida")
        if torneo is not None:
            consulta = consulta.filter(inscripcion__torneo_id=torneo)
        if ronda is not None:
            consulta = consulta.filter(ronda=ronda)
        if inscripcion is not None:
            consulta = consulta.filter(inscripcion_id=inscripcion)
        if partida is not None:
            consulta = consulta.filter(partida_id=partida)
        return consulta

    def perform_create(self, serializer):
        exigir_staff(self.request, "registrar intentos")
        serializer.save()

    def perform_update(self, serializer):
        exigir_staff(self.request, "corregir intentos")
        serializer.save()

    def perform_destroy(self, instance):
        exigir_staff(self.request, "borrar intentos")
        verificar_intento_editable(instance)
        with transaction.atomic():
            partida = instance.partida
            instance.delete()
            if partida is not None:
                # Le falta un intento: si estaba decidida, vuelve a en juego
                logica.decidir_por_marcas(partida, instance.registrado_por)


# ---------------------------------------------------------------------------
# Tablero público (APIView conectada a mano con path(), no con el router)
# ---------------------------------------------------------------------------

class TableroView(APIView):
    """
    GET /api/tablero/?evento=<id>

    Todo lo que muestra la pantalla del hall, en una sola respuesta, para
    consultarlo cada 5 segundos (polling):
    - llamados: partidas llamadas a mesa (los jugadores tienen que acercarse).
    - en_juego: partidas que se están jugando.
    - proximas: las siguientes partidas pendientes de la ronda actual.
    - ultimos_resultados: los 10 últimos resultados (sin pases libres).
    - rankings_marca: top 5 de cada torneo por marca, en su ronda actual.
    - campeones: los torneos del evento que ya terminaron.

    Es una APIView y no un ViewSet porque no corresponde a un modelo: junta
    datos de Partida, ResultadoPartida, Inscripcion, Intento y Torneo.
    """

    def get(self, request):
        evento_id = param_entero(request, "evento")
        if evento_id is None:
            raise ValidationError({"evento": ["Indica el evento: /api/tablero/?evento=<id>"]})
        evento = get_object_or_404(Evento, pk=evento_id)

        partidas = (
            Partida.objects.filter(torneo__evento=evento)
            .select_related(*PARTIDAS_CON_NOMBRES)
            .prefetch_related("intentos")
        )
        en_juego = partidas.filter(estado=Partida.Estado.EN_JUEGO).order_by("hora_inicio", "id")
        llamados = partidas.filter(estado=Partida.Estado.LLAMADA).order_by("id")
        proximas = partidas.filter(
            estado=Partida.Estado.PENDIENTE,
            torneo__estado=Torneo.Estado.EN_CURSO,
            ronda=F("torneo__ronda_actual"),
        ).order_by(F("hora_programada").asc(nulls_last=True), "id")[:8]

        ultimos = (
            ResultadoPartida.objects.filter(
                partida__torneo__evento=evento, partida__jugador_b__isnull=False
            )
            .select_related(
                "partida__torneo__disciplina",
                "partida__jugador_a__participante",
                "partida__jugador_b__participante",
                "ganador__participante",
            )
            .order_by("-registrado_en", "-id")[:10]
        )

        rankings = []
        campeones = []
        for torneo in evento.torneos.select_related("disciplina").order_by("nombre"):
            if torneo.estado == Torneo.Estado.FINALIZADO:
                campeones.append(
                    {"torneo": torneo.pk, "torneo_nombre": torneo.nombre,
                     "campeon": logica.campeon_de(torneo)}
                )
            if torneo.formato == Torneo.Formato.POR_MARCA and torneo.estado in (
                Torneo.Estado.EN_CURSO, Torneo.Estado.FINALIZADO
            ):
                rankings.append(
                    {
                        "torneo": torneo.pk,
                        "torneo_nombre": torneo.nombre,
                        "disciplina_nombre": torneo.disciplina.nombre,
                        "marca": logica.datos_marca(torneo),
                        "estado": torneo.estado,
                        "ronda": torneo.ronda_actual,
                        "top": logica.ranking_marca(torneo, torneo.ronda_actual)[:5],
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
                "llamados": PartidaSerializer(llamados, many=True).data,
                "en_juego": PartidaSerializer(en_juego, many=True).data,
                "proximas": PartidaSerializer(proximas, many=True).data,
                "ultimos_resultados": ResultadoPartidaSerializer(ultimos, many=True).data,
                "rankings_marca": rankings,
                "campeones": campeones,
            },
            status=status.HTTP_200_OK,
        )
