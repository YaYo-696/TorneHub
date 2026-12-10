from django.urls import path

from . import views

app_name = "web"

urlpatterns = [
    path("", views.inicio, name="inicio"),
    path("torneos/<int:pk>/", views.torneo_detalle, name="torneo"),
    path("partidas/", views.partidas, name="partidas"),
    path("tablero/<int:evento_id>/", views.tablero, name="tablero"),
    path("tv/", views.tv, name="tv"),
    path("pantalla/<int:pk>/", views.pantalla, name="pantalla"),
    path("sin-conexion/", views.sin_conexion, name="sin_conexion"),
    path("sw.js", views.service_worker, name="service_worker"),
    path("<str:recurso>/", views.crud, name="crud"),
]
