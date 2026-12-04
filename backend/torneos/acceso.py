"""
Entrada a la app móvil: RUT (y PIN para jueces y porteros) a cambio de un token.

- El token es el id y el rol del participante FIRMADOS con la SECRET_KEY de
  Django (django.core.signing). No se guarda en la base: nadie puede
  falsificarlo sin la clave, y vence solo a las 12 horas.
- La app lo manda en cada petición con el encabezado
      Authorization: Bearer <token>
  y TokenDeSesion (abajo) lo convierte en request.user = ese Participante.
- Con eso la API sabe quién registra cada resultado, intento o ingreso: el
  campo registrado_por se llena solo y un jugador no puede registrar nada.

El front web del organizador no usa token (es el PC de la organización). Que
TODAS las escrituras pidan login sería el siguiente paso (fase 8).
"""
from django.contrib.auth.hashers import check_password, make_password
from django.core import signing
from rest_framework import authentication, exceptions

from .models import Participante

SAL = "torneohub-acceso"
DURACION_SEGUNDOS = 12 * 60 * 60  # una jornada


def crear_token(participante):
    return signing.dumps({"id": participante.pk, "rol": participante.rol}, salt=SAL)


def leer_token(token):
    """Devuelve el Participante del token o lanza AuthenticationFailed (401)."""
    try:
        datos = signing.loads(token, salt=SAL, max_age=DURACION_SEGUNDOS)
    except signing.SignatureExpired:
        raise exceptions.AuthenticationFailed("Tu sesión venció: vuelve a entrar con tu RUT.")
    except signing.BadSignature:
        raise exceptions.AuthenticationFailed("Sesión inválida: vuelve a entrar con tu RUT.")

    participante = Participante.objects.filter(pk=datos.get("id")).first()
    if participante is None or not participante.activo:
        raise exceptions.AuthenticationFailed("Tu acceso está desactivado.")
    if participante.rol != datos.get("rol"):
        raise exceptions.AuthenticationFailed("Te cambiaron el rol: vuelve a entrar con tu RUT.")
    return participante


def guardar_pin(pin):
    """El PIN se guarda con hash, igual que las contraseñas de Django."""
    return make_password(pin)


def pin_correcto(participante, pin):
    return bool(participante.pin) and check_password(pin, participante.pin)


def persona_de(request):
    """El Participante que entró con su token, o None (por ejemplo, el front web)."""
    usuario = getattr(request, "user", None)
    return usuario if isinstance(usuario, Participante) else None


def exigir_staff(request, que):
    """Si la petición viene de la app con sesión de jugador, la rechaza (403)."""
    persona = persona_de(request)
    if persona is not None and not persona.es_staff:
        raise exceptions.PermissionDenied(f"Los jugadores no pueden {que}.")
    return persona


class TokenDeSesion(authentication.BaseAuthentication):
    """Lee 'Authorization: Bearer <token>'. Sin encabezado, la petición sigue anónima."""

    palabra = b"bearer"

    def authenticate(self, request):
        partes = authentication.get_authorization_header(request).split()
        if not partes or partes[0].lower() != self.palabra:
            return None
        if len(partes) != 2:
            raise exceptions.AuthenticationFailed("Encabezado Authorization mal formado.")
        return (leer_token(partes[1].decode()), None)

    def authenticate_header(self, request):
        # Hace que DRF responda 401 (y no 403) cuando el token es inválido
        return "Bearer"
