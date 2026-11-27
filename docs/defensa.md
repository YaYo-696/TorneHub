# Defensa — TorneoHub Campus

El banco de preguntas de la rúbrica, respondido para **este** proyecto. Cada respuesta dice en qué archivo y línea está lo que se explica. Las rutas son relativas a la raíz del repo.

> Si se modifica algún archivo, los números de línea pueden correrse: revísalos antes de la defensa.

---

## 1. ¿Qué `on_delete` tiene Torneo → Evento y por qué?

**PROTECT** (`backend/torneos/models.py:100`).

Un evento con torneos es historial: si se pudiera borrar, desaparecerían en cascada sus torneos, inscripciones, partidas y resultados. Con PROTECT, Django se niega a borrarlo y lanza `ProtectedError`.

Ese error no llega al usuario como un 500. Lo atrapa el manejador propio:
- `backend/torneos/excepciones.py:79` reconoce el `ProtectedError`.
- `excepciones.py:92` responde **409 Conflict** con el motivo: *"No se puede eliminar el evento "…": tiene 4 torneos asociados."*

El manejador se activa en `backend/config/settings.py:166`. Lo mismo pasa con Torneo → Disciplina (`models.py:103`), y la colección lo prueba en `00_Casos_Clave/09 Borrar disciplina con torneos`.

Para comparar con los otros tipos de `on_delete`, la tabla completa está en `docs/modelo-datos.md`:
- **CASCADE** (Inscripcion → Torneo): sin torneo, la inscripción no tiene sentido.
- **RESTRICT** (Partida → Inscripcion): no deja borrar una inscripción que ya jugó, pero sí el torneo entero.
- **SET_NULL** (Partida → Espacio): si se retira una mesa, la partida queda sin mesa.

## 2. ¿Por qué el front no se conecta directamente a MySQL?

- **Seguridad:** el código del front corre en el navegador de cualquiera. Si tuviera la clave de MySQL, cualquiera podría leerla con F12 y conectarse a la base. Las credenciales viven solo en `backend/.env` y se leen en `backend/config/settings.py:97`.
- **Las reglas están en un solo lugar:** las validaciones (RUT con módulo 11, cupo, un jugador no puede estar en dos mesas…) están en los serializers. Si el front fuera directo a la base, se las saltaría, y la app tendría que repetirlas.
- **Un solo contrato para todos:** front, app y Bruno hablan el mismo idioma (HTTP + JSON). Lo que crea la app aparece en el front.
- **Técnico:** un navegador no puede abrir una conexión TCP a MySQL; solo hace peticiones HTTP.

En el código: lo único que el front sabe del backend es su URL, en `frontend/src/config.js:4`, y todas las peticiones pasan por un solo `fetch` en `frontend/src/api.js:95`. Ver `docs/arquitectura.md`.

## 3. ¿Qué hace el serializer de Partida antes de guardar?

`PartidaSerializer` (`backend/torneos/serializers.py:470`). Primero DRF revisa los tipos y que los ids existan (`torneo`, `jugador_a`…). Después corre `validate()` (`serializers.py:520`), que combina lo que llega con lo que ya estaba guardado (`valor_actual`, `serializers.py:36`), en seis pasos:

1. **Lo que ya no se puede tocar** (`:523`): una partida finalizada no se edita (se corrige su resultado), y no se puede mover a otro torneo ni a otra ronda.
2. **Los jugadores** (`:543`): A ≠ B. Al crear, B es obligatorio (los *bye* solo los crean las acciones). Los jugadores solo cambian mientras la partida está pendiente.
3. **El torneo** (`:564`): tiene que ser de enfrentamiento y estar en curso. La ronda se toma de la ronda actual.
4. **Las inscripciones** (`:581`): las dos tienen que ser **de ese mismo torneo** y estar confirmadas.
5. **El espacio** (`:595`): tiene que estar activo y aceptar la disciplina del torneo (relación M2M Espacio ↔ Disciplina).
6. **Los estados** (`:607`): solo avanzan, pendiente → llamada → en juego; `finalizada` la pone únicamente el resultado.
   - Al llamar o jugar, `_validar_ocupacion()` (`:628`, llamado en `:621`) exige un espacio libre y que **ningún jugador esté llamado o jugando en otra partida, aunque sea de otro torneo**.
   - Al pasar a "en juego", la API pone `hora_inicio` (`:624`).

Si algo falla, responde **400** con el error en el campo que corresponde (`{"jugador_b": ["Un jugador no puede jugar contra sí mismo."]}`), y no se guarda nada.

## 4. ¿Qué genera `/api/partidas/5/` y dónde se registra?

**Dónde se registra:**
1. `backend/config/urls.py:13` monta `api/` con `include("torneos.urls")`.
2. `backend/torneos/urls.py:21` registra `router.register("partidas", views.PartidaViewSet)`.
3. El `DefaultRouter` crea dos rutas:
   - `partidas/` → `list` (GET) y `create` (POST).
   - `partidas/<pk>/` → `retrieve` (GET), `update` (PUT), `partial_update` (PATCH) y `destroy` (DELETE).

**Qué pasa con un GET:**
1. `PartidaViewSet` (`backend/torneos/views.py:760`) ejecuta `retrieve`, que hereda de `ModelViewSet`.
2. `get_object()` busca el id 5 dentro de `get_queryset()` (`views.py:774`), que trae con `select_related` el torneo, el espacio y los nombres de los jugadores.
3. Si no existe, responde **404** automáticamente.
4. Si existe, lo convierte a JSON con `PartidaSerializer` (`serializers.py:470`).

Con el fixture, la partida 5 es Valentina vs Benjamín en la ronda 1 del ajedrez. Quedó en tablas:

```json
{
  "id": 5,
  "torneo": 2,
  "torneo_nombre": "Ajedrez Rápido 15+10",
  "ronda": 1,
  "espacio": 2,
  "espacio_nombre": "Mesa Hall 2",
  "jugador_a": 7,
  "jugador_a_nombre": "Valentina Muñoz Díaz",
  "jugador_b": 8,
  "jugador_b_nombre": "Benjamín Soto Ruiz",
  "es_bye": false,
  "hora_programada": "2026-11-26T09:30:00-03:00",
  "estado": "finalizada",
  "hora_inicio": "2026-11-26T09:30:00-03:00",
  "hora_fin": "2026-11-26T09:58:00-03:00",
  "ganador_nombre": "Empate"
}
```

Las fechas cambian según el día en que se corrió `cargar_demo`.
- **Escritura con ids, lectura con nombres planos:** `jugador_a: 7` es la *inscripción* 7, y `jugador_a_nombre` sale de `source="jugador_a.participante.nombre_completo"`.
- `ganador_nombre` y `es_bye` son `SerializerMethodField`.

## 5. PUT vs PATCH (el front usa PATCH)

- **PUT** reemplaza el registro completo: hay que enviar **todos** los campos obligatorios. Si falta uno, DRF responde 400 *"Este campo es requerido."*
- **PATCH** es una actualización parcial: se envían **solo** los campos que cambian.

**El front usa PATCH:**
- `frontend/src/api.js:145`: `editar` → `metodo: "PATCH"`.
- El formulario genérico compara con los valores originales y manda **solo lo que cambió** (`frontend/src/componentes/Formulario.jsx:33`).
- Ejemplo: al cambiar el nombre de un evento, viaja únicamente `{"nombre": "…"}`.

**PATCH también se valida completo:** en `validate()`, los serializers combinan lo que llega con lo que ya estaba guardado (`valor_actual`, `serializers.py:36`).
- Ejemplo: en `EventoSerializer.validate` (`serializers.py:134`), un PATCH con solo `fecha_fin` se compara contra la `fecha_inicio` guardada.
- Lo prueban `test_patch_parcial_se_valida_con_lo_guardado` (`backend/torneos/tests/test_api.py:133`) y Bruno en `01_Eventos/06`.

En Bruno, cada carpeta de la 01 a la 09 tiene un PUT y un PATCH, para mostrar la diferencia.

## 6. ¿Cuándo 404, cuándo 400 y cuándo 409?

| Código | Significa | Ejemplo en TorneoHub | Dónde se genera |
|---|---|---|---|
| **404** Not Found | El recurso no existe | `GET /api/partidas/999999/`, o un RUT válido que nadie inscribió | `get_object()` de DRF; `NotFound` en `por_rut` (`views.py:579`) |
| **400** Bad Request | Lo que envió el cliente no es válido | RUT con dígito verificador malo; inscripción repetida; iniciar un torneo que no tiene las inscripciones abiertas | Serializers (`validate_rut`, `serializers.py:338`); `ErrorNegocio` en las acciones (`excepciones.py:19`) |
| **409** Conflict | La petición es válida, pero choca con el estado de la base | Borrar Ajedrez, que tiene torneos (PROTECT), o una inscripción que ya jugó (RESTRICT) | Manejador propio: `excepciones.py:79-92` |

**Nunca 500 por un dato del usuario:** si algo se escapa y choca con una restricción de la base (`IntegrityError`), el manejador responde 400 (`excepciones.py:94`).

El front distingue estos tipos en `frontend/src/api.js:126`. Además separa el caso de **API caída** (`api.js:104`): ahí no hay código HTTP porque no hubo respuesta, y se muestra el banner rojo.

## 7. ¿Por qué hay CORS para el front pero no para la app nativa?

**CORS es una regla del navegador.** Una página cargada desde `http://localhost:5173` que quiere leer la respuesta de `http://127.0.0.1:8000` está pidiendo a otro *origen* (otro puerto u otro host). El navegador lo bloquea, a menos que el servidor responda con `Access-Control-Allow-Origin` para ese origen.

En el backend:
- `django-cors-headers` está instalado (`settings.py:58`), con su middleware antes de `CommonMiddleware` (`settings.py:67`).
- Solo se permiten los orígenes del front (`settings.py:147`, desde `CORS_ALLOWED_ORIGINS` del `.env`).
- **Nunca** `CORS_ALLOW_ALL_ORIGINS = True`: eso permitiría que cualquier página web usara nuestra API desde el navegador de un visitante.

La **app de Expo no es un navegador**: el `fetch` de React Native no aplica la política de mismo origen, así que no hay nada que permitir (`movil/src/api.js:8`). Por la misma razón, Bruno tampoco necesita CORS.

## 8. ¿Por qué la app no puede usar `127.0.0.1`?

`127.0.0.1` (localhost) significa **"este mismo equipo"**. En el teléfono, esa dirección es el propio teléfono, y ahí no hay ningún Django. Por eso la app apunta a la IP del PC en la Wi-Fi: `movil/src/config.js:10`, por ejemplo `http://192.168.1.10:8000/api`.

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
- **Cambiar en el caso 03 el RUT inválido por uno válido:** la API responde 201 en vez de 400 y la aserción falla. Ojo: deja creado ese participante, así que después hay que borrarlo.

**La colección es repetible:** crea sus propios datos (los RUT se generan con dígito verificador válido en un *pre-request*), los encadena con `bru.setVar` y los borra al final. Por eso pasa entera **cada vez** que se corre, y nunca borra registros del fixture.

## 10. ¿De qué modelo y campo sale cada dato del JSON del tablero?

`GET /api/tablero/?evento=4` → `TableroView.get` (`backend/torneos/views.py:894`).

| Dato del JSON | Modelo y campo | Cómo se obtiene |
|---|---|---|
| `evento.id`, `nombre`, `sede`, `estado` | `Evento` | `get_object_or_404(Evento, pk=…)` |
| `generado_en` | — (no viene de la base) | `timezone.now()` en hora de Chile (`views.py:945`) |
| `en_juego[]` | `Partida` con `estado="en_juego"` del evento | `views.py:903`, serializado con `PartidaSerializer` (`views.py:946`) |
| `llamados[]` | `Partida` con `estado="llamada"` | `views.py:904` y `views.py:947` |
| `…torneo_nombre` | `Torneo.nombre` | `source="torneo.nombre"` |
| `…espacio_nombre` | `Espacio.nombre` | `source="espacio.nombre"` |
| `…jugador_a_nombre` / `jugador_b_nombre` | `Partida.jugador_a` → `Inscripcion.participante` → `Participante.nombre_completo` | `source="jugador_a.participante.nombre_completo"` |
| `…ronda`, `hora_inicio`, `estado` | `Partida.ronda`, `Partida.hora_inicio`, `Partida.estado` | campos directos |
| `ultimos_resultados[]` | `ResultadoPartida` del evento, sin pases libres, los 10 últimos por `registrado_en` | `views.py:906`, serializado con `ResultadoPartidaSerializer` (`views.py:948`) |
| `…ganador_nombre` | `ResultadoPartida.ganador` → `Inscripcion` → `Participante.nombre_completo` (null = empate) | `source=` |
| `…puntaje_a`, `puntaje_b`, `registrado_por` | `ResultadoPartida` | campos directos |
| `rankings_marca[]` | `Torneo` por marca, en curso o finalizado, del evento | `views.py:920` |
| `…top[].participante_nombre` | `Inscripcion.participante.nombre_completo` (confirmadas y con `ronda_alcanzada ≥ ronda`) | `ranking_marca()` (`views.py:137`) |
| `…top[].intentos[].texto` | `Intento.tiempo_cs` + `Intento.penalizacion` | `marcas.texto_intento()` |
| `…top[].mejor`, `promedio`, `posicion` | **Calculados**, no se guardan | `marcas.resumen_competidor()` (`marcas.py:92`), `calcular_promedio()` (`marcas.py:36`), `ordenar_ranking()` |

El front pide este JSON **cada 5 segundos** (`frontend/src/paginas/Tablero.jsx:6` y `:35`). Es una sola petición con todo lo que muestra la pantalla del hall.

---

## Preguntas probables extra

- **¿Por qué `Partida` apunta a `Inscripcion` y no a `Participante`?** Porque así cualquier jugador de una partida está, por diseño, inscrito en ese torneo. Además, el serializer revisa que las dos inscripciones sean del mismo torneo (`serializers.py:581`).
- **¿Por qué `mysqlclient` y no PyMySQL?** Es el driver oficial que soporta Django. PyMySQL obliga a falsear la versión del driver.
- **¿Por qué no se usan `__date` ni `Trunc*`?** En MySQL de Windows faltan las tablas de zonas horarias y esos lookups fallan con `USE_TZ=True` (`settings.py:135`). Se filtra por rangos.
- **¿Cómo se calcula un Ao5?** Se descartan el mejor y el peor de 5 intentos y se promedian los 3 del medio. Dos DNF dan DNF. Un +2 suma 2 segundos. Está en `marcas.py:36`, con sus pruebas en `backend/torneos/tests/test_marcas.py`.
- **¿Cómo se arma el cuadro de eliminación?** La semilla 1 juega contra la última, la 2 contra la penúltima, y así. Si son impares, el *bye* es para la mejor semilla (`views.py:114`). El *bye* se crea primero, así en la ronda siguiente los ganadores se vuelven a cruzar mejor contra peor.
- **¿Por qué polling y no WebSockets?** Los WebSockets estaban fuera de alcance. Un GET cada 5 s a un solo endpoint es simple, se puede explicar y basta para un hall.
- **¿Qué pasa si se cae Django en plena demo?**
  - En el front aparece el banner rojo y se vacían los datos (`frontend/src/useDatos.js:43`). El panel lo detecta aunque nadie haga clic, porque consulta a la API cada 10 s (`frontend/src/componentes/Layout.jsx:21`).
  - El tablero muestra "Sin conexión" y la app muestra su franja roja.
  - Todo se recarga solo cuando la API vuelve.
- **¿Cómo se corren las pruebas?** `python manage.py test torneos`: 35 tests (12 de marcas y 23 de API).

---

## Guion de la demo (5 minutos)

**Antes de empezar:**
1. Conectar el PC a la red del docente y ver la IP (`ipconfig` o `ip -4 addr`).
2. Poner esa IP en `backend/.env` (`ALLOWED_HOSTS`) y en `movil/src/config.js`.
3. Preparar los datos y levantar Django: `python manage.py cargar_demo` y `python manage.py runserver 0.0.0.0:8000`.
4. Levantar el front con `npm run dev` y abrir dos pestañas: el panel (`localhost:5173/torneos?evento=4`) y el tablero (`localhost:5173/tablero/4`), este último en el proyector.
5. Levantar la app con `npx expo start` y abrirla en el teléfono con Expo Go. Escribir el nombre del juez.
6. Tener Bruno abierto con el entorno Local.

| Tiempo | Qué se muestra | Qué se dice |
|---|---|---|
| 0:00 – 0:30 | `docs/arquitectura.md` | El problema: varios torneos el mismo día, mesas y jugadores compartidos, resultados a mano. La solución: una API con tres clientes, y solo el backend toca la base. |
| 0:30 – 1:30 | **Front:** torneos de la jornada 4 → detalle del Cubo 3x3 (ranking Ao5) → Partidas (kanban) | Enfrentamiento y marca en un solo sistema. Crear un participante con RUT `12.345.678-K` → error **400 al lado del campo**. Borrar la disciplina Ajedrez → **409** con el motivo. |
| 1:30 – 2:45 | **Demo E2:** teléfono (Juez) + tablero en el proyector | Partidas → Mesa Hall 1 → "Gana Camila Rojas Soto" → en menos de 5 s aparece en "Últimos resultados". Cubo → Josefa → intento 3 (`1234` + `+2`) → el ranking del tablero cambia solo. Pestaña Jugador con el RUT `15.314.187-8` → Valentina ve en amarillo que la llaman a la Mesa Hall 2. |
| 2:45 – 3:30 | **Bruno:** Runner de toda la colección | 142 peticiones, todas en verde. Abrir el caso `09` y explicar la aserción. Se puede correr dos veces seguidas porque crea y borra sus propios datos. |
| 3:30 – 4:15 | **Apagar Django** (Ctrl+C) | Banner rojo en el panel, "Sin conexión" en el tablero, franja roja en la app, y sin datos viejos en pantalla. Levantar Django de nuevo → todo vuelve solo. |
| 4:15 – 5:00 | **Código:** `PartidaSerializer.validate` y `models.py` (on_delete) | La regla "un jugador no puede estar en dos mesas a la vez, aunque sea de otro torneo" y la diferencia entre PROTECT y RESTRICT. Cierre. |

**Plan B:**
- Si la Wi-Fi del docente no deja que el teléfono vea al PC, usar el hotspot de un teléfono para los dos.
- Si la app falla, el resultado se carga desde el kanban del front: botón "Gana A".

---

## Checklist antes de entregar

Revisado contra las reglas del prompt:

| Regla | Estado | Dónde se ve |
|---|---|---|
| Solo el backend toca la BD; el front y la app no tienen credenciales | ✅ | `frontend/src/config.js`, `movil/src/config.js`: solo la URL de la API |
| 7 o más modelos con 5 o más campos, todos relacionados | ✅ 9 modelos | Tabla en `docs/modelo-datos.md` |
| CRUD completo de los 9 modelos y raíz navegable en `/api/` | ✅ | `torneos/urls.py:15-23`; Bruno carpetas 01 a 09 |
| Un dato inválido da 400 y nunca 500, incluido el borrado bloqueado | ✅ 409 / 400 | `excepciones.py`; tests y Bruno |
| El front muestra un error, no datos, con Django apagado | ✅ | Banner + `useDatos.js:43` |
| La app consume la misma API; lo que crea aparece en el front | ✅ | Demo E2 |
| Bruno cubre todos los endpoints, con 4 o más casos con aserciones, y pasa siempre | ✅ 142 peticiones, todas con aserciones | `coleccion/TorneoHub` |
| Repo con README, `.env.example`, `fixtures/datos.json`, `.gitignore` y `.gitattributes` | ✅ | Raíz y `backend/` |
| Nada exclusivo de Windows; comandos en PowerShell y bash | ✅ | README |
| Tests automáticos en verde | ✅ 35 tests | `python manage.py test torneos` |
| Integrantes y qué hizo cada uno en el README | ⬜ **Completar** | README, sección Integrantes |
| Probado en la torre con Windows (git pull → migrate → loaddata → front → app → Bruno) | ⬜ **Pendiente** | — |
| Colección corrida **dos veces seguidas** el día de la entrega | ⬜ **Pendiente** | — |
