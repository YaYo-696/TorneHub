"""Configuración de TorneoHub Campus.

Todo lo que cambia entre equipos (claves, base de datos, IP) se lee del archivo
``.env`` que está junto a ``manage.py``. Copia ``.env.example`` a ``.env`` y
completa los valores.
"""

import os
from pathlib import Path

from dotenv import load_dotenv

BASE_DIR = Path(__file__).resolve().parent.parent
load_dotenv(BASE_DIR / ".env")


def lista_env(nombre, por_defecto=""):
    """Lee una variable del .env como lista separada por comas."""
    texto = os.getenv(nombre, por_defecto)
    return [parte.strip() for parte in texto.split(",") if parte.strip()]


SECRET_KEY = os.getenv("SECRET_KEY", "clave-solo-para-desarrollo-cambiala-en-el-env")
DEBUG = os.getenv("DEBUG", "True").lower() in ("1", "true", "si", "sí", "yes")
ALLOWED_HOSTS = lista_env("ALLOWED_HOSTS", "127.0.0.1,localhost")

INSTALLED_APPS = [
    "django.contrib.admin",
    "django.contrib.auth",
    "django.contrib.contenttypes",
    "django.contrib.sessions",
    "django.contrib.messages",
    "django.contrib.staticfiles",
    "rest_framework",
    "corsheaders",
    "torneos",  # la API REST (modelos, serializers, vistas)
    "web",  # panel del organizador y tablero del hall (plantillas)
    "movil",  # app móvil web instalable (PWA) con pantallas por rol
]

MIDDLEWARE = [
    "django.middleware.security.SecurityMiddleware",
    "django.contrib.sessions.middleware.SessionMiddleware",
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

# --- Base de datos -----------------------------------------------------------
# MySQL 8 (Windows) o MariaDB 10.5+ (Arch). Django usa el mismo ENGINE para ambas.
# DB_ENGINE=sqlite queda solo como salvavidas para probar sin servidor de BD.
if os.getenv("DB_ENGINE", "mysql").lower() == "sqlite":
    DATABASES = {
        "default": {
            "ENGINE": "django.db.backends.sqlite3",
            "NAME": BASE_DIR / "db.sqlite3",
        }
    }
else:
    DATABASES = {
        "default": {
            "ENGINE": "django.db.backends.mysql",
            "NAME": os.getenv("DB_NAME", "torneohub"),
            "USER": os.getenv("DB_USER", "torneohub"),
            "PASSWORD": os.getenv("DB_PASSWORD", ""),
            "HOST": os.getenv("DB_HOST", "127.0.0.1"),
            "PORT": os.getenv("DB_PORT", "3306"),
            "OPTIONS": {
                "charset": "utf8mb4",
                "init_command": "SET sql_mode='STRICT_TRANS_TABLES'",
            },
            "TEST": {
                "CHARSET": "utf8mb4",
                "COLLATION": "utf8mb4_unicode_ci",
            },
        }
    }

AUTH_PASSWORD_VALIDATORS = [
    {"NAME": "django.contrib.auth.password_validation.UserAttributeSimilarityValidator"},
    {"NAME": "django.contrib.auth.password_validation.MinimumLengthValidator"},
    {"NAME": "django.contrib.auth.password_validation.CommonPasswordValidator"},
    {"NAME": "django.contrib.auth.password_validation.NumericPasswordValidator"},
]

# --- Idioma y hora -----------------------------------------------------------
LANGUAGE_CODE = "es-cl"
TIME_ZONE = "America/Santiago"
USE_I18N = True
USE_TZ = True

STATIC_URL = "static/"
STATIC_ROOT = BASE_DIR / "staticfiles"

DEFAULT_AUTO_FIELD = "django.db.models.BigAutoField"

# --- Django REST Framework ---------------------------------------------------
REST_FRAMEWORK = {
    # MVP: cualquiera puede leer y escribir (la fase de tokens quedó como extra).
    "DEFAULT_PERMISSION_CLASSES": ["rest_framework.permissions.AllowAny"],
    "DEFAULT_AUTHENTICATION_CLASSES": [
        "rest_framework.authentication.SessionAuthentication",
    ],
    # Sin paginación: las listas son arreglos JSON.
    "DEFAULT_PAGINATION_CLASS": None,
    # 409 para borrados bloqueados y 400 para choques con la BD (nunca 500).
    "EXCEPTION_HANDLER": "torneos.excepciones.manejador_excepciones",
}

# --- CORS ----------------------------------------------------------------------
# El panel y la app móvil se sirven desde el MISMO Django que la API (mismo
# origen), así que no necesitan CORS. Esta lista queda para un cliente web
# externo (por ejemplo, otro puerto). Nunca CORS_ALLOW_ALL_ORIGINS = True.
CORS_ALLOWED_ORIGINS = lista_env("CORS_ALLOWED_ORIGINS")
CORS_URLS_REGEX = r"^/api/.*$"
