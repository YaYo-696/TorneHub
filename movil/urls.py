from django.urls import path

from . import views

app_name = "movil"

urlpatterns = [
    path("", views.app, name="app"),
    path("manifest.webmanifest", views.manifest, name="manifest"),
]
