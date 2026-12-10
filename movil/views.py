"""App móvil de TorneoHub: una página web instalable (PWA).

No hay nada que compilar: el teléfono abre http://<IP-del-PC>:8000/app/ en el
navegador y, si quiere, la agrega a la pantalla de inicio. Igual que el panel,
esta vista solo entrega la pantalla; los datos se piden a la API con fetch.
"""

from django.http import JsonResponse
from django.shortcuts import render
from django.templatetags.static import static
from django.views.decorators.csrf import ensure_csrf_cookie


@ensure_csrf_cookie
def app(request):
    return render(request, "movil/app.html")


def manifest(request):
    """Manifiesto web: nombre, ícono y colores al instalarla en el teléfono."""
    datos = {
        "name": "TorneoHub Campus",
        "short_name": "TorneoHub",
        "description": "Agenda, arbitraje y control de ingreso de la jornada.",
        "start_url": "/app/",
        "scope": "/",
        "display": "standalone",
        "orientation": "portrait",
        "background_color": "#0f1720",
        "theme_color": "#17202b",
        "lang": "es-CL",
        "icons": [
            {"src": static("movil/icono-192.png"), "sizes": "192x192", "type": "image/png"},
            {"src": static("movil/icono-512.png"), "sizes": "512x512", "type": "image/png", "purpose": "any maskable"},
        ],
    }
    return JsonResponse(datos, content_type="application/manifest+json")
