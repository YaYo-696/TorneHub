"""Manejador de excepciones de la API: un dato malo nunca termina en 500.

- ProtectedError / RestrictedError (borrado bloqueado por una relación) -> 409
- IntegrityError (choque con una restricción de la BD) -> 400
- Todo lo demás lo maneja DRF con su formato estándar: {"campo": ["mensaje"]}.
"""

from collections import Counter

from django.db import IntegrityError
from django.db.models import ProtectedError, RestrictedError
from rest_framework import status
from rest_framework.response import Response
from rest_framework.views import exception_handler


def describir_objeto(context):
    """Texto del objeto que se intentó borrar, por ejemplo: disciplina «Ajedrez»."""
    vista = context.get("view")
    try:
        objeto = vista.get_object()
        return f"{objeto._meta.verbose_name} «{objeto}»"
    except Exception:  # si no se puede obtener, un texto genérico basta
        return "este registro"


def describir_relacionados(objetos):
    """Ejemplo: "3 torneos" o "2 partidas y 1 resultado de partida"."""
    conteo = Counter(obj._meta.model for obj in objetos)
    partes = []
    for modelo, cantidad in conteo.items():
        nombre = modelo._meta.verbose_name if cantidad == 1 else modelo._meta.verbose_name_plural
        partes.append(f"{cantidad} {nombre}")
    return " y ".join(partes)


def manejador_excepciones(exc, context):
    if isinstance(exc, (ProtectedError, RestrictedError)):
        objetos = exc.protected_objects if isinstance(exc, ProtectedError) else exc.restricted_objects
        mensaje = (
            f"No se puede eliminar {describir_objeto(context)}: "
            f"tiene asociados {describir_relacionados(objetos)}."
        )
        return Response({"detail": mensaje}, status=status.HTTP_409_CONFLICT)

    if isinstance(exc, IntegrityError):
        return Response(
            {"detail": "El dato choca con otro registro (restricción de la base de datos)."},
            status=status.HTTP_400_BAD_REQUEST,
        )

    return exception_handler(exc, context)
