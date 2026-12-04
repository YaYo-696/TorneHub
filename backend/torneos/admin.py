"""Panel de administración de Django para los 9 modelos."""
from django.contrib import admin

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


class TorneoEnLinea(admin.TabularInline):
    model = Torneo
    extra = 0
    fields = ["nombre", "disciplina", "formato", "estado", "ronda_actual"]
    readonly_fields = ["ronda_actual"]
    show_change_link = True


class InscripcionEnLinea(admin.TabularInline):
    model = Inscripcion
    extra = 0
    fields = ["participante", "estado", "check_in", "semilla", "ronda_alcanzada"]
    autocomplete_fields = ["participante"]


@admin.register(Evento)
class EventoAdmin(admin.ModelAdmin):
    list_display = ["nombre", "sede", "fecha_inicio", "fecha_fin", "estado", "despacho_automatico"]
    list_filter = ["estado"]
    search_fields = ["nombre"]
    inlines = [TorneoEnLinea]


@admin.register(Disciplina)
class DisciplinaAdmin(admin.ModelAdmin):
    list_display = ["nombre", "tipo_competencia", "gana_menor", "unidad", "decimales", "permite_empate", "activa"]
    list_filter = ["tipo_competencia", "activa"]
    search_fields = ["nombre"]


@admin.register(Torneo)
class TorneoAdmin(admin.ModelAdmin):
    list_display = ["nombre", "evento", "disciplina", "formato", "intentos", "estado", "ronda_actual",
                    "rondas_totales", "cupo_maximo"]
    list_filter = ["estado", "formato", "disciplina", "evento"]
    search_fields = ["nombre"]
    inlines = [InscripcionEnLinea]


@admin.register(Participante)
class ParticipanteAdmin(admin.ModelAdmin):
    list_display = ["nombre_completo", "rut", "rol", "correo", "carrera", "activo"]
    list_filter = ["rol", "activo"]
    search_fields = ["nombre_completo", "rut", "correo"]
    # El PIN se guarda con hash: se cambia desde la API o el front, no escribiendo el hash a mano
    exclude = ["pin"]


@admin.register(Inscripcion)
class InscripcionAdmin(admin.ModelAdmin):
    list_display = ["participante", "torneo", "estado", "check_in", "semilla", "ronda_alcanzada"]
    list_filter = ["estado", "check_in", "torneo"]
    search_fields = ["participante__nombre_completo", "participante__rut"]


@admin.register(Espacio)
class EspacioAdmin(admin.ModelAdmin):
    list_display = ["nombre", "ubicacion", "tipo", "activo"]
    list_filter = ["activo"]
    search_fields = ["nombre", "tipo"]
    filter_horizontal = ["disciplinas"]


@admin.register(Partida)
class PartidaAdmin(admin.ModelAdmin):
    list_display = ["id", "torneo", "ronda", "jugador_a", "jugador_b", "espacio", "estado"]
    list_filter = ["estado", "torneo", "ronda"]
    list_select_related = ["torneo", "espacio", "jugador_a__participante", "jugador_b__participante"]


@admin.register(ResultadoPartida)
class ResultadoPartidaAdmin(admin.ModelAdmin):
    list_display = ["partida", "ganador", "puntaje_a", "puntaje_b", "registrado_por", "registrado_en"]
    search_fields = ["registrado_por"]


@admin.register(Intento)
class IntentoAdmin(admin.ModelAdmin):
    list_display = ["inscripcion", "partida", "ronda", "numero", "valor", "penalizado", "nulo", "registrado_por"]
    list_filter = ["ronda", "penalizado", "nulo"]
