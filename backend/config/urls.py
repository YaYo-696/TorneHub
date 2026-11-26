"""
Rutas principales del proyecto.

- /api/       -> API REST de la app torneos (router + tablero)
- /api-auth/  -> login/logout de la API navegable
- /admin/     -> panel de administración de Django
"""
from django.contrib import admin
from django.urls import include, path

urlpatterns = [
    path("admin/", admin.site.urls),
    path("api/", include("torneos.urls")),
    path("api-auth/", include("rest_framework.urls")),
]
