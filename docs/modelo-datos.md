# Modelo de datos

Son 10 modelos en `torneos/models.py`, todos relacionados entre sí y con 5 o más campos propios (sin contar `id`).

```mermaid
erDiagram
    EVENTO ||--o{ TORNEO : "agrupa (PROTECT)"
    DISCIPLINA ||--o{ TORNEO : "define reglas (PROTECT)"
    DISCIPLINA }o--o{ ESPACIO : "se juega en (M2M)"
    TORNEO ||--o{ INSCRIPCION : "tiene (CASCADE)"
    PARTICIPANTE ||--o{ INSCRIPCION : "se inscribe (PROTECT)"
    TORNEO ||--o{ PARTIDA : "tiene (CASCADE)"
    ESPACIO |o--o{ PARTIDA : "se juega en (SET_NULL)"
    INSCRIPCION ||--o{ PARTIDA : "jugador_a / jugador_b (RESTRICT)"
    PARTIDA ||--o| RESULTADOPARTIDA : "resultado (CASCADE)"
    INSCRIPCION |o--o{ RESULTADOPARTIDA : "ganador (RESTRICT)"
    INSCRIPCION ||--o{ INTENTO : "hace (CASCADE)"
    PARTIDA |o--o{ INTENTO : "duelo (CASCADE)"
    ESPACIO |o--o{ PANTALLA : "muestra mesa (SET_NULL)"
    TORNEO |o--o{ PANTALLA : "muestra juego (SET_NULL)"
    EVENTO |o--o{ PANTALLA : "muestra tablero (SET_NULL)"

    EVENTO {
        string nombre
        string sede
        datetime fecha_inicio
        datetime fecha_fin
        text descripcion
        string estado
    }
    DISCIPLINA {
        string nombre UK
        string tipo_competencia
        bool permite_empate
        bool gana_menor
        string unidad
        int decimales
        int penalizacion
        text reglas
        bool activa
    }
    TORNEO {
        string nombre
        string formato
        int cupo_maximo
        string estado
        int ronda_actual
        int clasifican_por_ronda
        int intentos
        int descartar_mejores
        int descartar_peores
    }
    PARTICIPANTE {
        string nombre_completo
        string rut UK
        string correo UK
        string rol
        string carrera
        string alias
        string telefono
        bool activo
    }
    INSCRIPCION {
        string estado
        bool check_in
        int semilla
        int ronda_alcanzada
        datetime fecha_inscripcion
    }
    ESPACIO {
        string nombre UK
        string ubicacion
        string tipo
        bool activo
        text observaciones
    }
    PARTIDA {
        int ronda
        datetime hora_programada
        string estado
        datetime hora_inicio
        datetime hora_fin
    }
    RESULTADOPARTIDA {
        int puntaje_a
        int puntaje_b
        string registrado_por
        datetime registrado_en
        text observaciones
    }
    PANTALLA {
        string nombre UK
        string tipo
        int orden
        bool activa
        datetime ultima_conexion
    }
    INTENTO {
        int ronda
        int numero
        int valor
        bool penalizado
        bool nulo
        string registrado_por
        datetime registrado_en
    }
```

**Restricciones únicas:**

- `Inscripcion`: (`torneo`, `participante`).
- `Intento`: (`inscripcion`, `ronda`, `numero`).

**Por qué los jugadores de una partida apuntan a `Inscripcion`:** así, cualquier jugador de una partida está inscrito en ese torneo por diseño.

## Por qué cada `on_delete`

| Relación | on_delete | Por qué |
|---|---|---|
| Torneo → Evento | **PROTECT** | No se borra un evento que tiene torneos (historial). |
| Torneo → Disciplina | **PROTECT** | No se borra un catálogo en uso. Para retirarla se marca `activa=False`. |
| Inscripcion → Participante | **PROTECT** | No se borra una persona con historial. Para sacarla de circulación se marca `activo=False`. |
| Inscripcion → Torneo | **CASCADE** | Una inscripción no tiene sentido sin su torneo. |
| Partida → Torneo | **CASCADE** | Igual que la anterior. |
| ResultadoPartida → Partida | **CASCADE** | Un resultado no existe sin su partida. |
| Intento → Inscripcion | **CASCADE** | Los intentos son del competidor en ese torneo. |
| Intento → Partida | **CASCADE** | Los intentos de un duelo se van con el duelo. |
| Partida → Inscripcion (jugador_a, jugador_b) | **RESTRICT** | No deja borrar una inscripción suelta que ya jugó partidas, pero **sí** deja borrar el torneo completo, porque sus partidas caen en la misma cascada. Esa es la diferencia con PROTECT. |
| ResultadoPartida → Inscripcion (ganador) | **RESTRICT** | Igual que la anterior. |
| Partida → Espacio | **SET_NULL** | Si se retira una mesa, la partida queda sin mesa y se le asigna otra. |
| Pantalla → Espacio, Torneo y Evento | **SET_NULL** | Si se borra la mesa, el torneo o el evento, la TV no desaparece: queda "sin asignar" y el organizador le elige otra cosa. |

Un borrado bloqueado por PROTECT o RESTRICT responde **409 Conflict** con un mensaje que dice qué lo impide (`torneos/excepciones.py`).

## Marcas: cómo se guardan

`Intento.valor` es un entero en la escala de la disciplina. Con 2 decimales, `1234` = 12.34. Así no hay errores de redondeo de los `float`, y MySQL y MariaDB lo guardan igual.

- **Penalización:** se suma al valor efectivo.
- **Nulo:** cuenta como el peor intento.
- **Cálculo:** está en `torneos/marcas.py` y se prueba en `torneos/tests/test_marcas.py`.
