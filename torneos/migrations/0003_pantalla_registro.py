"""Pantallas que se registran solas: tipo "sin asignar", tablero del evento y última conexión."""

import django.db.models.deletion
from django.db import migrations, models


class Migration(migrations.Migration):

    dependencies = [
        ("torneos", "0002_pantalla"),
    ]

    operations = [
        migrations.AlterField(
            model_name="pantalla",
            name="tipo",
            field=models.CharField(
                choices=[
                    ("sin_asignar", "Sin asignar"),
                    ("mesa", "Mesa"),
                    ("juego", "Juego (torneo)"),
                    ("evento", "Tablero general del evento"),
                ],
                default="sin_asignar",
                max_length=12,
            ),
        ),
        migrations.AddField(
            model_name="pantalla",
            name="evento",
            field=models.ForeignKey(blank=True, null=True, on_delete=django.db.models.deletion.SET_NULL, related_name="pantallas", to="torneos.evento"),
        ),
        migrations.AddField(
            model_name="pantalla",
            name="ultima_conexion",
            field=models.DateTimeField(blank=True, null=True),
        ),
    ]
