"""Rutas de la API (prefijo /api/).

El DefaultRouter crea las rutas de los 10 ViewSets y la raíz navegable /api/.
El tablero es una APIView y se conecta a mano con path(): así se ve que el
router y path() conviven.
"""

from django.urls import include, path
from rest_framework.routers import DefaultRouter

from . import views

router = DefaultRouter()
router.register("eventos", views.EventoViewSet)
router.register("disciplinas", views.DisciplinaViewSet)
router.register("torneos", views.TorneoViewSet)
router.register("participantes", views.ParticipanteViewSet)
router.register("inscripciones", views.InscripcionViewSet)
router.register("espacios", views.EspacioViewSet)
router.register("partidas", views.PartidaViewSet)
router.register("resultados", views.ResultadoPartidaViewSet)
router.register("intentos", views.IntentoViewSet)
router.register("pantallas", views.PantallaViewSet)

urlpatterns = [
    path("tablero/", views.TableroView.as_view(), name="tablero"),
    path("", include(router.urls)),
]
