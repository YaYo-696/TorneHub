"""
Rutas de la API (se montan bajo /api/ en config/urls.py).

Fase 0: el router todavía no tiene recursos, pero ya muestra la raíz
navegable en /api/. En la fase 1 se registran los 9 ViewSets y en la
fase 2 se agrega path("tablero/", ...).
"""
from rest_framework.routers import DefaultRouter

router = DefaultRouter()

urlpatterns = router.urls
