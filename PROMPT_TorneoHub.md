# PROMPT MAESTRO — TorneoHub Campus (Evaluación N°4 Backend, INACAP Puerto Montt)

> Pega este documento completo al inicio de la sesión de Claude Code (o guárdalo como `CLAUDE.md` en la raíz del repo).
> Trabaja **por fases**. Al terminar cada fase: detente, muéstrame qué archivos creaste, dame una lista corta de pruebas manuales para verificarla y espera a que yo diga "continuemos". Yo hago el commit entre fases.

---

## 0. Contexto

Somos un grupo de Ingeniería Informática de INACAP sede Puerto Montt. Esto es la Evaluación N°4 (100 pts, exigencia 60 %): un proyecto integrado con **API REST en Django + DRF**, **front web**, **app móvil** y **colección de Bruno**, sobre una temática que resuelva un problema real de la comunidad.

**Problema:** la sede organiza seguido torneos de ajedrez, Magic, juegos de mesa, tenis de mesa y, próximamente, cubo Rubik. Varios corren el mismo día, comparten mesas y jugadores, y los resultados se centralizan a mano. Ningún sistema maneja juntos los torneos de enfrentamiento (1 vs 1) y los de **marca por tiempo** (speedcubing).

**Solución — TorneoHub Campus:** un gestor de jornadas con varios torneos en paralelo. El organizador lo arma desde el front web, los jueces cargan resultados y tiempos desde el teléfono, los jugadores ven su agenda y su llamado a mesa, y un tablero público se actualiza solo en el hall.

**Dos tipos de competencia (esto es lo central del diseño):**
- **Enfrentamiento:** dos jugadores, un ganador o un empate. Ajedrez, Magic, tenis de mesa, juegos de mesa, FIFA 1v1.
- **Marca:** cada competidor hace N intentos cronometrados y se ordena por promedio. Speedcubing con formato WCA: Ao5 (promedio de 5) o Mo3 (media de 3).

**Fuera de alcance (no lo implementes):** equipos, deportes de equipo, pagos, WebSockets, notificaciones push, despliegue en la nube y pareo suizo automático (queda como extra opcional).

---

## 1. Reglas no negociables (vienen de la rúbrica)

1. **Solo el backend toca la base de datos.** El front y la app hablan únicamente con la API por HTTP + JSON. Ni el front ni la app pueden tener credenciales, cadenas de conexión ni drivers de MySQL.
2. Mínimo 7 modelos propios con 5 o más campos cada uno (sin contar `id`), todos relacionados entre sí y sin campos de relleno. Este proyecto tiene **9 modelos**.
3. **CRUD completo** (list, retrieve, create, update, partial_update, destroy) para los 9 modelos, con raíz navegable en `/api/`.
4. Un dato inválido responde **400 con un mensaje, nunca 500**. Esto incluye un borrado bloqueado por una relación (ver la sección 5.4).
5. El front tiene que mostrar un **mensaje de error, no datos**, cuando Django está apagado.
6. La app consume la **misma API**. Lo que se crea en la app aparece en el front.
7. La colección de Bruno cubre todos los endpoints y tiene **mínimo 4 casos con aserciones** (aquí vamos a hacer unos 10). Tiene que pasar entera en el Runner **cada vez que se corre**, no solo la primera.
8. La estructura del repositorio, el README, `.env.example`, `fixtures/datos.json` y `.gitignore` siguen la sección 9.

---

## 2. Multiplataforma (obligatorio)

El equipo usa **Windows (torre) y Arch Linux (notebook)**. No puede haber nada exclusivo de Windows.

- Nada de `.bat` ni `.ps1` como único camino. Cualquier tarea automatizable va como **comando de gestión de Django** (`python manage.py ...`) o como script de npm.
- Siempre que un comando cambie según el sistema, el README lo da en **dos versiones: PowerShell y bash**. Por ejemplo, activar el venv (`.\venv\Scripts\Activate.ps1` / `source venv/bin/activate`) o ver la IP (`ipconfig` / `ip -4 addr`).
- Rutas con `pathlib` (`BASE_DIR / "fixtures"`), nunca con `\` escrito a mano.
- **Driver de MySQL: `mysqlclient`**, que es el oficial de Django.
  - Windows: se instala con wheel y no necesita nada más.
  - Arch: `sudo pacman -S --needed base-devel pkgconf mariadb-libs` y después `pip install mysqlclient`.
  - **No usar PyMySQL**: Django no lo soporta oficialmente y obliga a falsear su versión.
- **Base de datos:** MySQL 8 en Windows; en Arch, **MariaDB** (el "mysql" de los repos oficiales de Arch). Django usa el mismo `ENGINE` para las dos. Usa solo funciones del ORM compatibles con ambas.
- **Zona horaria:** `USE_TZ=True` y `TIME_ZONE="America/Santiago"`. **No uses los lookups `__date`, `__year`, `__month` ni `Trunc*`** sobre DateTimeField: en MySQL necesitan las tablas de zonas horarias cargadas, y en Windows no vienen. Filtra por rangos (`__gte` / `__lt`).
- Charset `utf8mb4` en la conexión (`OPTIONS: {"charset": "utf8mb4"}`).
- Fixtures con `python -X utf8 manage.py dumpdata torneos --indent 2 -o fixtures/datos.json`. El `-X` va **antes** de `manage.py`, y se usa `-o` en vez de `>` porque en PowerShell la redirección `>` guarda en UTF-16 y `loaddata` falla.
- `.gitattributes` con `* text=auto eol=lf` para que los archivos `.bru`, `.py` y `.js` no se ensucien con CRLF/LF entre equipos.
- Configuración por `.env` con `python-dotenv`: `SECRET_KEY`, `DEBUG`, `DB_NAME`, `DB_USER`, `DB_PASSWORD`, `DB_HOST`, `DB_PORT`, `ALLOWED_HOSTS`, `CORS_ALLOWED_ORIGINS` (estos dos últimos, listas separadas por comas).

---

## 3. Stack definitivo

| Pieza | Tecnología | Por qué |
|---|---|---|
| API | Python 3.12+ · **Django 5.2 LTS** (última 5.2.x; ≥5.2.8 si se usa Python 3.14) · Django REST Framework · django-cors-headers · python-dotenv · mysqlclient | Es lo visto en clase. La versión LTS tiene soporte hasta 2028. |
| BD | MySQL 8 / MariaDB 10.6+ | Lo pide la rúbrica. |
| Front web | **React + Vite** (JavaScript, sin TypeScript), React Router, `fetch` nativo, CSS propio | Mismo modelo mental que la app (componentes, `useState`, `useEffect`). Vite corre en `localhost:5173`. |
| App móvil | **React Native con Expo** (plantilla por defecto de `create-expo-app`, con Expo Router y pestañas), `fetch` nativo | Lo recomienda la rúbrica: no necesita Android Studio, se prueba con Expo Go escaneando un QR y funciona igual en Windows y en Linux. La versión del SDK tiene que coincidir con la Expo Go instalada en los teléfonos. |
| Colección | **Bruno** | Son archivos de texto dentro del repo, no pide cuenta y su CLI funciona en ambos sistemas. |
| Diagramas | Mermaid dentro de `.md` en `docs/` | GitHub los dibuja sin instalar nada. |

**Dependencias mínimas.** No agregues django-filter, drf-spectacular, axios, Redux ni librerías de UI. Los filtros se hacen con `get_queryset()` y `request.query_params`, como en el apunte de clase. Cada integrante tiene que poder explicar cada librería.

---

## 4. Modelo de datos (app `torneos`, 9 modelos)

Usa `choices` para los estados, `related_name` en todas las FK, `__str__` legible y `class Meta: ordering`. Los nombres van en español.

### 4.1 `Evento` — la jornada que agrupa los torneos paralelos
`nombre`, `sede` (default "INACAP Puerto Montt"), `fecha_inicio` (DateTime), `fecha_fin` (DateTime), `descripcion` (blank), `estado` (planificado / en_curso / finalizado)

### 4.2 `Disciplina` — catálogo de reglas
`nombre` (unique), `tipo_competencia` (enfrentamiento / marca), `permite_empate` (bool), `formato_marca` (ao5 / mo3, null; solo para marca), `reglas` (Text, blank), `activa` (bool)

### 4.3 `Torneo`
`evento` FK→Evento **PROTECT**, `disciplina` FK→Disciplina **PROTECT**, `nombre`, `formato` (eliminacion_directa / por_puntos / por_marca), `cupo_maximo` (PositiveInt), `estado` (borrador / inscripciones_abiertas / en_curso / finalizado), `ronda_actual` (PositiveInt, default 0, **solo lectura en la API**), `clasifican_por_ronda` (PositiveInt, null; solo para por_marca)

### 4.4 `Participante`
`nombre_completo`, `rut` (unique; se guarda normalizado como `12345678-K`), `correo` (EmailField, unique), `carrera` (blank), `alias` (blank), `telefono` (blank), `activo` (bool)

### 4.5 `Inscripcion`
`torneo` FK **CASCADE**, `participante` FK **PROTECT**, `estado` (pendiente / confirmada / cancelada), `check_in` (bool), `semilla` (PositiveInt, null), `ronda_alcanzada` (PositiveInt, default 1), `fecha_inscripcion` (auto_now_add).
Restricción única: (`torneo`, `participante`).

### 4.6 `Espacio` — mesa, estación de cubo, consola, tablero
`nombre` (unique), `ubicacion`, `tipo` (mesa / estacion_cubo / consola / tablero / otro), `activo` (bool), `observaciones` (blank), `disciplinas` **M2M**↔Disciplina (las disciplinas que se pueden jugar ahí)

### 4.7 `Partida` — solo para torneos de enfrentamiento
`torneo` FK **CASCADE**, `ronda` (PositiveInt), `espacio` FK→Espacio **SET_NULL** (null), `jugador_a` FK→**Inscripcion** **RESTRICT**, `jugador_b` FK→Inscripcion **RESTRICT** (null = pase libre o *bye*), `hora_programada` (null), `estado` (pendiente / llamada / en_juego / finalizada), `hora_inicio` (null, la pone la API), `hora_fin` (null, la pone la API)

> Los jugadores apuntan a `Inscripcion`, no a `Participante`. Así cualquier jugador de una partida está, por diseño, inscrito en ese torneo.

### 4.8 `ResultadoPartida`
`partida` **OneToOne** **CASCADE**, `puntaje_a` (PositiveInt, null), `puntaje_b` (PositiveInt, null), `ganador` FK→Inscripcion **RESTRICT** (null = empate), `registrado_por` (nombre del juez), `registrado_en` (auto_now_add), `observaciones` (blank)

### 4.9 `Intento` — un solve cronometrado (solo para torneos por marca)
`inscripcion` FK **CASCADE**, `ronda` (PositiveInt), `numero` (1..N), `tiempo_cs` (PositiveInt, centésimas de segundo; null si es DNF), `penalizacion` (ninguna / mas_dos / dnf), `registrado_por`, `registrado_en` (auto_now_add).
Restricción única: (`inscripcion`, `ronda`, `numero`).

### 4.10 Por qué cada `on_delete` (tiene que quedar escrito en `docs/modelo-datos.md`)
- **PROTECT** en Torneo→Evento, Torneo→Disciplina e Inscripcion→Participante: no se puede borrar un catálogo ni una persona que tiene historial. Para sacar a alguien de circulación se marca `activo=False`.
- **CASCADE** en Inscripcion→Torneo, Partida→Torneo, Resultado→Partida e Intento→Inscripcion: no tienen sentido sin su padre.
- **RESTRICT** en Partida→Inscripcion y Resultado→ganador: no deja borrar una inscripción suelta que ya jugó partidas, pero **sí** permite borrar el torneo completo, porque sus partidas caen en la misma cascada. Esa es justamente la diferencia con PROTECT.
- **SET_NULL** en Partida→Espacio: si se retira una mesa, la partida queda sin mesa asignada y se le asigna otra.

---

## 5. API REST

### 5.1 Estructura (lo visto en clase, en orden)
- `torneos/serializers.py`: un `ModelSerializer` por modelo, con **`fields = [...]` explícitos (nunca `"__all__"`)**, `read_only_fields` para todo lo que calcula la API, `source=` para los nombres legibles (`torneo_nombre`, `disciplina_nombre`, `jugador_a_nombre`…) y `SerializerMethodField` para los campos calculados (`tiempo_texto`, `promedio`).
- Escritura con ids y lectura con nombres planos (`*_nombre`), igual que La Picá: no uses serializers anidados para escribir.
- `torneos/views.py`: un **`ModelViewSet` por modelo** con docstring, porque la API navegable lo muestra. Los filtros van en `get_queryset()`. Las operaciones de negocio van con `@action`. Además hay **una `APIView`** (`TableroView`) conectada a mano con `path()`, para mostrar en la defensa que router y `path()` conviven.
- `torneos/urls.py`: `DefaultRouter` con los 9 recursos y `path("tablero/", ...)`. En `config/urls.py`: `api/`, `api-auth/` y `admin/`.
- En el código usa las constantes `status.HTTP_201_CREATED` y compañía, no números sueltos.
- Configuración: `LANGUAGE_CODE="es-cl"`, sin paginación (las listas son arreglos), permisos `AllowAny` en el MVP (ver la fase 8), renderers por defecto (JSON + API navegable).

### 5.2 Rutas (prefijo `/api/`)
`eventos/`, `disciplinas/`, `torneos/`, `participantes/`, `inscripciones/`, `espacios/`, `partidas/`, `resultados/`, `intentos/`, más `tablero/`.

**Filtros por query param** (en `get_queryset`):
- `torneos/?evento=&estado=&disciplina=`
- `participantes/?search=` (busca en `nombre_completo__icontains` o en el rut)
- `inscripciones/?torneo=&participante=&estado=`
- `espacios/?activo=&disciplina=`
- `partidas/?torneo=&evento=&ronda=&estado=&espacio=`
- `resultados/?torneo=`
- `intentos/?torneo=&ronda=&inscripcion=`

Usa `select_related` / `prefetch_related` donde haya FK.

**Acciones (`@action`):**
| Método y ruta | Qué hace |
|---|---|
| `POST torneos/{id}/iniciar/` | Pide estado `inscripciones_abiertas` y al menos 2 inscritos confirmados. Pasa a `en_curso` con `ronda_actual=1`. En eliminación directa genera la ronda 1 (orden por semilla y, sin semilla, por id): **la semilla 1 contra la última, la 2 contra la penúltima…** Si el número es impar, el *bye* es para **la mejor semilla (la 1)**, no para el último. |
| `POST torneos/{id}/siguiente_ronda/` | **Eliminación:** exige que todas las partidas de la ronda estén finalizadas y vuelve a cruzar a los ganadores, en el orden del cuadro, mejor contra peor (con *bye* para el mejor si son impares); si queda uno solo, el torneo pasa a `finalizado` y ese es el campeón. **Por marca:** primero exige que todos los que siguen en carrera tengan los N intentos; los mejores `clasifican_por_ronda` suben su `ronda_alcanzada`. Si los que corrieron la ronda eran `clasifican_por_ronda` o menos (también desde la ronda 1), esa era la final: el torneo pasa a `finalizado` y el campeón es el primero del ranking de esa ronda. **Por puntos:** solo avanza la ronda; los pareos los crea el organizador a mano con POST `partidas/`. |
| `POST torneos/{id}/finalizar/` | Cierra un torneo **por puntos** (acción aparte para no mezclarla con `siguiente_ronda`). Con otro formato responde 400. Exige que no quede ninguna partida de la ronda actual sin finalizar (si queda alguna, 400). El campeón es el primero de la tabla. |
| `GET torneos/{id}/tabla/` | **Por puntos:** tabla con PJ, G, E, P y Pts (victoria 1, empate 0,5, *bye* 1). **Eliminación:** partidas agrupadas por ronda para dibujar el cuadro. **Por marca:** ranking de la ronda (`?ronda=`, por defecto la actual) con los intentos, el mejor single y el promedio. En todos los formatos trae `campeon` (null mientras el torneo no termina). |
| `POST inscripciones/{id}/check_in/` | Marca `check_in=True` y pasa la inscripción a `confirmada`, respetando el cupo. |
| `GET participantes/por_rut/?rut=` | Devuelve un participante por RUT, o 404. Es la entrada de la app. |
| `GET participantes/{id}/agenda/` | Sus inscripciones y sus partidas `pendiente`, `llamada` o `en_juego` **de todos los torneos**, con mesa y hora. Es el valor "multi-torneo" del sistema. |
| `GET tablero/?evento=` (APIView) | En una sola respuesta para el polling: partidas en juego, llamados a mesa, últimos 10 resultados y el top 5 de cada torneo por marca. |

### 5.3 Reglas de negocio (en los serializers: `validate_<campo>` y `validate`)
**En `validate()`, combina `data` con `self.instance`** para que un PATCH parcial se valide igual que un POST.

- **Evento:** `fecha_fin` tiene que ser posterior a `fecha_inicio`.
- **Disciplina:** `formato_marca` es obligatorio si y solo si el tipo es `marca`; una disciplina de marca no admite empate; no se puede cambiar `tipo_competencia` si ya tiene torneos.
- **Torneo:** el formato tiene que calzar con la disciplina (`por_marca` ⇔ disciplina de marca); `clasifican_por_ronda` es obligatorio en `por_marca`; `cupo_maximo ≥ 2`. Por PATCH solo se permite `borrador ↔ inscripciones_abiertas`: los pasos a `en_curso` y `finalizado` se hacen únicamente con las acciones. Con el torneo en curso no se puede cambiar ni la disciplina ni el formato.
- **Participante:** `validate_rut` con dígito verificador módulo 11; acepta puntos y guion y guarda el RUT normalizado.
- **Inscripcion:** el torneo tiene que estar en `inscripciones_abiertas` y el participante `activo`; no se repite la inscripción (mensaje propio, además de la restricción en la BD); al confirmar no se puede superar `cupo_maximo`.
- **Espacio:** el nombre es único y tiene que tener al menos una disciplina.
- **Partida:** el torneo tiene que ser de enfrentamiento; `jugador_a ≠ jugador_b`; las dos inscripciones tienen que ser **de ese mismo torneo** y estar confirmadas; el espacio tiene que estar activo y aceptar la disciplina del torneo (M2M). Los estados solo avanzan `pendiente → llamada → en_juego`, y `finalizada` la pone únicamente el resultado. **Al pasar a `llamada` o `en_juego`:** se exige espacio; el espacio no puede tener otra partida llamada o en juego; **ningún jugador puede estar llamado o jugando en otra partida, aunque sea de otro torneo**. Las horas de inicio y fin las pone la API.
- **ResultadoPartida:** la partida tiene que estar `en_juego`; el ganador tiene que ser `jugador_a` o `jugador_b`; el empate (`ganador=null`) solo se permite si la disciplina lo admite **y** el formato es `por_puntos`; si vienen los dos puntajes, tienen que ser coherentes con el ganador. Al crear el resultado, dentro de `transaction.atomic()`, la partida pasa a `finalizada` y se guarda `hora_fin`. Solo se puede editar o borrar mientras la ronda de esa partida sea la actual. Si se borra, la partida vuelve a `en_juego`.
- **Intento:** el torneo tiene que ser `por_marca` y estar `en_curso`; la inscripción tiene que estar confirmada; `ronda == torneo.ronda_actual` y la inscripción tiene que seguir en carrera (`ronda_alcanzada ≥ ronda`); `numero` va de 1 a N (5 en Ao5, 3 en Mo3); con DNF, `tiempo_cs` va null, y sin DNF es obligatorio y mayor que 0. Solo se edita durante la ronda actual.
- **Bye:** se crea como una partida ya `finalizada` con un `ResultadoPartida` que da ganador a `jugador_a` y dice "Pase libre" en las observaciones. Es la única excepción a las reglas anteriores y se crea solo dentro de las acciones.

### 5.4 Errores (nunca 500)
- Formato estándar de DRF: `{"campo": ["mensaje"]}` o `{"non_field_errors": ["mensaje"]}`. **No inventes `{"error": ...}`.**
- Un `EXCEPTION_HANDLER` propio en `torneos/excepciones.py`:
  - `ProtectedError` y `RestrictedError` → **409 Conflict** `{"detail": "No se puede eliminar <objeto>: tiene <n> <relacionados> asociados."}`.
  - `IntegrityError` → 400 como red de seguridad.
  - Los errores de las acciones responden 400 con `{"detail": "..."}`.
- Los 404 llegan solos con `get_object()` / `get_object_or_404`.

### 5.5 Cálculo de marcas (en `torneos/marcas.py`, función pura y testeada)
- Tiempo efectivo: `tiempo_cs`, más 200 si la penalización es +2; DNF cuenta como infinito.
- **Ao5:** con los 5 intentos, se descartan el mejor y el peor y se promedian los 3 del medio, redondeando a la centésima. Dos o más DNF dan un promedio DNF.
- **Mo3:** media de los 3 intentos; cualquier DNF da DNF.
- **Ranking:** por promedio (los DNF al final); el desempate es el mejor single.
- **Formato de texto:** `"9.87"`, `"1:05.21"`, `"DNF"`.

### 5.6 Pruebas automáticas
`torneos/tests/` con `APITestCase`: Ao5 y Mo3 (con y sin DNF, y con +2), RUT válido e inválido, la misma persona en dos partidas a la vez, cupo lleno, ganador ajeno a la partida, borrado protegido → 409 y PATCH parcial validado. El usuario de MySQL necesita permiso para crear la base de prueba `test_<DB_NAME>`; déjalo indicado en el README.

---

## 6. Datos de demostración

- Un comando de gestión **`python manage.py cargar_demo`** (idempotente, con `--reset` opcional) que cree datos realistas desde el ORM. Después se exportan con el comando `dumpdata` de la sección 2 a `backend/fixtures/datos.json`.
- Mínimo 5 registros por modelo:
  - 5 eventos: 3 finalizados, el de hoy "Jornada Recreativa de Diciembre" en curso y 1 planificado.
  - 6 disciplinas: Ajedrez, Magic: The Gathering, Tenis de mesa, Juegos de mesa, Cubo 3x3 (Ao5) y Cubo 2x2 (Ao5).
  - 6 espacios: mesas del hall, 2 estaciones de cubo en el auditorio y la mesa de ping-pong del gimnasio.
  - Unos 16 participantes **ficticios** con RUT de prueba válido.
  - En el evento en curso: Ajedrez por puntos (ronda 2), Tenis de mesa por eliminación (ronda 1 a medias), Cubo 3x3 por marca (ronda 1 con intentos cargados) y un torneo de Magic en `inscripciones_abiertas` con cupo libre (la colección lo usa).
  - Al menos **una partida `en_juego`**, para cargar su resultado en vivo desde la app durante la demo.
- Las PK tienen que ser estables, porque la colección se apoya en ellas. Documenta en el README qué id es qué.

---

## 7. Colección de Bruno (`coleccion/TorneoHub/`)

- Entornos **`Local`** (`baseUrl = http://127.0.0.1:8000/api`) y **`Red`** (`baseUrl = http://<IP-del-PC>:8000/api`). **El `/api` va dentro de `baseUrl`**: las peticiones usan `{{baseUrl}}/torneos/`, no `{{baseUrl}}/api/...`.
- Carpetas `01_Eventos` … `09_Intentos`, cada una con listar, detalle, crear, PUT, PATCH y eliminar, más `10_Negocio` con las acciones (incluida `finalizar`) y el tablero.
- Aserciones dentro de `test("...", function () { ... })` con `res.getStatus()` y `res.getBody()`, igual que el ejemplo de la rúbrica.
- **La colección tiene que ser repetible**: crea sus propios datos, los encadena con `bru.setVar(...)` y los borra al final. Nunca borra registros del fixture. El RUT del participante de prueba se genera en un script *pre-request* con su dígito verificador válido.
- Casos mínimos en orden de `seq`:
  1. `GET /torneos/` → 200 y un arreglo.
  2. `POST /participantes/` válido (RUT generado) → 201 y trae `id` (se guarda `participanteId`).
  3. `POST /participantes/` con RUT inválido → 400 y el cuerpo trae la propiedad `rut`. *(negativo)*
  4. `GET /partidas/999999/` → 404. *(negativo)*
  5. `POST /inscripciones/` al torneo abierto del fixture → 201 (se guarda `inscripcionId`).
  6. El mismo `POST` repetido → 400 con `non_field_errors`. *(negativo)*
  7. `POST /partidas/` con el mismo jugador en A y en B → 400. *(negativo)*
  8. `PATCH /participantes/{{participanteId}}/` → 200 y el campo cambió.
  9. `DELETE /disciplinas/<id con torneos>/` → 409. *(negativo)*
  10. `GET /torneos/<id 3x3>/tabla/` → 200 y cada fila trae `promedio`.
  11. Limpieza: `DELETE` de la inscripción y del participante → 204.
- Que se pueda correr con `bru run --env Local` (en bash y en PowerShell es el mismo comando).

---

## 8. Clientes

### 8.1 Front web (`frontend/`, React + Vite) — panel del organizador y tablero público
- `src/config.js`: `export const API_URL = import.meta.env.VITE_API_URL ?? "http://127.0.0.1:8000/api"`. Es el único lugar donde aparece la URL.
- `src/api.js`: un único wrapper de `fetch` con timeout (`AbortController`) que normaliza los errores de DRF por campo y distingue "API caída" de "dato inválido".
- **Si la API no responde:** un banner rojo "No hay conexión con la API", y **se vacían los datos en pantalla** (nada de mostrar datos viejos).
- Vistas:
  - CRUD de Eventos, Disciplinas, Espacios y Participantes, con búsqueda.
  - **Torneos:** detalle con inscripciones, check-in y los botones Iniciar y Siguiente ronda; según el formato muestra el cuadro de eliminación, la tabla de puntos o el ranking.
  - **Partidas** en vista kanban por estado (pendiente, llamada, en juego, finalizada), con asignación de mesa y avance de estado.
  - Intentos del cubo (listar, editar y borrar).
- Los formularios muestran el error que devuelve la API **al lado del campo**. Para editar se usa **PATCH**, y para borrar se pide confirmación; si la API responde 409, se muestra su mensaje.
- **`/tablero/:eventoId`:** pantalla completa para el proyector del hall, con tema oscuro, letra grande, alto contraste y **polling cada 5 s** a `GET /tablero/?evento=`. No necesita recargar la página.
- Diseño sobrio y legible, con navegación lateral. No hace falta que sea responsive (el teléfono tiene su app).

### 8.2 App móvil (`movil/`, Expo) — operación en terreno
**No es el front achicado:** es otra interfaz, pensada para usarse de pie al lado de la mesa.
- `src/config.js`: `export const API_URL = "http://192.168.X.X:8000/api"`. Es un único lugar; se edita el día de la presentación con la IP del router del docente.
- Tres pestañas:
  - **Jugador:** busca su RUT (`por_rut`), ve su agenda multi-torneo con su llamado a mesa resaltado y los rankings del cubo. Se refresca tirando hacia abajo y con polling cada 10 s.
  - **Juez:** elige el evento y ve las partidas llamadas o en juego; puede pasar una partida a "en juego" y **cargar el resultado** (botones grandes: gana A / gana B / empate si aplica, y puntajes opcionales). En **modo cubo**, elige el torneo y el competidor y **carga los intentos 1..N** con teclado numérico (escribe `1234` → muestra `12.34`) y botones +2 / DNF; también puede corregir o borrar un intento.
  - **Check-in:** busca el RUT y confirma la asistencia a cada torneo.
- Botones grandes, confirmación antes de enviar, el error de la API visible y un estado de "sin conexión".
- **Demo E2:** el juez registra un resultado o un tiempo en el teléfono y, en menos de 5 s, aparece en el tablero proyectado del front.

### 8.3 Red (README y `settings.py`)
- `python manage.py runserver 0.0.0.0:8000`, con la IP del PC en `ALLOWED_HOSTS` (desde `.env`).
- `CORS_ALLOWED_ORIGINS` con solo los orígenes del front (`http://localhost:5173`, `http://127.0.0.1:5173`). **Nunca `CORS_ALLOW_ALL_ORIGINS = True`.** La app nativa no necesita CORS: hay que poder explicar por qué.
- Firewall: en Windows, permitir Python y dejar la red como "Privada"; en Linux, abrir el puerto 8000 solo si `ufw` o `firewalld` están activos.

---

## 9. Repositorio y entregables

```
proyecto-grupo-N/
├── .gitignore          ← venv/, node_modules/, __pycache__/, .env, .expo/, dist/
├── .gitattributes      ← * text=auto eol=lf
├── backend/
│   ├── config/  (settings.py, urls.py, wsgi.py, asgi.py)
│   ├── torneos/ (models, serializers, views, urls, excepciones, marcas, admin, tests/, management/commands/cargar_demo.py)
│   ├── fixtures/datos.json
│   ├── requirements.txt
│   ├── .env.example    ← solo los nombres de las variables
│   └── manage.py
├── frontend/
├── movil/
├── coleccion/TorneoHub/
├── docs/
│   ├── arquitectura.md   ← Mermaid: Front web → API ← App móvil; API → MySQL; Bruno → API (sin flechas del front ni de la app a la BD)
│   ├── modelo-datos.md   ← Mermaid erDiagram + tabla de on_delete con su justificación
│   └── defensa.md        ← ver abajo
└── README.md
```

**README:** el problema y la solución; los integrantes y qué hizo cada uno (lo dejo con marcadores para completar); las tecnologías y **por qué elegimos Expo**; la instalación paso a paso en este orden: BD → backend → `migrate` → `loaddata` → front → app → colección, **con comandos para PowerShell y para bash**; cómo cambiar la IP para la demo; y la tabla de ids del fixture. No hay usuario de prueba, porque el MVP no tiene login.

**`docs/defensa.md`:** el banco de preguntas de la rúbrica respondido para ESTE proyecto, con archivo y línea: el on_delete de Torneo→Evento; por qué el front no se conecta a MySQL; qué hace el serializer de Partida antes de guardar; qué genera `/api/partidas/5/` y dónde se registra; PUT vs PATCH (el front usa PATCH); 404 vs 400 vs 409; CORS en el front pero no en la app nativa; por qué la app no puede usar 127.0.0.1; cómo romper a propósito un caso de Bruno; de qué modelo y campo sale cada dato del JSON del tablero. Agrega además un guion de la demo de 5 minutos.

---

## 10. Fases (detente al final de cada una)

| Fase | Entregable | Cómo se verifica |
|---|---|---|
| **F0** | Estructura del repo, `.gitignore`, `.gitattributes`, venv, `requirements.txt`, `.env.example`, `settings.py` leyendo el `.env`, conexión a MySQL/MariaDB | `python manage.py check` y `migrate` sin errores en Windows y en Arch |
| **F1** | 9 modelos, migraciones, admin, serializers con todas sus validaciones, ViewSets con filtros, router, exception handler | Admin + API navegable; probar a mano un 400, un 404 y un 409 |
| **F2** | `marcas.py`, las acciones (`iniciar`, `siguiente_ronda`, `finalizar`, `tabla`, `check_in`, `por_rut`, `agenda`) y `TableroView` + tests | `python manage.py test` en verde; simular un torneo completo de eliminación y una ronda de Ao5 |
| **F3** | `cargar_demo` + `fixtures/datos.json` | `flush` → `loaddata` en el otro equipo sin errores de codificación |
| **F4** | Colección de Bruno | Correr el Runner **dos veces seguidas** y que todo pase |
| **F5** | Front web | Flujo completo del organizador; **apagar Django → banner de error y sin datos** |
| **F6** | App Expo | En un teléfono real con la misma Wi-Fi: el juez carga un resultado y aparece en el tablero |
| **F7** | `docs/` + README final + repaso de la checklist "Antes de entregar" de la rúbrica | Alguien ajeno al grupo levanta todo siguiendo el README |
| F8 *(opcional, si sobra tiempo)* | `TokenAuthentication` + `IsAuthenticatedOrReadOnly` para las escrituras; login del juez en la app; pareo suizo automático | La colección suma un request de login que guarda el token |

**Estilo de código:** simple y explicable. Cada integrante tiene que poder defender cualquier archivo, así que nada de metaprogramación ni abstracciones "elegantes". Comentarios y mensajes de error en español. Docstrings en todas las vistas. Si una decisión de este documento te parece mal, **dímelo antes de cambiarla**.
