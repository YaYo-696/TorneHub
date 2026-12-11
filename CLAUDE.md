# TorneoHub Campus — guía para trabajar en este repo

Evaluación N°4 de Backend (INACAP Puerto Montt). **Todo es Django**; lo único fuera de Django es la colección de Bruno.

## Reglas que no se rompen

1. **La API es lo principal.** Solo `torneos/` toca la base de datos. `web/` y `movil/` entregan pantallas que piden datos a `/api/` con `fetch` (`web/static/comun/api.js`). Nunca importar modelos en `web/` ni en `movil/`.
2. Son 10 modelos con CRUD completo (ModelViewSet), filtros en `get_queryset()` y reglas de negocio en `validate()` de los serializers, combinando con `self.instance` para que un PATCH se valide igual que un POST.
3. Un dato inválido da 400 con el formato de DRF y un borrado bloqueado da 409 (`torneos/excepciones.py`). Nunca 500.
4. La app móvil es una PWA servida por Django en `/app/`. Nada de Expo, React ni compilaciones.
5. Base de datos MySQL 8 o MariaDB con **PyMySQL** (`config/__init__.py`), configuración por `.env`. Todo tiene que funcionar en Windows y en Arch; en el README, comandos para PowerShell y bash.
6. Dependencias mínimas: Django 5.2, DRF, django-cors-headers, python-dotenv y PyMySQL. El front va sin librerías.
7. La colección de Bruno es repetible: crea, encadena con `bru.setVar` y borra sus propios datos. Nunca toca los registros del fixture.
8. El código es simple y explicable, y los comentarios y mensajes van en español.

## Comandos

```
python manage.py migrate
python manage.py cargar_demo [--reset]
python manage.py test
python manage.py runserver 0.0.0.0:8000
```

## Mapa

- `torneos/servicios.py`: acciones que tocan varios modelos (check-in, rondas, rankings, duelos por marcas).
- `torneos/marcas.py`: cálculo de marcas (funciones puras).
- `web/static/web/recursos.js`: columnas y campos de cada CRUD del panel.
- `movil/static/movil/app.js`: pantallas por rol (jugador, juez y portero).
- `docs/defensa.md`: respuestas para la defensa, con archivo y línea.
- `instaladores/instalar.bat` y `instalar.sh`: instalación completa e interactiva (proyecto, Python, MySQL/MariaDB portable o SQLite, .env, IP, demo, superusuario y servidor). El .bat lleva PowerShell embebido y va con CRLF.
