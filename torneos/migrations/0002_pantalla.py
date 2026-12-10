"""Agrega el modelo Pantalla (pantallas por mesa o por juego)."""

import django.db.models.deletion
from django.db import migrations, models


class Migration(migrations.Migration):

    dependencies = [
        ("torneos", "0001_initial"),
    ]

    operations = [
        migrations.CreateModel(
            name="Pantalla",
            fields=[
                ("id", models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name="ID")),
                ("nombre", models.CharField(max_length=80, unique=True)),
                ("tipo", models.CharField(choices=[("mesa", "Mesa"), ("juego", "Juego (torneo)")], default="mesa", max_length=10)),
                ("orden", models.PositiveIntegerField(default=0)),
                ("activa", models.BooleanField(default=True)),
                ("espacio", models.ForeignKey(blank=True, null=True, on_delete=django.db.models.deletion.SET_NULL, related_name="pantallas", to="torneos.espacio")),
                ("torneo", models.ForeignKey(blank=True, null=True, on_delete=django.db.models.deletion.SET_NULL, related_name="pantallas", to="torneos.torneo")),
            ],
            options={
                "verbose_name": "pantalla",
                "verbose_name_plural": "pantallas",
                "ordering": ["orden", "id"],
            },
        ),
    ]
