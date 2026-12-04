# Arquitectura — TorneoHub Campus

## Componentes

```mermaid
flowchart LR
    WEB["Front web<br/>React + Vite<br/>localhost:5173"]
    APP["App móvil (APK Android)<br/>Expo · React Native<br/>teléfono en la Wi-Fi"]
    BRUNO["Colección Bruno<br/>coleccion/TorneoHub"]
    API["API REST<br/>Django 5.2 + DRF<br/>:8000/api/"]
    BD[("MySQL 8 / MariaDB<br/>base torneohub")]

    WEB -- "HTTP + JSON<br/>fetch (con CORS)" --> API
    APP -- "HTTP + JSON<br/>fetch (sin CORS)" --> API
    BRUNO -- "HTTP + JSON" --> API
    API -- "ORM de Django<br/>mysqlclient" --> BD
```

**La regla central: solo el backend toca la base de datos.** Ni el front ni la app tienen credenciales, cadenas de conexión ni drivers de MySQL. Lo único que conocen es la URL de la API:

| Cliente | Dónde está la URL | Valor |
|---|---|---|
| Front web | `frontend/src/config.js` | `VITE_API_URL` o `http://127.0.0.1:8000/api` |
| App móvil | `movil/src/config.js` | `http://<IP-del-PC>:8000/api` |
| Bruno | `coleccion/TorneoHub/environments/` | `Local` (127.0.0.1) y `Red` (IP del PC) |

Las credenciales de MySQL viven solo en `backend/.env`, que no se sube al repo. `config/settings.py` las lee con `python-dotenv`.

## Capas del backend

```mermaid
flowchart TB
    URL["config/urls.py → torneos/urls.py<br/>DefaultRouter (9 recursos) + path('tablero/')"]
    ACC["torneos/acceso.py<br/>RUT + PIN → token firmado · TokenDeSesion"]
    VISTA["torneos/views.py<br/>9 ModelViewSet + @action + TableroView (APIView)"]
    SER["torneos/serializers.py<br/>validate_campo / validate: reglas de negocio"]
    NEG["torneos/logica.py<br/>rondas · pareos suizos · despacho de mesas · siguiente paso"]
    LOGICA["torneos/marcas.py<br/>Regla configurable · ranking · duelos (funciones puras)"]
    MOD["torneos/models.py<br/>9 modelos · on_delete · restricciones"]
    EXC["torneos/excepciones.py<br/>409 / 400 en vez de 500"]
    BD[("MySQL / MariaDB")]

    URL --> VISTA
    ACC -. "request.user" .-> VISTA
    VISTA --> SER
    VISTA --> NEG
    SER --> NEG
    NEG --> LOGICA
    NEG --> MOD
    SER --> MOD
    MOD --> BD
    VISTA -. "errores" .-> EXC
```

- **URLs:** el `DefaultRouter` crea `lista/` y `lista/<id>/` para cada ViewSet, más las `@action`. El tablero se conecta a mano con `path()`, para mostrar que las dos formas conviven.
- **Vistas:** filtros en `get_queryset()`, reglas de borrado en `perform_destroy()` y operaciones de negocio con `@action`: el panel del organizador (`panel`, `despachar`), la cola del juez (`trabajo_juez`), el portero (`asistencia`, `registrar_ingreso`, `anular_ingreso`), los torneos (`iniciar`, `siguiente_ronda`, `finalizar`, `generar_pareos`, `inscribir`, `tabla`), la entrada a la app (`acceso`), `por_rut`, `agenda` y `check_in`.
- **Lógica (`logica.py`):** lo que hacen las acciones por dentro, sin HTTP: armar las rondas (eliminación por semillas, por puntos con sistema suizo sin revanchas), el **despacho** que llama a la mesa la siguiente partida cuando una se libera, la ocupación de mesas y jugadores entre torneos, las tablas y el siguiente paso de cada torneo.
- **Acceso (`acceso.py`):** los jueces y porteros entran a la app con RUT + PIN (guardado con hash) y reciben un token firmado con la `SECRET_KEY` que vence en 12 horas. `TokenDeSesion` lo convierte en `request.user`: así `registrado_por` se llena solo y un jugador no puede registrar resultados.
- **Serializers:** cada regla de negocio está en `validate_<campo>()` o en `validate()`. Combinan lo que llega con lo que ya estaba guardado (`valor_actual`), así un PATCH parcial se valida igual que un POST.
- **Marcas:** `marcas.py` no conoce ninguna disciplina. Recibe una `Regla` armada con la configuración de la disciplina (gana la menor o la mayor, decimales, penalización) y la del torneo (intentos y descartes), y con eso calcula la marca, ordena el ranking y decide un duelo. Por eso cualquier formato (eliminación, por puntos o ranking) sirve para una disciplina por marcas.
- **Errores:** formato estándar de DRF (`{"campo": ["mensaje"]}`). Un borrado bloqueado por una relación responde 409, y un choque con la BD responde 400. Nunca 500.

## Flujo de la demo: del teléfono al tablero

```mermaid
sequenceDiagram
    actor Juez as Juez (app)
    participant API as API Django
    participant BD as MySQL
    participant Tablero as Tablero (front)

    Juez->>API: POST /api/resultados/ {partida, ganador}<br/>Authorization: Bearer <token>
    API->>API: TokenDeSesion → request.user = la jueza<br/>ResultadoPartidaSerializer.validate()<br/>(partida en juego, ganador de la partida…)
    API->>BD: INSERT resultado (registrado_por = la jueza)<br/>+ UPDATE partida → finalizada<br/>+ despacho: la siguiente partida → llamada a esa mesa<br/>(misma transacción)
    API-->>Juez: 201 Created
    loop cada 5 s (polling)
        Tablero->>API: GET /api/tablero/?evento=4
        API->>BD: partidas, resultados, intentos del evento
        API-->>Tablero: 200 JSON
    end
    Note over Tablero: El resultado aparece en "Últimos resultados"<br/>y la siguiente partida en "Llamados", en menos de 5 s
```

En un duelo de una disciplina por marcas el juez no envía el resultado: envía intentos (`POST /api/intentos/` con su `partida`). Cuando los dos jugadores completan sus intentos, `decidir_por_marcas()` registra el resultado en la misma transacción y la partida queda finalizada; desde ahí el flujo hacia el tablero es el mismo. Solo un empate total de marcas lo resuelve el juez con `POST /api/resultados/`.

No se usan WebSockets (están fuera de alcance): el tablero, el centro de control y la cola del juez preguntan cada 5 s; la agenda del jugador y la lista del portero, cada 10 s.

## Red el día de la presentación

```mermaid
flowchart LR
    subgraph PC["PC (Windows o Linux) · IP 192.168.x.x"]
        DJ["Django<br/>runserver 0.0.0.0:8000"]
        VITE["Vite<br/>localhost:5173"]
        BD[("MySQL")]
    end
    TEL["Teléfono con la APK TorneoHub<br/>misma Wi-Fi"]
    PROY["Navegador del proyector<br/>/tablero/4"]

    TEL -- "API: http://192.168.x.x:8000/api" --> DJ
    PROY --> VITE
    VITE -. "el navegador llama a la API" .-> DJ
    DJ --> BD
```

- Django escucha en `0.0.0.0` para aceptar conexiones desde la red, y la IP del PC va en `ALLOWED_HOSTS` (`backend/.env`).
- `CORS_ALLOWED_ORIGINS` tiene solo los orígenes del front. Nunca `CORS_ALLOW_ALL_ORIGINS = True`.
- El teléfono no puede usar `127.0.0.1`, que para él es el propio teléfono: usa la IP del PC, que se escribe en la entrada de la APK (**Servidor**) y queda guardada en el teléfono. La APK ya trae todo su código: no necesita Expo ni el puerto 8081 (eso es solo para desarrollar con Expo Go).
