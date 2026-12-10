"""python manage.py cargar_demo [--reset]

Carga los datos de demostración desde fixtures/datos.json. Es idempotente:
como el fixture trae PK fijas, correrlo dos veces deja los mismos registros.
Con --reset borra antes todos los datos de TorneoHub (en el orden que permiten
los on_delete) para partir limpio.

Si cambian los datos a mano y quieren guardarlos como nuevo fixture:
    python -X utf8 manage.py dumpdata torneos --indent 2 -o fixtures/datos.json
"""

from django.conf import settings
from django.core.management import call_command
from django.core.management.base import BaseCommand
from django.db import transaction

from torneos.models import (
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


class Command(BaseCommand):
    help = "Carga los datos de demostración (fixtures/datos.json). --reset borra antes los datos."

    def add_arguments(self, parser):
        parser.add_argument("--reset", action="store_true", help="Borra todos los datos de TorneoHub antes de cargar.")

    def handle(self, *args, **opciones):
        if opciones["reset"]:
            with transaction.atomic():
                # Primero los hijos: los RESTRICT/PROTECT no dejan borrar al revés.
                Pantalla.objects.all().delete()
                Intento.objects.all().delete()
                ResultadoPartida.objects.all().delete()
                Partida.objects.all().delete()
                Inscripcion.objects.all().delete()
                Torneo.objects.all().delete()
                Espacio.objects.all().delete()
                Participante.objects.all().delete()
                Disciplina.objects.all().delete()
                Evento.objects.all().delete()
            self.stdout.write("Datos anteriores borrados.")
        call_command("loaddata", str(settings.BASE_DIR / "fixtures" / "datos.json"))
        self.stdout.write(self.style.SUCCESS("Datos de demostración cargados."))
