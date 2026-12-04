"""
Configuración de Django para TorneoHub Campus.

Todo lo que cambia entre equipos (claves, base de datos, IP) se lee del archivo
backend/.env con python-dotenv. Ver backend/.env.example.
"""
import os
from pathlib import Path

from django.core.exceptions import ImproperlyConfigured
from dotenv import load_dotenv

# backend/  (rutas siempre con pathlib, nunca con "\" a mano)
BASE_DIR = Path(__file__).resolve().parent.parent

# Carga backend/.env en las variables de entorno
load_dotenv(BASE_DIR / ".env")


def leer_obligatoria(nombre):
    """Devuelve la variable del .env o avisa claramente si falta."""
    valor = os.getenv(nombre, "").strip()
    if not valor:
        raise ImproperlyConfigured(
            f"Falta la variable {nombre} en backend/.env (mira .env.example)."
        )
    return valor


def leer_lista(nombre, por_defecto=""):
    """Convierte 'a,b,c' en ['a', 'b', 'c'], ignorando espacios y vacíos."""
    valor = os.getenv(nombre, por_defecto)
    return [parte.strip() for parte in valor.split(",") if parte.strip()]


def leer_bool(nombre, por_defecto="False"):
    """Convierte True/true/1/si en True; cualquier otra cosa en False."""
    valor = os.getenv(nombre, por_defecto).strip().lower()
    return valor in ("true", "1", "si", "sí", "yes")


# --- Seguridad ---
SECRET_KEY = leer_obligatoria("SECRET_KEY")
DEBUG = leer_bool("DEBUG")
ALLOWED_HOSTS = leer_lista("ALLOWED_HOSTS", "127.0.0.1,localhost")


# --- Aplicaciones ---
INSTALLED_APPS = [
    "django.contrib.admin",
    "django.contrib.auth",
    "django.contrib.contenttypes",
    "django.contrib.sessions",
    "django.contrib.messages",
    "django.contrib.staticfiles",
    # Terceros
    "rest_framework",
    "corsheaders",
    # Propias
    "torneos",
]

MIDDLEWARE = [
    "django.middleware.security.SecurityMiddleware",
    "django.contrib.sessions.middleware.SessionMiddleware",
    # CorsMiddleware tiene que ir antes de CommonMiddleware
    "corsheaders.middleware.CorsMiddleware",
    "django.middleware.common.CommonMiddleware",
    "django.middleware.csrf.CsrfViewMiddleware",
    "django.contrib.auth.middleware.AuthenticationMiddleware",
    "django.contrib.messages.middleware.MessageMiddleware",
    "django.middleware.clickjacking.XFrameOptionsMiddleware",
]

ROOT_URLCONF = "config.urls"

TEMPLATES = [
    {
        "BACKEND": "django.template.backends.django.DjangoTemplates",
        "DIRS": [],
        "APP_DIRS": True,
        "OPTIONS": {
            "context_processors": [
                "django.template.context_processors.request",
                "django.contrib.auth.context_processors.auth",
                "django.contrib.messages.context_processors.messages",
            ],
        },
    },
]

WSGI_APPLICATION = "config.wsgi.application"


# --- Base de datos: MySQL 8 (Windows) o MariaDB (Arch) ---
# Django usa el mismo ENGINE para los dos; el driver es mysqlclient.
DATABASES = {
    "default": {
        "ENGINE": "django.db.backends.mysql",
        "NAME": leer_obligatoria("DB_NAME"),
        "USER": leer_obligatoria("DB_USER"),
        "PASSWORD": os.getenv("DB_PASSWORD", ""),
        "HOST": os.getenv("DB_HOST", "127.0.0.1"),
        "PORT": os.getenv("DB_PORT", "3306"),
        "OPTIONS": {
            "charset": "utf8mb4",
            # Modo estricto: MySQL rechaza datos truncados en vez de cortarlos callado
            "init_command": "SET sql_mode='STRICT_TRANS_TABLES'",
        },
        # La base de pruebas (test_<DB_NAME>) se crea con la misma codificación.
        # utf8mb4_unicode_ci existe tanto en MySQL 8 como en MariaDB.
        "TEST": {
            "CHARSET": "utf8mb4",
            "COLLATION": "utf8mb4_unicode_ci",
        },
    }
}


# --- Validación de contraseñas (para los usuarios del admin) ---
AUTH_PASSWORD_VALIDATORS = [
    {"NAME": "django.contrib.auth.password_validation.UserAttributeSimilarityValidator"},
    {"NAME": "django.contrib.auth.password_validation.MinimumLengthValidator"},
    {"NAME": "django.contrib.auth.password_validation.CommonPasswordValidator"},
    {"NAME": "django.contrib.auth.password_validation.NumericPasswordValidator"},
]


# --- Idioma y zona horaria ---
LANGUAGE_CODE = "es-cl"
TIME_ZONE = "America/Santiago"
USE_I18N = True
# Fechas guardadas en UTC. OJO: no usar __date/__year/__month ni Trunc* sobre
# DateTimeField (en MySQL de Windows faltan las tablas de zonas horarias).
USE_TZ = True


# --- Archivos estáticos (admin y API navegable) ---
STATIC_URL = "static/"
STATIC_ROOT = BASE_DIR / "staticfiles"

DEFAULT_AUTO_FIELD = "django.db.models.BigAutoField"


# --- CORS: solo los orígenes del front web (nunca CORS_ALLOW_ALL_ORIGINS) ---
# La app nativa (Expo) no pasa por CORS: CORS es una regla del navegador.
CORS_ALLOWED_ORIGINS = leer_lista(
    "CORS_ALLOWED_ORIGINS", "http://localhost:5173,http://127.0.0.1:5173"
)


# --- Django REST Framework ---
REST_FRAMEWORK = {
    # Quién hace la petición:
    # - TokenDeSesion: la app móvil manda "Authorization: Bearer <token>" (torneos/acceso.py).
    # - Session y Basic: el login de la API navegable (/api-auth/).
    "DEFAULT_AUTHENTICATION_CLASSES": [
        "torneos.acceso.TokenDeSesion",
        "rest_framework.authentication.SessionAuthentication",
        "rest_framework.authentication.BasicAuthentication",
    ],
    # Lectura y escritura abiertas (el front web es el PC de la organización).
    # Con sesión de jugador, la app no puede registrar resultados ni ingresos.
    "DEFAULT_PERMISSION_CLASSES": [
        "rest_framework.permissions.AllowAny",
    ],
    # Límite de intentos de la entrada a la app (para que nadie adivine un PIN)
    "DEFAULT_THROTTLE_RATES": {
        "acceso": "20/min",
    },
    # Sin paginación: las listas se devuelven como arreglos simples
    "DEFAULT_PAGINATION_CLASS": None,
    # Renderers por defecto: JSON + API navegable
    "DEFAULT_RENDERER_CLASSES": [
        "rest_framework.renderers.JSONRenderer",
        "rest_framework.renderers.BrowsableAPIRenderer",
    ],
    # Borrados bloqueados -> 409; choques con la BD -> 400 (nunca 500)
    "EXCEPTION_HANDLER": "torneos.excepciones.manejar_excepcion",
}
