"""Migración inicial de los 9 modelos de TorneoHub."""

import django.core.validators
import django.db.models.deletion
from django.db import migrations, models


class Migration(migrations.Migration):

    initial = True

    dependencies = []

    operations = [
        migrations.CreateModel(
            name="Disciplina",
            fields=[
                ("id", models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name="ID")),
                ("nombre", models.CharField(max_length=80, unique=True)),
                ("tipo_competencia", models.CharField(choices=[("enfrentamiento", "Por resultado"), ("marca", "Por marcas")], default="enfrentamiento", max_length=20)),
                ("permite_empate", models.BooleanField(default=False)),
                ("gana_menor", models.BooleanField(default=True)),
                ("unidad", models.CharField(blank=True, max_length=20)),
                ("decimales", models.PositiveSmallIntegerField(default=0, validators=[django.core.validators.MaxValueValidator(3)])),
                ("penalizacion", models.PositiveIntegerField(default=0)),
                ("reglas", models.TextField(blank=True)),
                ("activa", models.BooleanField(default=True)),
            ],
            options={
                "verbose_name": "disciplina",
                "verbose_name_plural": "disciplinas",
                "ordering": ["nombre"],
            },
        ),
        migrations.CreateModel(
            name="Evento",
            fields=[
                ("id", models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name="ID")),
                ("nombre", models.CharField(max_length=120)),
                ("sede", models.CharField(default="INACAP Puerto Montt", max_length=120)),
                ("fecha_inicio", models.DateTimeField()),
                ("fecha_fin", models.DateTimeField()),
                ("descripcion", models.TextField(blank=True)),
                ("estado", models.CharField(choices=[("planificado", "Planificado"), ("en_curso", "En curso"), ("finalizado", "Finalizado")], default="planificado", max_length=20)),
            ],
            options={
                "verbose_name": "evento",
                "verbose_name_plural": "eventos",
                "ordering": ["-fecha_inicio"],
            },
        ),
        migrations.CreateModel(
            name="Participante",
            fields=[
                ("id", models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name="ID")),
                ("nombre_completo", models.CharField(max_length=120)),
                ("rut", models.CharField(max_length=12, unique=True)),
                ("correo", models.EmailField(max_length=254, unique=True)),
                ("rol", models.CharField(choices=[("jugador", "Jugador"), ("juez", "Juez"), ("portero", "Portero")], default="jugador", max_length=10)),
                ("carrera", models.CharField(blank=True, max_length=120)),
                ("alias", models.CharField(blank=True, max_length=40)),
                ("telefono", models.CharField(blank=True, max_length=20)),
                ("activo", models.BooleanField(default=True)),
            ],
            options={
                "verbose_name": "participante",
                "verbose_name_plural": "participantes",
                "ordering": ["nombre_completo"],
            },
        ),
        migrations.CreateModel(
            name="Espacio",
            fields=[
                ("id", models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name="ID")),
                ("nombre", models.CharField(max_length=80, unique=True)),
                ("ubicacion", models.CharField(max_length=120)),
                ("tipo", models.CharField(blank=True, max_length=40)),
                ("activo", models.BooleanField(default=True)),
                ("observaciones", models.TextField(blank=True)),
                ("disciplinas", models.ManyToManyField(related_name="espacios", to="torneos.disciplina")),
            ],
            options={
                "verbose_name": "espacio",
                "verbose_name_plural": "espacios",
                "ordering": ["nombre"],
            },
        ),
        migrations.CreateModel(
            name="Torneo",
            fields=[
                ("id", models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name="ID")),
                ("nombre", models.CharField(max_length=120)),
                ("formato", models.CharField(choices=[("eliminacion_directa", "Eliminación directa"), ("por_puntos", "Por puntos"), ("por_marca", "Por marca (ranking)")], max_length=25)),
                ("cupo_maximo", models.PositiveIntegerField()),
                ("estado", models.CharField(choices=[("borrador", "Borrador"), ("inscripciones_abiertas", "Inscripciones abiertas"), ("en_curso", "En curso"), ("finalizado", "Finalizado")], default="borrador", max_length=25)),
                ("ronda_actual", models.PositiveIntegerField(default=0)),
                ("clasifican_por_ronda", models.PositiveIntegerField(blank=True, null=True)),
                ("intentos", models.PositiveSmallIntegerField(blank=True, null=True)),
                ("descartar_mejores", models.PositiveSmallIntegerField(default=0)),
                ("descartar_peores", models.PositiveSmallIntegerField(default=0)),
                ("disciplina", models.ForeignKey(on_delete=django.db.models.deletion.PROTECT, related_name="torneos", to="torneos.disciplina")),
                ("evento", models.ForeignKey(on_delete=django.db.models.deletion.PROTECT, related_name="torneos", to="torneos.evento")),
            ],
            options={
                "verbose_name": "torneo",
                "verbose_name_plural": "torneos",
                "ordering": ["evento_id", "id"],
            },
        ),
        migrations.CreateModel(
            name="Inscripcion",
            fields=[
                ("id", models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name="ID")),
                ("estado", models.CharField(choices=[("pendiente", "Pendiente"), ("confirmada", "Confirmada"), ("cancelada", "Cancelada")], default="pendiente", max_length=12)),
                ("check_in", models.BooleanField(default=False)),
                ("semilla", models.PositiveIntegerField(blank=True, null=True)),
                ("ronda_alcanzada", models.PositiveIntegerField(default=1)),
                ("fecha_inscripcion", models.DateTimeField(auto_now_add=True)),
                ("participante", models.ForeignKey(on_delete=django.db.models.deletion.PROTECT, related_name="inscripciones", to="torneos.participante")),
                ("torneo", models.ForeignKey(on_delete=django.db.models.deletion.CASCADE, related_name="inscripciones", to="torneos.torneo")),
            ],
            options={
                "verbose_name": "inscripción",
                "verbose_name_plural": "inscripciones",
                "ordering": ["torneo_id", "semilla", "id"],
                "constraints": [
                    models.UniqueConstraint(fields=("torneo", "participante"), name="inscripcion_unica_por_torneo"),
                ],
            },
        ),
        migrations.CreateModel(
            name="Partida",
            fields=[
                ("id", models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name="ID")),
                ("ronda", models.PositiveIntegerField()),
                ("hora_programada", models.DateTimeField(blank=True, null=True)),
                ("estado", models.CharField(choices=[("pendiente", "Pendiente"), ("llamada", "Llamada a mesa"), ("en_juego", "En juego"), ("finalizada", "Finalizada")], default="pendiente", max_length=12)),
                ("hora_inicio", models.DateTimeField(blank=True, null=True)),
                ("hora_fin", models.DateTimeField(blank=True, null=True)),
                ("espacio", models.ForeignKey(blank=True, null=True, on_delete=django.db.models.deletion.SET_NULL, related_name="partidas", to="torneos.espacio")),
                ("jugador_a", models.ForeignKey(on_delete=django.db.models.deletion.RESTRICT, related_name="partidas_como_a", to="torneos.inscripcion")),
                ("jugador_b", models.ForeignKey(blank=True, null=True, on_delete=django.db.models.deletion.RESTRICT, related_name="partidas_como_b", to="torneos.inscripcion")),
                ("torneo", models.ForeignKey(on_delete=django.db.models.deletion.CASCADE, related_name="partidas", to="torneos.torneo")),
            ],
            options={
                "verbose_name": "partida",
                "verbose_name_plural": "partidas",
                "ordering": ["torneo_id", "ronda", "id"],
            },
        ),
        migrations.CreateModel(
            name="ResultadoPartida",
            fields=[
                ("id", models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name="ID")),
                ("puntaje_a", models.PositiveIntegerField(blank=True, null=True)),
                ("puntaje_b", models.PositiveIntegerField(blank=True, null=True)),
                ("registrado_por", models.CharField(max_length=120)),
                ("registrado_en", models.DateTimeField(auto_now_add=True)),
                ("observaciones", models.TextField(blank=True)),
                ("ganador", models.ForeignKey(blank=True, null=True, on_delete=django.db.models.deletion.RESTRICT, related_name="partidas_ganadas", to="torneos.inscripcion")),
                ("partida", models.OneToOneField(on_delete=django.db.models.deletion.CASCADE, related_name="resultado", to="torneos.partida")),
            ],
            options={
                "verbose_name": "resultado de partida",
                "verbose_name_plural": "resultados de partida",
                "ordering": ["-registrado_en", "-id"],
            },
        ),
        migrations.CreateModel(
            name="Intento",
            fields=[
                ("id", models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name="ID")),
                ("ronda", models.PositiveIntegerField()),
                ("numero", models.PositiveSmallIntegerField()),
                ("valor", models.PositiveIntegerField(blank=True, null=True)),
                ("penalizado", models.BooleanField(default=False)),
                ("nulo", models.BooleanField(default=False)),
                ("registrado_por", models.CharField(max_length=120)),
                ("registrado_en", models.DateTimeField(auto_now_add=True)),
                ("inscripcion", models.ForeignKey(on_delete=django.db.models.deletion.CASCADE, related_name="intentos", to="torneos.inscripcion")),
                ("partida", models.ForeignKey(blank=True, null=True, on_delete=django.db.models.deletion.CASCADE, related_name="intentos", to="torneos.partida")),
            ],
            options={
                "verbose_name": "intento",
                "verbose_name_plural": "intentos",
                "ordering": ["inscripcion_id", "ronda", "numero"],
                "constraints": [
                    models.UniqueConstraint(fields=("inscripcion", "ronda", "numero"), name="intento_unico_por_ronda"),
                ],
            },
        ),
    ]
