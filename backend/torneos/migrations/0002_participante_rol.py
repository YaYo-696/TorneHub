# Agrega el rol del participante (jugador / juez / portero).
# Los participantes que ya existen quedan como jugadores.

from django.db import migrations, models


class Migration(migrations.Migration):

    dependencies = [
        ("torneos", "0001_initial"),
    ]

    operations = [
        migrations.AddField(
            model_name="participante",
            name="rol",
            field=models.CharField(
                choices=[("jugador", "Jugador"), ("juez", "Juez"), ("portero", "Portero")],
                default="jugador",
                max_length=10,
            ),
        ),
    ]
