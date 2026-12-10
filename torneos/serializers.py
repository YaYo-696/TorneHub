"""Serializers: convierten modelos <-> JSON y validan las reglas de negocio.

- Se escribe con ids y se lee con nombres planos (``*_nombre``).
- ``fields`` siempre explícitos (nunca "__all__").
- En ``validate()`` se combina ``data`` con ``self.instance`` (función ``valor``)
  para que un PATCH parcial se valide igual que un POST.
"""

from django.db import transaction
from django.db.models import Q
from django.utils import timezone
from rest_framework import serializers

from . import marcas, servicios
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


def valor(serializer, data, campo, por_defecto=None):
    """El valor que tendrá el campo después de guardar: el nuevo o el actual."""
    if campo in data:
        return data[campo]
    if serializer.instance is not None:
        return getattr(serializer.instance, campo)
    return por_defecto


# --- Evento ---------------------------------------------------------------------

class EventoSerializer(serializers.ModelSerializer):
    estado_nombre = serializers.CharField(source="get_estado_display", read_only=True)
    cantidad_torneos = serializers.IntegerField(source="torneos.count", read_only=True)

    class Meta:
        model = Evento
        fields = [
            "id", "nombre", "sede", "fecha_inicio", "fecha_fin", "descripcion",
            "estado", "estado_nombre", "cantidad_torneos",
        ]

    def validate(self, data):
        inicio = valor(self, data, "fecha_inicio")
        fin = valor(self, data, "fecha_fin")
        if inicio and fin and fin <= inicio:
            raise serializers.ValidationError(
                {"fecha_fin": "La fecha de término tiene que ser posterior a la de inicio."}
            )
        return data


# --- Disciplina -----------------------------------------------------------------

class DisciplinaSerializer(serializers.ModelSerializer):
    tipo_competencia_nombre = serializers.CharField(source="get_tipo_competencia_display", read_only=True)
    cantidad_torneos = serializers.IntegerField(source="torneos.count", read_only=True)

    class Meta:
        model = Disciplina
        fields = [
            "id", "nombre", "tipo_competencia", "tipo_competencia_nombre", "permite_empate",
            "gana_menor", "unidad", "decimales", "penalizacion", "reglas", "activa",
            "cantidad_torneos",
        ]

    def validate_decimales(self, value):
        if value > 3:
            raise serializers.ValidationError("Los decimales van de 0 a 3.")
        return value

    def validate(self, data):
        tipo = valor(self, data, "tipo_competencia", Disciplina.Tipo.ENFRENTAMIENTO)
        if tipo == Disciplina.Tipo.ENFRENTAMIENTO:
            # unidad, decimales y penalización solo se usan en disciplinas por marcas.
            data["unidad"] = ""
            data["decimales"] = 0
            data["penalizacion"] = 0

        if self.instance is not None and self.instance.torneos.exists():
            errores = {}
            for campo in ("tipo_competencia", "gana_menor", "decimales", "penalizacion"):
                if campo in data and data[campo] != getattr(self.instance, campo):
                    errores[campo] = (
                        "No se puede cambiar: la disciplina ya tiene torneos y "
                        "cambiaría cómo se leen las marcas guardadas."
                    )
            if errores:
                raise serializers.ValidationError(errores)
        return data


# --- Torneo ------------------------------------------------------------------------

class TorneoSerializer(serializers.ModelSerializer):
    evento_nombre = serializers.CharField(source="evento.nombre", read_only=True)
    disciplina_nombre = serializers.CharField(source="disciplina.nombre", read_only=True)
    tipo_competencia = serializers.CharField(source="disciplina.tipo_competencia", read_only=True)
    formato_nombre = serializers.CharField(source="get_formato_display", read_only=True)
    estado_nombre = serializers.CharField(source="get_estado_display", read_only=True)
    inscritos = serializers.SerializerMethodField()
    confirmados = serializers.SerializerMethodField()
    marca = serializers.SerializerMethodField()

    class Meta:
        model = Torneo
        fields = [
            "id", "evento", "evento_nombre", "disciplina", "disciplina_nombre", "tipo_competencia",
            "nombre", "formato", "formato_nombre", "cupo_maximo", "estado", "estado_nombre",
            "ronda_actual", "clasifican_por_ronda", "intentos", "descartar_mejores",
            "descartar_peores", "inscritos", "confirmados", "marca",
        ]
        read_only_fields = ["ronda_actual"]

    def get_inscritos(self, obj):
        return obj.inscripciones.exclude(estado=Inscripcion.Estado.CANCELADA).count()

    def get_confirmados(self, obj):
        return obj.inscripciones.filter(estado=Inscripcion.Estado.CONFIRMADA).count()

    def get_marca(self, obj):
        return servicios.descripcion_marca(obj)

    def validate_cupo_maximo(self, value):
        if value < 2:
            raise serializers.ValidationError("El cupo mínimo es 2.")
        if self.instance is not None:
            confirmados = self.instance.inscripciones.filter(estado=Inscripcion.Estado.CONFIRMADA).count()
            if value < confirmados:
                raise serializers.ValidationError(f"Ya hay {confirmados} confirmados: el cupo no puede ser menor.")
        return value

    def validate(self, data):
        errores = {}
        disciplina = valor(self, data, "disciplina")
        formato = valor(self, data, "formato")
        intentos = valor(self, data, "intentos")
        mejores = valor(self, data, "descartar_mejores", 0) or 0
        peores = valor(self, data, "descartar_peores", 0) or 0
        clasifican = valor(self, data, "clasifican_por_ronda")

        if disciplina is not None and formato == Torneo.Formato.MARCA and not disciplina.es_por_marcas:
            errores["formato"] = "El formato por marca solo sirve para disciplinas por marcas."

        if disciplina is not None and disciplina.es_por_marcas:
            if not intentos:
                errores["intentos"] = "Indica cuántos intentos tiene cada competidor."
            elif mejores + peores >= intentos:
                errores["descartar_peores"] = "Los descartes (mejores + peores) tienen que ser menos que los intentos."
        elif disciplina is not None:
            if intentos:
                errores["intentos"] = "Los intentos solo se usan en disciplinas por marcas."
            if mejores or peores:
                errores["descartar_mejores"] = "Los descartes solo se usan en disciplinas por marcas."

        if formato == Torneo.Formato.MARCA:
            if not clasifican:
                errores["clasifican_por_ronda"] = "Indica cuántos clasifican a la ronda siguiente."
        elif clasifican:
            errores["clasifican_por_ronda"] = "Solo se usa en el formato por marca."

        # Estados: a mano solo borrador <-> inscripciones abiertas.
        if "estado" in data:
            nuevo = data["estado"]
            actual = self.instance.estado if self.instance is not None else None
            manuales = (Torneo.Estado.BORRADOR, Torneo.Estado.INSCRIPCIONES)
            if nuevo != actual and (nuevo not in manuales or (actual is not None and actual not in manuales)):
                errores["estado"] = (
                    "A mano solo se cambia entre borrador e inscripciones abiertas. "
                    "Para iniciar o terminar usa las acciones iniciar, siguiente_ronda y finalizar."
                )

        # Con el torneo en curso no se cambian las reglas del juego.
        if self.instance is not None and self.instance.estado in (Torneo.Estado.EN_CURSO, Torneo.Estado.FINALIZADO):
            for campo in ("disciplina", "formato", "intentos", "descartar_mejores", "descartar_peores"):
                if campo in data and data[campo] != getattr(self.instance, campo):
                    errores[campo] = "No se puede cambiar: el torneo ya comenzó."

        if errores:
            raise serializers.ValidationError(errores)
        return data


# --- Participante --------------------------------------------------------------------

class ParticipanteSerializer(serializers.ModelSerializer):
    rol_nombre = serializers.CharField(source="get_rol_display", read_only=True)

    class Meta:
        model = Participante
        fields = [
            "id", "nombre_completo", "rut", "correo", "rol", "rol_nombre", "carrera",
            "alias", "telefono", "activo",
        ]
        # La unicidad del RUT se revisa en validate_rut, después de normalizarlo.
        extra_kwargs = {"rut": {"validators": []}}

    def validate_rut(self, value):
        try:
            rut = normalizar_rut(value)
        except ValueError as error:
            raise serializers.ValidationError(str(error))
        repetidos = Participante.objects.filter(rut=rut)
        if self.instance is not None:
            repetidos = repetidos.exclude(pk=self.instance.pk)
        if repetidos.exists():
            raise serializers.ValidationError("Ya existe un participante con este RUT.")
        return rut

    def validate_rol(self, value):
        instancia = self.instance
        if (
            instancia is not None
            and instancia.rol == Participante.Rol.JUGADOR
            and value != Participante.Rol.JUGADOR
            and instancia.inscripciones.exclude(estado=Inscripcion.Estado.CANCELADA).exists()
        ):
            raise serializers.ValidationError(
                "Este jugador tiene inscripciones vigentes: cancélalas antes de cambiarle el rol."
            )
        return value


# --- Inscripción ----------------------------------------------------------------------

class InscripcionSerializer(serializers.ModelSerializer):
    torneo_nombre = serializers.CharField(source="torneo.nombre", read_only=True)
    participante_nombre = serializers.CharField(source="participante.nombre_completo", read_only=True)
    participante_rut = serializers.CharField(source="participante.rut", read_only=True)
    participante_alias = serializers.CharField(source="participante.alias", read_only=True)
    estado_nombre = serializers.CharField(source="get_estado_display", read_only=True)

    class Meta:
        model = Inscripcion
        fields = [
            "id", "torneo", "torneo_nombre", "participante", "participante_nombre",
            "participante_rut", "participante_alias", "estado", "estado_nombre", "check_in",
            "semilla", "ronda_alcanzada", "fecha_inscripcion",
        ]
        read_only_fields = ["check_in", "ronda_alcanzada", "fecha_inscripcion"]
        # La inscripción repetida se revisa en validate() con un mensaje propio.
        validators = []

    def validate(self, data):
        torneo = valor(self, data, "torneo")
        participante = valor(self, data, "participante")
        estado = valor(self, data, "estado", Inscripcion.Estado.PENDIENTE)
        es_nueva = self.instance is None
        cambia_torneo = not es_nueva and "torneo" in data and data["torneo"] != self.instance.torneo
        cambia_persona = not es_nueva and "participante" in data and data["participante"] != self.instance.participante

        if es_nueva or cambia_persona:
            if participante.rol != Participante.Rol.JUGADOR:
                raise serializers.ValidationError(
                    {"participante": f"Solo los jugadores se inscriben en torneos ({participante.nombre_completo} es {participante.get_rol_display().lower()})."}
                )
            if not participante.activo:
                raise serializers.ValidationError({"participante": "El participante está inactivo."})

        if (es_nueva or cambia_torneo or cambia_persona) and torneo.estado != Torneo.Estado.INSCRIPCIONES:
            raise serializers.ValidationError({"torneo": "El torneo no tiene las inscripciones abiertas."})

        repetida = Inscripcion.objects.filter(torneo=torneo, participante=participante)
        if not es_nueva:
            repetida = repetida.exclude(pk=self.instance.pk)
        if repetida.exists():
            raise serializers.ValidationError("Este participante ya está inscrito en este torneo.")

        pasa_a_confirmada = estado == Inscripcion.Estado.CONFIRMADA and (
            es_nueva or cambia_torneo or self.instance.estado != Inscripcion.Estado.CONFIRMADA
        )
        if pasa_a_confirmada:
            confirmadas = torneo.inscripciones.filter(estado=Inscripcion.Estado.CONFIRMADA)
            if not es_nueva:
                confirmadas = confirmadas.exclude(pk=self.instance.pk)
            if confirmadas.count() >= torneo.cupo_maximo:
                raise serializers.ValidationError(
                    {"estado": f"El torneo ya completó su cupo de {torneo.cupo_maximo} confirmados."}
                )
        return data


# --- Espacio -------------------------------------------------------------------------------

class EspacioSerializer(serializers.ModelSerializer):
    disciplinas_nombres = serializers.SerializerMethodField()

    class Meta:
        model = Espacio
        fields = [
            "id", "nombre", "ubicacion", "tipo", "activo", "observaciones",
            "disciplinas", "disciplinas_nombres",
        ]

    def get_disciplinas_nombres(self, obj):
        return [d.nombre for d in obj.disciplinas.all()]

    def validate_disciplinas(self, value):
        if not value:
            raise serializers.ValidationError("El espacio tiene que aceptar al menos una disciplina.")
        return value


# --- Partida -------------------------------------------------------------------------------

def resumen_resultado(partida):
    resultado = getattr(partida, "resultado", None)
    if resultado is None:
        return None
    return {
        "id": resultado.id,
        "puntaje_a": resultado.puntaje_a,
        "puntaje_b": resultado.puntaje_b,
        "ganador": resultado.ganador_id,
        "ganador_nombre": servicios.nombre_de(resultado.ganador),
        "observaciones": resultado.observaciones,
        "registrado_por": resultado.registrado_por,
    }


class PartidaSerializer(serializers.ModelSerializer):
    torneo_nombre = serializers.CharField(source="torneo.nombre", read_only=True)
    disciplina_nombre = serializers.CharField(source="torneo.disciplina.nombre", read_only=True)
    es_por_marcas = serializers.SerializerMethodField()
    espacio_nombre = serializers.SerializerMethodField()
    jugador_a_nombre = serializers.SerializerMethodField()
    jugador_b_nombre = serializers.SerializerMethodField()
    estado_nombre = serializers.CharField(source="get_estado_display", read_only=True)
    admite_empate = serializers.SerializerMethodField()
    resultado = serializers.SerializerMethodField()
    marcas = serializers.SerializerMethodField()

    class Meta:
        model = Partida
        fields = [
            "id", "torneo", "torneo_nombre", "disciplina_nombre", "es_por_marcas", "admite_empate", "ronda",
            "espacio", "espacio_nombre", "jugador_a", "jugador_a_nombre", "jugador_b",
            "jugador_b_nombre", "hora_programada", "estado", "estado_nombre", "hora_inicio",
            "hora_fin", "resultado", "marcas",
        ]
        read_only_fields = ["hora_inicio", "hora_fin"]

    def get_es_por_marcas(self, obj):
        return obj.torneo.disciplina.es_por_marcas

    def get_admite_empate(self, obj):
        disciplina = obj.torneo.disciplina
        return disciplina.permite_empate and not disciplina.es_por_marcas and obj.torneo.formato == Torneo.Formato.PUNTOS

    def get_espacio_nombre(self, obj):
        return obj.espacio.nombre if obj.espacio_id else None

    def get_jugador_a_nombre(self, obj):
        return servicios.nombre_de(obj.jugador_a)

    def get_jugador_b_nombre(self, obj):
        return servicios.nombre_de(obj.jugador_b) if obj.jugador_b_id else "Pase libre"

    def get_resultado(self, obj):
        return resumen_resultado(obj)

    def get_marcas(self, obj):
        return servicios.marcas_de_partida(obj)

    def validate(self, data):
        errores = {}
        instancia = self.instance
        torneo = valor(self, data, "torneo")
        ronda = valor(self, data, "ronda")
        espacio = valor(self, data, "espacio")
        jugador_a = valor(self, data, "jugador_a")
        jugador_b = valor(self, data, "jugador_b")
        estado_actual = instancia.estado if instancia is not None else None
        estado = valor(self, data, "estado", Partida.Estado.PENDIENTE)

        if instancia is not None and instancia.estado == Partida.Estado.FINALIZADA:
            raise serializers.ValidationError(
                "La partida ya terminó. Para corregirla, edita o borra su resultado."
            )

        if torneo.formato == Torneo.Formato.MARCA:
            errores["torneo"] = "Los torneos por marca son un ranking: no usan partidas."
        elif torneo.estado != Torneo.Estado.EN_CURSO:
            errores["torneo"] = "El torneo no está en curso."

        cambian_jugadores = instancia is None or any(c in data for c in ("torneo", "ronda", "jugador_a", "jugador_b"))
        if cambian_jugadores:
            if instancia is not None and instancia.estado != Partida.Estado.PENDIENTE and (
                ("jugador_a" in data and data["jugador_a"] != instancia.jugador_a)
                or ("jugador_b" in data and data["jugador_b"] != instancia.jugador_b)
                or ("ronda" in data and data["ronda"] != instancia.ronda)
            ):
                errores["non_field_errors"] = ["Solo se cambian jugadores o ronda mientras la partida está pendiente."]
            if jugador_b is None:
                errores["jugador_b"] = "Indica el rival. Los pases libres los crea el sistema."
            elif jugador_a == jugador_b:
                errores["jugador_b"] = "Un jugador no puede jugar contra sí mismo."
            for campo, jugador in (("jugador_a", jugador_a), ("jugador_b", jugador_b)):
                if jugador is None or campo in errores:
                    continue
                if jugador.torneo_id != torneo.id:
                    errores[campo] = "Esta inscripción no es de este torneo."
                elif jugador.estado != Inscripcion.Estado.CONFIRMADA:
                    errores[campo] = "La inscripción no está confirmada."
                else:
                    otra = Partida.objects.filter(torneo=torneo, ronda=ronda).filter(
                        Q(jugador_a=jugador) | Q(jugador_b=jugador)
                    )
                    if instancia is not None:
                        otra = otra.exclude(pk=instancia.pk)
                    if otra.exists():
                        errores[campo] = f"{jugador.participante.nombre_completo} ya tiene partida en la ronda {ronda}."
            if instancia is None and "torneo" not in errores and ronda != torneo.ronda_actual:
                errores["ronda"] = f"Las partidas nuevas van en la ronda actual ({torneo.ronda_actual})."

        if espacio is not None and "espacio" in data:
            if not espacio.activo:
                errores["espacio"] = "El espacio está inactivo."
            elif not espacio.disciplinas.filter(pk=torneo.disciplina_id).exists():
                errores["espacio"] = f"En {espacio.nombre} no se juega {torneo.disciplina.nombre}."

        # Los estados solo avanzan: pendiente -> llamada -> en juego.
        orden = [Partida.Estado.PENDIENTE, Partida.Estado.LLAMADA, Partida.Estado.EN_JUEGO]
        if "estado" in data:
            if estado == Partida.Estado.FINALIZADA:
                errores["estado"] = "La partida se finaliza sola al registrar su resultado."
            elif instancia is None and estado != Partida.Estado.PENDIENTE:
                errores["estado"] = "Una partida nueva parte pendiente."
            elif estado_actual in orden and orden.index(estado) < orden.index(estado_actual):
                errores["estado"] = "El estado solo avanza: pendiente, llamada, en juego."

        # Para llamar o jugar: mesa libre y jugadores libres (en cualquier torneo).
        if estado in (Partida.Estado.LLAMADA, Partida.Estado.EN_JUEGO) and "estado" not in errores:
            if espacio is None:
                errores["espacio"] = "Asigna una mesa antes de llamar a la partida."
            elif "espacio" not in errores:
                ocupada = Partida.objects.filter(
                    espacio=espacio, estado__in=[Partida.Estado.LLAMADA, Partida.Estado.EN_JUEGO]
                )
                if instancia is not None:
                    ocupada = ocupada.exclude(pk=instancia.pk)
                if ocupada.exists():
                    errores["espacio"] = f"{espacio.nombre} está ocupada por otra partida."
            for jugador in (jugador_a, jugador_b):
                if jugador is None:
                    continue
                ocupado = servicios.partidas_activas_de(jugador.participante_id)
                if instancia is not None:
                    ocupado = ocupado.exclude(pk=instancia.pk)
                otra = ocupado.select_related("torneo").first()
                if otra is not None:
                    errores["estado"] = (
                        f"{jugador.participante.nombre_completo} ya está llamado o jugando "
                        f"en otra partida ({otra.torneo.nombre})."
                    )

        if errores:
            raise serializers.ValidationError(errores)
        return data

    def marcar_hora_inicio(self, validated_data, estado_anterior):
        if validated_data.get("estado") == Partida.Estado.EN_JUEGO and estado_anterior != Partida.Estado.EN_JUEGO:
            validated_data["hora_inicio"] = timezone.now()

    def create(self, validated_data):
        self.marcar_hora_inicio(validated_data, None)
        return super().create(validated_data)

    def update(self, instance, validated_data):
        self.marcar_hora_inicio(validated_data, instance.estado)
        return super().update(instance, validated_data)


# --- Resultado de partida ------------------------------------------------------------------

class ResultadoPartidaSerializer(serializers.ModelSerializer):
    torneo = serializers.IntegerField(source="partida.torneo_id", read_only=True)
    torneo_nombre = serializers.CharField(source="partida.torneo.nombre", read_only=True)
    partida_texto = serializers.SerializerMethodField()
    ganador_nombre = serializers.SerializerMethodField()
    es_empate = serializers.SerializerMethodField()

    class Meta:
        model = ResultadoPartida
        fields = [
            "id", "partida", "partida_texto", "torneo", "torneo_nombre", "puntaje_a",
            "puntaje_b", "ganador", "ganador_nombre", "es_empate", "registrado_por",
            "registrado_en", "observaciones",
        ]
        read_only_fields = ["registrado_en"]

    def get_partida_texto(self, obj):
        return str(obj.partida)

    def get_ganador_nombre(self, obj):
        return servicios.nombre_de(obj.ganador) if obj.ganador_id else "Empate"

    def get_es_empate(self, obj):
        return obj.ganador_id is None

    def validate(self, data):
        instancia = self.instance
        partida = valor(self, data, "partida")
        ganador = valor(self, data, "ganador")
        puntaje_a = valor(self, data, "puntaje_a")
        puntaje_b = valor(self, data, "puntaje_b")
        torneo = partida.torneo

        if instancia is not None and "partida" in data and data["partida"] != instancia.partida:
            raise serializers.ValidationError({"partida": "Un resultado no se cambia de partida."})
        if instancia is not None and instancia.partida.jugador_b_id is None:
            raise serializers.ValidationError("El resultado de un pase libre no se edita.")
        if instancia is None and partida.estado != Partida.Estado.EN_JUEGO:
            raise serializers.ValidationError({"partida": "La partida tiene que estar en juego."})
        if torneo.estado != Torneo.Estado.EN_CURSO or partida.ronda != torneo.ronda_actual:
            raise serializers.ValidationError("Solo se registran o corrigen resultados de la ronda actual.")

        if torneo.disciplina.es_por_marcas:
            decision = marcas.decidir_duelo(
                list(partida.intentos.filter(inscripcion_id=partida.jugador_a_id)),
                list(partida.intentos.filter(inscripcion_id=partida.jugador_b_id)),
                marcas.Regla.de_torneo(torneo),
            )
            if decision != "empate":
                raise serializers.ValidationError(
                    "En disciplinas por marcas el resultado lo calcula la API con los intentos. "
                    "A mano solo se registra el desempate de un empate total."
                )

        if ganador is not None and ganador not in (partida.jugador_a, partida.jugador_b):
            raise serializers.ValidationError({"ganador": "El ganador tiene que ser uno de los dos jugadores de la partida."})
        if ganador is None:
            admite = torneo.disciplina.permite_empate and torneo.formato == Torneo.Formato.PUNTOS
            if not admite or torneo.disciplina.es_por_marcas:
                raise serializers.ValidationError({"ganador": "Este torneo no admite empates: indica un ganador."})

        if puntaje_a is not None and puntaje_b is not None:
            coherente = (
                (ganador is None and puntaje_a == puntaje_b)
                or (ganador is not None and ganador == partida.jugador_a and puntaje_a > puntaje_b)
                or (ganador is not None and ganador == partida.jugador_b and puntaje_b > puntaje_a)
            )
            if not coherente:
                raise serializers.ValidationError({"puntaje_a": "Los puntajes no coinciden con el ganador."})
        return data

    def create(self, validated_data):
        with transaction.atomic():
            resultado = super().create(validated_data)
            partida = resultado.partida
            partida.estado = Partida.Estado.FINALIZADA
            partida.hora_fin = timezone.now()
            partida.save(update_fields=["estado", "hora_fin"])
        return resultado

    def update(self, instance, validated_data):
        with transaction.atomic():
            return super().update(instance, validated_data)


# --- Intento -------------------------------------------------------------------------------

class IntentoSerializer(serializers.ModelSerializer):
    torneo = serializers.IntegerField(source="inscripcion.torneo_id", read_only=True)
    participante_nombre = serializers.CharField(source="inscripcion.participante.nombre_completo", read_only=True)
    texto = serializers.SerializerMethodField()

    class Meta:
        model = Intento
        fields = [
            "id", "inscripcion", "participante_nombre", "torneo", "partida", "ronda", "numero",
            "valor", "penalizado", "nulo", "texto", "registrado_por", "registrado_en",
        ]
        read_only_fields = ["registrado_en"]
        # El intento repetido se revisa en validate() con un mensaje propio.
        validators = []

    def get_texto(self, obj):
        return marcas.texto_intento(obj, marcas.Regla.de_torneo(obj.inscripcion.torneo))

    def validate(self, data):
        inscripcion = valor(self, data, "inscripcion")
        partida = valor(self, data, "partida")
        ronda = valor(self, data, "ronda")
        numero = valor(self, data, "numero")
        valor_marca = valor(self, data, "valor")
        penalizado = valor(self, data, "penalizado", False)
        nulo = valor(self, data, "nulo", False)
        torneo = inscripcion.torneo
        disciplina = torneo.disciplina

        if self.instance is not None and "inscripcion" in data and data["inscripcion"] != self.instance.inscripcion:
            raise serializers.ValidationError({"inscripcion": "Un intento no se cambia de competidor."})
        if not disciplina.es_por_marcas:
            raise serializers.ValidationError({"inscripcion": "La disciplina de este torneo no es por marcas."})
        if torneo.estado != Torneo.Estado.EN_CURSO:
            raise serializers.ValidationError({"inscripcion": "El torneo no está en curso."})
        if inscripcion.estado != Inscripcion.Estado.CONFIRMADA:
            raise serializers.ValidationError({"inscripcion": "La inscripción no está confirmada."})

        errores = {}
        if torneo.formato == Torneo.Formato.MARCA:
            if partida is not None:
                errores["partida"] = "En el formato por marca los intentos van sin partida."
        elif partida is None:
            errores["partida"] = "Indica la partida (duelo) de este intento."
        elif partida.torneo_id != torneo.id:
            errores["partida"] = "La partida no es de este torneo."
        elif inscripcion.id not in (partida.jugador_a_id, partida.jugador_b_id):
            errores["partida"] = "Este competidor no juega esa partida."
        elif partida.estado not in (Partida.Estado.EN_JUEGO, Partida.Estado.FINALIZADA):
            errores["partida"] = "La partida tiene que estar en juego."
        elif ronda != partida.ronda:
            errores["ronda"] = "La ronda tiene que ser la de la partida."

        if ronda != torneo.ronda_actual:
            errores["ronda"] = f"Solo se cargan intentos de la ronda actual ({torneo.ronda_actual})."
        elif inscripcion.ronda_alcanzada < ronda:
            errores["inscripcion"] = "Este competidor ya quedó fuera del torneo."
        if numero is None or numero < 1 or numero > (torneo.intentos or 0):
            errores["numero"] = f"El número de intento va de 1 a {torneo.intentos}."
        if nulo and valor_marca is not None:
            errores["valor"] = "Un intento nulo va sin valor."
        if not nulo and valor_marca is None:
            errores["valor"] = "Ingresa la marca (o márcalo como nulo)."
        if penalizado and not disciplina.penalizacion:
            errores["penalizado"] = "Esta disciplina no tiene penalización."
        if penalizado and nulo:
            errores["penalizado"] = "Un intento nulo no se penaliza."

        repetido = Intento.objects.filter(inscripcion=inscripcion, ronda=ronda, numero=numero)
        if self.instance is not None:
            repetido = repetido.exclude(pk=self.instance.pk)
        if "numero" not in errores and repetido.exists():
            errores["numero"] = f"El intento {numero} de esta ronda ya está registrado."

        if errores:
            raise serializers.ValidationError(errores)
        return data

    def create(self, validated_data):
        with transaction.atomic():
            intento = super().create(validated_data)
            if intento.partida_id:
                servicios.decidir_por_marcas(intento.partida)
        return intento

    def update(self, instance, validated_data):
        with transaction.atomic():
            intento = super().update(instance, validated_data)
            if intento.partida_id:
                servicios.decidir_por_marcas(intento.partida)
        return intento


# --- Pantalla ------------------------------------------------------------------------------

class PantallaSerializer(serializers.ModelSerializer):
    tipo_nombre = serializers.CharField(source="get_tipo_display", read_only=True)
    muestra = serializers.SerializerMethodField()
    en_linea = serializers.SerializerMethodField()
    url = serializers.SerializerMethodField()

    class Meta:
        model = Pantalla
        fields = [
            "id", "nombre", "tipo", "tipo_nombre", "espacio", "torneo", "evento", "muestra",
            "orden", "activa", "ultima_conexion", "en_linea", "url",
        ]
        read_only_fields = ["ultima_conexion"]
        extra_kwargs = {"orden": {"required": False}}

    def get_muestra(self, obj):
        """Qué muestra, en palabras: "Mesa 1 Hall", "Ajedrez Rápido · Jornada..." o "Sin asignar"."""
        if obj.tipo == Pantalla.Tipo.MESA and obj.espacio_id:
            return obj.espacio.nombre
        if obj.tipo == Pantalla.Tipo.JUEGO and obj.torneo_id:
            return f"{obj.torneo.nombre} · {obj.torneo.evento.nombre}"
        if obj.tipo == Pantalla.Tipo.EVENTO and obj.evento_id:
            return f"Tablero general · {obj.evento.nombre}"
        return "Sin asignar"

    def get_en_linea(self, obj):
        """La TV consulta cada 5 s: si lo hizo en los últimos 20 s, está encendida."""
        if obj.ultima_conexion is None:
            return False
        return (timezone.now() - obj.ultima_conexion).total_seconds() < 20

    def get_url(self, obj):
        return f"/pantalla/{obj.id}/"

    def validate(self, data):
        tipo = valor(self, data, "tipo", Pantalla.Tipo.SIN_ASIGNAR)
        # Cada tipo usa un solo campo; los otros quedan vacíos.
        necesita = {
            Pantalla.Tipo.MESA: ("espacio", "Elige la mesa que muestra esta pantalla."),
            Pantalla.Tipo.JUEGO: ("torneo", "Elige el juego (torneo) que muestra esta pantalla."),
            Pantalla.Tipo.EVENTO: ("evento", "Elige el evento cuyo tablero muestra esta pantalla."),
        }
        usado = None
        if tipo in necesita:
            usado, mensaje = necesita[tipo]
            if valor(self, data, usado) is None:
                raise serializers.ValidationError({usado: mensaje})
        for campo in ("espacio", "torneo", "evento"):
            if campo != usado:
                data[campo] = None
        return data

    def create(self, validated_data):
        # Si no viene orden, queda al final de la lista.
        if not validated_data.get("orden"):
            ultima = Pantalla.objects.order_by("-orden").first()
            validated_data["orden"] = (ultima.orden if ultima else 0) + 1
        return super().create(validated_data)
