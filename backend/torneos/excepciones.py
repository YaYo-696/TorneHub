"""
Manejo de errores de la API: un dato inválido nunca debe responder 500.

- Los errores de validación de DRF siguen igual: {"campo": ["mensaje"]}.
- ProtectedError / RestrictedError (borrar algo con relaciones) -> 409 Conflict.
- IntegrityError (choque con una restricción de la BD) -> 400, como red de seguridad.
- ErrorNegocio (reglas de las acciones y de los borrados) -> 400 {"detail": "..."}.

Se activa en settings.py con REST_FRAMEWORK["EXCEPTION_HANDLER"].
"""
from django.db import IntegrityError
from django.db.models import ProtectedError, RestrictedError
from rest_framework import status
from rest_framework.exceptions import APIException
from rest_framework.response import Response
from rest_framework.views import exception_handler


class ErrorNegocio(APIException):
    """Una regla del torneo impide la operación. Responde 400 {"detail": "..."}."""

    status_code = status.HTTP_400_BAD_REQUEST
    default_detail = "La operación no cumple las reglas del torneo."
    default_code = "regla_de_negocio"


# Modelos con nombre femenino, para que el mensaje quede bien escrito
MODELOS_FEMENINOS = {"disciplina", "inscripcion", "partida"}


def _articulo(modelo):
    return "la" if modelo._meta.model_name in MODELOS_FEMENINOS else "el"


def _describir_relacionados(objetos):
    """{3 torneos} -> 'tiene 3 torneos asociados'."""
    conteo = {}
    modelos = {}
    for obj in objetos:
        nombre = obj._meta.model_name
        conteo[nombre] = conteo.get(nombre, 0) + 1
        modelos[nombre] = obj._meta

    partes = []
    for nombre, cantidad in conteo.items():
        meta = modelos[nombre]
        palabra = meta.verbose_name if cantidad == 1 else meta.verbose_name_plural
        partes.append(f"{cantidad} {palabra}")

    if len(partes) == 1:
        unico = next(iter(conteo))
        cantidad = conteo[unico]
        adjetivo = "asociada" if unico in MODELOS_FEMENINOS else "asociado"
        if cantidad > 1:
            adjetivo += "s"
        return f"tiene {partes[0]} {adjetivo}"
    return "tiene registros asociados (" + ", ".join(partes) + ")"


def _objeto_de_la_vista(context):
    """Intenta recuperar el objeto que se estaba borrando (para nombrarlo)."""
    vista = context.get("view")
    if vista is None or not hasattr(vista, "get_object"):
        return None
    try:
        return vista.get_object()
    except Exception:
        return None


def manejar_excepcion(exc, context):
    """EXCEPTION_HANDLER de DRF: primero el de DRF; si no lo maneja, los nuestros."""
    respuesta = exception_handler(exc, context)
    if respuesta is not None:
        return respuesta

    # OJO: ProtectedError y RestrictedError heredan de IntegrityError,
    # por eso se revisan primero.
    if isinstance(exc, (ProtectedError, RestrictedError)):
        if isinstance(exc, ProtectedError):
            relacionados = exc.protected_objects
        else:
            relacionados = exc.restricted_objects

        objeto = _objeto_de_la_vista(context)
        if objeto is not None:
            sujeto = f'{_articulo(objeto)} {objeto._meta.verbose_name} "{objeto}"'
        else:
            sujeto = "este registro"

        mensaje = f"No se puede eliminar {sujeto}: {_describir_relacionados(relacionados)}."
        return Response({"detail": mensaje}, status=status.HTTP_409_CONFLICT)

    if isinstance(exc, IntegrityError):
        return Response(
            {
                "detail": "Los datos chocan con una restricción de la base de datos "
                "(registro repetido o relación inválida)."
            },
            status=status.HTTP_400_BAD_REQUEST,
        )

    # Cualquier otra cosa sigue siendo un error del servidor (y hay que arreglarlo)
    return None
