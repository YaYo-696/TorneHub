"""
Serializers de TorneoHub Campus: un ModelSerializer por modelo.

Reglas generales:
- fields explícitos (nunca "__all__").
- Se escribe con ids (evento, torneo, jugador_a...) y se lee con nombres
  planos (*_nombre), sin serializers anidados.
- Las reglas de negocio van en validate_<campo> y validate().
- En validate() se combina "attrs" con self.instance (función valor_actual),
  así un PATCH parcial se valida igual que un POST.
- Lo que pasa DESPUÉS de guardar (cerrar la partida, llamar a la siguiente,
  decidir un duelo por marcas) está en logica.py.
"""
from django.db import transaction
from django.db.models import Q
from django.utils import timezone
from rest_framework import serializers

from . import logica
from .acceso import guardar_pin, persona_de
from .excepciones import ErrorNegocio
from .marcas import formatear, texto_intento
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


# ---------------------------------------------------------------------------
# Ayudas
# ---------------------------------------------------------------------------

def valor_actual(serializer, attrs, campo, por_defecto=None):
    """
    Valor que va a quedar en el campo después de guardar:
    el que viene en la petición o, si no viene (PATCH), el que ya tenía.
    """
    if campo in attrs:
        return attrs[campo]
    if serializer.instance is not None:
        return getattr(serializer.instance, campo)
    return por_defecto


def calcular_dv(cuerpo):
    """Dígito verificador del RUT chileno (módulo 11). cuerpo: '12345678'."""
    suma = 0
    factor = 2
    for digito in reversed(cuerpo):
        suma += int(digito) * factor
        factor = 2 if factor == 7 else factor + 1
    resto = 11 - (suma % 11)
    if resto == 11:
        return "0"
    if resto == 10:
        return "K"
    return str(resto)


def normalizar_rut(texto):
    """
    Acepta '12.345.678-5', '12345678-5' o '123456785' y devuelve '12345678-5'.
    Lanza ValueError con el motivo si el RUT no es válido.
    """
    limpio = str(texto).replace(".", "").replace("-", "").replace(" ", "").upper()
    if len(limpio) < 2:
        raise ValueError("El RUT está incompleto.")

    cuerpo, dv = limpio[:-1], limpio[-1]
    if not cuerpo.isdigit() or not (dv.isdigit() or dv == "K"):
        raise ValueError("El RUT solo puede tener números y, al final, un dígito o K.")

    numero = int(cuerpo)
    if numero < 1_000_000 or numero > 99_999_999:
        raise ValueError("El RUT tiene que tener 7 u 8 dígitos antes del guion.")

    cuerpo = str(numero)  # quita ceros a la izquierda
    if calcular_dv(cuerpo) != dv:
        raise ValueError("El dígito verificador no corresponde: revisa el RUT.")
    return f"{cuerpo}-{dv}"


def completar_registrado_por(serializer, attrs):
    """
    Si la petición viene de la app con sesión de juez, registrado_por es SU
    nombre (no se puede escribir otro). Sin sesión (front web, Bruno) hay que
    enviarlo.
    """
    persona = persona_de(serializer.context.get("request"))
    if persona is not None:
        attrs["registrado_por"] = persona.nombre_completo
    elif not valor_actual(serializer, attrs, "registrado_por"):
        raise serializers.ValidationError(
            {"registrado_por": "Indica quién registra (o entra a la app como juez)."}
        )


def verificar_resultado_editable(resultado):
    """Un resultado solo se corrige o borra en la ronda actual y si no es un bye."""
    partida = resultado.partida
    torneo = partida.torneo
    if partida.jugador_b_id is None:
        raise ErrorNegocio("Los pases libres (bye) no se editan ni se borran.")
    if torneo.estado != Torneo.Estado.EN_CURSO or partida.ronda != torneo.ronda_actual:
        raise ErrorNegocio(
            f"Solo se corrigen resultados de la ronda actual del torneo "
            f"(ronda {torneo.ronda_actual}); esta partida es de la ronda {partida.ronda}."
        )


def verificar_intento_editable(intento):
    """Un intento solo se corrige o borra durante la ronda actual de su torneo."""
    torneo = intento.inscripcion.torneo
    if torneo.estado != Torneo.Estado.EN_CURSO or intento.ronda != torneo.ronda_actual:
        raise ErrorNegocio(
            f"Solo se corrigen intentos de la ronda actual del torneo "
            f"(ronda {torneo.ronda_actual}); este intento es de la ronda {intento.ronda}."
        )


# ---------------------------------------------------------------------------
# Evento
# ---------------------------------------------------------------------------

class EventoSerializer(serializers.ModelSerializer):
    class Meta:
        model = Evento
        fields = [
            "id",
            "nombre",
            "sede",
            "fecha_inicio",
            "fecha_fin",
            "descripcion",
            "estado",
            "despacho_automatico",
        ]

    def validate(self, attrs):
        inicio = valor_actual(self, attrs, "fecha_inicio")
        fin = valor_actual(self, attrs, "fecha_fin")
        if inicio and fin and fin <= inicio:
            raise serializers.ValidationError(
                {"fecha_fin": "La fecha de término tiene que ser posterior a la de inicio."}
            )
        return attrs


# ---------------------------------------------------------------------------
# Disciplina
# ---------------------------------------------------------------------------

class DisciplinaSerializer(serializers.ModelSerializer):
    class Meta:
        model = Disciplina
        fields = [
            "id",
            "nombre",
            "tipo_competencia",
            "permite_empate",
            "gana_menor",
            "unidad",
            "decimales",
            "penalizacion",
            "reglas",
            "activa",
        ]

    def validate_decimales(self, value):
        if value > 3:
            raise serializers.ValidationError("Las marcas pueden tener de 0 a 3 decimales.")
        return value

    def validate(self, attrs):
        tipo = valor_actual(self, attrs, "tipo_competencia")
        errores = {}

        # Lo que describe una marca solo tiene sentido en las disciplinas por marcas
        if tipo == Disciplina.TipoCompetencia.ENFRENTAMIENTO:
            sin_marcas = "Solo se usa en las disciplinas por marcas; déjalo vacío."
            if valor_actual(self, attrs, "unidad", ""):
                errores["unidad"] = sin_marcas
            if valor_actual(self, attrs, "decimales", 0):
                errores["decimales"] = sin_marcas
            if valor_actual(self, attrs, "penalizacion", 0):
                errores["penalizacion"] = sin_marcas

        if self.instance is not None and self.instance.torneos.exists():
            # Cambiarlos reinterpretaría marcas que ya están registradas
            for campo in ("tipo_competencia", "gana_menor", "decimales", "penalizacion"):
                if campo in attrs and attrs[campo] != getattr(self.instance, campo):
                    errores[campo] = (
                        "No se puede cambiar: la disciplina ya tiene torneos "
                        "y cambiaría cómo se leen sus resultados."
                    )

        if errores:
            raise serializers.ValidationError(errores)
        return attrs


# ---------------------------------------------------------------------------
# Torneo
# ---------------------------------------------------------------------------

class TorneoSerializer(serializers.ModelSerializer):
    evento_nombre = serializers.CharField(source="evento.nombre", read_only=True)
    disciplina_nombre = serializers.CharField(source="disciplina.nombre", read_only=True)
    tipo_competencia = serializers.CharField(
        source="disciplina.tipo_competencia", read_only=True
    )
    inscritos_confirmados = serializers.SerializerMethodField()
    marca = serializers.SerializerMethodField()

    class Meta:
        model = Torneo
        fields = [
            "id",
            "evento",
            "evento_nombre",
            "disciplina",
            "disciplina_nombre",
            "tipo_competencia",
            "nombre",
            "formato",
            "cupo_maximo",
            "estado",
            "ronda_actual",
            "clasifican_por_ronda",
            "rondas_totales",
            "intentos",
            "descartar_mejores",
            "descartar_peores",
            "marca",
            "inscritos_confirmados",
        ]
        read_only_fields = ["ronda_actual"]

    def get_inscritos_confirmados(self, obj):
        # En las listas viene precalculado con annotate() (ver TorneoViewSet)
        anotado = getattr(obj, "total_confirmados", None)
        if anotado is not None:
            return anotado
        return logica.confirmados_en(obj)

    def get_marca(self, obj):
        return logica.datos_marca(obj)

    def validate_cupo_maximo(self, value):
        if value < 2:
            raise serializers.ValidationError("El cupo mínimo es de 2 participantes.")
        return value

    def validate_rondas_totales(self, value):
        if value is not None and value < 1:
            raise serializers.ValidationError("Tiene que jugarse al menos 1 ronda.")
        return value

    def validate_clasifican_por_ronda(self, value):
        if value is not None and value < 1:
            raise serializers.ValidationError("Tiene que clasificar al menos 1 competidor.")
        return value

    def validate(self, attrs):
        disciplina = valor_actual(self, attrs, "disciplina")
        formato = valor_actual(self, attrs, "formato")
        clasifican = valor_actual(self, attrs, "clasifican_por_ronda")
        intentos = valor_actual(self, attrs, "intentos")
        mejores = valor_actual(self, attrs, "descartar_mejores", 0)
        peores = valor_actual(self, attrs, "descartar_peores", 0)
        estado_nuevo = valor_actual(self, attrs, "estado", Torneo.Estado.BORRADOR)
        errores = {}

        # Eliminación y por puntos sirven para cualquier disciplina (en una por
        # marcas, cada partida la decide la marca). El ranking, solo por marcas.
        if disciplina is not None and formato == Torneo.Formato.POR_MARCA and not disciplina.es_marca:
            errores["formato"] = (
                f'"{disciplina.nombre}" se decide por resultado: el formato por_marca '
                f"es solo para disciplinas por marcas."
            )

        if formato == Torneo.Formato.POR_MARCA and not clasifican:
            errores["clasifican_por_ronda"] = (
                "Es obligatorio en los torneos por marca: cuántos pasan a la ronda siguiente."
            )
        if formato and formato != Torneo.Formato.POR_MARCA and clasifican:
            errores["clasifican_por_ronda"] = "Solo se usa en torneos por marca; déjalo vacío."

        rondas_totales = valor_actual(self, attrs, "rondas_totales")
        if rondas_totales and formato != Torneo.Formato.POR_PUNTOS:
            errores["rondas_totales"] = (
                "Solo se usa en torneos por puntos (los demás terminan solos); déjalo vacío."
            )
        elif (
            rondas_totales
            and self.instance is not None
            and rondas_totales < self.instance.ronda_actual
        ):
            errores["rondas_totales"] = (
                f"El torneo ya va en la ronda {self.instance.ronda_actual}: no puede tener menos."
            )

        # Cómo se calcula la marca: lo define cada torneo
        if disciplina is not None and disciplina.es_marca:
            if not intentos:
                errores["intentos"] = (
                    f'"{disciplina.nombre}" es por marcas: indica cuántos intentos hace cada uno.'
                )
            elif mejores + peores >= intentos:
                errores["descartar_peores"] = (
                    f"Con {intentos} intento(s) no se pueden descartar {mejores + peores}: "
                    f"tiene que contar al menos uno."
                )
        elif disciplina is not None:
            sin_marcas = f'"{disciplina.nombre}" se decide por resultado; déjalo vacío.'
            if intentos:
                errores["intentos"] = sin_marcas
            if mejores:
                errores["descartar_mejores"] = sin_marcas
            if peores:
                errores["descartar_peores"] = sin_marcas

        cambia_disciplina = "disciplina" in attrs and (
            self.instance is None or attrs["disciplina"].pk != self.instance.disciplina_id
        )
        if cambia_disciplina and not attrs["disciplina"].activa:
            errores["disciplina"] = "La disciplina está inactiva."

        editables = {Torneo.Estado.BORRADOR, Torneo.Estado.INSCRIPCIONES_ABIERTAS}
        if self.instance is None:
            if estado_nuevo not in editables:
                errores["estado"] = (
                    "Un torneo nuevo parte en borrador o inscripciones_abiertas."
                )
        else:
            actual = self.instance.estado
            if "estado" in attrs and attrs["estado"] != actual:
                if actual not in editables or attrs["estado"] not in editables:
                    errores["estado"] = (
                        "Por edición solo se cambia entre borrador e inscripciones_abiertas. "
                        "Para iniciar, avanzar o cerrar el torneo usa las acciones iniciar, "
                        "siguiente_ronda y finalizar."
                    )

            if actual in (Torneo.Estado.EN_CURSO, Torneo.Estado.FINALIZADO):
                if cambia_disciplina:
                    errores["disciplina"] = "No se puede cambiar con el torneo en curso o finalizado."
                for campo in ("formato", "intentos", "descartar_mejores", "descartar_peores"):
                    if campo in attrs and attrs[campo] != getattr(self.instance, campo):
                        errores[campo] = "No se puede cambiar con el torneo en curso o finalizado."

            if "cupo_maximo" in attrs:
                confirmados = logica.confirmados_en(self.instance)
                if attrs["cupo_maximo"] < confirmados:
                    errores["cupo_maximo"] = (
                        f"Ya hay {confirmados} inscritos confirmados; el cupo no puede ser menor."
                    )

        if errores:
            raise serializers.ValidationError(errores)
        return attrs


# ---------------------------------------------------------------------------
# Participante
# ---------------------------------------------------------------------------

class ParticipanteSerializer(serializers.ModelSerializer):
    # Se declara a mano para validar el RUT ya normalizado (con o sin puntos)
    rut = serializers.CharField(
        max_length=20, help_text="Con o sin puntos; se guarda como 12345678-K."
    )
    rol_nombre = serializers.CharField(source="get_rol_display", read_only=True)
    # El PIN solo se escribe (nunca se devuelve). Se guarda con hash.
    pin = serializers.CharField(
        write_only=True, required=False, allow_blank=True,
        help_text="Solo jueces y porteros: 4 a 6 dígitos para entrar a la app.",
    )
    tiene_pin = serializers.SerializerMethodField()

    class Meta:
        model = Participante
        fields = [
            "id",
            "nombre_completo",
            "rut",
            "correo",
            "rol",
            "rol_nombre",
            "carrera",
            "alias",
            "telefono",
            "activo",
            "pin",
            "tiene_pin",
        ]

    def get_tiene_pin(self, obj):
        return bool(obj.pin)

    def validate_pin(self, value):
        if value and not (value.isdigit() and 4 <= len(value) <= 6):
            raise serializers.ValidationError("El PIN tiene que ser de 4 a 6 dígitos.")
        return value

    def validate(self, attrs):
        """Jueces y porteros necesitan PIN; a los jugadores no se les guarda."""
        rol = valor_actual(self, attrs, "rol", Participante.Rol.JUGADOR)
        pin_nuevo = attrs.get("pin", "")
        tenia_pin = self.instance is not None and bool(self.instance.pin)

        if rol == Participante.Rol.JUGADOR:
            attrs["pin"] = ""  # un jugador entra solo con el RUT
        elif pin_nuevo:
            attrs["pin"] = guardar_pin(pin_nuevo)
        elif tenia_pin:
            attrs.pop("pin", None)  # se mantiene el que tenía
        else:
            raise serializers.ValidationError(
                {"pin": "Los jueces y porteros necesitan un PIN de 4 a 6 dígitos para entrar a la app."}
            )
        return attrs

    def validate_rol(self, value):
        """Un jugador con inscripciones vigentes no puede pasar a juez o portero."""
        cambia = self.instance is not None and self.instance.rol != value
        if cambia and self.instance.rol == Participante.Rol.JUGADOR:
            vigentes = self.instance.inscripciones.exclude(
                estado=Inscripcion.Estado.CANCELADA
            ).count()
            if vigentes:
                raise serializers.ValidationError(
                    f"{self.instance.nombre_completo} tiene {vigentes} inscripción(es) vigente(s): "
                    "cancélalas antes de cambiarle el rol."
                )
        return value

    def validate_rut(self, value):
        try:
            rut = normalizar_rut(value)
        except ValueError as error:
            raise serializers.ValidationError(str(error))

        repetidos = Participante.objects.filter(rut=rut)
        if self.instance is not None:
            repetidos = repetidos.exclude(pk=self.instance.pk)
        if repetidos.exists():
            raise serializers.ValidationError(f"Ya existe un participante con el RUT {rut}.")
        return rut


# ---------------------------------------------------------------------------
# Inscripcion
# ---------------------------------------------------------------------------

class InscripcionSerializer(serializers.ModelSerializer):
    torneo_nombre = serializers.CharField(source="torneo.nombre", read_only=True)
    participante_nombre = serializers.CharField(
        source="participante.nombre_completo", read_only=True
    )
    participante_rut = serializers.CharField(source="participante.rut", read_only=True)

    class Meta:
        model = Inscripcion
        fields = [
            "id",
            "torneo",
            "torneo_nombre",
            "participante",
            "participante_nombre",
            "participante_rut",
            "estado",
            "check_in",
            "semilla",
            "ronda_alcanzada",
            "fecha_inscripcion",
        ]
        # check_in lo marca la acción check_in; ronda_alcanzada, siguiente_ronda
        read_only_fields = ["check_in", "ronda_alcanzada", "fecha_inscripcion"]
        # Sin el validador automático de la restricción única:
        # el duplicado se revisa en validate() con un mensaje propio.
        validators = []

    def validate(self, attrs):
        torneo = valor_actual(self, attrs, "torneo")
        participante = valor_actual(self, attrs, "participante")
        estado = valor_actual(self, attrs, "estado", Inscripcion.Estado.PENDIENTE)

        if self.instance is not None:
            if "torneo" in attrs and attrs["torneo"].pk != self.instance.torneo_id:
                raise serializers.ValidationError(
                    {"torneo": "No se puede mover una inscripción a otro torneo: cancélala y crea una nueva."}
                )
            if "participante" in attrs and attrs["participante"].pk != self.instance.participante_id:
                raise serializers.ValidationError(
                    {"participante": "No se puede cambiar la persona de una inscripción."}
                )
        else:
            if torneo.estado != Torneo.Estado.INSCRIPCIONES_ABIERTAS:
                raise serializers.ValidationError(
                    {"torneo": f'"{torneo.nombre}" no tiene las inscripciones abiertas '
                               f"(estado: {torneo.get_estado_display().lower()})."}
                )
            if participante.rol != Participante.Rol.JUGADOR:
                raise serializers.ValidationError(
                    {"participante": f"{participante.nombre_completo} es "
                                     f"{participante.get_rol_display().lower()}: solo los jugadores "
                                     "se inscriben en torneos."}
                )
            if not participante.activo:
                raise serializers.ValidationError(
                    {"participante": f"{participante.nombre_completo} está inactivo."}
                )
            if Inscripcion.objects.filter(torneo=torneo, participante=participante).exists():
                # Sin campo: DRF lo responde en non_field_errors
                raise serializers.ValidationError(
                    f'{participante.nombre_completo} ya está inscrito en "{torneo.nombre}".'
                )

        # Al volver a activar una inscripción (cancelada -> pendiente o confirmada)
        # se revisa de nuevo a la persona: pudo cambiar de rol o quedar inactiva.
        reactiva = (
            self.instance is not None
            and self.instance.estado == Inscripcion.Estado.CANCELADA
            and estado != Inscripcion.Estado.CANCELADA
        )
        if reactiva:
            if participante.rol != Participante.Rol.JUGADOR:
                raise serializers.ValidationError(
                    {"participante": f"{participante.nombre_completo} ahora es "
                                     f"{participante.get_rol_display().lower()}: solo juegan los jugadores."}
                )
            if not participante.activo:
                raise serializers.ValidationError(
                    {"participante": f"{participante.nombre_completo} está inactivo."}
                )

        pasa_a_confirmada = estado == Inscripcion.Estado.CONFIRMADA and (
            self.instance is None or self.instance.estado != Inscripcion.Estado.CONFIRMADA
        )
        if pasa_a_confirmada:
            if torneo.estado != Torneo.Estado.INSCRIPCIONES_ABIERTAS:
                raise serializers.ValidationError(
                    {"estado": "Solo se confirman inscripciones mientras el torneo tiene las inscripciones abiertas."}
                )
            excluir = self.instance.pk if self.instance is not None else None
            if logica.confirmados_en(torneo, excluir) >= torneo.cupo_maximo:
                raise serializers.ValidationError(
                    {"estado": f"El torneo ya completó su cupo de {torneo.cupo_maximo} inscritos confirmados."}
                )

        return attrs


# ---------------------------------------------------------------------------
# Espacio
# ---------------------------------------------------------------------------

class EspacioSerializer(serializers.ModelSerializer):
    disciplinas_nombres = serializers.SerializerMethodField()

    class Meta:
        model = Espacio
        fields = [
            "id",
            "nombre",
            "ubicacion",
            "tipo",
            "activo",
            "observaciones",
            "disciplinas",
            "disciplinas_nombres",
        ]

    def get_disciplinas_nombres(self, obj):
        return [disciplina.nombre for disciplina in obj.disciplinas.all()]

    def validate_disciplinas(self, value):
        if not value:
            raise serializers.ValidationError(
                "El espacio tiene que aceptar al menos una disciplina."
            )
        return value


# ---------------------------------------------------------------------------
# Partida
# ---------------------------------------------------------------------------

ESTADOS_ACTIVOS = logica.ESTADOS_ACTIVOS
ORDEN_ESTADOS = [Partida.Estado.PENDIENTE, Partida.Estado.LLAMADA, Partida.Estado.EN_JUEGO]


class PartidaSerializer(serializers.ModelSerializer):
    torneo_nombre = serializers.CharField(source="torneo.nombre", read_only=True)
    espacio_nombre = serializers.CharField(
        source="espacio.nombre", read_only=True, allow_null=True
    )
    jugador_a_nombre = serializers.CharField(
        source="jugador_a.participante.nombre_completo", read_only=True
    )
    jugador_b_nombre = serializers.CharField(
        source="jugador_b.participante.nombre_completo", read_only=True, allow_null=True
    )
    tipo_competencia = serializers.CharField(
        source="torneo.disciplina.tipo_competencia", read_only=True
    )
    es_bye = serializers.SerializerMethodField()
    admite_empate = serializers.SerializerMethodField()
    ganador_nombre = serializers.SerializerMethodField()
    marcas = serializers.SerializerMethodField()

    class Meta:
        model = Partida
        fields = [
            "id",
            "torneo",
            "torneo_nombre",
            "tipo_competencia",
            "ronda",
            "espacio",
            "espacio_nombre",
            "jugador_a",
            "jugador_a_nombre",
            "jugador_b",
            "jugador_b_nombre",
            "es_bye",
            "admite_empate",
            "hora_programada",
            "estado",
            "hora_inicio",
            "hora_fin",
            "ganador_nombre",
            "marcas",
        ]
        read_only_fields = ["hora_inicio", "hora_fin"]
        # Si no se envía la ronda, se usa la ronda actual del torneo
        extra_kwargs = {"ronda": {"required": False}}

    def get_es_bye(self, obj):
        return obj.jugador_b_id is None

    def get_admite_empate(self, obj):
        return logica.admite_empate(obj.torneo)

    def get_ganador_nombre(self, obj):
        # Si la partida no tiene resultado, Django lanza un error que getattr atrapa
        resultado = getattr(obj, "resultado", None)
        if resultado is None:
            return None
        if resultado.ganador_id is None:
            return "Empate"
        return resultado.ganador.participante.nombre_completo

    def get_marcas(self, obj):
        """
        Solo en disciplinas por marcas: los intentos de cada jugador y su marca.
        {"a": {...}, "b": {...}} con el mismo formato del ranking.
        """
        regla = obj.torneo.regla
        if regla is None or obj.jugador_b_id is None:
            return None
        return {
            "a": logica.resumen_en_partida(obj, obj.jugador_a_id, regla),
            "b": logica.resumen_en_partida(obj, obj.jugador_b_id, regla),
        }

    def validate(self, attrs):
        partida = self.instance

        # 1) Lo que ya no se puede tocar
        if partida is not None:
            if partida.estado == Partida.Estado.FINALIZADA:
                raise serializers.ValidationError(
                    "La partida ya está finalizada. Para corregirla, edita o borra su resultado."
                )
            if "torneo" in attrs and attrs["torneo"].pk != partida.torneo_id:
                raise serializers.ValidationError(
                    {"torneo": "No se puede mover una partida a otro torneo."}
                )
            if "ronda" in attrs and attrs["ronda"] != partida.ronda:
                raise serializers.ValidationError(
                    {"ronda": "No se puede cambiar la ronda de una partida."}
                )

        torneo = valor_actual(self, attrs, "torneo")
        jugador_a = valor_actual(self, attrs, "jugador_a")
        jugador_b = valor_actual(self, attrs, "jugador_b")
        espacio = valor_actual(self, attrs, "espacio")

        # 2) Los jugadores
        if jugador_b is not None and jugador_a.pk == jugador_b.pk:
            raise serializers.ValidationError(
                {"jugador_b": "Un jugador no puede jugar contra sí mismo."}
            )

        if partida is None:
            if attrs.get("jugador_b") is None:
                raise serializers.ValidationError(
                    {"jugador_b": "Indica al rival. Los pases libres (bye) los crean las acciones del torneo."}
                )
        else:
            if "jugador_b" in attrs and attrs["jugador_b"] is None and partida.jugador_b_id is not None:
                raise serializers.ValidationError(
                    {"jugador_b": "Indica al rival: una partida no se convierte en pase libre (bye) a mano."}
                )
            cambian_jugadores = (
                ("jugador_a" in attrs and attrs["jugador_a"].pk != partida.jugador_a_id)
                or ("jugador_b" in attrs and getattr(attrs["jugador_b"], "pk", None) != partida.jugador_b_id)
            )
            if cambian_jugadores and partida.estado != Partida.Estado.PENDIENTE:
                raise serializers.ValidationError(
                    "Los jugadores solo se cambian mientras la partida está pendiente."
                )

        # 3) El torneo
        if torneo.formato == Torneo.Formato.POR_MARCA:
            raise serializers.ValidationError(
                {"torneo": "Los torneos por marca no tienen partidas: es un ranking de intentos."}
            )
        if partida is None:
            if torneo.estado != Torneo.Estado.EN_CURSO:
                raise serializers.ValidationError(
                    {"torneo": "Las partidas se crean con el torneo en curso (usa la acción iniciar)."}
                )
            ronda = attrs.get("ronda") or torneo.ronda_actual
            if ronda != torneo.ronda_actual:
                raise serializers.ValidationError(
                    {"ronda": f"Solo se crean partidas de la ronda actual ({torneo.ronda_actual})."}
                )
            attrs["ronda"] = ronda

        # 4) Las dos inscripciones tienen que ser de ESTE torneo y estar confirmadas
        errores = {}
        for campo, inscripcion in (("jugador_a", jugador_a), ("jugador_b", jugador_b)):
            if inscripcion is None:
                continue
            if inscripcion.torneo_id != torneo.pk:
                errores[campo] = (
                    f"La inscripción {inscripcion.pk} es de otro torneo, no de \"{torneo.nombre}\"."
                )
            elif inscripcion.estado != Inscripcion.Estado.CONFIRMADA:
                errores[campo] = (
                    f"La inscripción de {inscripcion.participante.nombre_completo} no está confirmada."
                )

        # 5) El espacio tiene que estar activo y aceptar la disciplina del torneo
        if "espacio" in attrs and espacio is not None:
            if not espacio.activo:
                errores["espacio"] = f"{espacio.nombre} está inactivo."
            elif not espacio.disciplinas.filter(pk=torneo.disciplina_id).exists():
                errores["espacio"] = (
                    f"En {espacio.nombre} no se juega {torneo.disciplina.nombre}."
                )

        # 6) Cada jugador juega una sola partida por ronda
        ronda = attrs.get("ronda", partida.ronda if partida is not None else None)
        mismas = Partida.objects.filter(torneo=torneo, ronda=ronda)
        if partida is not None:
            mismas = mismas.exclude(pk=partida.pk)
        for campo, inscripcion in (("jugador_a", jugador_a), ("jugador_b", jugador_b)):
            if inscripcion is None or campo in errores:
                continue
            if mismas.filter(Q(jugador_a=inscripcion) | Q(jugador_b=inscripcion)).exists():
                errores[campo] = (
                    f"{inscripcion.participante.nombre_completo} ya tiene una partida en la ronda {ronda}."
                )

        if errores:
            raise serializers.ValidationError(errores)

        # 7) Estados: solo avanzan; "finalizada" la pone el resultado
        estado_actual = partida.estado if partida is not None else Partida.Estado.PENDIENTE
        estado_nuevo = attrs.get("estado", estado_actual)

        if estado_nuevo == Partida.Estado.FINALIZADA:
            raise serializers.ValidationError(
                {"estado": "La partida se finaliza sola al registrar su resultado (POST /resultados/) "
                           "o, en las disciplinas por marcas, al completar los intentos."}
            )
        if ORDEN_ESTADOS.index(estado_nuevo) < ORDEN_ESTADOS.index(estado_actual):
            raise serializers.ValidationError(
                {"estado": "El estado solo avanza: pendiente → llamada → en juego."}
            )

        if estado_nuevo in ESTADOS_ACTIVOS:
            self._validar_ocupacion(espacio, jugador_a, jugador_b)

        if estado_nuevo == Partida.Estado.EN_JUEGO and estado_actual != Partida.Estado.EN_JUEGO:
            attrs["hora_inicio"] = timezone.now()

        return attrs

    def _validar_ocupacion(self, espacio, jugador_a, jugador_b):
        """Mesa libre y jugadores libres, mirando TODOS los torneos (ver logica.py)."""
        if espacio is None:
            raise serializers.ValidationError(
                {"espacio": "Para llamar o jugar la partida hay que asignarle un espacio."}
            )
        excluir = self.instance.pk if self.instance is not None else None

        ocupada = logica.mesa_ocupada_por(espacio, excluir)
        if ocupada is not None:
            raise serializers.ValidationError(
                {"espacio": f"{espacio.nombre} está ocupado por otra partida "
                            f"({ocupada.torneo.nombre}, ronda {ocupada.ronda})."}
            )

        for inscripcion in (jugador_a, jugador_b):
            if inscripcion is None:
                continue
            choque = logica.partida_activa_de(inscripcion.participante_id, excluir)
            if choque is not None:
                raise serializers.ValidationError(
                    f"{inscripcion.participante.nombre_completo} ya está llamado o jugando en "
                    f"otra partida: {logica.describir_partida(choque)}."
                )


# ---------------------------------------------------------------------------
# ResultadoPartida
# ---------------------------------------------------------------------------

class ResultadoPartidaSerializer(serializers.ModelSerializer):
    # Declarada a mano: la regla "una partida, un resultado" se revisa con mensaje propio
    partida = serializers.PrimaryKeyRelatedField(queryset=Partida.objects.all())
    torneo = serializers.IntegerField(source="partida.torneo_id", read_only=True)
    torneo_nombre = serializers.CharField(source="partida.torneo.nombre", read_only=True)
    ronda = serializers.IntegerField(source="partida.ronda", read_only=True)
    jugador_a_nombre = serializers.CharField(
        source="partida.jugador_a.participante.nombre_completo", read_only=True
    )
    jugador_b_nombre = serializers.CharField(
        source="partida.jugador_b.participante.nombre_completo",
        read_only=True,
        allow_null=True,
    )
    ganador_nombre = serializers.CharField(
        source="ganador.participante.nombre_completo", read_only=True, allow_null=True
    )

    class Meta:
        model = ResultadoPartida
        fields = [
            "id",
            "partida",
            "torneo",
            "torneo_nombre",
            "ronda",
            "jugador_a_nombre",
            "jugador_b_nombre",
            "puntaje_a",
            "puntaje_b",
            "ganador",
            "ganador_nombre",
            "registrado_por",
            "registrado_en",
            "observaciones",
        ]
        read_only_fields = ["registrado_en"]
        # Con sesión de juez se llena solo (ver completar_registrado_por)
        extra_kwargs = {"registrado_por": {"required": False}}

    def validate(self, attrs):
        resultado = self.instance
        completar_registrado_por(self, attrs)

        if resultado is not None:
            if "partida" in attrs and attrs["partida"].pk != resultado.partida_id:
                raise serializers.ValidationError(
                    {"partida": "No se puede mover un resultado a otra partida."}
                )
            verificar_resultado_editable(resultado)

        partida = valor_actual(self, attrs, "partida")
        torneo = partida.torneo

        if resultado is None:
            if ResultadoPartida.objects.filter(partida=partida).exists():
                raise serializers.ValidationError(
                    {"partida": "Esta partida ya tiene resultado; corrígelo con PATCH."}
                )
            if partida.estado != Partida.Estado.EN_JUEGO:
                raise serializers.ValidationError(
                    {"partida": f"La partida tiene que estar en juego para registrar su resultado "
                                f"(está {partida.get_estado_display().lower()})."}
                )

        # Por marcas: el resultado lo pone la API; a mano solo para desempatar
        if torneo.disciplina.es_marca and partida.jugador_b_id is not None:
            if not logica.empate_de_marcas(partida):
                raise serializers.ValidationError(
                    {"partida": "Esta partida se decide por marcas: el resultado se registra solo "
                                "al completar los intentos. A mano solo se decide un empate de marcas."}
                )
            if valor_actual(self, attrs, "ganador") is None:
                raise serializers.ValidationError(
                    {"ganador": "Hay empate de marcas: indica quién gana el desempate."}
                )

        ganador = valor_actual(self, attrs, "ganador")
        puntaje_a = valor_actual(self, attrs, "puntaje_a")
        puntaje_b = valor_actual(self, attrs, "puntaje_b")

        if ganador is not None:
            if ganador.pk not in (partida.jugador_a_id, partida.jugador_b_id):
                raise serializers.ValidationError(
                    {"ganador": "El ganador tiene que ser uno de los dos jugadores de la partida."}
                )
        else:
            admite_empate = (
                torneo.disciplina.permite_empate
                and torneo.formato == Torneo.Formato.POR_PUNTOS
            )
            if not admite_empate:
                raise serializers.ValidationError(
                    {"ganador": "Indica un ganador: en este torneo no hay empates "
                                "(solo en disciplinas que lo permiten y con formato por puntos)."}
                )

        if puntaje_a is not None and puntaje_b is not None:
            if ganador is None and puntaje_a != puntaje_b:
                raise serializers.ValidationError(
                    "Con empate los dos puntajes tienen que ser iguales."
                )
            if ganador is not None and ganador.pk == partida.jugador_a_id and puntaje_a <= puntaje_b:
                raise serializers.ValidationError(
                    "Los puntajes no calzan con el ganador: ganó el jugador A, "
                    "así que puntaje_a tiene que ser mayor."
                )
            if ganador is not None and ganador.pk == partida.jugador_b_id and puntaje_b <= puntaje_a:
                raise serializers.ValidationError(
                    "Los puntajes no calzan con el ganador: ganó el jugador B, "
                    "así que puntaje_b tiene que ser mayor."
                )

        return attrs

    def create(self, validated_data):
        # Resultado, cierre de la partida y llamado de la siguiente van juntos o no va ninguno
        with transaction.atomic():
            resultado = super().create(validated_data)
            partida = resultado.partida
            partida.estado = Partida.Estado.FINALIZADA
            partida.hora_fin = timezone.now()
            partida.save(update_fields=["estado", "hora_fin"])
            # Se liberó la mesa: si el evento tiene despacho automático, pasa el siguiente
            logica.despachar_si_corresponde(partida.torneo.evento)
        return resultado


# ---------------------------------------------------------------------------
# Intento
# ---------------------------------------------------------------------------

class IntentoSerializer(serializers.ModelSerializer):
    participante_nombre = serializers.CharField(
        source="inscripcion.participante.nombre_completo", read_only=True
    )
    torneo = serializers.IntegerField(source="inscripcion.torneo_id", read_only=True)
    torneo_nombre = serializers.CharField(source="inscripcion.torneo.nombre", read_only=True)
    texto = serializers.SerializerMethodField()

    class Meta:
        model = Intento
        fields = [
            "id",
            "inscripcion",
            "participante_nombre",
            "torneo",
            "torneo_nombre",
            "partida",
            "ronda",
            "numero",
            "valor",
            "penalizado",
            "nulo",
            "texto",
            "registrado_por",
            "registrado_en",
        ]
        read_only_fields = ["registrado_en"]
        # Si no se envía la ronda, se usa la de la partida o la actual del torneo.
        # registrado_por se llena solo con la sesión del juez.
        extra_kwargs = {"ronda": {"required": False}, "registrado_por": {"required": False}}
        # El intento repetido se revisa en validate() con un mensaje propio
        validators = []

    def get_texto(self, obj):
        regla = obj.inscripcion.torneo.regla
        if regla is None:
            return ""
        return texto_intento(obj.valor, obj.penalizado, obj.nulo, regla)

    def validate(self, attrs):
        intento = self.instance
        completar_registrado_por(self, attrs)

        if intento is not None:
            if "inscripcion" in attrs and attrs["inscripcion"].pk != intento.inscripcion_id:
                raise serializers.ValidationError(
                    {"inscripcion": "No se puede pasar un intento a otro competidor."}
                )
            if "partida" in attrs and getattr(attrs["partida"], "pk", None) != intento.partida_id:
                raise serializers.ValidationError(
                    {"partida": "No se puede pasar un intento a otra partida."}
                )
            verificar_intento_editable(intento)

        inscripcion = valor_actual(self, attrs, "inscripcion")
        partida = valor_actual(self, attrs, "partida")
        torneo = inscripcion.torneo
        disciplina = torneo.disciplina
        nombre = inscripcion.participante.nombre_completo

        # 1) El torneo y la inscripción
        if not disciplina.es_marca:
            raise serializers.ValidationError(
                {"inscripcion": f'"{disciplina.nombre}" se decide por resultado: no lleva intentos.'}
            )
        if torneo.estado != Torneo.Estado.EN_CURSO:
            raise serializers.ValidationError(
                {"inscripcion": f'El torneo "{torneo.nombre}" no está en curso.'}
            )
        if inscripcion.estado != Inscripcion.Estado.CONFIRMADA:
            raise serializers.ValidationError(
                {"inscripcion": f"La inscripción de {nombre} no está confirmada."}
            )

        # 2) Ranking (por_marca) o duelo (eliminación / por puntos)
        if torneo.formato == Torneo.Formato.POR_MARCA:
            if partida is not None:
                raise serializers.ValidationError(
                    {"partida": "En un torneo por marca los intentos van sin partida (es un ranking)."}
                )
            ronda_propia = torneo.ronda_actual
        else:
            if partida is None:
                raise serializers.ValidationError(
                    {"partida": "En este torneo los intentos van dentro de una partida: indica cuál."}
                )
            if partida.torneo_id != torneo.pk:
                raise serializers.ValidationError(
                    {"partida": f'La partida {partida.pk} es de otro torneo, no de "{torneo.nombre}".'}
                )
            if partida.jugador_b_id is None:
                raise serializers.ValidationError({"partida": "Un pase libre (bye) no lleva intentos."})
            if inscripcion.pk not in (partida.jugador_a_id, partida.jugador_b_id):
                raise serializers.ValidationError(
                    {"inscripcion": f"{nombre} no juega la partida {partida.pk}."}
                )
            if partida.estado not in (Partida.Estado.EN_JUEGO, Partida.Estado.FINALIZADA):
                raise serializers.ValidationError(
                    {"partida": "Primero pon la partida en juego (estado en_juego)."}
                )
            ronda_propia = partida.ronda

        ronda = attrs.get("ronda") or (intento.ronda if intento is not None else ronda_propia)
        if ronda != ronda_propia or ronda != torneo.ronda_actual:
            raise serializers.ValidationError(
                {"ronda": f"Solo se registran intentos de la ronda actual ({torneo.ronda_actual})."}
            )
        attrs["ronda"] = ronda

        if inscripcion.ronda_alcanzada < ronda:
            raise serializers.ValidationError(
                {"inscripcion": f"{nombre} no clasificó a la ronda {ronda}."}
            )

        # 3) El número de intento lo limita el torneo
        numero = valor_actual(self, attrs, "numero")
        if not 1 <= numero <= torneo.intentos:
            raise serializers.ValidationError(
                {"numero": f"En este torneo cada uno hace {torneo.intentos} intento(s): va de 1 a {torneo.intentos}."}
            )

        # 4) La marca: un nulo no tiene valor; si no, el valor es obligatorio
        nulo = valor_actual(self, attrs, "nulo", False)
        penalizado = valor_actual(self, attrs, "penalizado", False)
        if nulo:
            attrs["valor"] = None
            attrs["penalizado"] = False
        else:
            if valor_actual(self, attrs, "valor") is None:
                if disciplina.decimales:
                    ejemplo = formatear(1234, torneo.regla)
                    formato = f"entero sin punto: con {disciplina.decimales} decimal(es), 1234 = {ejemplo}"
                else:
                    formato = "un número entero"
                raise serializers.ValidationError(
                    {"valor": f"Si el intento no es nulo, la marca es obligatoria ({formato})."}
                )
            if penalizado and not disciplina.penalizacion:
                raise serializers.ValidationError(
                    {"penalizado": f'"{disciplina.nombre}" no tiene penalización.'}
                )

        repetido = Intento.objects.filter(inscripcion=inscripcion, ronda=ronda, numero=numero)
        if intento is not None:
            repetido = repetido.exclude(pk=intento.pk)
        if repetido.exists():
            raise serializers.ValidationError(
                f"{nombre} ya tiene registrado el intento {numero} de la ronda {ronda}."
            )

        return attrs

    def create(self, validated_data):
        # El intento y el resultado del duelo van juntos o no va ninguno
        with transaction.atomic():
            intento = super().create(validated_data)
            if intento.partida_id is not None:
                logica.decidir_por_marcas(intento.partida, intento.registrado_por)
        return intento

    def update(self, instance, validated_data):
        with transaction.atomic():
            intento = super().update(instance, validated_data)
            if intento.partida_id is not None:
                logica.decidir_por_marcas(intento.partida, intento.registrado_por)
        return intento


# ---------------------------------------------------------------------------
# Datos de entrada de las acciones (no corresponden a un modelo)
# ---------------------------------------------------------------------------

class AccesoSerializer(serializers.Serializer):
    """POST /participantes/acceso/: el RUT y, si es juez o portero, su PIN."""

    rut = serializers.CharField(max_length=20)
    pin = serializers.CharField(max_length=6, required=False, allow_blank=True)

    def validate_rut(self, value):
        try:
            return normalizar_rut(value)
        except ValueError as error:
            raise serializers.ValidationError(str(error))


class IngresoSerializer(serializers.Serializer):
    """POST /eventos/{id}/registrar_ingreso/ y anular_ingreso/: {"participante": <id>}."""

    participante = serializers.PrimaryKeyRelatedField(queryset=Participante.objects.all())


class InscripcionMasivaSerializer(serializers.Serializer):
    """POST /torneos/{id}/inscribir/: varios participantes de una vez."""

    participantes = serializers.ListField(
        child=serializers.IntegerField(min_value=1), allow_empty=False, max_length=300
    )
    # True: quedan confirmadas (si hay cupo). False: quedan pendientes.
    confirmar = serializers.BooleanField(default=True)
