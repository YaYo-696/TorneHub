"""
Modelos de TorneoHub Campus (9 modelos).

Mapa rápido de relaciones:
    Evento 1──N Torneo N──1 Disciplina N──M Espacio
    Torneo 1──N Inscripcion N──1 Participante
    Torneo 1──N Partida (jugador_a / jugador_b -> Inscripcion) 1──1 ResultadoPartida
    Inscripcion 1──N Intento N──1 Partida (opcional)   (solo disciplinas por marcas)

Nada es fijo de una disciplina en particular: cómo se mide una marca lo dice
la Disciplina (gana la menor o la mayor, unidad, decimales, penalización) y
cómo se calcula lo dice el Torneo (intentos y cuántos se descartan).

La justificación de cada on_delete está en docs/modelo-datos.md.
"""
from django.db import models

from .marcas import Regla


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
    # True: cuando una mesa se libera, la API llama sola a la siguiente partida
    # (ver logica.despachar). False: el organizador llama a mano.
    despacho_automatico = models.BooleanField(default=True)

    class Meta:
        ordering = ["-fecha_inicio"]
        verbose_name = "evento"
        verbose_name_plural = "eventos"

    def __str__(self):
        return self.nombre


class Disciplina(models.Model):
    """Qué se juega y cómo se decide: ajedrez, Magic, cubo, dardos, lo que sea."""

    class TipoCompetencia(models.TextChoices):
        ENFRENTAMIENTO = "enfrentamiento", "Por resultado (se informa quién ganó)"
        MARCA = "marca", "Por marcas (cada uno registra sus intentos)"

    nombre = models.CharField(max_length=80, unique=True)
    tipo_competencia = models.CharField(
        max_length=20, choices=TipoCompetencia.choices
    )
    permite_empate = models.BooleanField(default=False)
    # --- Solo disciplinas por marcas ---
    # True: gana la marca menor (un tiempo). False: gana la mayor (puntos, metros).
    gana_menor = models.BooleanField(default=True)
    # Texto libre para mostrar: "s", "pts", "m", "kg"... (puede ir vacío)
    unidad = models.CharField(max_length=20, blank=True)
    # Las marcas se guardan como enteros: con 2 decimales, 1234 = 12.34
    decimales = models.PositiveSmallIntegerField(default=0)
    # Cuánto se suma a un intento penalizado, en la misma escala (0 = sin penalización)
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
    def es_marca(self):
        return self.tipo_competencia == self.TipoCompetencia.MARCA


class Torneo(models.Model):
    """Un torneo de una disciplina dentro de un evento."""

    class Formato(models.TextChoices):
        ELIMINACION_DIRECTA = "eliminacion_directa", "Eliminación directa"
        POR_PUNTOS = "por_puntos", "Por puntos"
        POR_MARCA = "por_marca", "Por marca (ranking por rondas)"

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
    # Solo para por_puntos: cuántas rondas se juegan. Al cerrar la última, el
    # torneo termina solo. null = el organizador lo cierra con "finalizar".
    rondas_totales = models.PositiveSmallIntegerField(null=True, blank=True)
    # --- Solo disciplinas por marcas: cómo se calcula la marca de cada uno ---
    # Ej.: 5 intentos sin el mejor ni el peor (Ao5); 3 intentos sin descartes (Mo3)
    intentos = models.PositiveSmallIntegerField(null=True, blank=True)
    descartar_mejores = models.PositiveSmallIntegerField(default=0)
    descartar_peores = models.PositiveSmallIntegerField(default=0)

    class Meta:
        ordering = ["evento_id", "nombre"]
        verbose_name = "torneo"
        verbose_name_plural = "torneos"

    def __str__(self):
        return f"{self.nombre} — {self.evento.nombre}"

    @property
    def regla(self):
        """Regla de cálculo de marcas (torneos/marcas.py), o None si no es por marcas."""
        disciplina = self.disciplina
        if not disciplina.es_marca or not self.intentos:
            return None
        return Regla(
            intentos=self.intentos,
            descartar_mejores=self.descartar_mejores,
            descartar_peores=self.descartar_peores,
            gana_menor=disciplina.gana_menor,
            penalizacion=disciplina.penalizacion,
            decimales=disciplina.decimales,
        )


class Participante(models.Model):
    """
    Toda persona de la jornada: los que juegan, los jueces y los porteros.
    El RUT se guarda normalizado: 12345678-K. El rol decide qué pantallas
    ve en la app móvil; solo los jugadores se inscriben en torneos.
    """

    class Rol(models.TextChoices):
        JUGADOR = "jugador", "Jugador"
        JUEZ = "juez", "Juez"
        PORTERO = "portero", "Portero"

    nombre_completo = models.CharField(max_length=120)
    rut = models.CharField(max_length=12, unique=True)
    correo = models.EmailField(unique=True)
    rol = models.CharField(max_length=10, choices=Rol.choices, default=Rol.JUGADOR)
    carrera = models.CharField(max_length=120, blank=True)
    alias = models.CharField(max_length=60, blank=True)
    telefono = models.CharField(max_length=20, blank=True)
    activo = models.BooleanField(default=True)
    # PIN de 4 a 6 dígitos de jueces y porteros para entrar a la app.
    # Se guarda con hash (make_password), nunca en texto plano. Los jugadores no tienen.
    pin = models.CharField(max_length=128, blank=True)

    # Para que DRF lo trate como "usuario" cuando entra con su token de la app
    # (ver torneos/acceso.py). No es un campo de la base de datos.
    is_authenticated = True

    class Meta:
        ordering = ["nombre_completo"]
        verbose_name = "participante"
        verbose_name_plural = "participantes"

    def __str__(self):
        return f"{self.nombre_completo} ({self.rut})"

    @property
    def es_staff(self):
        """Jueces y porteros: entran a la app con RUT + PIN."""
        return self.rol in (self.Rol.JUEZ, self.Rol.PORTERO)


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
    """Lugar donde se juega: una mesa, una estación, una consola, una cancha..."""

    nombre = models.CharField(max_length=80, unique=True)
    ubicacion = models.CharField(max_length=120)
    # Texto libre: "Mesa", "Estación", "Consola"... (no hay una lista fija)
    tipo = models.CharField(max_length=40, blank=True)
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
    """Enfrentamiento 1 vs 1 (torneos de eliminación o por puntos).

    Los jugadores apuntan a Inscripcion, no a Participante: así cualquier
    jugador de una partida está, por diseño, inscrito en ese torneo.
    En una disciplina por marcas, los dos registran sus intentos y el
    resultado lo calcula la API (ver serializers.decidir_por_marcas).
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
    """Un intento con marca (solo disciplinas por marcas).

    - En un torneo por_marca va suelto (sin partida): suma al ranking de la ronda.
    - En eliminación o por puntos va dentro de una partida: decide el duelo.
    """

    inscripcion = models.ForeignKey(
        Inscripcion, on_delete=models.CASCADE, related_name="intentos"
    )
    partida = models.ForeignKey(
        Partida,
        on_delete=models.CASCADE,
        null=True,
        blank=True,
        related_name="intentos",
    )
    ronda = models.PositiveIntegerField()
    numero = models.PositiveSmallIntegerField()
    # En la escala de la disciplina (con 2 decimales, 1234 = 12.34). null si es nulo.
    valor = models.PositiveIntegerField(null=True, blank=True)
    # Suma la penalización de la disciplina
    penalizado = models.BooleanField(default=False)
    # Intento que no cuenta (en cubo se llama DNF; en otras, falta o tiro nulo)
    nulo = models.BooleanField(default=False)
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
