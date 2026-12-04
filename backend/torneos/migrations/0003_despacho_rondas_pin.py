# Agrega tres campos para el rediseño del flujo:
# - Evento.despacho_automatico: la API llama sola a la siguiente partida cuando
#   se libera una mesa (los eventos que ya existen quedan con el despacho activo).
# - Torneo.rondas_totales: cuántas rondas tiene un torneo por puntos (vacío = se
#   cierra a mano con "finalizar").
# - Participante.pin: PIN con hash de jueces y porteros para entrar a la app.

from django.db import migrations, models


class Migration(migrations.Migration):

    dependencies = [
        ("torneos", "0002_participante_rol"),
    ]

    operations = [
        migrations.AddField(
            model_name="evento",
            name="despacho_automatico",
            field=models.BooleanField(default=True),
        ),
        migrations.AddField(
            model_name="torneo",
            name="rondas_totales",
            field=models.PositiveSmallIntegerField(blank=True, null=True),
        ),
        migrations.AddField(
            model_name="participante",
            name="pin",
            field=models.CharField(blank=True, max_length=128),
        ),
    ]
