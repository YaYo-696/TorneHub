"""Rutas del proyecto.

- ``/api/``      API REST (lo principal: el panel, la app y Bruno hablan solo con ella)
- ``/api-auth/`` login de la API navegable de DRF
- ``/admin/``    administrador de Django
- ``/app/``      app móvil web (PWA) con pantallas por rol
- ``/``          panel del organizador y tablero del hall
"""

from django.contrib import admin
from django.urls import include, path

urlpatterns = [
    path("admin/", admin.site.urls),
    path("api/", include("torneos.urls")),
    path("api-auth/", include("rest_framework.urls")),
    path("app/", include("movil.urls")),
    path("", include("web.urls")),
]
