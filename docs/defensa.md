# Defensa — TorneoHub Campus

El banco de preguntas de la rúbrica, respondido para **este** proyecto. Cada respuesta dice en qué archivo y línea está lo que se explica. Las rutas son relativas a la raíz del repo.

> Si se modifica algún archivo, los números de línea pueden correrse: revísalos antes de la defensa.

---

## 1. ¿Qué `on_delete` tiene Torneo → Evento y por qué?

**PROTECT** (`backend/torneos/models.py:102`).

Un evento con torneos es historial: si se pudiera borrar, desaparecerían en cascada sus torneos, inscripciones, partidas y resultados. Con PROTECT, Django se niega a borrarlo y lanza `ProtectedError`.

Ese error no llega al usuario como un 500. Lo atrapa el manejador propio:
- `backend/torneos/excepciones.py:79` reconoce el `ProtectedError`.
- `excepciones.py:92` responde **409 Conflict** con el motivo: *"No se puede eliminar el evento "…": tiene 4 torneos asociados."*

El manejador se activa en `backend/config/settings.py:179`. Lo mismo pasa con Torneo → Disciplina (`models.py:105`), y la colección lo prueba en `00_Casos_Clave/09 Borrar disciplina con torneos`.

Para comparar con los otros tipos de `on_delete`, la tabla completa está en `docs/modelo-datos.md`:
- **CASCADE** (Inscripcion → Torneo): sin torneo, la inscripción no tiene sentido.
- **RESTRICT** (Partida → Inscripcion): no deja borrar una inscripción que ya jugó, pero sí el torneo entero.
- **SET_NULL** (Partida → Espacio): si se retira una mesa, la partida queda sin mesa.

## 2. ¿Por qué el front no se conecta directamente a MySQL?

- **Seguridad:** el código del front corre en el navegador de cualquiera. Si tuviera la clave de MySQL, cualquiera podría leerla con F12 y conectarse a la base. Las credenciales viven solo en `backend/.env` y se leen en `backend/config/settings.py:97`.
- **Las reglas están en un solo lugar:** las validaciones (RUT con módulo 11, cupo, un jugador no puede estar en dos mesas…) están en los serializers y en `logica.py`. Si el front fuera directo a la base, se las saltaría, y la app tendría que repetirlas.
- **Un solo contrato para todos:** front, app y Bruno hablan el mismo idioma (HTTP + JSON). Lo que crea la app aparece en el front.
- **Técnico:** un navegador no puede abrir una conexión TCP a MySQL; solo hace peticiones HTTP.

En el código: lo único que el front sabe del backend es su URL, en `frontend/src/config.js:4`, y todas las peticiones pasan por un solo `fetch` en `frontend/src/api.js:95`. Ver `docs/arquitectura.md`.

## 3. ¿Qué hace el serializer de Partida antes de guardar?

`PartidaSerializer` (`backend/torneos/serializers.py:601`). Primero DRF revisa los tipos y que los ids existan (`torneo`, `jugador_a`…). Después corre `validate()` (`serializers.py:678`), que combina lo que llega con lo que ya estaba guardado (`valor_actual`, `serializers.py:40`), en siete pasos:

1. **Lo que ya no se puede tocar** (`:678`): una partida finalizada no se edita (se corrige su resultado), y no se puede mover a otro torneo ni a otra ronda.
2. **Los jugadores** (`:698`): A ≠ B. Al crear, B es obligatorio y al editar no se puede dejar vacío: los *bye* solo los crean las acciones. Los jugadores solo cambian mientras la partida está pendiente.
3. **El torneo** (`:723`): tiene que estar en curso y no ser por_marca (ese formato es un ranking, sin partidas). La ronda se toma de la ronda actual. Sirve cualquier disciplina: si es por marcas, la partida se decide con los intentos.
4. **Las inscripciones** (`:740`): las dos tienen que ser **de ese mismo torneo** y estar confirmadas.
5. **El espacio** (`:754`): tiene que estar activo y aceptar la disciplina del torneo (relación M2M Espacio ↔ Disciplina).
6. **Una partida por ronda** (`:763`): ningún jugador puede tener otra partida en la misma ronda del torneo.
7. **Los estados** (`:779`): solo avanzan, pendiente → llamada → en juego; `finalizada` la pone el resultado (o, en una disciplina por marcas, la API al completar los intentos).
   - Al llamar o jugar, `_validar_ocupacion()` (`:801`, llamado en `:794`) exige un espacio libre y que **ningún jugador esté llamado o jugando en otra partida, aunque sea de otro torneo**. Las consultas están en `logica.py`: `mesa_ocupada_por` y `partida_activa_de` (`backend/torneos/logica.py:114`).
   - Al pasar a "en juego", la API pone `hora_inicio` (`:797`).

Si algo falla, responde **400** con el error en el campo que corresponde (`{"jugador_b": ["Un jugador no puede jugar contra sí mismo."]}`), y no se guarda nada.

## 4. ¿Qué genera `/api/partidas/5/` y dónde se registra?

**Dónde se registra:**
1. `backend/config/urls.py:13` monta `api/` con `include("torneos.urls")`.
2. `backend/torneos/urls.py:21` registra `router.register("partidas", views.PartidaViewSet)`.
3. El `DefaultRouter` crea dos rutas:
   - `partidas/` → `list` (GET) y `create` (POST).
   - `partidas/<pk>/` → `retrieve` (GET), `update` (PUT), `partial_update` (PATCH) y `destroy` (DELETE).

**Qué pasa con un GET:**
1. `PartidaViewSet` (`backend/torneos/views.py:1098`) ejecuta `retrieve`, que hereda de `ModelViewSet`.
2. `get_object()` busca el id 5 dentro de `get_queryset()`, que trae con `select_related` el torneo, el espacio y los nombres de los jugadores, y con `prefetch_related` sus intentos.
3. Si no existe, responde **404** automáticamente.
4. Si existe, lo convierte a JSON con `PartidaSerializer` (`serializers.py:601`).

Con el fixture, la partida 5 es Valentina vs Benjamín en la ronda 1 del ajedrez. Quedó en tablas:

```json
{
  "id": 5,
  "torneo": 2,
  "torneo_nombre": "Ajedrez Rápido 15+10",
  "tipo_competencia": "enfrentamiento",
  "ronda": 1,
  "espacio": 2,
  "espacio_nombre": "Mesa Hall 2",
  "jugador_a": 7,
  "jugador_a_nombre": "Valentina Muñoz Díaz",
  "jugador_b": 8,
  "jugador_b_nombre": "Benjamín Soto Ruiz",
  "es_bye": false,
  "admite_empate": true,
  "hora_programada": "2026-11-26T09:30:00-03:00",
  "estado": "finalizada",
  "hora_inicio": "2026-11-26T09:30:00-03:00",
  "hora_fin": "2026-11-26T09:58:00-03:00",
  "ganador_nombre": "Empate",
  "marcas": null
}
```

Las fechas cambian según el día en que se corrió `cargar_demo`.
- **Escritura con ids, lectura con nombres planos:** `jugador_a: 7` es la *inscripción* 7, y `jugador_a_nombre` sale de `source="jugador_a.participante.nombre_completo"`.
- `ganador_nombre`, `es_bye`, `admite_empate` y `marcas` son `SerializerMethodField`. `marcas` es `null` porque el ajedrez se decide por resultado; en un duelo de una disciplina por marcas (por ejemplo la partida 15, del torneo 7) trae los intentos y la marca de cada jugador (`get_marcas`, `serializers.py:662`).

## 5. PUT vs PATCH (el front usa PATCH)

- **PUT** reemplaza el registro completo: hay que enviar **todos** los campos obligatorios. Si falta uno, DRF responde 400 *"Este campo es requerido."*
- **PATCH** es una actualización parcial: se envían **solo** los campos que cambian.

**El front usa PATCH:**
- `frontend/src/api.js:145`: `editar` → `metodo: "PATCH"`.
- El formulario genérico compara con los valores originales y manda **solo lo que cambió** (`frontend/src/componentes/Formulario.jsx:52`).
- Ejemplo: al cambiar el nombre de un evento, viaja únicamente `{"nombre": "…"}`. El interruptor del despacho automático en la Jornada manda solo `{"despacho_automatico": false}`.

**PATCH también se valida completo:** en `validate()`, los serializers combinan lo que llega con lo que ya estaba guardado (`valor_actual`, `serializers.py:40`).
- Ejemplo: en `EventoSerializer.validate` (`serializers.py:147`), un PATCH con solo `fecha_fin` se compara contra la `fecha_inicio` guardada.
- Lo prueban `test_patch_parcial_se_valida_con_lo_guardado` (`backend/torneos/tests/test_api.py:169`) y Bruno en `01_Eventos/06`.

En Bruno, cada carpeta de la 01 a la 09 tiene un PUT y un PATCH, para mostrar la diferencia.

## 6. ¿Cuándo 404, cuándo 400, cuándo 401/403 y cuándo 409?

| Código | Significa | Ejemplo en TorneoHub | Dónde se genera |
|---|---|---|---|
| **404** Not Found | El recurso no existe | `GET /api/partidas/999999/`, o un RUT válido que nadie inscribió | `get_object()` de DRF; `NotFound` en `acceso` y `por_rut` (`views.py:895`) |
| **400** Bad Request | Lo que envió el cliente no es válido | RUT con dígito verificador malo; inscripción repetida; iniciar un torneo que no tiene las inscripciones abiertas; un juez que entra sin PIN | Serializers (`validate_rut`, `serializers.py:445`); `ErrorNegocio` en las acciones (`excepciones.py:19`) |
| **401** Unauthorized | El token de la app no vale (inventado o vencido) | `Authorization: Bearer token-inventado` | `leer_token` (`backend/torneos/acceso.py:30`) |
| **403** Forbidden | Hay sesión, pero ese rol no puede hacerlo | Un **jugador** con su token intenta registrar un resultado | `exigir_staff` (`acceso.py:62`) |
| **409** Conflict | La petición es válida, pero choca con el estado de la base | Borrar Ajedrez, que tiene torneos (PROTECT), o una inscripción que ya jugó (RESTRICT) | Manejador propio: `excepciones.py:79` |

**Nunca 500 por un dato del usuario:** si algo se escapa y choca con una restricción de la base (`IntegrityError`), el manejador responde 400 (`excepciones.py:94`). Los cuerpos raros también: `registrar_ingreso` con una lista en vez de `{"participante": …}` responde 400 porque lo lee un serializer (`IngresoSerializer`, `serializers.py:1148`).

El front distingue estos tipos en `frontend/src/api.js:126`. Además separa el caso de **API caída** (`frontend/src/api.js:104`): ahí no hay código HTTP porque no hubo respuesta, y se muestra el banner rojo.

## 7. ¿Por qué hay CORS para el front pero no para la app nativa?

**CORS es una regla del navegador.** Una página cargada desde `http://localhost:5173` que quiere leer la respuesta de `http://127.0.0.1:8000` está pidiendo a otro *origen* (otro puerto u otro host). El navegador lo bloquea, a menos que el servidor responda con `Access-Control-Allow-Origin` para ese origen.

En el backend:
- `django-cors-headers` está instalado (`settings.py:58`), con su middleware antes de `CommonMiddleware` (`settings.py:67`).
- Solo se permiten los orígenes del front (`settings.py:147`, desde `CORS_ALLOWED_ORIGINS` del `.env`).
- **Nunca** `CORS_ALLOW_ALL_ORIGINS = True`: eso permitiría que cualquier página web usara nuestra API desde el navegador de un visitante.

La **app (la APK) no es un navegador**: el `fetch` de React Native no aplica la política de mismo origen, así que no hay nada que permitir (`movil/src/api.js:12`). Por la misma razón, Bruno tampoco necesita CORS.

## 8. ¿Por qué la app no puede usar `127.0.0.1`?

`127.0.0.1` (localhost) significa **"este mismo equipo"**. En el teléfono, esa dirección es el propio teléfono, y ahí no hay ningún Django. Por eso la app apunta a la IP del PC en la Wi-Fi, por ejemplo `http://192.168.1.10:8000/api`. Como es una APK, esa IP no puede quedar fija al compilar: se escribe en la entrada (**Servidor → Cambiar**), la app prueba que la API responda y la guarda en el teléfono (`movil/src/servidor.js`). `movil/src/config.js:11` es solo el valor por defecto.

Para que eso funcione:
1. `python manage.py runserver 0.0.0.0:8000`: por defecto Django escucha solo en 127.0.0.1; con `0.0.0.0` acepta conexiones desde la red.
2. La IP del PC en `ALLOWED_HOSTS` (`settings.py:45`, desde el `.env`). Si no está, Django responde 400 *DisallowedHost*.
3. El teléfono en la misma red, y el firewall con el puerto 8000 abierto (en Windows, red "Privada").

## 9. ¿Cómo se rompe a propósito un caso de Bruno?

Para demostrar que las aserciones prueban algo de verdad:

1. Abrir `coleccion/TorneoHub/00_Casos_Clave/09 Borrar disciplina con torneos.bru`.
2. Cambiar `expect(res.getStatus()).to.equal(409);` por `.to.equal(204);`.
3. Correr el caso: queda en **rojo**, con *"expected 409 to equal 204"*. La API sigue respondiendo 409, porque Ajedrez tiene torneos, y no se borró nada.
4. Dejarlo como estaba: vuelve a verde.

Otras formas:
- **Apagar Django:** todos los casos fallan con `ECONNREFUSED`. Es la diferencia entre "falló la aserción" y "no hubo respuesta".
- **Cambiar en `11_Jornada/04` el PIN `1234` por otro:** la API responde 400 y la aserción falla (y los casos que usan el token de la jueza, también).

**La colección es repetible:** crea sus propios datos (los RUT se generan con dígito verificador válido en un *pre-request*), los encadena con `bru.setVar` y los borra al final. Sus torneos de prueba van al **evento 5**, que tiene el despacho automático apagado: así no mueve las mesas de la jornada en curso. Por eso pasa entera **cada vez** que se corre, y nunca borra registros del fixture.

## 10. ¿De qué modelo y campo sale cada dato del JSON del tablero?

`GET /api/tablero/?evento=4` → `TableroView.get` (`backend/torneos/views.py:1253`).

| Dato del JSON | Modelo y campo | Cómo se obtiene |
|---|---|---|
| `evento.id`, `nombre`, `sede`, `estado` | `Evento` | `get_object_or_404(Evento, pk=…)` |
| `generado_en` | — (no viene de la base) | `timezone.now()` en hora de Chile |
| `llamados[]` | `Partida` con `estado="llamada"` | `views.py:1282`, serializado con `PartidaSerializer` |
| `en_juego[]` | `Partida` con `estado="en_juego"` del evento | `views.py:1281` |
| `proximas[]` | `Partida` pendientes de la ronda actual (`ronda=F("torneo__ronda_actual")`), las 8 primeras | `views.py:1283` |
| `…torneo_nombre` | `Torneo.nombre` | `source="torneo.nombre"` |
| `…espacio_nombre` | `Espacio.nombre` | `source="espacio.nombre"` |
| `…jugador_a_nombre` / `jugador_b_nombre` | `Partida.jugador_a` → `Inscripcion.participante` → `Participante.nombre_completo` | `source="jugador_a.participante.nombre_completo"` |
| `…ronda`, `hora_inicio`, `estado` | `Partida.ronda`, `Partida.hora_inicio`, `Partida.estado` | campos directos |
| `ultimos_resultados[]` | `ResultadoPartida` del evento, sin pases libres, los 10 últimos por `registrado_en` | `views.py:1289`, serializado con `ResultadoPartidaSerializer` |
| `…ganador_nombre` | `ResultadoPartida.ganador` → `Inscripcion` → `Participante.nombre_completo` (null = empate) | `source=` |
| `…puntaje_a`, `puntaje_b`, `registrado_por`, `observaciones` | `ResultadoPartida` | campos directos (un duelo por marcas trae en `observaciones` las dos marcas) |
| `en_juego[].marcas` | `Intento` de esa partida (solo disciplinas por marcas) | `PartidaSerializer.get_marcas()` |
| `rankings_marca[]` | `Torneo` por marca, en curso o finalizado, del evento | recorre `evento.torneos` |
| `…marca` | `Disciplina` (gana_menor, unidad, decimales, penalizacion) + `Torneo` (intentos, descartes) | `datos_marca()` (`logica.py:47`) |
| `…top[].participante_nombre` | `Inscripcion.participante.nombre_completo` (confirmadas y con `ronda_alcanzada ≥ ronda`) | `ranking_marca()` (`logica.py:392`) |
| `…top[].intentos[].texto` | `Intento.valor` + `penalizado` + `nulo`, con los decimales de la disciplina | `marcas.texto_intento()` (`backend/torneos/marcas.py:93`) |
| `…top[].mejor`, `resultado`, `posicion` | **Calculados**, no se guardan | `marcas.resumen_competidor()` (`marcas.py:102`), `calcular_resultado()` (`marcas.py:55`), `ordenar_ranking()` (`marcas.py:147`) |
| `campeones[]` | `Torneo` finalizados del evento | `campeon_de()` (`logica.py:415`) |

El front pide este JSON **cada 5 segundos** (`frontend/src/paginas/Tablero.jsx:6` y `:35`). Es una sola petición con todo lo que muestra la pantalla del hall.

---

## La app como APK (preguntas probables)

- **¿Por qué una APK y no Expo Go?** El profesor pidió una app propia. Expo Go es una app de Expo que carga nuestro código; la APK es nuestra: tiene su nombre, su ícono y su paquete (`cl.inacap.torneohub`, en `movil/app.json`), se instala sola y funciona sin Expo Go ni el servidor de Expo. Expo Go queda solo para programar sin compilar.
- **¿Cómo se compila?** En el PC, con `bash movil/generar_apk.sh`, sin cuentas ni nube: `expo prebuild` genera el proyecto Android nativo (la carpeta `android/`) a partir de `app.json`, y Gradle lo compila con el JDK 17 y el SDK de Android (`./gradlew assembleRelease`). El resultado es `movil/TorneoHub.apk`.
- **¿Pasan los datos por internet?** No. La app habla directo con Django en el PC por la Wi-Fi (`http://IP-del-PC:8000/api`). Internet solo se usa la primera vez que se compila, para bajar el SDK.
- **¿Cómo sabe a qué servidor conectarse si la IP cambia?** En la entrada se escribe la IP del PC; `normalizarServidor` le agrega `http://`, el puerto 8000 y `/api`, `probarServidor` hace un `GET /api/` con 5 s de límite y, si responde, `guardarServidor` la deja en AsyncStorage (`movil/src/servidor.js`). Al abrir, `_layout.jsx` la lee antes de mostrar nada. Es lo único que la app guarda: la sesión (el token) vive en memoria, así que cerrar la app es salir.
- **¿Por qué `usesCleartextTraffic`?** Desde Android 9, una app compilada no puede usar `http://` (sin cifrar) salvo que lo declare. La API corre en la red local sin certificado HTTPS, así que el plugin `expo-build-properties` lo activa en `app.json`. En producción se usaría HTTPS y se quitaría.
- **¿Qué permisos pide?** Internet (por defecto) y vibración (`VIBRATE`), para avisar al jugador cuando lo llaman a mesa.

## El flujo rediseñado (preguntas probables)

- **¿Qué cambió respecto de la primera versión?** El profesor pidió que fuera mucho menos engorroso. Ahora la jornada **se dirige sola**: la API arma los pareos, llama a las mesas cuando se liberan y dice cuál es el siguiente paso de cada torneo; el organizador mira un solo centro de control; el juez trabaja desde una sola cola; el portero marca con un toque. Se mantuvieron los 9 modelos y solo se agregaron 3 campos (migración `backend/torneos/migrations/0003_despacho_rondas_pin.py:11`): `Evento.despacho_automatico`, `Torneo.rondas_totales` y `Participante.pin`.
- **¿Dónde está la lógica nueva?** En `backend/torneos/logica.py`: funciones que reciben modelos y los cambian, sin HTTP. Las usan los serializers (al guardar) y las vistas (en las `@action`). Así las vistas quedan cortas y la lógica se puede probar y explicar por separado.
- **¿Cómo se llaman las partidas solas (despacho)?** `despachar()` (`logica.py:524`) recorre las partidas pendientes de la ronda actual, en orden, y llama a cada una si (1) los dos jugadores ya registraron su ingreso, (2) ninguno está llamado o jugando otra partida —de cualquier torneo— y (3) hay una mesa activa y libre que acepta la disciplina. Si el evento tiene `despacho_automatico`, se ejecuta sola al iniciar o cerrar una ronda, al registrar un resultado (se liberó una mesa), al decidirse un duelo por marcas y al registrar el ingreso de un jugador (`despachar_si_corresponde`, `logica.py:595`). Con `simular=True` no guarda nada: así el panel muestra la cola y **el motivo** de cada partida que espera.
- **¿Cómo se arman los pareos por puntos?** `pareos_por_puntos()` (`logica.py:254`). Ronda 1: por semilla, la mitad de arriba contra la de abajo. Desde la ronda 2, sistema suizo simple: se ordena por la tabla y cada uno juega con el más cercano que no haya enfrentado; si más abajo no queda salida, se vuelve atrás y se prueba el siguiente (`emparejar_sin_revancha`, `logica.py:319`, búsqueda con retroceso). Con jugadores impares, el bye es para el peor ubicado que no haya tenido uno. Con `rondas_totales`, al cerrar la última ronda el torneo termina solo.
- **¿Cómo sabe el panel cuál es el siguiente paso?** `siguiente_paso()` (`logica.py:623`) mira el estado y el avance de la ronda: borrador → "Abrir inscripciones"; abiertas con 2 o más confirmados → "Iniciar"; en curso con todo terminado → "Cerrar ronda"; si no, cuántas partidas faltan. El front solo dibuja el botón y llama a la acción que corresponde.
- **¿Cómo entra un juez a la app?** `POST /participantes/acceso/` (`views.py:880`) con el RUT. Si es juez o portero, la API pide el PIN (400 con el error en `pin`); con el PIN correcto entrega un **token**: el id y el rol firmados con la `SECRET_KEY` (`django.core.signing`, `acceso.py:26`). No se guarda en la base y vence a las 12 horas. La app lo manda en `Authorization: Bearer …` y la clase `TokenDeSesion` (`acceso.py:70`) lo convierte en `request.user`. El PIN se guarda con hash (`make_password`, como las contraseñas de Django) y la entrada admite 20 intentos por minuto (`ScopedRateThrottle`, `settings.py:169`).
- **¿Para qué sirve el token si el front no lo usa?** Para que la API sepa quién registra: con sesión de juez, `registrado_por` se llena solo con su nombre (`completar_registrado_por`, `serializers.py:90`), y con sesión de jugador no se puede registrar nada (403). El front es el PC de la organización y no pide login: exigirlo en **todas** las escrituras sería el siguiente paso.
- **¿Qué errores tenía la primera versión y cómo se corrigieron?** Los cuatro tienen su prueba en `backend/torneos/tests/test_flujo.py` (`backend/torneos/tests/test_flujo.py:27`):
  1. Al borrar un resultado (o un intento de un duelo), la partida volvía a "en juego" sin revisar si su mesa o sus jugadores ya estaban en otra partida. Ahora `reabrir_partida()` (`logica.py:132`) lo revisa y, si hay choque, responde 400 sin cambiar nada.
  2. Un `PATCH` con `{"jugador_b": null}` convertía una partida en *bye* a mano. Ahora responde 400 (paso 2 del serializer).
  3. `registrar_ingreso` con un cuerpo que no era un objeto (por ejemplo `[1]`) daba 500. Ahora lo lee `IngresoSerializer` y responde 400.
  4. Una inscripción cancelada de alguien que después pasó a juez se podía volver a confirmar. Ahora, al reactivarla, se revisa de nuevo que sea jugador y esté activo (`serializers.py:529`), y lo mismo hace `hacer_check_in`.

## Otras preguntas probables

- **¿Por qué `Partida` apunta a `Inscripcion` y no a `Participante`?** Porque así cualquier jugador de una partida está, por diseño, inscrito en ese torneo. Además, el serializer revisa que las dos inscripciones sean del mismo torneo (`serializers.py:740`).
- **¿Por qué `mysqlclient` y no PyMySQL?** Es el driver oficial que soporta Django. PyMySQL obliga a falsear la versión del driver.
- **¿Por qué no se usan `__date` ni `Trunc*`?** En MySQL de Windows faltan las tablas de zonas horarias y esos lookups fallan con `USE_TZ=True` (`settings.py:135`). Se filtra por rangos.
- **¿Cómo se calcula una marca?** Con una `Regla` (`marcas.py:27`) que no conoce ninguna disciplina: los intentos y los descartes vienen del torneo, y si gana la menor o la mayor, los decimales y la penalización vienen de la disciplina. Se ordenan los intentos de mejor a peor, se descartan los mejores y peores indicados y se promedia el resto (`calcular_resultado`, `marcas.py:55`). Un nulo cuenta como el peor; si hay más nulos que peores descartados, la marca es nula. Ejemplos: el "Ao5" del cubo es `Regla(5, 1, 1)`, el "Mo3" es `Regla(3)` y "mejor de 3 saltos" es `Regla(3, 0, 2, gana_menor=False)`. Las pruebas están en `backend/torneos/tests/test_marcas.py`.
- **¿Y si en un torneo de cubo se inscriben solo dos?** Se arma como eliminación (o por puntos) con la disciplina por marcas: es un duelo 1 vs 1. Cada uno hace sus intentos (`POST /intentos/` con la `partida`) y, al completarlos los dos, `decidir_por_marcas()` (`logica.py:458`) registra el resultado, finaliza la partida y llama a la siguiente. Si se corrige o borra un intento, el resultado se recalcula. Solo un empate total lo decide el juez a mano.
- **¿Cómo se arma el cuadro de eliminación?** La semilla 1 juega contra la última, la 2 contra la penúltima, y así. Si son impares, el *bye* es para la mejor semilla (`logica.py:228`). El *bye* se crea primero, así en la ronda siguiente los ganadores se vuelven a cruzar mejor contra peor.
- **¿Por qué polling y no WebSockets?** Los WebSockets estaban fuera de alcance. Un GET cada 5 s a un solo endpoint (el tablero, el panel o la cola del juez) es simple, se puede explicar y basta para un hall.
- **¿Qué pasa si se cae Django en plena demo?**
  - En el front aparece el banner rojo y se vacían los datos (`frontend/src/useDatos.js:43`). El panel lo detecta aunque nadie haga clic, porque consulta a la API cada 10 s (`frontend/src/componentes/Layout.jsx:37`).
  - El tablero muestra "Sin conexión" y la app muestra su franja roja.
  - Todo se recarga solo cuando la API vuelve.
- **¿Cómo decide la app qué pantallas mostrar?** La respuesta de `acceso` trae el `rol` del participante (`models.py:157`: jugador, juez o portero), que el organizador asignó en el PC. Con ese rol la app lo manda a su carpeta de pantallas (`movil/src/sesion.jsx:41`), y el `_layout.jsx` de cada carpeta devuelve a la entrada a quien no tenga ese rol (`movil/src/LayoutRol.jsx:15`).
- **¿Cómo funciona el control de ingreso?** El portero ve la lista de `GET /eventos/4/asistencia/` (`views.py:327`) y, cuando alguien llega, un toque abre su tarjeta y "Marcar ingreso" llama a `POST /eventos/4/registrar_ingreso/` (`views.py:389`). Dentro de `transaction.atomic()` se hace el check-in de **todas** las inscripciones de esa persona en la jornada con la misma función que usa el check-in por torneo del front (`hacer_check_in`, `logica.py:165`): se confirma solo si el torneo tiene las inscripciones abiertas y queda cupo. Si sus partidas pueden empezar, el despacho las llama. Si fue un error, `anular_ingreso` (`views.py:448`) lo deshace.
- **¿Por qué `rol` es un `choices` y no una tabla?** Porque cada rol necesita pantallas programadas en la app: agregar un rol nuevo siempre es tocar código. Una tabla de roles no ahorraría nada y sumaría un modelo que no se usa en ninguna regla.
- **¿Cómo se corren las pruebas?** `python manage.py test torneos`: 77 tests (17 de marcas, 41 de API y 19 del flujo rediseñado).

---

## Guion de la demo (5 minutos)

**Antes de empezar:**
1. Conectar el PC a la red del docente.
2. `python iniciar.py --demo`: escribe la IP del PC en `backend/.env` y Bruno, recarga los datos de la demo con la fecha del día, y levanta Django y el front. Abre el centro de control (`/jornada?evento=4`) y el tablero (`/tablero/4`), este último para el proyector.
3. Abrir la **APK TorneoHub** en el teléfono → **Servidor → Cambiar** → la IP que mostró el script → **Probar y guardar**.
4. Tener Bruno abierto con el entorno Local.

| Tiempo | Qué se muestra | Qué se dice |
|---|---|---|
| 0:00 – 0:30 | `docs/arquitectura.md` | El problema: varios torneos el mismo día, mesas y jugadores compartidos, resultados a mano. La solución: una API con tres clientes, solo el backend toca la base, y la jornada se dirige sola. |
| 0:30 – 1:15 | **Front → Jornada** | Indicadores, mesas (las tres del hall ocupadas) y la cola: la partida 11 de ajedrez espera porque Isidora Pérez está jugando un duelo de cubo (la regla de no estar en dos mesas, entre torneos). Cada torneo con su siguiente paso: en Magic, "Iniciar con 2 jugadores". |
| 1:15 – 2:30 | **Teléfono como jueza** (`17.094.580-8`, PIN `1234`) + tablero | La cola del juez: tocar Mesa Hall 1 → "Gana Camila Rojas" → en menos de 5 s aparece en el tablero y la mesa queda libre. Estación del Cubo 3x3 → Josefa → `1234` + `+2.00 s` → el ranking del tablero cambia. Duelo de cubo → Isidora → intento 3 → la API decide el duelo **y, como Isidora quedó libre, llama sola la partida 11 a la Mesa Hall 1** (despacho automático): aparece en "Llamados" del tablero. |
| 2:30 – 3:00 | **Teléfono como portero** (`17.408.767-9`, PIN `1234`) | Buscar "renata" → un toque → "Marcar ingreso" → en la Jornada sube el contador; "Deshacer" lo quita. **Salir** → entrar como Valentina (`15.314.187-8`): su agenda con el llamado en amarillo (el teléfono vibra). |
| 3:00 – 3:30 | **Bruno:** Runner de toda la colección | 193 peticiones en verde. Abrir el caso `09` y explicar la aserción. Se puede correr dos veces seguidas porque crea y borra sus propios datos. |
| 3:30 – 4:15 | **Apagar Django** (Ctrl+C) | Banner rojo en el panel, "Sin conexión" en el tablero, franja roja en la app, sin datos viejos en pantalla. Levantar Django → todo vuelve solo. |
| 4:15 – 5:00 | **Código:** `logica.despachar` y `PartidaSerializer.validate` | La regla "un jugador no puede estar en dos mesas a la vez, aunque sea de otro torneo", y cómo el despacho la respeta. Cierre. |

**Plan B:**
- Si la Wi-Fi del docente no deja que el teléfono vea al PC, usar el hotspot de un teléfono para los dos.
- Si la app falla, el resultado se carga desde el kanban del front (Partidas): botón "Gana A".

---

## Checklist antes de entregar

| Regla | Estado | Dónde se ve |
|---|---|---|
| Solo el backend toca la BD; el front y la app no tienen credenciales | ✅ | `frontend/src/config.js`, `movil/src/config.js`: solo la URL de la API |
| 7 o más modelos con 5 o más campos, todos relacionados | ✅ 9 modelos | Tabla en `docs/modelo-datos.md` |
| CRUD completo de los 9 modelos y raíz navegable en `/api/` | ✅ | `backend/torneos/urls.py:15` a `:23`; Bruno carpetas 01 a 09 |
| Un dato inválido da 400 y nunca 500, incluido el borrado bloqueado | ✅ 409 / 400 | `excepciones.py`; tests y Bruno |
| El front muestra un error, no datos, con Django apagado | ✅ | Banner + `useDatos.js` |
| La app consume la misma API; lo que crea aparece en el front | ✅ | Demo |
| La app móvil es una APK propia, no Expo Go | ⬜ **Compilar** con `bash movil/generar_apk.sh` e instalarla en el teléfono de la demo | `movil/app.json`, `movil/generar_apk.sh` |
| Bruno cubre todos los endpoints, con 4 o más casos con aserciones, y pasa siempre | ✅ 193 peticiones, todas con aserciones | `coleccion/TorneoHub` |
| Repo con README, `.env.example`, `fixtures/datos.json`, `.gitignore` y `.gitattributes` | ✅ | Raíz y `backend/` |
| Nada exclusivo de Windows; comandos en PowerShell y bash | ✅ | README |
| Tests automáticos en verde | ⬜ **Correr** `python manage.py test torneos` (77) | — |
| Integrantes y qué hizo cada uno en el README | ⬜ **Completar** | README, sección Integrantes |
| Probado en la torre con Windows (git pull → `limpiar_obsoletos.py` → migrate → loaddata → front → app → Bruno) | ⬜ **Pendiente** | — |
| Colección corrida **dos veces seguidas** el día de la entrega | ⬜ **Pendiente** | — |
