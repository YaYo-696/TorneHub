# Arquitectura — TorneoHub Campus

## Componentes

```mermaid
flowchart LR
    WEB["Front web<br/>React + Vite<br/>localhost:5173"]
    APP["App móvil<br/>Expo · React Native<br/>teléfono en la Wi-Fi"]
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
    VISTA["torneos/views.py<br/>9 ModelViewSet + @action + TableroView (APIView)"]
    SER["torneos/serializers.py<br/>validate_campo / validate: reglas de negocio"]
    LOGICA["torneos/marcas.py<br/>Ao5 · Mo3 · ranking (funciones puras)"]
    MOD["torneos/models.py<br/>9 modelos · on_delete · restricciones"]
    EXC["torneos/excepciones.py<br/>409 / 400 en vez de 500"]
    BD[("MySQL / MariaDB")]

    URL --> VISTA
    VISTA --> SER
    VISTA --> LOGICA
    SER --> MOD
    MOD --> BD
    VISTA -. "errores" .-> EXC
```

- **URLs:** el `DefaultRouter` crea `lista/` y `lista/<id>/` para cada ViewSet, más las `@action`. El tablero se conecta a mano con `path()`, para mostrar que las dos formas conviven.
- **Vistas:** filtros en `get_queryset()`, reglas de borrado en `perform_destroy()` y operaciones de negocio con `@action` (`iniciar`, `siguiente_ronda`, `finalizar`, `tabla`, `check_in`, `por_rut`, `agenda`).
- **Serializers:** cada regla de negocio está en `validate_<campo>()` o en `validate()`. Combinan lo que llega con lo que ya estaba guardado (`valor_actual`), así un PATCH parcial se valida igual que un POST.
- **Errores:** formato estándar de DRF (`{"campo": ["mensaje"]}`). Un borrado bloqueado por una relación responde 409, y un choque con la BD responde 400. Nunca 500.

## Flujo de la demo: del teléfono al tablero

```mermaid
sequenceDiagram
    actor Juez as Juez (app)
    participant API as API Django
    participant BD as MySQL
    participant Tablero as Tablero (front)

    Juez->>API: POST /api/resultados/ {partida, ganador, registrado_por}
    API->>API: ResultadoPartidaSerializer.validate()<br/>(partida en juego, ganador de la partida…)
    API->>BD: INSERT resultado + UPDATE partida → finalizada<br/>(misma transacción)
    API-->>Juez: 201 Created
    loop cada 5 s (polling)
        Tablero->>API: GET /api/tablero/?evento=4
        API->>BD: partidas, resultados, intentos del evento
        API-->>Tablero: 200 JSON
    end
    Note over Tablero: El resultado aparece en<br/>"Últimos resultados" en menos de 5 s
```

No se usan WebSockets (están fuera de alcance): el tablero pregunta cada 5 s y la app cada 10 s.

## Red el día de la presentación

```mermaid
flowchart LR
    subgraph PC["PC (Windows o Linux) · IP 192.168.x.x"]
        DJ["Django<br/>runserver 0.0.0.0:8000"]
        VITE["Vite<br/>localhost:5173"]
        METRO["Expo / Metro<br/>:8081"]
        BD[("MySQL")]
    end
    TEL["Teléfono con Expo Go<br/>misma Wi-Fi"]
    PROY["Navegador del proyector<br/>/tablero/4"]

    TEL -- "carga la app" --> METRO
    TEL -- "API: http://192.168.x.x:8000/api" --> DJ
    PROY --> VITE
    VITE -. "el navegador llama a la API" .-> DJ
    DJ --> BD
```

- Django escucha en `0.0.0.0` para aceptar conexiones desde la red, y la IP del PC va en `ALLOWED_HOSTS` (`backend/.env`).
- `CORS_ALLOWED_ORIGINS` tiene solo los orígenes del front. Nunca `CORS_ALLOW_ALL_ORIGINS = True`.
- El teléfono no puede usar `127.0.0.1`, que para él es el propio teléfono: usa la IP del PC.
