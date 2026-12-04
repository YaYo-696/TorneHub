# TorneoHub Campus

> Evaluación N°4 — Backend · Ingeniería Informática · INACAP sede Puerto Montt

## El problema

La sede organiza seguido torneos de ajedrez, Magic, juegos de mesa, tenis de mesa y, próximamente, cubo Rubik. Varios corren el mismo día, comparten mesas y jugadores, y los resultados se centralizan a mano. Ningún sistema maneja juntos los torneos que se deciden **por resultado** (alguien gana la partida) y los que se deciden **por marcas** (tiempos, puntajes, distancias), y cada disciplina tiene sus propias reglas.

## La solución

**TorneoHub Campus** es un gestor de jornadas con varios torneos en paralelo, pensado para que la jornada **se dirija sola**:
- El organizador la dirige desde el **centro de control** del front web: cada torneo muestra su **siguiente paso en un botón** (abrir inscripciones, iniciar, cerrar ronda) y se ven en vivo las mesas libres y la cola de partidas.
- **La API arma los pareos y llama a las mesas sola:** al iniciar o cerrar una ronda se crean las partidas (eliminación por semillas; por puntos, sistema suizo sin revanchas) y, cuando una mesa se libera, se llama a la siguiente partida cuyos jugadores ya llegaron.
- En la **app móvil** (una APK de Android propia), cada persona entra con su RUT (jueces y porteros, además, con un **PIN**): el portero marca el ingreso con un toque, el juez trabaja desde una sola cola y carga resultados y marcas con un teclado grande, y el jugador ve su agenda y el teléfono le **vibra** cuando lo llaman.
- Un **tablero público** se actualiza solo en el hall: llamados, partidas en juego, próximas, resultados, rankings y campeones.

Todo pasa por una **API REST en Django + DRF**, y **solo el backend toca la base de datos**.

**Nada está fijo de una disciplina en particular.** Todo se configura desde cero:
- La **disciplina** dice cómo se decide: **por resultado** (se informa quién ganó, con empate si lo permite) o **por marcas** (cada uno registra intentos). En las de marcas define si gana la marca menor o la mayor, la unidad (texto libre), los decimales y cuánto suma una penalización (0 si no tiene).
- El **torneo** dice el formato y, si la disciplina es por marcas, cómo se calcula la marca de cada uno: cuántos intentos hace y cuántos de los mejores y de los peores se descartan antes de promediar. Lo que en cubo se llama Ao5 es "5 intentos, sin el mejor ni el peor"; Mo3 es "3 intentos sin descartes".
- **Cualquier formato sirve para cualquier disciplina:** eliminación directa (con *bye*) y por puntos arman partidas 1 vs 1; si la disciplina es por marcas, cada partida la decide la API comparando las marcas de los dos (por ejemplo, un duelo Mo3 cuando se inscribe poca gente). El formato **por marca** es un ranking por rondas en el que clasifican los mejores.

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
| App móvil | **APK de Android** hecha con **Expo** (React Native) y Expo Router, compilada en el propio PC (sin cuentas ni nube) | Ver abajo. |
| Colección | Bruno | Son archivos de texto dentro del repo, no pide cuenta y su CLI funciona en Windows y en Linux. |
| Diagramas | Mermaid en `docs/` | GitHub los dibuja sin instalar nada. |

**Por qué Expo:**
- Genera una **APK propia** de Android (nombre, ícono y paquete `cl.inacap.torneohub`) con un solo script que compila en el PC, sin Android Studio, sin cuentas y sin nube.
- Mientras se programa, se prueba al instante en el teléfono con **Expo Go**, sin compilar.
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
├── movil/                App Android (APK, con Expo): src/app/ (entrada por RUT + pantallas por rol), src/api.js,
│                         src/servidor.js, app.json, generar_apk.sh
├── coleccion/TorneoHub/  Colección de Bruno (193 peticiones)
├── docs/                 arquitectura.md · modelo-datos.md · defensa.md
└── README.md
```

## Documentación

- [`docs/arquitectura.md`](docs/arquitectura.md): diagrama de componentes (front web → API ← app móvil; API → MySQL; Bruno → API), capas del backend y flujo de la demo.
- [`docs/modelo-datos.md`](docs/modelo-datos.md): diagrama entidad-relación de los 9 modelos y por qué cada `on_delete`.
- [`docs/defensa.md`](docs/defensa.md): banco de preguntas de la rúbrica respondido con archivo y línea, guion de la demo de 5 minutos y checklist de entrega.

---

## Actualizar desde la versión anterior

Si ya tenían el proyecto instalado antes del rediseño, una sola vez (desde la raíz del repo, con el venv activo):

| PowerShell | bash |
|---|---|
| `python limpiar_obsoletos.py` | `python3 limpiar_obsoletos.py` |

Borra los archivos que dejaron de usarse (pantallas viejas de la app y peticiones renumeradas de Bruno). Después, en `backend/`: `python manage.py migrate` (aplica la migración `0003`: despacho automático, rondas y PIN) y `python manage.py cargar_demo`. La APK se genera con `bash movil/generar_apk.sh`.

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
6. Muestra la IP que hay que escribir en la APK (**Servidor → Cambiar**). Con `--expo`, levanta además Expo para desarrollar con Expo Go.

**Ctrl+C detiene todo.**

| Opción | Para qué |
|---|---|
| `--demo` | Recarga antes los datos de demostración (`cargar_demo`). Úsalo el día de la presentación. |
| `--expo` | Levanta además Expo (desarrollo de la app con Expo Go, sin compilar la APK). |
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
- **Bruno** (app de escritorio) y un **teléfono Android** para la APK. Para generarla, el script `movil/generar_apk.sh` instala solo lo que falta (JDK 17 y el SDK de Android, unos 3 GB la primera vez).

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

- `test` corre 77 pruebas automáticas (cálculo de marcas con distintas reglas, duelos decididos por marcas, configuración de disciplinas y torneos, RUT, roles y control de ingreso, reglas de partidas, 409, flujos completos, entrada con PIN y token, despacho automático, pareos por puntos, panel y trabajo del juez). Crea y borra la base `test_torneohub`.
- Abre <http://127.0.0.1:8000/api/>: es la raíz navegable de la API, con los 9 recursos. El tablero está en `/api/tablero/?evento=4`.
- **Entrada a la app:** los jugadores entran con su RUT; los jueces y porteros de la demo, con su RUT y el PIN **`1234`** (ver la tabla de RUT más abajo). El front web del organizador no pide login. El admin de Django (<http://127.0.0.1:8000/admin/>) es opcional: `python manage.py createsuperuser`.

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

3. **Genera la APK** (una sola vez; no hay que repetirlo cuando cambia la IP):

   ```
   cd movil
   bash generar_apk.sh
   ```

   Todo se compila **en el PC**: no pide cuentas ni usa la nube. La primera vez instala lo que Android exige para compilar cualquier APK (JDK 17 con `apt` y el SDK de Android en `~/Android/Sdk`) y tarda de 10 a 20 minutos; las siguientes, solo compila. Deja el archivo en **`movil/TorneoHub.apk`** y, si hay un teléfono conectado por USB con *Depuración USB*, lo instala directo. El script es para Linux (Mint, Ubuntu o Debian); en Windows se puede compilar abriendo la carpeta `movil/android` con Android Studio después de `npx expo prebuild -p android`.

4. **Instálala:** pasa `TorneoHub.apk` al teléfono (cable, Drive, Telegram) y ábrelo (Android pide permitir "instalar apps desconocidas" la primera vez). Aparece como **TorneoHub** con su propio ícono.

5. **Conéctala:** con el teléfono **en la misma Wi-Fi**, en la entrada de la app toca **Servidor: … · Cambiar**, escribe la IP del PC (`192.168.1.50`; el puerto 8000 y `/api` se agregan solos) y **Probar y guardar**. Queda guardada en el teléfono.

> Para programar sin compilar: `npx expo start` (o `python iniciar.py --expo`) y escanear el QR con **Expo Go**. La IP por defecto de ese modo está en `movil/src/config.js` y la escribe `iniciar.py`.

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
2. Corre `python iniciar.py --demo`: escribe la IP en `backend/.env` (`ALLOWED_HOSTS`) y en Bruno, deja la "Jornada Recreativa de Diciembre" con la fecha de ese día, y levanta Django y el front.
3. En la APK: **Servidor → Cambiar** → la IP que mostró el script → **Probar y guardar**. No hay que volver a compilar.
4. Para usar Bruno desde otro equipo, usa el entorno **Red** con la misma IP.

El guion de los 5 minutos está en [`docs/defensa.md`](docs/defensa.md).

**Si el teléfono no llega al PC:**
- **Windows:** permite Python en el firewall y deja la red como **Privada**.
- **Linux:** si el firewall está activo (`sudo ufw status`), abre los puertos con `sudo ufw allow 8000/tcp` (y `8081/tcp` solo si se desarrolla con Expo Go).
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
| 5 | Open de Speedcubing de Verano | planificado, **despacho automático apagado** (ahí crea sus torneos de prueba la colección de Bruno) |

**Disciplinas:** 1 Ajedrez (por resultado, admite empate) · 2 Magic: The Gathering · 3 Tenis de mesa · 4 Juegos de mesa · 5 Cubo 3x3 y 6 Cubo 2x2 (por marcas: gana la menor, en `s`, 2 decimales, penalización de 2.00)

**Espacios:**
- 1, 2 y 3: Mesa Hall 1, 2 y 3 (ajedrez, Magic, juegos de mesa).
- 4 y 5: Estación Cubo A y B (auditorio).
- 6: Mesa de Ping-Pong (gimnasio).

**Participantes (personas de la jornada):**
- 1 al 19: **jugadores**. Del 17 al 19 (Renata Gallardo, Maximiliano Ortiz y Amanda Cifuentes) están inscritos en Magic (torneo 5) y **todavía no registran su ingreso**: sirven para mostrar al portero.
- 20 al 22: **jueces** (Carolina Gallardo, Rodrigo Ramírez y Fernanda Ortega).
- 23 y 24: **porteros** (Pablo Navarro y Javiera Cárdenas).

**RUT de prueba para entrar a la app (uno por rol):**

| Rol | Persona | RUT | PIN |
|---|---|---|---|
| Jugador | Camila Rojas (1) | `15.104.729-7` | — |
| Jugador sin ingreso | Renata Gallardo (17) | `16.780.393-8` | — |
| Juez | Carolina Gallardo (20) | `17.094.580-8` | `1234` |
| Portero | Pablo Navarro (23) | `17.408.767-9` | `1234` |

Todos los jueces (20 a 22) y porteros (23 y 24) de la demo tienen el PIN `1234`. En una jornada real, cada uno tiene el suyo: se asigna en el front, en Personas.

**Torneos**

| id | Torneo | Evento | Formato | Estado |
|---|---|---|---|---|
| 1 | Copa Magic de Septiembre | 1 | eliminación | finalizado (campeón: Agustín Reyes) |
| 2 | Ajedrez Rápido 15+10 | 4 | por puntos, 3 rondas | en curso, ronda 2 |
| 3 | Tenis de Mesa Individual | 4 | eliminación | en curso, ronda 1 a medias (5 inscritos: la semilla 1 tiene bye) |
| 4 | Cubo 3x3 — Clasificatoria | 4 | por marca: 5 intentos sin el mejor ni el peor, clasifican 4 | en curso, ronda 1 con intentos cargados |
| **5** | **Magic: The Gathering — Draft** | 4 | eliminación | **inscripciones abiertas** (cupo libre; lo usa la colección) |
| 6 | Cubo 2x2 Open de Verano | 5 | por marca | borrador |
| 7 | Cubo 3x3 — Duelos | 4 | eliminación con duelos por marcas: 3 intentos sin descartes | en curso, ronda 1 (4 inscritos) |

**Partidas para la demo en vivo (evento 4)**

| id | Torneo | Partida | Estado | Espacio |
|---|---|---|---|---|
| **8** | Ajedrez, ronda 2 | Camila Rojas vs Antonella Silva | **en juego** → cargar su resultado desde la app | Mesa Hall 1 |
| 9 | Ajedrez, ronda 2 | Tomás Vargas vs Valentina Muñoz | llamada | Mesa Hall 2 |
| 10 | Ajedrez, ronda 2 | Matías Fuentes vs Benjamín Soto | llamada | Mesa Hall 3 |
| **11** | Ajedrez, ronda 2 | Isidora Pérez vs Joaquín Castro | **pendiente: espera mesa** (las 3 del hall están ocupadas) → cuando el juez cierre la partida 8, la API la llama sola a la Mesa Hall 1 | — |
| 14 | Tenis de mesa, ronda 1 | Josefa Torres vs Diego Carrasco | llamada | Mesa de Ping-Pong |
| **15** | Cubo — Duelos, ronda 1 | Agustín Reyes (12.36, completo) vs Isidora Pérez (2 de 3 intentos) | **en juego** → con el 3.er intento de Isidora la API decide el duelo | Estación Cubo A |
| 16 | Cubo — Duelos, ronda 1 | Emilia Bravo vs Benjamín Soto | llamada | Estación Cubo B |

**Cubo 3x3 — Clasificatoria (torneo 4), ronda 1:** Emilia Bravo 10.62 · Agustín Reyes 12.44 · Lucas Espinoza 15.83 · Joaquín Castro 18.39 · Matías Fuentes Nulo (tiene dos intentos nulos y solo se descarta un peor). Josefa Torres va en su 3.er intento (inscripción 23): sus intentos se cargan en vivo desde la app.

Valentina Muñoz (participante 3, RUT `15.314.187-8`) juega ajedrez y tenis de mesa. Josefa Torres (participante 13) juega tenis de mesa y cubo. Las dos sirven para mostrar la agenda multi-torneo y la regla de que una persona no puede estar en dos partidas a la vez.

---

## Qué hace cada cliente

### Front web (`frontend/`)

Centro de control del organizador y tablero público del hall. Habla **solo con la API** (HTTP + JSON): no tiene credenciales ni conexión a MySQL. El menú está ordenado por momento: **En vivo** (Jornada, Partidas), **Organizar** (Torneos, Personas) y **Configuración** (Eventos, Disciplinas, Mesas y espacios).

| Ruta | Qué hay |
|---|---|
| `/jornada` | **Centro de control** (la pantalla de inicio). Una sola petición, `GET /eventos/{id}/panel/`, cada 5 s: cuántos jugadores llegaron, partidas en juego y llamadas, mesas libres; cada torneo con su avance y su **siguiente paso en un botón** (abrir inscripciones → iniciar → cerrar ronda → campeón); las mesas libres u ocupadas; y la cola de partidas con el **motivo** de las que esperan ("falta el ingreso de…", "no hay mesa libre para…"). Botones "Llamar siguientes" y el interruptor del despacho automático. "+ Torneo" crea uno en el evento sin salir de la pantalla. |
| `/partidas` | Kanban por estado (pendiente, llamada, en juego, finalizada): asignar mesa, llamar, empezar y cargar el resultado, más "Llamar siguientes". |
| `/torneos` y `/torneos/:id` | Lista y detalle. En el detalle: **inscribir a varios de una vez** (lista con casillas y buscador), check-in por torneo, el cuadro, la tabla de puntos o el ranking según el formato, "Armar pareos faltantes" (por puntos) y la carga de marcas. |
| `/participantes` (Personas) | CRUD con búsqueda por nombre, alias o RUT y filtro por rol. Los jueces y porteros llevan un **PIN** (se escribe, nunca se muestra). **"Importar lista…"** crea a muchas personas pegando una lista (`Nombre; RUT; correo; rol; alias`), con el resultado de cada línea. |
| `/eventos`, `/disciplinas`, `/espacios` | CRUD. El evento tiene el interruptor "Llamar partidas automáticamente" y el botón **Dirigir**, que abre su centro de control. |
| `/tablero/:eventoId` | Pantalla del proyector (tema oscuro), cada 5 s: llamados, en juego, **próximas**, últimos resultados, rankings por marca y **campeones**. Para la demo: `/tablero/4`. |

- **Errores:** un 400 aparece al lado de cada campo. Un 409 (borrado bloqueado) muestra el mensaje de la API.
- **Si Django se apaga:** aparece un banner rojo y se vacían los datos en pantalla. Cuando la API vuelve, todo se recarga solo.
- **Otra URL de la API:** copia `frontend/.env.example` como `frontend/.env` y completa `VITE_API_URL`. Por defecto usa `http://127.0.0.1:8000/api`.

### App móvil (`movil/`)

Es la herramienta de quien está **de pie al lado de la mesa**, no el front achicado. Consume la **misma API**: lo que se carga en la app aparece en el front y en el tablero.

**Entrada:** la primera pantalla tiene un teclado grande para el RUT (con la tecla K). La app llama a `POST /participantes/acceso/`: un jugador entra directo; a un juez o portero la API le pide el **PIN** y la app muestra el teclado del PIN. Con el PIN correcto, la API entrega un **token** (firmado, vence en 12 horas) que la app manda en cada petición (`Authorization: Bearer …`). Con él la API sabe qué juez registra cada resultado (no se escribe el nombre) y un jugador no puede registrar nada (403). Cada rol tiene su carpeta en `src/app/`: `(jugador)/`, `(juez)/` y `(portero)/`. Arriba a la derecha está **Salir**; si el token vence, la app vuelve sola a la entrada.

| Rol | Pantallas | Qué hace |
|---|---|---|
| **Jugador** | `/agenda` | Su agenda de todos los torneos con el llamado a mesa resaltado (**el teléfono vibra** cuando lo llaman), sus rankings por marca y el campeón de los torneos que terminaron. Cada 10 s o deslizando hacia abajo. |
| **Juez** | `/arbitraje` → `/partida/<id>` y `/estacion/<id>` | **Una sola cola** (`GET /eventos/{id}/trabajo_juez/`, cada 5 s): partidas en juego, llamadas (botón "Empezar") y estaciones de marcas. Tocar una partida abre su pantalla: **dos botones gigantes** "Gana A" / "Gana B" (y "Empate" si el torneo lo admite) con puntaje opcional; si es un duelo por marcas, se cargan los intentos de A y B con un **teclado propio** que va alternando de lado, y la API decide sola. En una estación (torneo por marca) el juez carga los intentos del competidor que tiene enfrente y, al completar, la app **pasa sola al siguiente**; abajo se ve el ranking en vivo. Tocar un intento ya cargado permite borrarlo para corregirlo. |
| **Portero** | `/ingreso` | Contador (`34 / 52 ingresaron`) y la lista de jugadores inscritos ("Por ingresar" / "Ingresaron") con un buscador que filtra mientras se escribe (sin tildes ni mayúsculas; también por RUT). **Un toque** abre la tarjeta de la persona con sus torneos y el botón "Marcar ingreso" (esa es la confirmación); se hace el check-in de todos sus torneos y, si sus partidas pueden empezar, la API las llama. "**Deshacer**" quita un ingreso marcado por error. |

Los errores de la API se muestran en pantalla y, sin conexión, aparece una franja roja.

- **Por qué la app no puede usar `127.0.0.1`:** en el teléfono, `127.0.0.1` es el propio teléfono, no el PC donde corre Django.
- **Por qué la app no necesita CORS:** CORS es una regla de los navegadores; por eso el front en `localhost:5173` sí la necesita. La app nativa no es un navegador, así que Django no tiene que permitir su "origen".
- **Es una APK propia:** `app.json` define el nombre, el ícono, el paquete `cl.inacap.torneohub` y el permiso de vibración. Android bloquea por defecto el tráfico `http://` en las apps compiladas, y la API de la red local no tiene HTTPS: por eso `expo-build-properties` activa `usesCleartextTraffic`.
- **La IP no queda fija al compilar:** se cambia en la entrada (**Servidor**) y se guarda en el teléfono con AsyncStorage (`movil/src/servidor.js`). Es lo único que se guarda: la sesión no.

### Colección de Bruno (`coleccion/TorneoHub/`)

Prueba **todos** los endpoints: 193 peticiones, todas con aserciones.

| Carpeta | Qué prueba |
|---|---|
| `00_Casos_Clave` | Los casos de la rúbrica, en orden: 200, 201, RUT inválido (400), 404, inscripción y su duplicado (400), mismo jugador en A y B (400), PATCH, borrado protegido (409), ranking por marca, inscribir a un juez (400), la lista del portero, registrar el ingreso y el ingreso repetido (400), y la limpieza |
| `01_Eventos` … `09_Intentos` | CRUD completo de cada recurso (listar, detalle, crear, PUT, PATCH y eliminar), más algún caso negativo |
| `10_Negocio` | Tablero, `por_rut`, `agenda`, `tabla`, un torneo por puntos completo (`check_in` → `iniciar`, que arma el pareo solo → resultado → `finalizar`) y un duelo por marcas completo (intentos → la API decide → campeón) |
| `11_Jornada` | El flujo rediseñado: entrada con RUT y con RUT + PIN (y los dos errores), token falso (401), `panel`, `trabajo_juez` con token, `despachar`, `inscribir` a varios, `registrar_ingreso` y `anular_ingreso`, `generar_pareos` (400 en un torneo por marca) y la limpieza |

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
| "Probar y guardar" dice que no responde, o la app dice "Sin conexión con el sistema" | La IP escrita en **Servidor** no es la del PC, Django no está en `0.0.0.0:8000`, la IP no está en `ALLOWED_HOSTS`, o el firewall bloquea el puerto 8000. |
| `generar_apk.sh` falla en la descarga | Revisa la conexión a internet: solo la primera vez baja el SDK y las dependencias de Gradle. Vuelve a correrlo: retoma lo que falta. |
| Android no deja instalar el `.apk` | Permite "instalar apps desconocidas" para la app desde la que lo abres (Chrome, Archivos o Drive). Si ya había una versión firmada con otra llave, desinstálala primero. |
| El teléfono abre `exp://…` en el navegador (modo desarrollo) | Ábrelo desde Expo Go (*Scan QR code*), no desde el navegador. |

---

## Fuera de alcance

Por decisión del enunciado: equipos y deportes de equipo, pagos, WebSockets (se usa *polling*), notificaciones push y despliegue en la nube. Ya implementados de los opcionales: entrada de jueces y porteros con RUT + PIN y token, y pareo suizo automático. Pendiente: que **todas** las escrituras del front también pidan login (hoy el front es el PC de la organización y no usa token).
