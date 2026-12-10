"""Panel del organizador y tablero del hall.

Estas vistas solo entregan las pantallas (HTML, CSS y JavaScript). NO consultan
la base de datos: los datos los pide cada pantalla a la API con fetch, igual
que la app móvil y Bruno. Así se cumple que solo la API toca la base de datos.
"""

from django.conf import settings
from django.http import Http404
from django.shortcuts import render
from django.views.decorators.cache import never_cache
from django.views.decorators.csrf import ensure_csrf_cookie

# Recursos que se administran con la pantalla genérica de CRUD.
RECURSOS = {
    "eventos": "Eventos",
    "disciplinas": "Disciplinas",
    "espacios": "Espacios",
    "participantes": "Participantes",
    "torneos": "Torneos",
    "pantallas": "Pantallas",
}


@ensure_csrf_cookie
def inicio(request):
    return render(request, "web/inicio.html", {"seccion": "inicio"})


@ensure_csrf_cookie
def crud(request, recurso):
    if recurso not in RECURSOS:
        raise Http404("Sección desconocida")
    return render(request, "web/crud.html", {"seccion": recurso, "recurso": recurso, "titulo": RECURSOS[recurso]})


@ensure_csrf_cookie
def torneo_detalle(request, pk):
    return render(request, "web/torneo.html", {"seccion": "torneos", "torneo_id": pk})


@ensure_csrf_cookie
def partidas(request):
    return render(request, "web/partidas.html", {"seccion": "partidas"})


def tablero(request, evento_id):
    return render(request, "web/tablero.html", {"evento_id": evento_id})


def tv(request):
    """Se abre en cada TV: la primera vez pide un nombre y se registra; después
    muestra lo que el organizador le asigna en Gestión → Pantallas."""
    return render(request, "web/tv.html")


def pantalla(request, pk):
    """Vista previa de una pantalla desde el panel (botón "Ver"), sin registrar nada."""
    return render(request, "web/tv.html", {"pantalla_id": pk})


def sin_conexion(request):
    return render(request, "web/sin_conexion.html")


@never_cache
def service_worker(request):
    respuesta = render(
        request, "web/sw.js", {"static_prefix": settings.STATIC_URL if settings.STATIC_URL.startswith("/") else "/" + settings.STATIC_URL},
        content_type="application/javascript",
    )
    return respuesta
