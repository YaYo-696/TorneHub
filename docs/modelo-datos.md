# Modelo de datos — TorneoHub Campus

App `torneos`, **9 modelos** (`backend/torneos/models.py`), todos relacionados entre sí. La rúbrica pide 7 o más modelos con 5 o más campos cada uno (sin contar `id`):

| Modelo | Campos propios (sin `id`) | Cantidad |
|---|---|---|
| `Evento` | nombre, sede, fecha_inicio, fecha_fin, descripcion, estado | 6 |
| `Disciplina` | nombre, tipo_competencia, permite_empate, formato_marca, reglas, activa | 6 |
| `Torneo` | evento, disciplina, nombre, formato, cupo_maximo, estado, ronda_actual, clasifican_por_ronda | 8 |
| `Participante` | nombre_completo, rut, correo, carrera, alias, telefono, activo | 7 |
| `Inscripcion` | torneo, participante, estado, check_in, semilla, ronda_alcanzada, fecha_inscripcion | 7 |
| `Espacio` | nombre, ubicacion, tipo, activo, observaciones, disciplinas (M2M) | 6 |
| `Partida` | torneo, ronda, espacio, jugador_a, jugador_b, hora_programada, estado, hora_inicio, hora_fin | 9 |
| `ResultadoPartida` | partida, puntaje_a, puntaje_b, ganador, registrado_por, registrado_en, observaciones | 7 |
| `Intento` | inscripcion, ronda, numero, tiempo_cs, penalizacion, registrado_por, registrado_en | 7 |

## Diagrama entidad-relación

```mermaid
erDiagram
    EVENTO ||--o{ TORNEO : "agrupa (PROTECT)"
    DISCIPLINA ||--o{ TORNEO : "da las reglas (PROTECT)"
    DISCIPLINA }o--o{ ESPACIO : "se juega en (M2M)"
    TORNEO ||--o{ INSCRIPCION : "tiene (CASCADE)"
    PARTICIPANTE ||--o{ INSCRIPCION : "se inscribe (PROTECT)"
    TORNEO ||--o{ PARTIDA : "tiene (CASCADE)"
    ESPACIO |o--o{ PARTIDA : "se juega en (SET_NULL)"
    INSCRIPCION ||--o{ PARTIDA : "jugador_a (RESTRICT)"
    INSCRIPCION |o--o{ PARTIDA : "jugador_b (RESTRICT)"
    PARTIDA ||--o| RESULTADO_PARTIDA : "tiene (CASCADE)"
    INSCRIPCION |o--o{ RESULTADO_PARTIDA : "ganador (RESTRICT)"
    INSCRIPCION ||--o{ INTENTO : "registra (CASCADE)"

    EVENTO {
        bigint id PK
        varchar nombre
        varchar sede "default INACAP Puerto Montt"
        datetime fecha_inicio
        datetime fecha_fin "posterior a fecha_inicio"
        text descripcion
        varchar estado "planificado, en_curso, finalizado"
    }
    DISCIPLINA {
        bigint id PK
        varchar nombre UK
        varchar tipo_competencia "enfrentamiento, marca"
        bool permite_empate
        varchar formato_marca "ao5, mo3 o null"
        text reglas
        bool activa
    }
    TORNEO {
        bigint id PK
        bigint evento_id FK
        bigint disciplina_id FK
        varchar nombre
        varchar formato "eliminacion_directa, por_puntos, por_marca"
        int cupo_maximo "2 o más"
        varchar estado "borrador, inscripciones_abiertas, en_curso, finalizado"
        int ronda_actual "solo lectura en la API"
        int clasifican_por_ronda "solo por_marca"
    }
    PARTICIPANTE {
        bigint id PK
        varchar nombre_completo
        varchar rut UK "normalizado 12345678-K"
        varchar correo UK
        varchar carrera
        varchar alias
        varchar telefono
        bool activo
    }
    INSCRIPCION {
        bigint id PK
        bigint torneo_id FK
        bigint participante_id FK
        varchar estado "pendiente, confirmada, cancelada"
        bool check_in
        int semilla "null"
        int ronda_alcanzada
        datetime fecha_inscripcion
    }
    ESPACIO {
        bigint id PK
        varchar nombre UK
        varchar ubicacion
        varchar tipo "mesa, estacion_cubo, consola, tablero, otro"
        bool activo
        text observaciones
    }
    PARTIDA {
        bigint id PK
        bigint torneo_id FK
        int ronda
        bigint espacio_id FK "null"
        bigint jugador_a_id FK
        bigint jugador_b_id FK "null es bye"
        datetime hora_programada
        varchar estado "pendiente, llamada, en_juego, finalizada"
        datetime hora_inicio "la pone la API"
        datetime hora_fin "la pone la API"
    }
    RESULTADO_PARTIDA {
        bigint id PK
        bigint partida_id FK "OneToOne"
        int puntaje_a
        int puntaje_b
        bigint ganador_id FK "null es empate"
        varchar registrado_por
        datetime registrado_en
        text observaciones
    }
    INTENTO {
        bigint id PK
        bigint inscripcion_id FK
        int ronda
        int numero "1 a 5 en Ao5, 1 a 3 en Mo3"
        int tiempo_cs "centésimas, null si DNF"
        varchar penalizacion "ninguna, mas_dos, dnf"
        varchar registrado_por
        datetime registrado_en
    }
```

## Restricciones

| Dónde | Restricción | Para qué |
|---|---|---|
| `Inscripcion` | única (`torneo`, `participante`) | Una persona no se inscribe dos veces en el mismo torneo. El serializer da antes un mensaje propio. |
| `Intento` | única (`inscripcion`, `ronda`, `numero`) | No hay dos "intento 3" del mismo competidor en la misma ronda. |
| `Participante` | `rut` y `correo` únicos | El RUT se valida con módulo 11 y se guarda normalizado. |
| `Disciplina`, `Espacio` | `nombre` único | Catálogos sin duplicados. |
| `ResultadoPartida` | `partida` OneToOne | Una partida tiene un solo resultado. |

**Los jugadores de una partida apuntan a `Inscripcion`, no a `Participante`.** Así, cualquier jugador de una partida está, por diseño, inscrito en ese torneo. Además, el serializer revisa que las dos inscripciones sean de ese mismo torneo y estén confirmadas.

## Por qué cada `on_delete`

| Relación | `on_delete` | Línea | Por qué |
|---|---|---|---|
| Torneo → Evento | **PROTECT** | `models.py:100` | No se puede borrar un evento que tiene historial de torneos. La API responde **409** con el motivo. |
| Torneo → Disciplina | **PROTECT** | `models.py:103` | Un catálogo con torneos no se borra; para sacarlo de circulación se marca `activa=False`. |
| Inscripcion → Participante | **PROTECT** | `models.py:157` | No se borra a una persona con inscripciones; se marca `activo=False`. |
| Inscripcion → Torneo | **CASCADE** | `models.py:154` | Una inscripción no tiene sentido sin su torneo. |
| Partida → Torneo | **CASCADE** | `models.py:223` | Una partida no tiene sentido sin su torneo. |
| ResultadoPartida → Partida | **CASCADE** | `models.py:269` | El resultado es parte de la partida. |
| Intento → Inscripcion | **CASCADE** | `models.py:304` | Los tiempos son del competidor en ese torneo. |
| Partida → Inscripcion (jugador_a, jugador_b) | **RESTRICT** | `models.py:234`, `models.py:239` | No deja borrar una inscripción suelta que ya jugó partidas (**409**), pero **sí** deja borrar el torneo completo, porque sus partidas caen en la misma cascada. |
| ResultadoPartida → ganador (Inscripcion) | **RESTRICT** | `models.py:275` | Igual que el anterior: el historial de resultados no queda huérfano. |
| Partida → Espacio | **SET_NULL** | `models.py:228` | Si se retira una mesa, la partida queda sin mesa asignada y se le asigna otra. |

### PROTECT vs RESTRICT, con un ejemplo

- `DELETE /api/inscripciones/<id>/` de alguien que ya jugó una partida → **409**. La partida la "sujeta" con RESTRICT.
- `DELETE /api/torneos/<id>/` → **204**. Django borra en cascada el torneo, sus inscripciones y sus partidas. Como la partida que sujetaba a la inscripción también cae en esa misma cascada, RESTRICT lo permite.
- Con **PROTECT** en vez de RESTRICT, borrar el torneo completo también fallaría. Esa es justamente la diferencia.

Lo prueba `test_borrar_inscripcion_que_ya_jugo_responde_409` en `backend/torneos/tests/test_api.py`.

## Campos que calcula la API (no se guardan)

| Campo | De dónde sale |
|---|---|
| `*_nombre` (`torneo_nombre`, `jugador_a_nombre`…) | `source=` en el serializer: se lee siguiendo las FK. |
| `inscritos_confirmados` (Torneo) | `annotate(Count(...))` en `TorneoViewSet.get_queryset()`. |
| `tiempo_texto` (Intento) | `SerializerMethodField` → `marcas.texto_intento()`. |
| `promedio`, `mejor`, `posicion` (rankings) | `marcas.resumen_competidor()` y `marcas.ordenar_ranking()`. |
| `es_bye`, `ganador_nombre` (Partida) | `SerializerMethodField`. |
| `campeon` (acciones y `tabla/`) | `campeon_de()` en `views.py`. |
