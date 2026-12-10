"""Modelos de TorneoHub Campus (10 modelos, todos relacionados).

Evento ─< Torneo >─ Disciplina >─< Espacio
              │
              ├─< Inscripcion >─ Participante
              │        │
              └─< Partida ─ ResultadoPartida
                       │
                       └─< Intento (marcas)

Pantalla >─ Espacio (mesa) ó Torneo (juego) ó Evento (tablero general)

La justificación de cada ``on_delete`` está en docs/modelo-datos.md.
"""

from django.core.validators import MaxValueValidator
from django.db import models


class Evento(models.Model):
    """Jornada que agrupa varios torneos que se juegan en paralelo."""

    class Estado(models.TextChoices):
        PLANIFICADO = "planificado", "Planificado"
        EN_CURSO = "en_curso", "En curso"
        FINALIZADO = "finalizado", "Finalizado"

    nombre = models.CharField(max_length=120)
    sede = models.CharField(max_length=120, default="INACAP Puerto Montt")
    fecha_inicio = models.DateTimeField()
    fecha_fin = models.DateTimeField()
    descripcion = models.TextField(blank=True)
    estado = models.CharField(max_length=20, choices=Estado.choices, default=Estado.PLANIFICADO)

    class Meta:
        ordering = ["-fecha_inicio"]
        verbose_name = "evento"
        verbose_name_plural = "eventos"

    def __str__(self):
        return self.nombre


class Disciplina(models.Model):
    """Catálogo de reglas: cómo se decide y cómo se mide una disciplina."""

    class Tipo(models.TextChoices):
        ENFRENTAMIENTO = "enfrentamiento", "Por resultado"
        MARCA = "marca", "Por marcas"

    nombre = models.CharField(max_length=80, unique=True)
    tipo_competencia = models.CharField(max_length=20, choices=Tipo.choices, default=Tipo.ENFRENTAMIENTO)
    permite_empate = models.BooleanField(default=False)
    # Los cuatro campos siguientes solo se usan si la disciplina es por marcas.
    gana_menor = models.BooleanField(default=True)
    unidad = models.CharField(max_length=20, blank=True)
    decimales = models.PositiveSmallIntegerField(default=0, validators=[MaxValueValidator(3)])
    penalizacion = models.PositiveIntegerField(default=0)
    reglas = models.TextField(blank=True)
    activa = models.BooleanField(default=True)

    class Meta:
        ordering = ["nombre"]
        verbose_name = "disciplina"
        verbose_name_plural = "disciplinas"

    def __str__(self):
        return self.nombre

    @property
    def es_por_marcas(self):
        return self.tipo_competencia == self.Tipo.MARCA


class Torneo(models.Model):
    """Un torneo de una disciplina dentro de un evento."""

    class Formato(models.TextChoices):
        ELIMINACION = "eliminacion_directa", "Eliminación directa"
        PUNTOS = "por_puntos", "Por puntos"
        MARCA = "por_marca", "Por marca (ranking)"

    class Estado(models.TextChoices):
        BORRADOR = "borrador", "Borrador"
        INSCRIPCIONES = "inscripciones_abiertas", "Inscripciones abiertas"
        EN_CURSO = "en_curso", "En curso"
        FINALIZADO = "finalizado", "Finalizado"

    evento = models.ForeignKey(Evento, on_delete=models.PROTECT, related_name="torneos")
    disciplina = models.ForeignKey(Disciplina, on_delete=models.PROTECT, related_name="torneos")
    nombre = models.CharField(max_length=120)
    formato = models.CharField(max_length=25, choices=Formato.choices)
    cupo_maximo = models.PositiveIntegerField()
    estado = models.CharField(max_length=25, choices=Estado.choices, default=Estado.BORRADOR)
    ronda_actual = models.PositiveIntegerField(default=0)
    clasifican_por_ronda = models.PositiveIntegerField(null=True, blank=True)
    # Solo para disciplinas por marcas: cuántos intentos y cuántos se descartan.
    intentos = models.PositiveSmallIntegerField(null=True, blank=True)
    descartar_mejores = models.PositiveSmallIntegerField(default=0)
    descartar_peores = models.PositiveSmallIntegerField(default=0)

    class Meta:
        ordering = ["evento_id", "id"]
        verbose_name = "torneo"
        verbose_name_plural = "torneos"

    def __str__(self):
        return self.nombre


class Participante(models.Model):
    """Toda persona de la jornada. Su rol decide qué pantallas ve en la app."""

    class Rol(models.TextChoices):
        JUGADOR = "jugador", "Jugador"
        JUEZ = "juez", "Juez"
        PORTERO = "portero", "Portero"

    nombre_completo = models.CharField(max_length=120)
    rut = models.CharField(max_length=12, unique=True)  # normalizado: 12345678-K
    correo = models.EmailField(unique=True)
    rol = models.CharField(max_length=10, choices=Rol.choices, default=Rol.JUGADOR)
    carrera = models.CharField(max_length=120, blank=True)
    alias = models.CharField(max_length=40, blank=True)
    telefono = models.CharField(max_length=20, blank=True)
    activo = models.BooleanField(default=True)

    class Meta:
        ordering = ["nombre_completo"]
        verbose_name = "participante"
        verbose_name_plural = "participantes"

    def __str__(self):
        return f"{self.nombre_completo} ({self.rut})"


class Inscripcion(models.Model):
    """Un jugador inscrito en un torneo."""

    class Estado(models.TextChoices):
        PENDIENTE = "pendiente", "Pendiente"
        CONFIRMADA = "confirmada", "Confirmada"
        CANCELADA = "cancelada", "Cancelada"

    torneo = models.ForeignKey(Torneo, on_delete=models.CASCADE, related_name="inscripciones")
    participante = models.ForeignKey(Participante, on_delete=models.PROTECT, related_name="inscripciones")
    estado = models.CharField(max_length=12, choices=Estado.choices, default=Estado.PENDIENTE)
    check_in = models.BooleanField(default=False)
    semilla = models.PositiveIntegerField(null=True, blank=True)
    ronda_alcanzada = models.PositiveIntegerField(default=1)
    fecha_inscripcion = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["torneo_id", "semilla", "id"]
        verbose_name = "inscripción"
        verbose_name_plural = "inscripciones"
        constraints = [
            models.UniqueConstraint(fields=["torneo", "participante"], name="inscripcion_unica_por_torneo"),
        ]

    def __str__(self):
        return f"{self.participante.nombre_completo} en {self.torneo.nombre}"


class Espacio(models.Model):
    """Lugar físico donde se juega: mesa, consola, estación de cubo..."""

    nombre = models.CharField(max_length=80, unique=True)
    ubicacion = models.CharField(max_length=120)
    tipo = models.CharField(max_length=40, blank=True)
    activo = models.BooleanField(default=True)
    observaciones = models.TextField(blank=True)
    disciplinas = models.ManyToManyField(Disciplina, related_name="espacios")

    class Meta:
        ordering = ["nombre"]
        verbose_name = "espacio"
        verbose_name_plural = "espacios"

    def __str__(self):
        return self.nombre


class Partida(models.Model):
    """Un enfrentamiento 1 vs 1 (eliminación o por puntos, de cualquier disciplina)."""

    class Estado(models.TextChoices):
        PENDIENTE = "pendiente", "Pendiente"
        LLAMADA = "llamada", "Llamada a mesa"
        EN_JUEGO = "en_juego", "En juego"
        FINALIZADA = "finalizada", "Finalizada"

    torneo = models.ForeignKey(Torneo, on_delete=models.CASCADE, related_name="partidas")
    ronda = models.PositiveIntegerField()
    espacio = models.ForeignKey(
        Espacio, on_delete=models.SET_NULL, null=True, blank=True, related_name="partidas"
    )
    jugador_a = models.ForeignKey(Inscripcion, on_delete=models.RESTRICT, related_name="partidas_como_a")
    # null = pase libre (bye)
    jugador_b = models.ForeignKey(
        Inscripcion, on_delete=models.RESTRICT, null=True, blank=True, related_name="partidas_como_b"
    )
    hora_programada = models.DateTimeField(null=True, blank=True)
    estado = models.CharField(max_length=12, choices=Estado.choices, default=Estado.PENDIENTE)
    hora_inicio = models.DateTimeField(null=True, blank=True)  # la pone la API
    hora_fin = models.DateTimeField(null=True, blank=True)  # la pone la API

    class Meta:
        ordering = ["torneo_id", "ronda", "id"]
        verbose_name = "partida"
        verbose_name_plural = "partidas"

    def __str__(self):
        rival = self.jugador_b.participante.nombre_completo if self.jugador_b_id else "pase libre"
        return f"R{self.ronda}: {self.jugador_a.participante.nombre_completo} vs {rival}"


class ResultadoPartida(models.Model):
    """Resultado de una partida. ganador = null significa empate."""

    partida = models.OneToOneField(Partida, on_delete=models.CASCADE, related_name="resultado")
    puntaje_a = models.PositiveIntegerField(null=True, blank=True)
    puntaje_b = models.PositiveIntegerField(null=True, blank=True)
    ganador = models.ForeignKey(
        Inscripcion, on_delete=models.RESTRICT, null=True, blank=True, related_name="partidas_ganadas"
    )
    registrado_por = models.CharField(max_length=120)
    registrado_en = models.DateTimeField(auto_now_add=True)
    observaciones = models.TextField(blank=True)

    class Meta:
        ordering = ["-registrado_en", "-id"]
        verbose_name = "resultado de partida"
        verbose_name_plural = "resultados de partida"

    def __str__(self):
        return f"Resultado de {self.partida}"


class Intento(models.Model):
    """Un intento con marca (solo disciplinas por marcas).

    ``valor`` va en la escala de la disciplina: con 2 decimales, 1234 = 12.34.
    Con partida decide un duelo; sin partida suma al ranking de un torneo por marca.
    """

    inscripcion = models.ForeignKey(Inscripcion, on_delete=models.CASCADE, related_name="intentos")
    partida = models.ForeignKey(
        Partida, on_delete=models.CASCADE, null=True, blank=True, related_name="intentos"
    )
    ronda = models.PositiveIntegerField()
    numero = models.PositiveSmallIntegerField()
    valor = models.PositiveIntegerField(null=True, blank=True)
    penalizado = models.BooleanField(default=False)
    nulo = models.BooleanField(default=False)
    registrado_por = models.CharField(max_length=120)
    registrado_en = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["inscripcion_id", "ronda", "numero"]
        verbose_name = "intento"
        verbose_name_plural = "intentos"
        constraints = [
            models.UniqueConstraint(fields=["inscripcion", "ronda", "numero"], name="intento_unico_por_ronda"),
        ]

    def __str__(self):
        return f"Intento {self.numero} R{self.ronda} de {self.inscripcion.participante.nombre_completo}"


class Pantalla(models.Model):
    """Una pantalla física (TV o monitor) del evento.

    La TV se registra sola con un nombre (por ejemplo "Pantalla 01") y queda
    "sin asignar". Desde el panel (Gestión → Pantallas) el organizador decide
    qué muestra: una mesa, un juego (torneo) o el tablero general del evento.
    La TV consulta la API cada 5 s y cambia sola.
    """

    class Tipo(models.TextChoices):
        SIN_ASIGNAR = "sin_asignar", "Sin asignar"
        MESA = "mesa", "Mesa"
        JUEGO = "juego", "Juego (torneo)"
        EVENTO = "evento", "Tablero general del evento"

    nombre = models.CharField(max_length=80, unique=True)
    tipo = models.CharField(max_length=12, choices=Tipo.choices, default=Tipo.SIN_ASIGNAR)
    # Solo se usa uno de los tres, según el tipo.
    espacio = models.ForeignKey(
        Espacio, on_delete=models.SET_NULL, null=True, blank=True, related_name="pantallas"
    )
    torneo = models.ForeignKey(
        Torneo, on_delete=models.SET_NULL, null=True, blank=True, related_name="pantallas"
    )
    evento = models.ForeignKey(
        Evento, on_delete=models.SET_NULL, null=True, blank=True, related_name="pantallas"
    )
    orden = models.PositiveIntegerField(default=0)
    activa = models.BooleanField(default=True)
    ultima_conexion = models.DateTimeField(null=True, blank=True)  # la pone la API

    class Meta:
        ordering = ["orden", "id"]
        verbose_name = "pantalla"
        verbose_name_plural = "pantallas"

    def __str__(self):
        return self.nombre
