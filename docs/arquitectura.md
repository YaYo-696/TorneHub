# Arquitectura de TorneoHub Campus

Todo vive en **un solo proyecto de Django**. La API (app `torneos`) es la única que toca la base de datos. El panel, el tablero y la app móvil son páginas que Django entrega, pero que piden los datos a la API por HTTP + JSON con `fetch`, igual que Bruno.

```mermaid
flowchart LR
    subgraph Clientes
        PANEL["Panel del organizador<br/>web/ (navegador del PC)"]
        TABLERO["Tablero del hall<br/>web/tablero (proyector)"]
        PANTALLAS["Pantallas de TV<br/>web/tv (una por mesa, juego o entrada)"]
        APP["App móvil por rol<br/>movil/ (PWA en el teléfono)"]
        BRUNO["Bruno<br/>coleccion/TorneoHub"]
    end
    subgraph Django["Proyecto Django (config/)"]
        API["API REST · DRF<br/>torneos/ (ViewSets, serializers, acciones)"]
    end
    BD[("MySQL 8 / MariaDB")]

    PANEL -- "fetch /api/ (JSON)" --> API
    TABLERO -- "GET /api/tablero/ cada 5 s" --> API
    PANTALLAS -- "GET /api/pantallas/{id}/vista/ cada 5 s" --> API
    APP -- "fetch /api/ (JSON)" --> API
    BRUNO -- "HTTP /api/" --> API
    API -- "ORM de Django (PyMySQL)" --> BD
```

No hay ninguna flecha del panel, del tablero ni de la app hacia la base de datos: no tienen credenciales, cadena de conexión ni driver.

## Capas de la API

```mermaid
flowchart TB
    URL["torneos/urls.py<br/>DefaultRouter (10 recursos) + path('tablero/')"] --> VISTAS["torneos/views.py<br/>ModelViewSet por modelo + @action + TableroView"]
    VISTAS --> SER["torneos/serializers.py<br/>validate() con las reglas de negocio"]
    VISTAS --> SERV["torneos/servicios.py<br/>iniciar, rondas, check-in, rankings, duelos"]
    SERV --> MARCAS["torneos/marcas.py<br/>cálculo de marcas (funciones puras)"]
    SER --> MOD["torneos/models.py<br/>10 modelos"]
    SERV --> MOD
    VISTAS -. errores .-> EXC["torneos/excepciones.py<br/>409 en borrados bloqueados, nunca 500"]
```

## Cómo se ve cuando Django está apagado

`web/templates/web/sw.js` es un *service worker*. Guarda una copia de las pantallas y de los archivos estáticos, pero **nunca** de las respuestas de `/api/`. Si el servidor se apaga:

1. La pantalla se carga desde la copia guardada.
2. `api()` en `web/static/comun/api.js` no logra conectarse, así que muestra el banner rojo **"No hay conexión con la API"**.
3. Cada pantalla vacía sus datos: nunca se muestran datos viejos.

Con la pantalla ya abierta pasa lo mismo: cada 10 s `vigilarConexion()` pregunta a la raíz de la API si sigue viva. Si no responde, aparece el banner y se vacían los datos; cuando vuelve, la pantalla se recarga sola.

> El *service worker* solo funciona en `localhost` o con HTTPS. En el teléfono por `http://<IP>` la app funciona igual y se puede agregar a la pantalla de inicio. Lo único que no tiene es la copia sin conexión: si el servidor se cae, el navegador muestra su propio error al recargar, y con la pantalla abierta aparece el aviso "Sin conexión con el servidor".
