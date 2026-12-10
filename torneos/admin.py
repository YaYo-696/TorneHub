"""Administrador de Django para revisar los datos a mano."""

from django.contrib import admin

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


@admin.register(Evento)
class EventoAdmin(admin.ModelAdmin):
    list_display = ("id", "nombre", "sede", "fecha_inicio", "estado")
    list_filter = ("estado",)
    search_fields = ("nombre",)


@admin.register(Disciplina)
class DisciplinaAdmin(admin.ModelAdmin):
    list_display = ("id", "nombre", "tipo_competencia", "permite_empate", "unidad", "decimales", "activa")
    list_filter = ("tipo_competencia", "activa")


@admin.register(Torneo)
class TorneoAdmin(admin.ModelAdmin):
    list_display = ("id", "nombre", "evento", "disciplina", "formato", "estado", "ronda_actual")
    list_filter = ("estado", "formato", "evento")
    readonly_fields = ("ronda_actual",)


@admin.register(Participante)
class ParticipanteAdmin(admin.ModelAdmin):
    list_display = ("id", "nombre_completo", "rut", "rol", "activo")
    list_filter = ("rol", "activo")
    search_fields = ("nombre_completo", "rut", "alias")


@admin.register(Inscripcion)
class InscripcionAdmin(admin.ModelAdmin):
    list_display = ("id", "participante", "torneo", "estado", "check_in", "semilla", "ronda_alcanzada")
    list_filter = ("estado", "check_in", "torneo")


@admin.register(Espacio)
class EspacioAdmin(admin.ModelAdmin):
    list_display = ("id", "nombre", "ubicacion", "tipo", "activo")
    filter_horizontal = ("disciplinas",)


@admin.register(Partida)
class PartidaAdmin(admin.ModelAdmin):
    list_display = ("id", "torneo", "ronda", "jugador_a", "jugador_b", "espacio", "estado")
    list_filter = ("estado", "torneo")


@admin.register(ResultadoPartida)
class ResultadoPartidaAdmin(admin.ModelAdmin):
    list_display = ("id", "partida", "ganador", "puntaje_a", "puntaje_b", "registrado_por", "registrado_en")


@admin.register(Intento)
class IntentoAdmin(admin.ModelAdmin):
    list_display = ("id", "inscripcion", "partida", "ronda", "numero", "valor", "penalizado", "nulo")
    list_filter = ("ronda",)


@admin.register(Pantalla)
class PantallaAdmin(admin.ModelAdmin):
    list_display = ("id", "orden", "nombre", "tipo", "espacio", "torneo", "evento", "activa", "ultima_conexion")
    list_editable = ("orden", "activa")
