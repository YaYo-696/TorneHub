"""
Borra los archivos que dejaron de usarse con el rediseño del flujo.

Uso (una sola vez, desde la raíz del repo):
    PowerShell:  python limpiar_obsoletos.py
    bash:        python3 limpiar_obsoletos.py

Si usan git, después: git add -A  (los borrados quedan registrados).
Este archivo también se puede borrar después de correrlo.
"""
from pathlib import Path

RAIZ = Path(__file__).resolve().parent

OBSOLETOS = [
    "coleccion/TorneoHub/07_Partidas/07 Listar partidas del torneo.bru",
    "coleccion/TorneoHub/07_Partidas/08 Crear partida.bru",
    "coleccion/TorneoHub/07_Partidas/09 Detalle partida.bru",
    "coleccion/TorneoHub/07_Partidas/10 Editar partida (PUT).bru",
    "coleccion/TorneoHub/07_Partidas/11 Editar partida (PATCH).bru",
    "coleccion/TorneoHub/07_Partidas/12 Llamar sin espacio.bru",
    "coleccion/TorneoHub/07_Partidas/13 Partida inexistente.bru",
    "coleccion/TorneoHub/07_Partidas/14 Eliminar partida.bru",
    "coleccion/TorneoHub/07_Partidas/15 Limpiar torneo.bru",
    "coleccion/TorneoHub/07_Partidas/16 Limpiar participante A.bru",
    "coleccion/TorneoHub/07_Partidas/17 Limpiar participante B.bru",
    "coleccion/TorneoHub/08_Resultados/08 Preparar partida.bru",
    "coleccion/TorneoHub/10_Negocio/19 Crear pareo de la ronda 1.bru",
    "coleccion/TorneoHub/10_Negocio/25 Siguiente ronda.bru",
    "coleccion/TorneoHub/10_Negocio/26 Finalizar torneo por puntos.bru",
    "movil/src/JuezMarcas.jsx",
    "movil/src/JuezPartidas.jsx",
    "movil/src/BuscarRut.jsx",
    "movil/eas.json",
]

borrados = 0
for ruta in OBSOLETOS:
    archivo = RAIZ / ruta
    if archivo.exists():
        archivo.unlink()
        borrados += 1
        print(f"Borrado: {ruta}")
print(f"Listo: {borrados} archivo(s) borrado(s).")
