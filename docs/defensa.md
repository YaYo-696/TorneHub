# Banco de preguntas para la defensa

Respuestas para **este** proyecto, con archivo y línea. Si se edita el código, las líneas pueden moverse unas pocas posiciones: el nombre de la función o clase sirve para encontrarlas.

---

### 1. ¿Qué `on_delete` tiene Torneo → Evento y por qué?

`PROTECT`, en `torneos/models.py:87`. Un evento con torneos es historial: si se pudiera borrar, se perderían sus torneos, inscripciones y resultados.

Al intentar `DELETE /api/eventos/4/`, Django lanza `ProtectedError`. Nuestro manejador (`torneos/excepciones.py:37`) lo convierte en **409 Conflict** con un mensaje como *"No se puede eliminar evento «Jornada…»: tiene asociados 5 torneos."*

Comparación con las otras relaciones (detalle en `docs/modelo-datos.md`):

- `CASCADE` en Inscripcion → Torneo: una inscripción no tiene sentido sin su torneo.
- `RESTRICT` en Partida → Inscripcion: bloquea borrar una inscripción suelta que ya jugó, pero deja borrar el torneo completo.

### 2. ¿Por qué el front no se conecta a MySQL?

Porque **solo la API toca la base de datos**.

- Las vistas de `web/views.py` y `movil/views.py` solo entregan HTML, CSS y JS; no importan ningún modelo.
- Cada pantalla pide los datos a `/api/` con `fetch`. La única URL de la API está en `web/static/comun/api.js:11` (`API_URL`).
- Las credenciales de la BD están solo en el `.env` del servidor, que lee `config/settings.py`. El navegador nunca las ve.

Ventajas:

- **Seguridad:** las credenciales nunca llegan al cliente.
- **Una sola fuente de reglas:** las validaciones viven en los serializers, así que el panel, la app y Bruno reciben las mismas respuestas.
- **Cualquier cliente sirve:** la misma API atiende a cualquiera que hable HTTP y JSON.

### 3. ¿Qué hace el serializer de Partida antes de guardar?

`PartidaSerializer.validate()` está en `torneos/serializers.py:373`. Combina `data` con `self.instance` (función `valor`), así que un PATCH parcial se valida igual que un POST. Revisa:

1. Que la partida no esté finalizada: para corregirla se edita su resultado.
2. Que el torneo no sea `por_marca` y que esté en curso.
3. Que `jugador_a` y `jugador_b` sean distintos.
4. Que las dos inscripciones sean **de ese torneo** y estén confirmadas.
5. Que cada jugador tenga **una sola partida por ronda**.
6. Que una partida nueva vaya en la ronda actual.
7. Que el espacio esté activo y acepte la disciplina (M2M `Espacio.disciplinas`).
8. Que el estado solo avance (`pendiente → llamada → en_juego`) y que `finalizada` la ponga solo el resultado.
9. Al pasar a `llamada` o `en_juego`:
   - exige mesa, y que esa mesa no esté ocupada;
   - **ningún jugador puede estar llamado o jugando en otra partida, aunque sea de otro torneo** (`servicios.partidas_activas_de`).

Después, `create()`/`update()` llaman a `marcar_hora_inicio()` (`torneos/serializers.py:469`), que pone `hora_inicio` cuando la partida pasa a en juego. Esa hora la pone la API, no el cliente.

### 4. ¿Qué genera `/api/partidas/5/` y dónde se registra?

- **Dónde:** `torneos/urls.py:20` → `router.register("partidas", views.PartidaViewSet)`.
- **Qué rutas crea:** el `DefaultRouter` crea `partidas/` (list y create) y `partidas/<pk>/` (retrieve, update, partial_update y destroy). Con el 5:
  - `GET` devuelve la partida 5;
  - `PUT` la reemplaza;
  - `PATCH` la modifica en parte;
  - `DELETE` la borra.
- **Quién responde:** `PartidaViewSet` (`torneos/views.py:429`) arma el queryset y `PartidaSerializer` convierte a JSON.
- **Si no existe:** `get_object()` responde 404 solo.

El tablero, en cambio, es una `APIView` conectada a mano con `path("tablero/", ...)` (`torneos/urls.py:25`): el router y `path()` conviven.

### 5. ¿PUT o PATCH? ¿Cuál usa el front?

- `PUT` reemplaza el recurso completo: hay que mandar todos los campos obligatorios.
- `PATCH` cambia solo los campos enviados.

El panel usa **PATCH** para editar (`web/static/web/crud.js:277`) y para los cambios puntuales, como estado de partida, semilla o mesa. En la colección de Bruno cada carpeta tiene un caso PUT y uno PATCH.

Como `validate()` combina con `self.instance`, un PATCH no puede saltarse reglas. Ejemplo: mandar solo `fecha_fin` anterior a `fecha_inicio` responde 400.

### 6. ¿Qué diferencia hay entre 404, 400 y 409?

| Código | Cuándo | Ejemplo |
|---|---|---|
| 404 | El recurso no existe | `GET /api/partidas/999999/` (caso 4 de Bruno) |
| 400 | Dato inválido o regla de negocio rota, con el formato de DRF `{"campo": ["mensaje"]}` | RUT con dígito verificador malo, juez inscrito en un torneo, filtro `?evento=abc` (`filtro_entero`, `torneos/views.py:47`) |
| 409 | La petición es válida pero choca con el estado de la BD: un borrado bloqueado por PROTECT o RESTRICT | `DELETE /api/disciplinas/1/` (caso 9) |

**Nunca 500:**

- Los filtros numéricos se validan antes de consultar.
- Las acciones capturan `ErrorNegocio` y responden 400.
- `IntegrityError` se convierte en 400 como red de seguridad.

### 7. CORS: ¿por qué casi no lo usamos?

CORS es una protección **del navegador**: bloquea que una página de un origen (esquema, host y puerto) lea respuestas de otro origen.

En TorneoHub el panel y la app se sirven desde el **mismo Django y el mismo puerto** que la API (mismo origen), así que no hay petición cruzada y CORS no aplica.

`django-cors-headers` queda instalado y configurado con una lista blanca vacía (`config/settings.py:136`, solo para `/api/`) por si algún día se agrega un cliente web en otro puerto. **Nunca** `CORS_ALLOW_ALL_ORIGINS = True`.

Bruno no es un navegador, así que CORS no le afecta. Una app nativa compilada tampoco, por la misma razón.

### 8. ¿Por qué la app del teléfono no puede usar `127.0.0.1`?

`127.0.0.1` es *localhost*: el propio equipo. En el teléfono, `127.0.0.1` es el teléfono, no el PC donde corre Django. Por eso:

- el teléfono abre `http://<IP-del-PC>:8000/app/`;
- el servidor se levanta con `runserver 0.0.0.0:8000`, para escuchar en todas las interfaces y no solo en localhost;
- la IP va en `ALLOWED_HOSTS`.

La app usa rutas relativas (`/api/...`), así que llama a la misma IP desde la que se abrió: no hay ninguna IP escrita en el código.

### 9. ¿Cómo rompo a propósito un caso de Bruno?

Por ejemplo, en `coleccion/TorneoHub/00_Casos_Clave/09 Borrar disciplina con torneos negativo.bru`, cambia `to.equal(409)` por `to.equal(204)` y corre el Runner: el caso falla en rojo y muestra *expected 409 to equal 204*.

Otras formas:

- Apagar Django: todos fallan por conexión.
- En el caso 3, mandar un RUT válido: responde 201 en vez de 400.
- Cambiar `torneo: 5` por `torneo: 1` en el caso 5: el torneo 1 no tiene inscripciones abiertas y responde 400.

Después se deshace el cambio y vuelve a pasar todo.

### 10. ¿De qué modelo y campo sale cada dato del JSON del tablero?

`GET /api/tablero/?evento=4` lo arma `TableroView` (`torneos/views.py:529`):

| Clave del JSON | Origen |
|---|---|
| `evento` | `Evento.id`, `nombre`, `estado`, `sede` |
| `en_juego` | `Partida` con `estado="en_juego"` de los torneos del evento, con `PartidaSerializer`: `espacio_nombre` ← `Espacio.nombre`; `jugador_a_nombre` ← `Inscripcion → Participante.nombre_completo`; `torneo_nombre` ← `Torneo.nombre`; `hora_inicio` ← `Partida.hora_inicio`; `marcas` ← `Intento` de esa partida (solo duelos por marcas) |
| `llamados` | Igual, con `estado="llamada"` |
| `ultimos_resultados` | Los últimos 10 `ResultadoPartida` del evento (sin pases libres): `ganador_nombre` ← `ganador → Participante.nombre_completo`; `puntaje_a` y `puntaje_b`; `registrado_en`; `partida_texto` ← `str(Partida)` |
| `rankings` | Por cada `Torneo` del evento con `formato="por_marca"`: el top 5 de `servicios.ranking_marca()`, calculado desde `Intento.valor`, `penalizado` y `nulo` con la regla de `Torneo.intentos` y `descartar_*` y de `Disciplina.gana_menor`, `decimales` y `penalizacion` |
| `torneos` | Cada torneo del evento con su `campeon` (`servicios.campeon()`) |

El tablero lo consulta cada 5 s (`web/static/web/tablero.js:74`).

### 11. ¿Cómo decide la app qué pantallas mostrar?

1. La persona escribe su RUT y la app llama a `GET /api/participantes/por_rut/?rut=` (`torneos/views.py:309`). El RUT se normaliza: acepta puntos, guion y K.
2. La respuesta trae `rol` (`jugador`, `juez` o `portero`).
3. `RUTA_POR_ROL` (`movil/static/movil/app.js:11`) manda a `#/agenda`, `#/arbitraje` o `#/ingreso`.
4. Si el `rol` de la sesión no coincide con la pantalla, `mostrar()` lo redirige a la suya.

Casos de error:

- RUT no registrado → 404 → "RUT no registrado. Acércate a la organización."
- `activo=false` → "Tu acceso está desactivado."

La sesión vive en `sessionStorage`: al cerrar la pestaña, vuelve a pedir el RUT.

### 12. ¿Por qué el RUT no es una contraseña?

El RUT no es secreto: cualquiera que sepa el RUT de un juez puede entrar como juez y cargar resultados. Es una **decisión consciente del MVP**, para que la demo sea simple, y los permisos de la API son `AllowAny`.

La mejora prevista es:

- `TokenAuthentication` + `IsAuthenticatedOrReadOnly` para todas las escrituras;
- login de juez y portero con RUT + PIN, que devuelve un token;
- un request de login en Bruno que guarde el token.

### 13. ¿Cómo funciona el control de ingreso del portero?

- **Lista:** `GET /api/eventos/{id}/asistencia/` (acción en `EventoViewSet`, `torneos/views.py:71`). Trae los participantes de rol jugador con alguna inscripción no cancelada en torneos del evento. Cada uno viene con `ingresado` (true si alguna inscripción tiene `check_in`) y sus torneos.
- **Búsqueda:** la app filtra **en el teléfono** mientras se escribe (`pantallaPortero`, `movil/static/movil/app.js:627`):
  - por nombre o alias, sin tildes ni mayúsculas ("jose" encuentra a "José"), y cada palabra escrita tiene que aparecer;
  - o por RUT, desde 3 dígitos.
- **Registro:** `POST /api/eventos/{id}/registrar_ingreso/` con `{"participante": id}` (`torneos/views.py:125`). Dentro de `transaction.atomic()` hace `hacer_check_in` (`torneos/servicios.py:25`) en cada inscripción del evento:
  - si estaba pendiente y el torneo tiene inscripciones abiertas, la **confirma respetando el cupo** (con `select_for_update` sobre el torneo, por si hay dos porteros a la vez);
  - si ya estaba confirmada, solo marca el check-in.
- **Respuesta:** el detalle por torneo (`ok` y `detalle`).
- **Responde 400** si no es jugador, si está inactivo, si no tiene inscripciones, si ya había ingresado o si no se pudo marcar ninguna.

### 14. ¿Por qué `rol` es un `choices` y no una tabla?

Cada rol necesita **código propio** en la app: sus pantallas. Una tabla `Rol` permitiría crear un rol "árbitro2" desde el admin, pero la app no sabría qué mostrarle. Con `choices` (`torneos/models.py:112`), agregar un rol es un cambio de código consciente: una opción nueva y sus pantallas.

### 15. ¿Por qué todo Django, y la app como página web instalable (PWA)?

- La rúbrica lo sugiere, y en el notebook del equipo la compilación de la app nativa nunca terminó.
- Una PWA es una página web con un manifiesto (`/app/manifest.webmanifest`): el teléfono la abre en el navegador y puede **agregarla a la pantalla de inicio**, con ícono y a pantalla completa.
- No hay compilación, SDK, Expo Go ni versiones que calzar. Funciona igual en Windows y en Arch.
- Usa **la misma API**: lo que se crea en la app aparece en el panel y en el tablero.

### 16. ¿Por qué PyMySQL? ¿Qué es eso de la versión en `config/__init__.py`?

`mysqlclient` (el driver oficial) se compila en C y en Arch necesita paquetes del sistema. PyMySQL es Python puro: `pip install` y listo.

Django busca un módulo llamado `MySQLdb`, y `pymysql.install_as_MySQLdb()` (`config/__init__.py:20`) hace que PyMySQL responda con ese nombre. Django 5.2 además exige que `MySQLdb` informe la versión 2.2.1 o superior. PyMySQL informa un número antiguo por compatibilidad, así que lo ajustamos.

Si el equipo tiene `mysqlclient` instalado, se usa ese y no se toca nada.

### 17. ¿Cómo se decide un duelo por marcas?

Cada vez que se crea, corrige o borra un intento de una partida, la API llama a `decidir_por_marcas()` (`torneos/servicios.py:378`):

- Si los dos tienen todos sus intentos, gana la mejor marca (`marcas.decidir_duelo`); el desempate es el mejor intento. La API crea o actualiza el `ResultadoPartida` y finaliza la partida.
- Si empatan en todo, no hace nada: el juez registra el desempate a mano.
- Si falta algún intento, quita el resultado y la partida vuelve a "en juego".

La marca se calcula en `torneos/marcas.py:63` (`calcular_marca`): ordena los intentos, descarta los mejores y peores indicados y promedia. Un nulo cuenta como el peor.

### 18. ¿Cómo funcionan las pantallas de TV?

Cada TV es un registro del modelo `Pantalla` (`torneos/models.py`): un nombre, un `tipo` (sin asignar, mesa, juego o tablero del evento), lo que muestra (`espacio`, `torneo` o `evento`), un `orden`, si está `activa` y su `ultima_conexion`.

1. **La TV se registra sola.** En la TV se abre `/tv/` (menú Salida → Pantallas TV ↗). La primera vez pide un nombre y llama a `POST /api/pantallas/registrar/` (`PantallaViewSet.registrar`). Si el nombre ya existe (sin importar mayúsculas), devuelve la misma pantalla: no se duplica. El id queda en el `localStorage` de esa TV.
2. **El organizador asigna desde el PC.** En Gestión → Pantallas aparecen las TV registradas, con ● Encendida si consultaron en los últimos 20 s (`en_linea`). "Asignar" hace un PATCH; `PantallaSerializer.validate()` exige el campo que corresponde al tipo y limpia los otros. Las flechas ↑↓ llaman a `POST /api/pantallas/ordenar/`.
3. **La TV cambia sola.** Cada 5 s pide `GET /api/pantallas/{id}/vista/`, que devuelve según el tipo:
   - **mesa:** la partida en juego o llamada ahí, lo que viene y los últimos resultados (solo de eventos en curso);
   - **juego:** las partidas de la ronda actual y la tabla del torneo (`datos_tabla`);
   - **tablero del evento:** lo mismo que `/api/tablero/` (`datos_tablero`);
   - **sin asignar:** la TV muestra su nombre en grande y "Esperando asignación".

Así, cuando termina una partida en la Mesa 1, se reasigna la Pantalla 01 desde el PC: nadie tiene que ir a la TV con teclado y mouse.

**`on_delete`:** `SET_NULL` en Pantalla → Espacio, Torneo y Evento. Si se borra lo que mostraba, la TV no se pierde: queda sin asignar.

---

## Guion de la demo (5 minutos)

1. **(30 s) Problema y arquitectura.** Mostrar `docs/arquitectura.md`: un Django, la API al centro, y el panel, la app y Bruno como clientes por HTTP.
2. **(60 s) Panel.**
   - En Inicio, el evento 4 con sus 5 torneos en paralelo.
   - Abrir **Cubo 3x3 Ranking (Ao5)**: el ranking con descartes, los nulos y "+2". Cargar los 2 intentos que le faltan a Florencia y ver cómo sube.
   - En **Partidas** (kanban): asignar la Mesa 3 a la partida pendiente y llamarla.
3. **(15 s) Tablero.** Abrir `/tablero/4/` en otra ventana (proyector). Se ve la partida recién llamada.
4. **(90 s) Teléfono.**
   - **Portero** (`23.408.767-3`): contador 16/19; buscar "jose" y registrar el ingreso de José Ignacio, con ✔ en Magic. Mostrar en el panel (torneo 5) que su inscripción quedó confirmada.
   - **Juez** (`23.094.580-2`): en la Mesa 1 (ajedrez), cargar "Gana A". **En menos de 5 s aparece en el tablero.**
   - **Juez**, duelo de cubo: cargar el intento 2 y el 3 de Isidora. La API decide sola el duelo.
   - **Jugador** (`21.104.729-1`): su agenda multi-torneo con el llamado a mesa.
5. **(45 s) Bruno.** Correr el Runner completo: todo en verde. Volver a correrlo: sigue verde, porque es repetible. Mostrar un negativo (409 al borrar la disciplina 1).
6. **(30 s) Pantallas de TV.** En otra ventana (la "TV") abrir `/tv/` y registrarla como "Pantalla 07": queda esperando. En Gestión → Pantallas aparece encendida; asignarle la Mesa 1. En 5 s la TV muestra la partida de Camila y Matías.
7. **(30 s) Sin conexión.** Apagar Django (Ctrl+C): el panel y el tablero muestran el banner rojo y se vacían. Encenderlo: vuelven solos.
8. **(30 s) Preguntas.** Tener abiertos `models.py`, `serializers.py` y esta hoja.
