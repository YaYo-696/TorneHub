"""
Rutas de la API (se montan bajo /api/ en config/urls.py).

El DefaultRouter crea, para cada recurso, la lista (/eventos/) y el detalle
(/eventos/<id>/), y además la raíz navegable /api/.
En la fase 2 se agrega path("tablero/", ...) para mostrar que router y
path() conviven.
"""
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

urlpatterns = router.urls
