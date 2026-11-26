"""
Rutas de la API (se montan bajo /api/ en config/urls.py).

Aquí conviven dos formas de declarar rutas:
- El DefaultRouter crea, para cada ViewSet, la lista (/eventos/), el detalle
  (/eventos/<id>/), las @action (/torneos/<id>/iniciar/...) y la raíz /api/.
- path() conecta a mano la APIView del tablero (/tablero/).
"""
from django.urls import path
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

urlpatterns = [
    path("tablero/", views.TableroView.as_view(), name="tablero"),
] + router.urls
