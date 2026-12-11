# TorneoHub Campus

Evaluación N°4 de Backend · Ingeniería Informática · INACAP sede Puerto Montt.

## El problema

La sede organiza seguido torneos de ajedrez, Magic, juegos de mesa, tenis de mesa y cubo Rubik. Varios se juegan el mismo día, comparten mesas y jugadores, y los resultados se juntan a mano. Ningún sistema maneja a la vez los torneos que se deciden **por resultado** (gana uno, pierde el otro o empatan) y los que se deciden **por marcas** (tiempos, puntajes o distancias). Además, cada disciplina tiene sus propias reglas.

## La solución

TorneoHub Campus gestiona **jornadas con varios torneos en paralelo**:

- **Panel del organizador** (navegador del PC): arma eventos, disciplinas, mesas, torneos e inscripciones, y registra a cada persona con su **rol** (jugador, juez o portero).
- **App móvil** (navegador del teléfono, instalable): cada persona entra con su RUT y solo ve las pantallas de su rol.
  - El **portero** registra la llegada de los jugadores.
  - El **juez** carga resultados e intentos.
  - El **jugador** ve su agenda y su llamado a mesa.
- **Tablero del hall** (proyector): se actualiza solo cada 5 segundos.
- **Pantallas de TV** (una por mesa, por juego o en la entrada): cada TV abre `http://<IP>:8000/tv/` una sola vez y se registra con un nombre ("Pantalla 01"). Desde el panel → **Gestión → Pantallas** el organizador decide qué muestra cada una: una mesa, un juego (torneo) o el tablero general. La TV cambia sola, sin tocarla.
- **API REST** (Django REST Framework): el núcleo. El panel, la app y Bruno hablan **solo** con ella.

Hay dos formas de decidir, y ninguna disciplina viene escrita en el código:

- **Por resultado:** dos jugadores; gana uno o empatan.
- **Por marcas:** cada competidor hace intentos.
  - La **disciplina** define cómo se mide: si gana la marca menor o la mayor, la unidad, los decimales y la penalización.
  - El **torneo** define cómo se calcula: cuántos intentos hay y cuántos mejores y peores se descartan antes de promediar. "Ao5" equivale a 5 intentos sin el mejor ni el peor; "Mo3", a 3 intentos sin descartes.

Los formatos de eliminación y por puntos sirven para cualquier disciplina. Si la disciplina es por marcas, la API decide cada duelo comparando las marcas. El formato por marca es un ranking por rondas.

## Arquitectura: todo en Django

```
Navegador del PC (panel + tablero) ─┐
Teléfono (app web por rol)  ────────┼──HTTP + JSON──▶  API REST (DRF)  ──ORM──▶  MySQL / MariaDB
Bruno (colección de pruebas) ───────┘
```

Un solo proyecto de Django con tres apps:

| App | Qué es |
|---|---|
| `torneos/` | **La API**: 10 modelos, serializers con las reglas de negocio, ViewSets, acciones, tablero y pruebas. Es la **única** parte que toca la base de datos. |
| `web/` | Panel del organizador y tablero del hall. Las vistas solo entregan HTML, CSS y JS; los datos se piden a `/api/` con `fetch`. |
| `movil/` | App móvil web instalable (PWA) con pantallas por rol. También usa solo `/api/`. |

**Por qué así:**

- La app móvil es una página web que el teléfono abre en el navegador y puede agregar a la pantalla de inicio. No hay que compilar nada, no se necesita Android Studio ni Expo, y funciona igual en Windows y en Linux. Así lo sugiere la rúbrica.
- El panel y la app se sirven desde el mismo Django que la API (mismo origen), así que no hay problemas de CORS.
- El panel y la app **no** consultan la base de datos: llaman a la API con `fetch`, igual que lo haría cualquier cliente externo.
- Si Django se apaga, cada pantalla muestra **"No hay conexión con la API"** y vacía los datos (ver `web/static/comun/api.js`).

## Tecnologías

Python 3.12+, Django 5.2 LTS, Django REST Framework, django-cors-headers, python-dotenv y **PyMySQL**. PyMySQL es Python puro: se instala con `pip` en Windows y en Arch sin compilar nada. Si alguien tiene `mysqlclient` instalado, se usa ese automáticamente (ver `config/__init__.py`). El front usa HTML, CSS y JavaScript sin librerías. Las pruebas de la API se hacen con Bruno.

## Instalación automática (recomendada)

En la carpeta `instaladores/` hay un instalador que hace **todo** solo y te pregunta lo necesario:

| Sistema | Archivo | Cómo se usa |
|---|---|---|
| Windows | `instaladores/instalar.bat` | Doble clic |
| Linux (Arch, Debian/Ubuntu, Fedora) | `instaladores/instalar.sh` | `bash instaladores/instalar.sh` |

Qué hace, en orden:

1. **Proyecto:** si el instalador está dentro del repo, usa ese. Si está suelto (por ejemplo, en un pendrive), clona o descarga el repo de GitHub a la carpeta que le digas.
2. **Python:** busca Python 3.10 o superior. Si no hay, lo instala solo para tu usuario (sin administrador).
3. **Entorno:** crea el entorno virtual `entorno` e instala `requirements.txt`.
4. **Base de datos:** te pregunta si usar MySQL/MariaDB o SQLite.
   - **Windows:** usa el MySQL que haya (XAMPP o MySQL instalado). Si no hay ninguno, descarga una **MariaDB portable** que corre desde `.mariadb/` sin instalar nada.
   - **Linux:** usa o instala MariaDB con el gestor de paquetes.
   - Crea la base y el usuario con la clave que escribas.
   - Si algo falla, ofrece seguir con **SQLite**.
5. **IP:** la detecta y te pregunta si es la correcta.
6. **`.env`:** lo escribe solo (clave secreta, base de datos e IP). Si ya había uno, lo respalda como `.env.respaldo`.
7. **Django:** corre `migrate` y `cargar_demo`, y crea el superusuario.
8. **Servidor:** abre el puerto 8000 en el firewall (si hay permisos), muestra las direcciones para el panel, las TV y la app, y enciende el servidor.

Si lo vuelves a correr en un PC donde ya está instalado, ofrece **solo encender**: base de datos + servidor, actualizando la IP.

> **Sin internet en el laboratorio:** deja junto al instalador (en el pendrive) el zip del repo (`TorneHub-main.zip`), el instalador de Python (`python-3.12.x-amd64.exe`) y el zip de MariaDB (`mariadb-11.4.x-winx64.zip`). El instalador los usa en vez de descargarlos.

### MySQL o SQLite, sin tocar el código

El proyecto funciona con las dos bases. Lo decide la línea `DB_ENGINE` del `.env`: `mysql` o `sqlite`. También se puede elegir solo para un comando, sin editar el `.env`:

```powershell
$env:DB_ENGINE="sqlite"; python manage.py migrate     # PowerShell
```

```bash
DB_ENGINE=sqlite python manage.py migrate              # bash
```

## Instalación paso a paso

Orden: **BD → entorno de Python → `.env` → migrate → datos de demo → runserver → teléfono → Bruno**.

### 1. Base de datos (MySQL 8 en Windows o MariaDB en Arch)

En Arch, si MariaDB no está instalado:

```bash
sudo pacman -S --needed mariadb
sudo mariadb-install-db --user=mysql --basedir=/usr --datadir=/var/lib/mysql
sudo systemctl enable --now mariadb
```

Después entra a la consola (`mysql -u root -p` en Windows, `sudo mariadb` en Arch) y crea la base y el usuario:

```sql
CREATE DATABASE torneohub CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci;
CREATE USER 'torneohub'@'localhost' IDENTIFIED BY 'cambia-esta-clave';
GRANT ALL PRIVILEGES ON torneohub.* TO 'torneohub'@'localhost';
-- Para que "python manage.py test" pueda crear la base de pruebas:
GRANT ALL PRIVILEGES ON test_torneohub.* TO 'torneohub'@'localhost';
FLUSH PRIVILEGES;
```

### 2. Entorno de Python

PowerShell (Windows):

```powershell
py -3 -m venv venv
.\venv\Scripts\Activate.ps1
pip install -r requirements.txt
Copy-Item .env.example .env
```

bash (Arch Linux):

```bash
python -m venv venv
source venv/bin/activate
pip install -r requirements.txt
cp .env.example .env
```

Edita `.env`: pon una `SECRET_KEY` cualquiera y larga, y en `DB_PASSWORD` la clave del paso 1.

> ¿Sin servidor de BD a mano? Con `DB_ENGINE=sqlite` en el `.env` el proyecto funciona con un archivo `db.sqlite3`. Sirve solo para probar rápido; la entrega usa MySQL/MariaDB.

### 3. Tablas y datos de demostración

Los comandos son iguales en PowerShell y en bash:

```
python manage.py migrate
python manage.py cargar_demo
python manage.py createsuperuser        (opcional, para /admin/)
python manage.py runserver 0.0.0.0:8000
```

`cargar_demo` carga `fixtures/datos.json`. Es idempotente, y con `--reset` borra antes todos los datos de TorneoHub. También sirve `python manage.py loaddata fixtures/datos.json`.

Si cambian los datos y quieren guardarlos como nuevo fixture:

```
python -X utf8 manage.py dumpdata torneos --indent 2 -o fixtures/datos.json
```

El `-X utf8` va **antes** de `manage.py`, y se usa `-o` en vez de `>`: en PowerShell, `>` guarda el archivo en UTF-16 y después `loaddata` falla.

> Si ya tenían la base creada con la versión anterior, basta con `python manage.py migrate` (crea la tabla de pantallas) y `python manage.py cargar_demo` (carga las pantallas de ejemplo).

Con el servidor encendido:

| Dirección | Qué es |
|---|---|
| http://127.0.0.1:8000/ | Panel del organizador |
| http://127.0.0.1:8000/tablero/4/ | Tablero del hall (evento 4, el que está en curso) |
| http://127.0.0.1:8000/tv/ | Se abre en cada TV: la primera vez pide un nombre y se registra |
| http://127.0.0.1:8000/pantallas/ | Gestión de pantallas: qué muestra cada TV, su orden y si está encendida |
| http://127.0.0.1:8000/app/ | App móvil |
| http://127.0.0.1:8000/api/ | API navegable de DRF |
| http://127.0.0.1:8000/admin/ | Admin de Django |

> Deja `DEBUG=True` para la demo: con `DEBUG=False`, `runserver` no sirve los archivos CSS y JS.

### 4. Usar la app desde el teléfono (misma Wi-Fi)

1. Busca la IP del PC: `ipconfig` en PowerShell o `ip -4 addr` en bash. Por ejemplo, `192.168.1.100`.
2. Agrégala en `.env`: `ALLOWED_HOSTS=127.0.0.1,localhost,192.168.1.100`.
3. Levanta el servidor escuchando en toda la red: `python manage.py runserver 0.0.0.0:8000`.
4. Firewall:
   - **Windows:** permite "Python" cuando lo pregunte y deja la red como **Privada**.
   - **Linux:** solo si tienes `ufw` o `firewalld` activo, abre el puerto 8000 (`sudo ufw allow 8000/tcp`, o `sudo firewall-cmd --add-port=8000/tcp`).
5. En el teléfono, abre `http://192.168.1.100:8000/app/` y entra con un RUT de la tabla de abajo.
6. Para "instalarla", usa el menú del navegador → **Agregar a la pantalla de inicio**.

**Día de la presentación:** con la red del docente solo cambia la IP en `ALLOWED_HOSTS` y en el entorno `Red` de Bruno. La app no guarda ninguna IP: usa la misma dirección desde la que se abrió.

> El teléfono no puede usar `127.0.0.1`, porque esa dirección es el propio teléfono. Hay que usar la IP del PC.

### 4b. Pantallas de TV

1. En cada TV (o en el navegador de un Chromecast o stick) abre `http://192.168.1.100:8000/tv/` y déjalo como página de inicio o favorito.
2. La primera vez pide un nombre: escribe `Pantalla 01`. Queda en "Esperando asignación".
3. En el PC, **Gestión → Pantallas**: aparece `Pantalla 01` con su estado (● Encendida / ○ Apagada). Toca **Asignar** y elige qué muestra: una mesa, un juego o el tablero general.
4. En unos 5 segundos la TV cambia sola. Cuando termina una partida o cambia la mesa, se reasigna desde el PC.

Si el navegador de la TV borra sus datos, basta escribir otra vez el mismo nombre: se reconecta a la misma pantalla, no crea otra.

### 5. Pruebas automáticas

```
python manage.py test
```

Cubren el cálculo de marcas y el RUT, las validaciones (400, 404 y 409), las acciones (eliminación completa, ranking por marca y duelo decidido por marcas) y los roles con el control de ingreso.

### 6. Colección de Bruno

- **En la app de escritorio:** abre la carpeta `coleccion/TorneoHub`, elige el entorno `Local` (o `Red` con la IP del PC) y córrela completa con el **Runner**.
- **Por consola**, igual en PowerShell y en bash:

  ```
  npm install -g @usebruno/cli
  cd coleccion/TorneoHub
  bru run --env Local
  ```

  Si tu versión de la CLI no recorre las carpetas, agrega `-r`.

La colección es **repetible**: crea sus propios datos, los encadena con `bru.setVar(...)` y los borra al final. Nunca modifica registros del fixture. Puedes correrla dos veces seguidas y pasa entera.

| Carpeta | Contenido |
|---|---|
| `00_Casos_Clave` | Los 16 casos con aserciones, 7 de ellos negativos |
| `01_Eventos` … `09_Intentos` | CRUD completo de cada modelo: listar, detalle, crear, PUT, PATCH y eliminar |
| `11_Pantallas` | Registro de una TV, reconexión por nombre, asignación a mesa, juego y tablero, y negativos |
| `10_Negocio` | Tablas, portero, entrada por RUT, agenda, tablero, un duelo por marcas completo y un torneo por puntos de punta a punta |

## Datos de demostración (ids estables)

**Eventos:** 1, 2 y 3 finalizados · **4 "Jornada Recreativa de Diciembre" (en curso)** · 5 planificado.

| Torneo | Disciplina y formato | Estado |
|---|---|---|
| 1 Ajedrez Rápido Diciembre | Ajedrez · por puntos | En curso, ronda 2. Una partida en juego (Mesa 1), una llamada (Mesa 2) y una pendiente |
| 2 Tenis de Mesa Diciembre | Tenis de mesa · eliminación | Ronda 1 a medias: pase libre, una partida terminada y una en juego |
| 3 Cubo 3x3 Duelos (Mo3) | Cubo 3x3 · eliminación por marcas | Un duelo decidido por marcas y otro en juego a medias |
| 4 Cubo 3x3 Ranking (Ao5) | Cubo 3x3 · por marca | Ronda 1 con intentos cargados (dos competidores incompletos) |
| 5 Magic Draft Diciembre | Magic · por puntos | Inscripciones abiertas: inscritos 17, 18 y 19 sin ingreso (inscripciones 31 a 33) |
| 6 Ajedrez Aniversario | Ajedrez · eliminación | Finalizado (evento 3) |
| 7 Juegos de Mesa Verano | Juegos de mesa · por puntos | Inscripciones abiertas (evento 5) |

**Disciplinas:**

| Id | Nombre |
|---|---|
| 1 | Ajedrez |
| 2 | Magic: The Gathering |
| 3 | Tenis de mesa |
| 4 | Juegos de mesa |
| 5 | Cubo 3x3 (por marcas, en s, 2 decimales, +2.00 de penalización) |
| 6 | Cubo 2x2 (por marcas, en s, 2 decimales, +2.00 de penalización) |

**Espacios:**

| Id | Nombre | Nota |
|---|---|---|
| 1 a 4 | Mesas del hall | La Mesa 4 queda libre para Bruno |
| 5 y 6 | Estaciones de cubo | La estación 6 queda libre para Bruno |
| 7 | Mesa de ping-pong | |

**Pantallas:**

| Id | Nombre | Muestra |
|---|---|---|
| 1 | Pantalla 00 | Tablero general del evento 4 (entrada) |
| 2 | Pantalla 01 | Mesa 1 Hall |
| 3 | Pantalla 02 | Mesa de ping-pong |
| 4 | Pantalla 03 | Torneo 1 (ajedrez) |
| 5 | Pantalla 04 | Torneo 4 (ranking de cubo) |
| 6 | Pantalla 05 | Sin asignar |

Para usar una de estas en una TV, abre `/tv/` y escribe el mismo nombre: se conecta a esa pantalla.

**RUT de prueba para entrar a la app** (son ficticios):

| Rol | Persona | RUT |
|---|---|---|
| Jugador | 1 · Camila Rojas Soto (jugando en Mesa 1) | `21.104.729-1` |
| Jugador | 4 · Benjamín Silva Torres (llamado a Mesa 2) | `21.418.916-K` |
| Jugador | 11 · Martina Cárcamo Oyarzún (ranking de cubo) | `22.152.019-K` |
| Jugador | 17 · José Ignacio Pérez Low (todavía sin ingreso) | `22.780.393-2` |
| Juez | 20 · Patricia Henríquez Soto | `23.094.580-2` |
| Portero | 23 · Hernán Gómez Cárdenas | `23.408.767-3` |

Participantes: del 1 al 19 son jugadores, del 20 al 22 jueces y 23 y 24 porteros.

## API (prefijo `/api/`)

CRUD completo en `eventos/`, `disciplinas/`, `torneos/`, `participantes/`, `inscripciones/`, `espacios/`, `partidas/`, `resultados/`, `intentos/` y `pantallas/`.

**Filtros:**

| Ruta | Filtros |
|---|---|
| `eventos/` | `?estado=` |
| `disciplinas/` | `?tipo=` `?activa=` |
| `torneos/` | `?evento=&estado=&disciplina=` |
| `participantes/` | `?search=&rol=&activo=` |
| `inscripciones/` | `?torneo=&participante=&estado=` |
| `espacios/` | `?activo=&disciplina=` |
| `partidas/` | `?torneo=&evento=&ronda=&estado=&espacio=` |
| `resultados/` | `?torneo=` |
| `intentos/` | `?torneo=&ronda=&inscripcion=&partida=` |
| `pantallas/` | `?activa=` |

**Acciones:**

| Método y ruta | Qué hace |
|---|---|
| `POST torneos/{id}/iniciar/` | Pasa el torneo a en curso. En eliminación arma el cuadro: la semilla 1 contra la última, y el pase libre es para la semilla 1 |
| `POST torneos/{id}/siguiente_ronda/` | Cierra la ronda y arma la siguiente, o termina el torneo |
| `POST torneos/{id}/finalizar/` | Cierra un torneo por puntos |
| `GET torneos/{id}/tabla/` | Tabla de puntos, cuadro de eliminación o ranking (`?ronda=`), con `marca` y `campeon` |
| `POST inscripciones/{id}/check_in/` | Check-in en un torneo, respetando el cupo |
| `GET eventos/{id}/asistencia/` | Lista del portero |
| `POST eventos/{id}/registrar_ingreso/` | `{"participante": id}`: check-in en todos sus torneos del evento |
| `GET participantes/por_rut/?rut=` | Entrada de la app; trae el `rol` |
| `GET participantes/{id}/agenda/` | Partidas e inscripciones de una persona en todos los torneos |
| `POST pantallas/registrar/` | `{"nombre": "Pantalla 01"}`: la TV se registra (201) o se reconecta si el nombre ya existe (200) |
| `POST pantallas/ordenar/` | `{"orden": [3, 1, 2]}`: guarda el orden de las pantallas |
| `GET pantallas/{id}/vista/` | Lo que muestra una TV según lo asignado: mesa, juego, tablero general o "sin asignar". Marca la TV como encendida |
| `GET tablero/?evento=` | Todo lo del hall en una sola respuesta (es una APIView conectada con `path()`) |

**Errores:** un dato inválido responde 400 con el formato de DRF (`{"campo": ["mensaje"]}`). Un registro que no existe responde 404. Un borrado bloqueado por una relación responde 409 (`{"detail": "..."}`). Nunca responde 500.

## Estructura

```
torneohub/
├── config/            settings (lee .env), urls, driver PyMySQL
├── torneos/           LA API: models, serializers, views, urls, servicios, marcas, rut,
│                      excepciones, admin, tests/, management/commands/cargar_demo.py
├── web/               panel del organizador, tablero y pantallas de TV (plantillas + static)
├── movil/             app móvil web instalable (plantilla, manifest, static)
├── fixtures/          datos.json
├── coleccion/         TorneoHub/ (Bruno)
├── docs/              arquitectura.md, modelo-datos.md, defensa.md
├── instaladores/      instalar.bat (Windows) e instalar.sh (Linux): instalan y encienden todo
├── requirements.txt
├── .env.example
└── manage.py
```
