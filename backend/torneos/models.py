"""
Modelos de TorneoHub Campus (9 modelos).

Mapa rápido de relaciones:
    Evento 1──N Torneo N──1 Disciplina N──M Espacio
    Torneo 1──N Inscripcion N──1 Participante
    Torneo 1──N Partida (jugador_a / jugador_b -> Inscripcion) 1──1 ResultadoPartida
    Inscripcion 1──N Intento   (solo torneos por marca: speedcubing)

La justificación de cada on_delete está en docs/modelo-datos.md.
"""
from django.db import models


class Evento(models.Model):
    """Jornada que agrupa varios torneos que corren en paralelo."""

    class Estado(models.TextChoices):
        PLANIFICADO = "planificado", "Planificado"
        EN_CURSO = "en_curso", "En curso"
        FINALIZADO = "finalizado", "Finalizado"

    nombre = models.CharField(max_length=120)
    sede = models.CharField(max_length=120, default="INACAP Puerto Montt")
    fecha_inicio = models.DateTimeField()
    fecha_fin = models.DateTimeField()
    descripcion = models.TextField(blank=True)
    estado = models.CharField(
        max_length=20, choices=Estado.choices, default=Estado.PLANIFICADO
    )

    class Meta:
        ordering = ["-fecha_inicio"]
        verbose_name = "evento"
        verbose_name_plural = "eventos"

    def __str__(self):
        return self.nombre


class Disciplina(models.Model):
    """Catálogo de reglas: ajedrez, Magic, cubo 3x3, etc."""

    class TipoCompetencia(models.TextChoices):
        ENFRENTAMIENTO = "enfrentamiento", "Enfrentamiento (1 vs 1)"
        MARCA = "marca", "Marca por tiempo"

    class FormatoMarca(models.TextChoices):
        AO5 = "ao5", "Promedio de 5 (Ao5)"
        MO3 = "mo3", "Media de 3 (Mo3)"

    nombre = models.CharField(max_length=80, unique=True)
    tipo_competencia = models.CharField(
        max_length=20, choices=TipoCompetencia.choices
    )
    permite_empate = models.BooleanField(default=False)
    formato_marca = models.CharField(
        max_length=5, choices=FormatoMarca.choices, null=True, blank=True
    )
    reglas = models.TextField(blank=True)
    activa = models.BooleanField(default=True)

    class Meta:
        ordering = ["nombre"]
        verbose_name = "disciplina"
        verbose_name_plural = "disciplinas"

    def __str__(self):
        return self.nombre

    @property
    def es_marca(self):
        return self.tipo_competencia == self.TipoCompetencia.MARCA

    @property
    def intentos_por_ronda(self):
        """Cantidad de intentos de cada competidor por ronda (5 en Ao5, 3 en Mo3)."""
        if self.formato_marca == self.FormatoMarca.AO5:
            return 5
        if self.formato_marca == self.FormatoMarca.MO3:
            return 3
        return 0


class Torneo(models.Model):
    """Un torneo de una disciplina dentro de un evento."""

    class Formato(models.TextChoices):
        ELIMINACION_DIRECTA = "eliminacion_directa", "Eliminación directa"
        POR_PUNTOS = "por_puntos", "Por puntos"
        POR_MARCA = "por_marca", "Por marca (tiempo)"

    class Estado(models.TextChoices):
        BORRADOR = "borrador", "Borrador"
        INSCRIPCIONES_ABIERTAS = "inscripciones_abiertas", "Inscripciones abiertas"
        EN_CURSO = "en_curso", "En curso"
        FINALIZADO = "finalizado", "Finalizado"

    evento = models.ForeignKey(
        Evento, on_delete=models.PROTECT, related_name="torneos"
    )
    disciplina = models.ForeignKey(
        Disciplina, on_delete=models.PROTECT, related_name="torneos"
    )
    nombre = models.CharField(max_length=120)
    formato = models.CharField(max_length=25, choices=Formato.choices)
    cupo_maximo = models.PositiveIntegerField()
    estado = models.CharField(
        max_length=25, choices=Estado.choices, default=Estado.BORRADOR
    )
    # Solo lo cambian las acciones iniciar/siguiente_ronda (solo lectura en la API)
    ronda_actual = models.PositiveIntegerField(default=0)
    # Solo para por_marca: cuántos pasan a la ronda siguiente
    clasifican_por_ronda = models.PositiveIntegerField(null=True, blank=True)

    class Meta:
        ordering = ["evento_id", "nombre"]
        verbose_name = "torneo"
        verbose_name_plural = "torneos"

    def __str__(self):
        return f"{self.nombre} — {self.evento.nombre}"


class Participante(models.Model):
    """Persona que compite. El RUT se guarda normalizado: 12345678-K."""

    nombre_completo = models.CharField(max_length=120)
    rut = models.CharField(max_length=12, unique=True)
    correo = models.EmailField(unique=True)
    carrera = models.CharField(max_length=120, blank=True)
    alias = models.CharField(max_length=60, blank=True)
    telefono = models.CharField(max_length=20, blank=True)
    activo = models.BooleanField(default=True)

    class Meta:
        ordering = ["nombre_completo"]
        verbose_name = "participante"
        verbose_name_plural = "participantes"

    def __str__(self):
        return f"{self.nombre_completo} ({self.rut})"


class Inscripcion(models.Model):
    """Un participante inscrito en un torneo."""

    class Estado(models.TextChoices):
        PENDIENTE = "pendiente", "Pendiente"
        CONFIRMADA = "confirmada", "Confirmada"
        CANCELADA = "cancelada", "Cancelada"

    torneo = models.ForeignKey(
        Torneo, on_delete=models.CASCADE, related_name="inscripciones"
    )
    participante = models.ForeignKey(
        Participante, on_delete=models.PROTECT, related_name="inscripciones"
    )
    estado = models.CharField(
        max_length=15, choices=Estado.choices, default=Estado.PENDIENTE
    )
    check_in = models.BooleanField(default=False)
    semilla = models.PositiveIntegerField(null=True, blank=True)
    # Hasta qué ronda llegó (sube en siguiente_ronda de los torneos por marca)
    ronda_alcanzada = models.PositiveIntegerField(default=1)
    fecha_inscripcion = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["torneo_id", "id"]
        verbose_name = "inscripción"
        verbose_name_plural = "inscripciones"
        constraints = [
            models.UniqueConstraint(
                fields=["torneo", "participante"], name="inscripcion_unica"
            ),
        ]

    def __str__(self):
        return f"{self.participante.nombre_completo} en {self.torneo.nombre}"


class Espacio(models.Model):
    """Mesa, estación de cubo, consola o tablero donde se juega."""

    class Tipo(models.TextChoices):
        MESA = "mesa", "Mesa"
        ESTACION_CUBO = "estacion_cubo", "Estación de cubo"
        CONSOLA = "consola", "Consola"
        TABLERO = "tablero", "Tablero"
        OTRO = "otro", "Otro"

    nombre = models.CharField(max_length=80, unique=True)
    ubicacion = models.CharField(max_length=120)
    tipo = models.CharField(max_length=20, choices=Tipo.choices)
    activo = models.BooleanField(default=True)
    observaciones = models.TextField(blank=True)
    # Disciplinas que se pueden jugar en este espacio
    disciplinas = models.ManyToManyField(Disciplina, related_name="espacios")

    class Meta:
        ordering = ["nombre"]
        verbose_name = "espacio"
        verbose_name_plural = "espacios"

    def __str__(self):
        return f"{self.nombre} ({self.ubicacion})"


class Partida(models.Model):
    """Enfrentamiento 1 vs 1 (solo torneos de enfrentamiento).

    Los jugadores apuntan a Inscripcion, no a Participante: así cualquier
    jugador de una partida está, por diseño, inscrito en ese torneo.
    """

    class Estado(models.TextChoices):
        PENDIENTE = "pendiente", "Pendiente"
        LLAMADA = "llamada", "Llamada a mesa"
        EN_JUEGO = "en_juego", "En juego"
        FINALIZADA = "finalizada", "Finalizada"

    torneo = models.ForeignKey(
        Torneo, on_delete=models.CASCADE, related_name="partidas"
    )
    ronda = models.PositiveIntegerField()
    espacio = models.ForeignKey(
        Espacio,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="partidas",
    )
    jugador_a = models.ForeignKey(
        Inscripcion, on_delete=models.RESTRICT, related_name="partidas_como_a"
    )
    # null = pase libre (bye)
    jugador_b = models.ForeignKey(
        Inscripcion,
        on_delete=models.RESTRICT,
        null=True,
        blank=True,
        related_name="partidas_como_b",
    )
    hora_programada = models.DateTimeField(null=True, blank=True)
    estado = models.CharField(
        max_length=15, choices=Estado.choices, default=Estado.PENDIENTE
    )
    # Las pone la API (al pasar a en_juego y al registrar el resultado)
    hora_inicio = models.DateTimeField(null=True, blank=True)
    hora_fin = models.DateTimeField(null=True, blank=True)

    class Meta:
        ordering = ["torneo_id", "ronda", "id"]
        verbose_name = "partida"
        verbose_name_plural = "partidas"

    def __str__(self):
        rival = self.jugador_b.participante.nombre_completo if self.jugador_b else "BYE"
        return (
            f"{self.torneo.nombre} R{self.ronda}: "
            f"{self.jugador_a.participante.nombre_completo} vs {rival}"
        )


class ResultadoPartida(models.Model):
    """Resultado de una partida. ganador = null significa empate."""

    partida = models.OneToOneField(
        Partida, on_delete=models.CASCADE, related_name="resultado"
    )
    puntaje_a = models.PositiveIntegerField(null=True, blank=True)
    puntaje_b = models.PositiveIntegerField(null=True, blank=True)
    ganador = models.ForeignKey(
        Inscripcion,
        on_delete=models.RESTRICT,
        null=True,
        blank=True,
        related_name="victorias",
    )
    registrado_por = models.CharField(max_length=120)
    registrado_en = models.DateTimeField(auto_now_add=True)
    observaciones = models.TextField(blank=True)

    class Meta:
        ordering = ["-registrado_en"]
        verbose_name = "resultado"
        verbose_name_plural = "resultados"

    def __str__(self):
        if self.ganador is None:
            return f"Empate en {self.partida}"
        return f"Gana {self.ganador.participante.nombre_completo} ({self.partida})"


class Intento(models.Model):
    """Un solve cronometrado (solo torneos por marca)."""

    class Penalizacion(models.TextChoices):
        NINGUNA = "ninguna", "Ninguna"
        MAS_DOS = "mas_dos", "+2"
        DNF = "dnf", "DNF"

    inscripcion = models.ForeignKey(
        Inscripcion, on_delete=models.CASCADE, related_name="intentos"
    )
    ronda = models.PositiveIntegerField()
    numero = models.PositiveSmallIntegerField()
    # Centésimas de segundo (1234 = 12.34 s). null si es DNF.
    tiempo_cs = models.PositiveIntegerField(null=True, blank=True)
    penalizacion = models.CharField(
        max_length=10, choices=Penalizacion.choices, default=Penalizacion.NINGUNA
    )
    registrado_por = models.CharField(max_length=120)
    registrado_en = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["inscripcion_id", "ronda", "numero"]
        verbose_name = "intento"
        verbose_name_plural = "intentos"
        constraints = [
            models.UniqueConstraint(
                fields=["inscripcion", "ronda", "numero"], name="intento_unico"
            ),
        ]

    def __str__(self):
        return (
            f"{self.inscripcion.participante.nombre_completo} "
            f"R{self.ronda} intento {self.numero}"
        )
