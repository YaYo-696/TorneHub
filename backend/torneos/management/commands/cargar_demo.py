"""
python manage.py cargar_demo [--reset]

Carga los datos de demostración de TorneoHub Campus desde el ORM.

- Idempotente: se puede correr las veces que se quiera; siempre deja los
  datos de la demo igual que al principio, con los MISMOS ids (la colección
  de Bruno y el README se apoyan en ellos).
- Sin --reset: actualiza los registros de la demo y rehace los torneos 1 a 6
  (sus inscripciones, partidas, resultados e intentos). Lo demás no se toca.
- Con --reset: borra antes TODOS los datos de la app torneos.

Las fechas se calculan desde HOY: el evento 4 ("Jornada Recreativa de
Diciembre") queda en curso el día en que se corre el comando.

Todas las personas son ficticias y sus RUT son de prueba.

Después se exporta el fixture con:
    python -X utf8 manage.py dumpdata torneos --indent 2 -o fixtures/datos.json
"""
from datetime import timedelta

from django.core.management.base import BaseCommand
from django.db import transaction
from django.utils import timezone

from torneos.models import (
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
from torneos.serializers import calcular_dv

TORNEOS_DEMO = [1, 2, 3, 4, 5, 6]

CONFIRMADA = Inscripcion.Estado.CONFIRMADA
PENDIENTE = Inscripcion.Estado.PENDIENTE

# (id, nombre completo, usuario del correo, carrera, alias)
PARTICIPANTES = [
    (1, "Camila Rojas Soto", "camila.rojas", "Ingeniería en Informática", "Cami"),
    (2, "Matías Fuentes Vera", "matias.fuentes", "Técnico en Electricidad", ""),
    (3, "Valentina Muñoz Díaz", "valentina.munoz", "Ingeniería en Informática", "Vale"),
    (4, "Benjamín Soto Ruiz", "benjamin.soto", "Ingeniería en Mecánica", ""),
    (5, "Isidora Pérez Lagos", "isidora.perez", "Diseño Gráfico", ""),
    (6, "Tomás Vargas Pino", "tomas.vargas", "Ingeniería en Informática", "Tomi"),
    (7, "Antonella Silva Mora", "antonella.silva", "Administración de Empresas", ""),
    (8, "Joaquín Castro León", "joaquin.castro", "Técnico en Mecánica Automotriz", ""),
    (9, "Florencia Díaz Ortiz", "florencia.diaz", "Ingeniería en Prevención de Riesgos", "Flo"),
    (10, "Vicente Morales Paz", "vicente.morales", "Ingeniería en Informática", "Vicho"),
    (11, "Martina Herrera Cruz", "martina.herrera", "Técnico en Enfermería", ""),
    (12, "Agustín Reyes Navarro", "agustin.reyes", "Ingeniería en Informática", "Agus"),
    (13, "Josefa Torres Campos", "josefa.torres", "Contabilidad General", ""),
    (14, "Lucas Espinoza Araya", "lucas.espinoza", "Técnico en Telecomunicaciones", ""),
    (15, "Emilia Bravo Sepúlveda", "emilia.bravo", "Ingeniería en Informática", "Emi"),
    (16, "Diego Carrasco Vidal", "diego.carrasco", "Técnico en Electricidad", "Dieguito"),
]


def rut_de_prueba(numero):
    """RUT ficticio pero con dígito verificador válido."""
    cuerpo = str(15_000_000 + numero * 104_729)
    return f"{cuerpo}-{calcular_dv(cuerpo)}"


def guardar(modelo, pk, **campos):
    """Crea o actualiza el registro con ese id (así los ids no cambian nunca)."""
    objeto, _ = modelo.objects.update_or_create(pk=pk, defaults=campos)
    return objeto


class Command(BaseCommand):
    help = (
        "Carga los datos de demostración (idempotente, ids fijos). "
        "Con --reset borra antes todos los datos de la app torneos."
    )

    def add_arguments(self, parser):
        parser.add_argument(
            "--reset",
            action="store_true",
            help="Borra TODOS los datos de la app torneos antes de cargar la demo.",
        )

    def handle(self, *args, **opciones):
        # Las 9:00 de hoy, en hora de Chile
        self.hoy = timezone.localtime().replace(hour=9, minute=0, second=0, microsecond=0)

        with transaction.atomic():
            if opciones["reset"]:
                self.borrar_todo()
            else:
                self.limpiar_torneos_demo()

            self.cargar_disciplinas()
            self.cargar_espacios()
            self.cargar_participantes()
            self.cargar_eventos()
            self.cargar_torneos()
            self.cargar_copa_magic_septiembre()
            self.cargar_ajedrez()
            self.cargar_tenis()
            self.cargar_cubo()
            self.cargar_magic_abierto()

        self.stdout.write(self.style.SUCCESS("Datos de demostración cargados:"))
        for modelo in (
            Evento, Disciplina, Torneo, Participante, Inscripcion,
            Espacio, Partida, ResultadoPartida, Intento,
        ):
            self.stdout.write(f"  {modelo._meta.verbose_name_plural}: {modelo.objects.count()}")

    # ------------------------------------------------------------------
    # Limpieza
    # ------------------------------------------------------------------

    def borrar_todo(self):
        # Al borrar los torneos se van en cascada sus inscripciones, partidas,
        # resultados e intentos. Después ya nada protege a los catálogos.
        Torneo.objects.all().delete()
        Espacio.objects.all().delete()
        Participante.objects.all().delete()
        Disciplina.objects.all().delete()
        Evento.objects.all().delete()
        self.stdout.write("Se borraron todos los datos de la app torneos.")

    def limpiar_torneos_demo(self):
        # Se borra de abajo hacia arriba por los RESTRICT (resultado -> ganador,
        # partida -> jugadores). Así se puede volver a correr aunque en la demo
        # se hayan cargado resultados o intentos nuevos.
        Intento.objects.filter(inscripcion__torneo_id__in=TORNEOS_DEMO).delete()
        ResultadoPartida.objects.filter(partida__torneo_id__in=TORNEOS_DEMO).delete()
        Partida.objects.filter(torneo_id__in=TORNEOS_DEMO).delete()
        Inscripcion.objects.filter(torneo_id__in=TORNEOS_DEMO).delete()

    # ------------------------------------------------------------------
    # Atajos
    # ------------------------------------------------------------------

    def hora(self, horas, minutos=0, dias=0):
        """Hoy (o hoy ± días) a la hora indicada."""
        return self.hoy.replace(hour=horas, minute=minutos) + timedelta(days=dias)

    def inscribir(self, pk, torneo, participante_id, estado=CONFIRMADA, semilla=None,
                  check_in=True, ronda_alcanzada=1, cuando=None):
        inscripcion = guardar(
            Inscripcion, pk,
            torneo=torneo,
            participante_id=participante_id,
            estado=estado,
            check_in=check_in,
            semilla=semilla,
            ronda_alcanzada=ronda_alcanzada,
        )
        # fecha_inscripcion es auto_now_add: se corrige con update()
        Inscripcion.objects.filter(pk=pk).update(fecha_inscripcion=cuando or self.hora(8, 30))
        return inscripcion

    def partida(self, pk, torneo, ronda, jugador_a, jugador_b, estado,
                espacio=None, programada=None, inicio=None, fin=None):
        return guardar(
            Partida, pk,
            torneo=torneo,
            ronda=ronda,
            jugador_a=jugador_a,
            jugador_b=jugador_b,
            estado=estado,
            espacio=espacio,
            hora_programada=programada,
            hora_inicio=inicio,
            hora_fin=fin,
        )

    def resultado(self, pk, partida, ganador, puntaje_a=None, puntaje_b=None,
                  juez="Profesor Ramírez", observaciones=""):
        guardar(
            ResultadoPartida, pk,
            partida=partida,
            ganador=ganador,
            puntaje_a=puntaje_a,
            puntaje_b=puntaje_b,
            registrado_por=juez,
            observaciones=observaciones,
        )
        ResultadoPartida.objects.filter(pk=pk).update(registrado_en=partida.hora_fin)

    def bye(self, pk_partida, pk_resultado, torneo, ronda, inscripcion, cuando):
        """Igual que crear_bye() de views.py, pero con ids fijos."""
        partida = self.partida(
            pk_partida, torneo, ronda, inscripcion, None, Partida.Estado.FINALIZADA,
            inicio=cuando, fin=cuando,
        )
        self.resultado(pk_resultado, partida, inscripcion, juez="Sistema", observaciones="Pase libre")

    # ------------------------------------------------------------------
    # Catálogos
    # ------------------------------------------------------------------

    def cargar_disciplinas(self):
        enfrentamiento = Disciplina.TipoCompetencia.ENFRENTAMIENTO
        marca = Disciplina.TipoCompetencia.MARCA
        self.ajedrez = guardar(
            Disciplina, 1, nombre="Ajedrez", tipo_competencia=enfrentamiento,
            permite_empate=True, formato_marca=None, activa=True,
            reglas="Reglamento FIDE. Ritmo rápido 15 minutos + 10 segundos por jugada.",
        )
        self.magic = guardar(
            Disciplina, 2, nombre="Magic: The Gathering", tipo_competencia=enfrentamiento,
            permite_empate=False, formato_marca=None, activa=True,
            reglas="Partidas al mejor de 3 juegos. 50 minutos por ronda.",
        )
        self.tenis = guardar(
            Disciplina, 3, nombre="Tenis de mesa", tipo_competencia=enfrentamiento,
            permite_empate=False, formato_marca=None, activa=True,
            reglas="Al mejor de 5 sets de 11 puntos.",
        )
        self.juegos_mesa = guardar(
            Disciplina, 4, nombre="Juegos de mesa", tipo_competencia=enfrentamiento,
            permite_empate=True, formato_marca=None, activa=True,
            reglas="Juegos para 2 personas (Carcassonne, Azul, Patchwork). Se acuerda el juego en la mesa.",
        )
        self.cubo3 = guardar(
            Disciplina, 5, nombre="Cubo 3x3", tipo_competencia=marca,
            permite_empate=False, formato_marca=Disciplina.FormatoMarca.AO5, activa=True,
            reglas="Formato WCA: 5 intentos, se descartan el mejor y el peor (Ao5). 15 s de inspección.",
        )
        self.cubo2 = guardar(
            Disciplina, 6, nombre="Cubo 2x2", tipo_competencia=marca,
            permite_empate=False, formato_marca=Disciplina.FormatoMarca.AO5, activa=True,
            reglas="Formato WCA: 5 intentos, promedio Ao5. 15 s de inspección.",
        )

    def cargar_espacios(self):
        mesa = Espacio.Tipo.MESA
        juegos_de_mesa = [self.ajedrez, self.magic, self.juegos_mesa]
        cubos = [self.cubo3, self.cubo2]

        self.mesa1 = guardar(Espacio, 1, nombre="Mesa Hall 1", ubicacion="Hall central, primer piso",
                             tipo=mesa, activo=True, observaciones="Junto a la escalera.")
        self.mesa2 = guardar(Espacio, 2, nombre="Mesa Hall 2", ubicacion="Hall central, primer piso",
                             tipo=mesa, activo=True, observaciones="")
        self.mesa3 = guardar(Espacio, 3, nombre="Mesa Hall 3", ubicacion="Hall central, primer piso",
                             tipo=mesa, activo=True, observaciones="Cerca del enchufe para el reloj digital.")
        self.estacion_a = guardar(Espacio, 4, nombre="Estación Cubo A", ubicacion="Auditorio",
                                  tipo=Espacio.Tipo.ESTACION_CUBO, activo=True,
                                  observaciones="Con timer y tapete.")
        self.estacion_b = guardar(Espacio, 5, nombre="Estación Cubo B", ubicacion="Auditorio",
                                  tipo=Espacio.Tipo.ESTACION_CUBO, activo=True,
                                  observaciones="Con timer y tapete.")
        self.ping_pong = guardar(Espacio, 6, nombre="Mesa de Ping-Pong", ubicacion="Gimnasio",
                                 tipo=mesa, activo=True, observaciones="Traer paletas propias si se puede.")

        for espacio in (self.mesa1, self.mesa2, self.mesa3):
            espacio.disciplinas.set(juegos_de_mesa)
        for espacio in (self.estacion_a, self.estacion_b):
            espacio.disciplinas.set(cubos)
        self.ping_pong.disciplinas.set([self.tenis])

    def cargar_participantes(self):
        for pk, nombre, usuario, carrera, alias in PARTICIPANTES:
            guardar(
                Participante, pk,
                nombre_completo=nombre,
                rut=rut_de_prueba(pk),
                correo=f"{usuario}@correo.ejemplo.cl",
                carrera=carrera,
                alias=alias,
                telefono=f"+56 9 5555 {1000 + pk}",
                activo=True,
            )

    def cargar_eventos(self):
        finalizado = Evento.Estado.FINALIZADO
        self.evento_magic = guardar(
            Evento, 1, nombre="Copa Magic de Septiembre", estado=finalizado,
            fecha_inicio=self.hora(15, dias=-75), fecha_fin=self.hora(20, dias=-75),
            descripcion="Torneo de Magic organizado por el club de juegos de la sede.",
        )
        guardar(
            Evento, 2, nombre="Tarde de Juegos de Mesa de Octubre", estado=finalizado,
            fecha_inicio=self.hora(15, dias=-40), fecha_fin=self.hora(19, dias=-40),
            descripcion="Se organizó en papel, antes del sistema: no tiene torneos cargados.",
        )
        guardar(
            Evento, 3, nombre="Jornada de Ajedrez de Noviembre", estado=finalizado,
            fecha_inicio=self.hora(10, dias=-12), fecha_fin=self.hora(14, dias=-12),
            descripcion="Se organizó en papel, antes del sistema: no tiene torneos cargados.",
        )
        self.jornada = guardar(
            Evento, 4, nombre="Jornada Recreativa de Diciembre", estado=Evento.Estado.EN_CURSO,
            fecha_inicio=self.hora(9), fecha_fin=self.hora(19),
            descripcion="Ajedrez, tenis de mesa, cubo Rubik y Magic en paralelo durante todo el día.",
        )
        self.evento_verano = guardar(
            Evento, 5, nombre="Open de Speedcubing de Verano", estado=Evento.Estado.PLANIFICADO,
            fecha_inicio=self.hora(10, dias=40), fecha_fin=self.hora(17, dias=40),
            descripcion="Primer open de cubo Rubik de la sede. Inscripciones próximamente.",
        )

    def cargar_torneos(self):
        formato = Torneo.Formato
        estado = Torneo.Estado
        self.t_copa_magic = guardar(
            Torneo, 1, evento=self.evento_magic, disciplina=self.magic,
            nombre="Copa Magic de Septiembre", formato=formato.ELIMINACION_DIRECTA,
            cupo_maximo=8, estado=estado.FINALIZADO, ronda_actual=2, clasifican_por_ronda=None,
        )
        self.t_ajedrez = guardar(
            Torneo, 2, evento=self.jornada, disciplina=self.ajedrez,
            nombre="Ajedrez Rápido 15+10", formato=formato.POR_PUNTOS,
            cupo_maximo=16, estado=estado.EN_CURSO, ronda_actual=2, clasifican_por_ronda=None,
        )
        self.t_tenis = guardar(
            Torneo, 3, evento=self.jornada, disciplina=self.tenis,
            nombre="Tenis de Mesa Individual", formato=formato.ELIMINACION_DIRECTA,
            cupo_maximo=8, estado=estado.EN_CURSO, ronda_actual=1, clasifican_por_ronda=None,
        )
        self.t_cubo = guardar(
            Torneo, 4, evento=self.jornada, disciplina=self.cubo3,
            nombre="Cubo 3x3 — Ronda Abierta", formato=formato.POR_MARCA,
            cupo_maximo=12, estado=estado.EN_CURSO, ronda_actual=1, clasifican_por_ronda=4,
        )
        self.t_magic = guardar(
            Torneo, 5, evento=self.jornada, disciplina=self.magic,
            nombre="Magic: The Gathering — Draft", formato=formato.ELIMINACION_DIRECTA,
            cupo_maximo=16, estado=estado.INSCRIPCIONES_ABIERTAS, ronda_actual=0,
            clasifican_por_ronda=None,
        )
        guardar(
            Torneo, 6, evento=self.evento_verano, disciplina=self.cubo2,
            nombre="Cubo 2x2 Open de Verano", formato=formato.POR_MARCA,
            cupo_maximo=24, estado=estado.BORRADOR, ronda_actual=0, clasifican_por_ronda=8,
        )

    # ------------------------------------------------------------------
    # Torneo 1: Copa Magic de Septiembre (eliminación, finalizado)
    # ------------------------------------------------------------------

    def cargar_copa_magic_septiembre(self):
        t = self.t_copa_magic
        dia = -75
        cuando = self.hora(14, 30, dias=dia)
        s1 = self.inscribir(1, t, 9, semilla=1, ronda_alcanzada=2, cuando=cuando)
        s2 = self.inscribir(2, t, 10, semilla=2, cuando=cuando)
        s3 = self.inscribir(3, t, 12, semilla=3, ronda_alcanzada=2, cuando=cuando)
        s4 = self.inscribir(4, t, 14, semilla=4, cuando=cuando)

        fin = Partida.Estado.FINALIZADA
        # Ronda 1: semilla 1 vs 4 y semilla 2 vs 3
        p1 = self.partida(1, t, 1, s1, s4, fin, self.mesa1,
                          inicio=self.hora(15, dias=dia), fin=self.hora(15, 45, dias=dia))
        p2 = self.partida(2, t, 1, s2, s3, fin, self.mesa2,
                          inicio=self.hora(15, dias=dia), fin=self.hora(15, 50, dias=dia))
        self.resultado(1, p1, s1, 2, 1)
        self.resultado(2, p2, s3, 0, 2)
        # Final: Florencia vs Agustín
        p3 = self.partida(3, t, 2, s1, s3, fin, self.mesa1,
                          inicio=self.hora(16, 10, dias=dia), fin=self.hora(17, 5, dias=dia))
        self.resultado(3, p3, s3, 1, 2, observaciones="Final muy pareja.")

    # ------------------------------------------------------------------
    # Torneo 2: Ajedrez por puntos (en curso, ronda 2)
    # ------------------------------------------------------------------

    def cargar_ajedrez(self):
        t = self.t_ajedrez
        # Inscripciones 5..12 = participantes 1..8
        i = {n: self.inscribir(4 + n, t, n) for n in range(1, 9)}

        fin = Partida.Estado.FINALIZADA
        # Ronda 1 (terminada)
        r1 = [
            (4, i[1], i[2], self.mesa1, i[1]),
            (5, i[3], i[4], self.mesa2, None),   # tablas (empate)
            (6, i[5], i[6], self.mesa3, i[6]),
            (7, i[7], i[8], self.mesa1, i[7]),
        ]
        for numero, (pk, a, b, mesa, ganador) in enumerate(r1):
            inicio = self.hora(9, 30) if numero < 3 else self.hora(10, 5)
            partida = self.partida(pk, t, 1, a, b, fin, mesa,
                                   programada=inicio, inicio=inicio, fin=inicio + timedelta(minutes=28))
            self.resultado(
                pk, partida, ganador, juez="Profesora Gallardo",
                observaciones="Tablas por repetición." if ganador is None else "",
            )

        # Ronda 2 (en juego ahora mismo)
        self.partida(8, t, 2, i[1], i[7], Partida.Estado.EN_JUEGO, self.mesa1,
                     programada=self.hora(10, 45), inicio=self.hora(10, 50))
        self.partida(9, t, 2, i[6], i[3], Partida.Estado.LLAMADA, self.mesa2,
                     programada=self.hora(10, 45))
        self.partida(10, t, 2, i[2], i[4], Partida.Estado.PENDIENTE, programada=self.hora(11, 30))
        self.partida(11, t, 2, i[5], i[8], Partida.Estado.PENDIENTE, programada=self.hora(11, 30))

    # ------------------------------------------------------------------
    # Torneo 3: Tenis de mesa por eliminación (ronda 1 a medias)
    # ------------------------------------------------------------------

    def cargar_tenis(self):
        t = self.t_tenis
        s1 = self.inscribir(13, t, 10, semilla=1)
        s2 = self.inscribir(14, t, 3, semilla=2)
        s3 = self.inscribir(15, t, 13, semilla=3)
        s4 = self.inscribir(16, t, 16, semilla=4)
        s5 = self.inscribir(17, t, 11, semilla=5)

        # Son 5: la semilla 1 recibe el bye; después 2 vs 5 y 3 vs 4
        # (mismo orden que crear_ronda_eliminacion en views.py)
        self.bye(12, 8, t, 1, s1, self.hora(9, 15))
        p13 = self.partida(13, t, 1, s2, s5, Partida.Estado.FINALIZADA, self.ping_pong,
                           programada=self.hora(9, 30), inicio=self.hora(9, 30), fin=self.hora(9, 55))
        self.resultado(9, p13, s2, 3, 1, juez="Profesor Ramírez")
        self.partida(14, t, 1, s3, s4, Partida.Estado.LLAMADA, self.ping_pong,
                     programada=self.hora(10, 45))

    # ------------------------------------------------------------------
    # Torneo 4: Cubo 3x3 por marca (ronda 1 con intentos cargados)
    # ------------------------------------------------------------------

    def cargar_cubo(self):
        t = self.t_cubo
        ninguna = Intento.Penalizacion.NINGUNA
        mas_dos = Intento.Penalizacion.MAS_DOS
        dnf = Intento.Penalizacion.DNF

        # (id inscripción, participante, intentos [(tiempo_cs, penalización)])
        competidores = [
            (18, 12, [(1245, ninguna), (1102, ninguna), (1350, mas_dos), (1187, ninguna), (1299, ninguna)]),
            (19, 15, [(987, ninguna), (1054, ninguna), (None, dnf), (1011, ninguna), (1120, ninguna)]),
            (20, 14, [(1543, ninguna), (1620, ninguna), (1498, ninguna), (1702, ninguna), (1587, ninguna)]),
            (21, 2, [(2210, ninguna), (2105, ninguna), (None, dnf), (None, dnf), (1980, ninguna)]),
            (22, 8, [(1830, ninguna), (1765, ninguna), (1912, ninguna), (1888, ninguna), (1799, ninguna)]),
            # Josefa va en su tercer intento (también está jugando tenis de mesa)
            (23, 13, [(1650, ninguna), (1720, ninguna)]),
        ]

        pk_intento = 1
        for pk_inscripcion, participante_id, intentos in competidores:
            inscripcion = self.inscribir(pk_inscripcion, t, participante_id)
            for numero, (tiempo, penalizacion) in enumerate(intentos, start=1):
                guardar(
                    Intento, pk_intento,
                    inscripcion=inscripcion,
                    ronda=1,
                    numero=numero,
                    tiempo_cs=tiempo,
                    penalizacion=penalizacion,
                    registrado_por="Juez de cubo",
                )
                Intento.objects.filter(pk=pk_intento).update(
                    registrado_en=self.hora(10) + timedelta(minutes=2 * pk_intento)
                )
                pk_intento += 1

    # ------------------------------------------------------------------
    # Torneo 5: Magic con inscripciones abiertas (lo usa la colección)
    # ------------------------------------------------------------------

    def cargar_magic_abierto(self):
        t = self.t_magic
        self.inscribir(24, t, 4)
        self.inscribir(25, t, 7, estado=PENDIENTE, check_in=False)
        self.inscribir(26, t, 9)
