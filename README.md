# TorneoHub Campus

> Evaluación N°4 — Backend · Ingeniería Informática · INACAP sede Puerto Montt

## El problema

La sede organiza seguido torneos de ajedrez, Magic, juegos de mesa, tenis de mesa y, próximamente, cubo Rubik. Varios corren el mismo día, comparten mesas y jugadores, y los resultados se centralizan a mano. Ningún sistema maneja juntos los torneos de **enfrentamiento** (1 vs 1) y los de **marca por tiempo** (speedcubing).

## La solución

**TorneoHub Campus** es un gestor de jornadas con varios torneos en paralelo:
- El organizador lo arma desde el **front web**.
- Los jueces cargan resultados y tiempos desde la **app móvil**.
- Los jugadores ven su agenda y su llamado a mesa.
- Un **tablero público** se actualiza solo en el hall.

Todo pasa por una **API REST en Django + DRF**, y **solo el backend toca la base de datos**.

Hay dos tipos de competencia:
- **Enfrentamiento:** dos jugadores, un ganador o un empate. Formatos de eliminación directa (con *bye*) o por puntos.
- **Marca:** cada competidor hace N intentos cronometrados y se ordena por promedio, con el formato WCA Ao5 o Mo3.

## Integrantes

| Nombre | Qué hizo |
|---|---|
| _(completar)_ | _(completar)_ |
| _(completar)_ | _(completar)_ |
| _(completar)_ | _(completar)_ |

## Tecnologías

| Pieza | Tecnología | Por qué |
|---|---|---|
| API | Python 3.12+ · Django 5.2 LTS · Django REST Framework · django-cors-headers · python-dotenv · mysqlclient | Es lo visto en clase. La versión LTS tiene soporte hasta 2028. `mysqlclient` es el driver oficial de Django. |
| Base de datos | MySQL 8 (Windows) / MariaDB 10.6+ (Linux) | Lo pide la rúbrica. Django usa el mismo `ENGINE` para las dos. |
| Front web | React + Vite (JavaScript), React Router, `fetch` nativo, CSS propio | Mismo modelo mental que la app: componentes, `useState`, `useEffect`. |
| App móvil | **Expo** (React Native) con Expo Router | Ver abajo. |
| Colección | Bruno | Son archivos de texto dentro del repo, no pide cuenta y su CLI funciona en Windows y en Linux. |
| Diagramas | Mermaid en `docs/` | GitHub los dibuja sin instalar nada. |

**Por qué Expo:**
- No necesita Android Studio ni Xcode.
- Se prueba en el teléfono real con la app **Expo Go**, escaneando un QR.
- Funciona igual desde Windows y desde Linux.
- Usa el mismo React que el front, así que todo el grupo puede leer los dos.

Sin dependencias "mágicas": ni django-filter, ni axios, ni Redux, ni librerías de UI. Los filtros se hacen en `get_queryset()` y las peticiones con un solo wrapper de `fetch` por cliente.

## Estructura del repositorio

```
.
├── backend/              API Django + DRF
│   ├── config/           settings.py (lee el .env), urls.py
│   ├── torneos/          models, serializers, views, urls, excepciones, marcas, admin, tests/,
│   │                     management/commands/cargar_demo.py
│   ├── fixtures/datos.json
│   ├── requirements.txt
│   └── .env.example      solo los nombres de las variables
├── frontend/             Front web (React + Vite): src/api.js, src/paginas/, src/componentes/
├── movil/                App Expo: src/app/ (pestañas), src/api.js, src/config.js
├── coleccion/TorneoHub/  Colección de Bruno (142 peticiones)
├── docs/                 arquitectura.md · modelo-datos.md · defensa.md
└── README.md
```

## Documentación

- [`docs/arquitectura.md`](docs/arquitectura.md): diagrama de componentes (front web → API ← app móvil; API → MySQL; Bruno → API), capas del backend y flujo de la demo.
- [`docs/modelo-datos.md`](docs/modelo-datos.md): diagrama entidad-relación de los 9 modelos y por qué cada `on_delete`.
- [`docs/defensa.md`](docs/defensa.md): banco de preguntas de la rúbrica respondido con archivo y línea, guion de la demo de 5 minutos y checklist de entrega.

---

## Levantar todo con un comando

Con el proyecto ya instalado (pasos 0 a 3 de la instalación), todo se levanta desde la raíz del repo:

| PowerShell | bash |
|---|---|
| `python iniciar.py` | `python3 iniciar.py` |

El script `iniciar.py` hace esto:
1. Detecta la **IP del PC** y la escribe en `backend/.env` (`ALLOWED_HOSTS`), en `movil/src/config.js` y en el entorno `Red` de Bruno.
2. Revisa la conexión a MySQL y aplica las migraciones pendientes.
3. Instala las dependencias del front y de la app si faltan.
4. Levanta **Django** (`0.0.0.0:8000`) y el **front** (`localhost:5173`) en segundo plano, con sus registros en `logs/`.
5. Abre en el navegador el panel y el tablero del evento en curso.
6. Levanta **Expo** en la misma terminal, para escanear el QR con Expo Go.

**Ctrl+C detiene todo.**

| Opción | Para qué |
|---|---|
| `--demo` | Recarga antes los datos de demostración (`cargar_demo`). Úsalo el día de la presentación. |
| `--sin-app` | No levanta Expo: solo la API y el front. |
| `--sin-navegador` | No abre pestañas. |
| `--sin-ip` | No toca la IP en los archivos de configuración. |

> El script reemplaza en `ALLOWED_HOSTS` la IP de red anterior por la actual. Si `git status` muestra cambios en `movil/src/config.js` o en `Red.bru`, es la IP: no hace falta subirlos.

---

## Instalación paso a paso

El orden es BD → backend → `migrate` → `loaddata` → front → app → colección. Cuando un comando cambia según el sistema, se da en **PowerShell** (Windows) y en **bash** (Linux).

### 0. Requisitos

- **Python 3.12 o superior**, **git**, y **MySQL 8** (Windows) o **MariaDB 10.6+** (Linux).
- **Node.js LTS**, para el front, la app y la CLI de Bruno:
  - Windows: instalador desde nodejs.org.
  - Linux: con nvm. Corre `curl -o- https://raw.githubusercontent.com/nvm-sh/nvm/v0.40.3/install.sh | bash`, abre una terminal nueva y corre `nvm install --lts`.
- **Bruno** (app de escritorio) y, en el teléfono, **Expo Go** actualizada.

### 1. Motor de base de datos

**Windows (PowerShell):** instala MySQL 8 con el MySQL Installer y deja el servicio corriendo.

**Arch Linux (bash):**

```bash
sudo pacman -S --needed mariadb
sudo mariadb-install-db --user=mysql --basedir=/usr --datadir=/var/lib/mysql
sudo systemctl enable --now mariadb
```

**Linux Mint / Ubuntu (bash):**

```bash
sudo apt install mariadb-server
sudo systemctl enable --now mariadb
```

### 2. Crear la base y el usuario

Entra a la consola como administrador:

| PowerShell | bash |
|---|---|
| `mysql -u root -p` | `sudo mariadb` |

Y ejecuta (cambia la clave):

```sql
CREATE DATABASE torneohub CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci;
CREATE USER 'torneohub'@'localhost' IDENTIFIED BY 'cambia_esta_clave';
GRANT ALL PRIVILEGES ON torneohub.* TO 'torneohub'@'localhost';
-- Permiso para que "manage.py test" cree y borre la base de pruebas
GRANT ALL PRIVILEGES ON test_torneohub.* TO 'torneohub'@'localhost';
FLUSH PRIVILEGES;
EXIT;
```

> Se usa `utf8mb4_unicode_ci` porque existe tanto en MySQL 8 como en MariaDB.

### 3. Backend: dependencias, entorno virtual y `.env`

**Dependencias de sistema para `mysqlclient`:**
- **Windows:** nada; `pip` descarga el wheel ya compilado.
- **Arch:** `sudo pacman -S --needed base-devel pkgconf mariadb-libs`
- **Linux Mint / Ubuntu:** `sudo apt install python3-dev python3-venv build-essential pkg-config libmariadb-dev`

**Entorno virtual:**

| Paso | PowerShell | bash |
|---|---|---|
| Entrar al backend | `cd backend` | `cd backend` |
| Crear el venv | `python -m venv venv` | `python3 -m venv venv` |
| Activarlo | `.\venv\Scripts\Activate.ps1` | `source venv/bin/activate` |
| Instalar | `pip install -r requirements.txt` | `pip install -r requirements.txt` |
| Copiar el `.env` | `Copy-Item .env.example .env` | `cp .env.example .env` |

> Si PowerShell no deja activar el venv, corre una sola vez: `Set-ExecutionPolicy -Scope CurrentUser RemoteSigned`.

Genera una `SECRET_KEY` (el comando es igual en ambos):

```
python -c "from django.core.management.utils import get_random_secret_key; print(get_random_secret_key())"
```

Y completa `backend/.env`:

```
SECRET_KEY=<la que generaste>
DEBUG=True
DB_NAME=torneohub
DB_USER=torneohub
DB_PASSWORD=cambia_esta_clave
DB_HOST=127.0.0.1
DB_PORT=3306
ALLOWED_HOSTS=127.0.0.1,localhost
CORS_ALLOWED_ORIGINS=http://localhost:5173,http://127.0.0.1:5173
```

### 4. Migrar

Con el venv activo y dentro de `backend/` (de aquí en adelante, los comandos son iguales en PowerShell y bash):

```
python manage.py check --database default
python manage.py migrate
```

### 5. Cargar los datos de demostración

```
python manage.py loaddata fixtures/datos.json
```

Otra opción es generarlos desde el ORM con el comando propio; así las fechas quedan con el día de hoy:

```
python manage.py cargar_demo           # idempotente: deja la demo como al principio
python manage.py cargar_demo --reset   # borra antes TODOS los datos de torneos
```

Para regenerar el fixture después de `cargar_demo`:

```
python -X utf8 manage.py dumpdata torneos --indent 2 -o fixtures/datos.json
```

> El `-X utf8` va **antes** de `manage.py`, y se usa `-o` en vez de `>`: en PowerShell, `>` guarda en UTF-16 y después `loaddata` falla.

### 6. Probar y levantar la API

```
python manage.py test torneos
python manage.py runserver
```

- `test` corre 35 pruebas automáticas (cálculo de Ao5 y Mo3, RUT, reglas de partidas, 409, flujos completos). Crea y borra la base `test_torneohub`.
- Abre <http://127.0.0.1:8000/api/>: es la raíz navegable de la API, con los 9 recursos. El tablero está en `/api/tablero/?evento=4`.
- **No hay usuario de prueba:** el MVP no tiene login. El admin de Django (<http://127.0.0.1:8000/admin/>) es opcional: `python manage.py createsuperuser`.

### 7. Front web

En otra terminal, con Django corriendo:

```
cd frontend
npm install        # solo la primera vez
npm run dev
```

Abre <http://localhost:5173>.

### 8. App móvil

1. Averigua la **IP del PC** en la Wi-Fi:

   | PowerShell | bash |
   |---|---|
   | `ipconfig` (Dirección IPv4) | `ip -4 addr` (la de `wlan0` o `wlp…`) |

2. Agrega esa IP a `ALLOWED_HOSTS` en `backend/.env` (por ejemplo `ALLOWED_HOSTS=127.0.0.1,localhost,192.168.1.50`) y levanta Django **escuchando en la red**:

   ```
   python manage.py runserver 0.0.0.0:8000
   ```

3. Pon la misma IP en **`movil/src/config.js`** (es el único lugar): `http://192.168.1.50:8000/api`.

4. En otra terminal:

   ```
   cd movil
   npm install        # solo la primera vez
   npx expo start
   ```

5. Con el teléfono **en la misma Wi-Fi**, abre la app **Expo Go**, toca *Scan QR code* y escanea el QR de la terminal. En iPhone, escanéalo con la cámara. El enlace `exp://…` no se abre en el navegador.

### 9. Colección de Bruno

- **En la app de Bruno:** *Open Collection* → carpeta `coleccion/TorneoHub` → entorno **Local** (arriba a la derecha) → clic derecho en la colección → *Run*.
- **Por consola:**

  ```
  npm install -g @usebruno/cli
  cd coleccion/TorneoHub
  bru run --env Local
  ```

---

## Demo: cambiar la IP

El día de la presentación, con el PC conectado a la red del docente:

1. Mira la IP nueva (`ipconfig` o `ip -4 addr`).
2. Cámbiala en `backend/.env` (`ALLOWED_HOSTS`) y en `movil/src/config.js`.
3. Corre `python manage.py cargar_demo`: deja la "Jornada Recreativa de Diciembre" con la fecha de ese día y la demo parte limpia.
4. Levanta `python manage.py runserver 0.0.0.0:8000`, `npm run dev` y `npx expo start`.
5. Para usar Bruno desde otro equipo, usa el entorno **Red** con la misma IP.

El guion de los 5 minutos está en [`docs/defensa.md`](docs/defensa.md).

**Si el teléfono no llega al PC:**
- **Windows:** permite Python en el firewall y deja la red como **Privada**.
- **Linux:** si el firewall está activo (`sudo ufw status`), abre los puertos con `sudo ufw allow 8000/tcp` y `sudo ufw allow 8081/tcp`.
- Si la red aísla a los equipos entre sí (pasa en redes de universidad o con invitados), usa el hotspot de un teléfono para el PC y el teléfono.

---

## Ids del fixture

Los ids son fijos: la colección de Bruno se apoya en ellos. Las personas son ficticias y sus RUT son de prueba (válidos, pero inventados).

**Eventos**

| id | Evento | Estado |
|---|---|---|
| 1 | Copa Magic de Septiembre | finalizado |
| 2 | Tarde de Juegos de Mesa de Octubre | finalizado (sin torneos: se hizo en papel) |
| 3 | Jornada de Ajedrez de Noviembre | finalizado (sin torneos: se hizo en papel) |
| **4** | **Jornada Recreativa de Diciembre** | **en curso** → tablero: `/tablero/4` |
| 5 | Open de Speedcubing de Verano | planificado |

**Disciplinas:** 1 Ajedrez (admite empate) · 2 Magic: The Gathering · 3 Tenis de mesa · 4 Juegos de mesa · 5 Cubo 3x3 (Ao5) · 6 Cubo 2x2 (Ao5)

**Espacios:**
- 1, 2 y 3: Mesa Hall 1, 2 y 3 (ajedrez, Magic, juegos de mesa).
- 4 y 5: Estación Cubo A y B (auditorio).
- 6: Mesa de Ping-Pong (gimnasio).

**Participantes:** del 1 al 16.

**Torneos**

| id | Torneo | Evento | Formato | Estado |
|---|---|---|---|---|
| 1 | Copa Magic de Septiembre | 1 | eliminación | finalizado (campeón: Agustín Reyes) |
| 2 | Ajedrez Rápido 15+10 | 4 | por puntos | en curso, ronda 2 |
| 3 | Tenis de Mesa Individual | 4 | eliminación | en curso, ronda 1 a medias (5 inscritos: la semilla 1 tiene bye) |
| 4 | Cubo 3x3 — Ronda Abierta | 4 | por marca (Ao5, clasifican 4) | en curso, ronda 1 con intentos cargados |
| **5** | **Magic: The Gathering — Draft** | 4 | eliminación | **inscripciones abiertas** (cupo libre; lo usa la colección) |
| 6 | Cubo 2x2 Open de Verano | 5 | por marca | borrador |

**Partidas para la demo en vivo (evento 4)**

| id | Torneo | Partida | Estado | Espacio |
|---|---|---|---|---|
| **8** | Ajedrez, ronda 2 | Camila Rojas vs Antonella Silva | **en juego** → cargar su resultado desde la app | Mesa Hall 1 |
| 9 | Ajedrez, ronda 2 | Tomás Vargas vs Valentina Muñoz | llamada | Mesa Hall 2 |
| 10, 11 | Ajedrez, ronda 2 | Matías vs Benjamín · Isidora vs Joaquín | pendientes | — |
| 14 | Tenis de mesa, ronda 1 | Josefa Torres vs Diego Carrasco | llamada | Mesa de Ping-Pong |

**Cubo 3x3 (torneo 4), ronda 1:** Emilia Bravo 10.62 · Agustín Reyes 12.44 · Lucas Espinoza 15.83 · Joaquín Castro 18.39 · Matías Fuentes DNF. Josefa Torres va en su 3.er intento (inscripción 23): sus intentos se cargan en vivo desde la app.

Valentina Muñoz (participante 3, RUT `15.314.187-8`) juega ajedrez y tenis de mesa. Josefa Torres (participante 13) juega tenis de mesa y cubo. Las dos sirven para mostrar la agenda multi-torneo y la regla de que una persona no puede estar en dos partidas a la vez.

---

## Qué hace cada cliente

### Front web (`frontend/`)

Panel del organizador y tablero público del hall. Habla **solo con la API** (HTTP + JSON): no tiene credenciales ni conexión a MySQL.

| Ruta | Qué hay |
|---|---|
| `/eventos`, `/disciplinas`, `/espacios`, `/participantes` | CRUD con búsqueda. Para editar usa PATCH: solo viajan los campos que cambiaron. |
| `/torneos` y `/torneos/:id` | Detalle con inscripciones y check-in, botones Iniciar / Siguiente ronda / Finalizar, y el cuadro, la tabla o el ranking según el formato |
| `/partidas` | Kanban por estado: asignar mesa, llamar, empezar y cargar el resultado |
| `/intentos` | Intentos del cubo: listar, corregir y borrar |
| `/tablero/:eventoId` | Pantalla del proyector (tema oscuro). Se actualiza sola cada 5 s. Para la demo: `/tablero/4`. |

- **Errores:** un 400 aparece al lado de cada campo. Un 409 (borrado bloqueado) muestra el mensaje de la API.
- **Si Django se apaga:** aparece un banner rojo y se vacían los datos en pantalla. Cuando la API vuelve, todo se recarga solo.
- **Otra URL de la API:** copia `frontend/.env.example` como `frontend/.env` y completa `VITE_API_URL`. Por defecto usa `http://127.0.0.1:8000/api`.

### App móvil (`movil/`)

Es la herramienta de quien está **de pie al lado de la mesa**, no el front achicado. Consume la **misma API**: lo que se carga en la app aparece en el front y en el tablero.

| Pestaña | Para quién | Qué hace |
|---|---|---|
| **Jugador** | Participantes | Busca su RUT y ve su agenda de todos los torneos, con su llamado a mesa resaltado y los rankings del cubo. Se actualiza cada 10 s o deslizando hacia abajo. |
| **Juez** | Jueces | *Partidas:* empieza las partidas llamadas y carga el resultado (Gana A / Gana B / Empate si aplica, puntaje opcional). *Cubo:* carga los intentos 1..N con el teclado numérico (`1234` → `12.34`), +2 y DNF; también corrige y borra. |
| **Check-in** | Puerta | Busca el RUT y confirma la asistencia a cada torneo (respeta el cupo). |

Todo envío pide confirmación. Los errores de la API se muestran en pantalla, y sin conexión aparece una franja roja.

- **Por qué la app no puede usar `127.0.0.1`:** en el teléfono, `127.0.0.1` es el propio teléfono, no el PC donde corre Django.
- **Por qué la app no necesita CORS:** CORS es una regla de los navegadores; por eso el front en `localhost:5173` sí la necesita. La app nativa no es un navegador, así que Django no tiene que permitir su "origen".
- La versión del SDK de Expo tiene que ser la misma de la Expo Go del teléfono. Si Expo Go reclama, actualízala desde la tienda.

### Colección de Bruno (`coleccion/TorneoHub/`)

Prueba **todos** los endpoints: 142 peticiones, todas con aserciones.

| Carpeta | Qué prueba |
|---|---|
| `00_Casos_Clave` | Los 11 casos de la rúbrica, en orden: 200, 201, RUT inválido (400), 404, inscripción y su duplicado (400), mismo jugador en A y B (400), PATCH, borrado protegido (409) y tabla del cubo |
| `01_Eventos` … `09_Intentos` | CRUD completo de cada recurso (listar, detalle, crear, PUT, PATCH y eliminar), más algún caso negativo |
| `10_Negocio` | Tablero, `por_rut`, `agenda`, `tabla`, y un torneo por puntos completo: `check_in` → `iniciar` → pareo → resultado → `siguiente_ronda` → `finalizar` |

**Es repetible:** cada carpeta crea sus propios datos (participantes con RUT generado en un script *pre-request*, torneos, espacios), los encadena con `bru.setVar(...)` y los borra al final. Nunca borra registros del fixture, así que se puede correr dos veces seguidas.

- **Antes de correrla:** el backend levantado y los datos de la demo cargados. Si en la demo se inician o cierran los torneos 2, 3 o 5 del fixture, vuelve a correr `python manage.py cargar_demo`.
- **Entornos:** `Local` usa `http://127.0.0.1:8000/api`. En `Red`, cambia `192.168.X.X` por la IP del PC. El `/api` va dentro de `baseUrl`, así que las peticiones son `{{baseUrl}}/torneos/`.

---

## Problemas comunes

| Síntoma | Solución |
|---|---|
| `Access denied … to database 'test_torneohub'` al correr los tests | Falta el `GRANT … ON test_torneohub.*` del paso 2. |
| `Falta la variable … en backend/.env` | Completa el `.env` del paso 3. |
| PowerShell no deja activar el venv | `Set-ExecutionPolicy -Scope CurrentUser RemoteSigned`, una sola vez. |
| `loaddata` falla por la codificación | El fixture se generó con `>` en PowerShell. Regenéralo con `-X utf8` y `-o`, como en el paso 5. |
| Bruno: `ECONNREFUSED 127.0.0.1:8000` | Django no está corriendo: levántalo en otra terminal. |
| `npm: orden no encontrada` | Falta Node.js: ver el paso 0. |
| El teléfono abre `exp://…` en el navegador | Ábrelo desde Expo Go (*Scan QR code*), no desde el navegador. |
| La app dice "Sin conexión con el sistema" | La IP de `movil/src/config.js` no es la del PC, Django no está en `0.0.0.0:8000`, la IP no está en `ALLOWED_HOSTS`, o el firewall bloquea el puerto 8000. |

---

## Fuera de alcance

Por decisión del enunciado: equipos y deportes de equipo, pagos, WebSockets (se usa *polling*), notificaciones push y despliegue en la nube. Opcionales no implementados: login con token para las escrituras, login del juez en la app y pareo suizo automático.
