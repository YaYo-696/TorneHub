#!/usr/bin/env python3
"""
Lanzador de TorneoHub Campus: levanta todo con un solo comando.

    Windows (PowerShell):  python iniciar.py
    Linux (bash):          python3 iniciar.py

Qué hace, en orden:
  1. Detecta la IP del PC en la red y la escribe en backend/.env (ALLOWED_HOSTS),
     movil/src/config.js y el entorno "Red" de Bruno.
  2. Revisa la conexión a MySQL/MariaDB y aplica las migraciones pendientes.
  3. (Con --demo) recarga los datos de demostración con cargar_demo.
  4. Instala las dependencias del front y de la app si faltan (npm install).
  5. Levanta Django (0.0.0.0:8000) y el front (Vite, localhost:5173) en segundo
     plano, con sus registros en la carpeta logs/.
  6. Abre en el navegador el panel y el tablero del evento en curso.
  7. Muestra la IP que hay que escribir en la APK (Servidor → Cambiar).
     Con --expo, en cambio, levanta Expo para desarrollar la app con Expo Go.

Ctrl+C detiene TODO.

Opciones:
  --demo           recarga los datos de demostración antes de levantar (cargar_demo)
  --expo           levanta además Expo (desarrollo de la app con Expo Go)
  --sin-navegador  no abre pestañas en el navegador
  --sin-ip         no toca la IP en los archivos de configuración

Solo usa la biblioteca estándar de Python: no hay que instalar nada para correrlo.
"""
import argparse
import json
import os
import re
import shutil
import signal
import socket
import subprocess
import sys
import time
import urllib.request
import webbrowser
from pathlib import Path

RAIZ = Path(__file__).resolve().parent
BACKEND = RAIZ / "backend"
FRONTEND = RAIZ / "frontend"
MOVIL = RAIZ / "movil"
LOGS = RAIZ / "logs"
ES_WINDOWS = os.name == "nt"

URL_API = "http://127.0.0.1:8000/api/"
URL_FRONT = "http://localhost:5173"

procesos = []  # procesos en segundo plano que hay que apagar al salir


# ---------------------------------------------------------------------------
# Mensajes
# ---------------------------------------------------------------------------

# Módulos nativos que usa la APK y que no venían en la versión anterior de la app
MODULOS_APK = ["@react-native-async-storage/async-storage", "expo-build-properties"]


def paso(texto):
    print(f"\n▶ {texto}", flush=True)


def ok(texto):
    print(f"  ✔ {texto}", flush=True)


def aviso(texto):
    print(f"  ⚠ {texto}", flush=True)


def error(texto):
    print(f"\n✖ {texto}\n", flush=True)
    detener_todo()
    sys.exit(1)


# ---------------------------------------------------------------------------
# IP del PC
# ---------------------------------------------------------------------------

def ip_local():
    """IP del PC en la red local. No envía nada: solo pregunta qué interfaz usaría."""
    s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    try:
        s.connect(("8.8.8.8", 80))
        return s.getsockname()[0]
    except OSError:
        return None
    finally:
        s.close()


def reemplazar_en_archivo(ruta, patron, nuevo):
    """Reemplaza la primera coincidencia del patrón. Devuelve True si cambió el archivo."""
    if not ruta.exists():
        return False
    texto = ruta.read_text(encoding="utf-8")
    cambiado = re.sub(patron, nuevo, texto, count=1, flags=re.MULTILINE)
    if cambiado == texto:
        return False
    ruta.write_text(cambiado, encoding="utf-8", newline="\n")
    return True


def actualizar_ip(ip):
    # backend/.env: agrega la IP a ALLOWED_HOSTS si no está
    env = BACKEND / ".env"
    texto = env.read_text(encoding="utf-8")
    coincidencia = re.search(r"^ALLOWED_HOSTS=(.*)$", texto, flags=re.MULTILINE)
    hosts = [h.strip() for h in coincidencia.group(1).split(",") if h.strip()] if coincidencia else []
    if ip not in hosts:
        hosts = [h for h in hosts if not re.fullmatch(r"\d+\.\d+\.\d+\.\d+", h) or h == "127.0.0.1"]
        hosts.append(ip)
        linea = "ALLOWED_HOSTS=" + ",".join(hosts)
        if coincidencia:
            texto = texto.replace(coincidencia.group(0), linea)
        else:
            texto = texto.rstrip("\n") + "\n" + linea + "\n"
        env.write_text(texto, encoding="utf-8", newline="\n")
        ok(f"backend/.env → ALLOWED_HOSTS={','.join(hosts)}")
    else:
        ok(f"backend/.env ya tenía {ip} en ALLOWED_HOSTS")

    # movil/src/config.js: la URL de la API que usa el teléfono
    if reemplazar_en_archivo(
        MOVIL / "src" / "config.js",
        r'^export const API_URL = "http://[^":/]+:8000/api";',
        f'export const API_URL = "http://{ip}:8000/api";',
    ):
        ok(f"movil/src/config.js → http://{ip}:8000/api")

    # Bruno: entorno "Red"
    if reemplazar_en_archivo(
        RAIZ / "coleccion" / "TorneoHub" / "environments" / "Red.bru",
        r"^(\s*baseUrl: )http://[^:/\s]+:8000/api",
        rf"\g<1>http://{ip}:8000/api",
    ):
        ok(f"Bruno (entorno Red) → http://{ip}:8000/api")


# ---------------------------------------------------------------------------
# Procesos
# ---------------------------------------------------------------------------

def python_del_venv():
    if ES_WINDOWS:
        ruta = BACKEND / "venv" / "Scripts" / "python.exe"
    else:
        ruta = BACKEND / "venv" / "bin" / "python"
    if not ruta.exists():
        error(
            "No encontré el entorno virtual en backend/venv.\n"
            "  Créalo e instala las dependencias (README, paso 3)."
        )
    return str(ruta)


def comando(nombre):
    """Ruta completa de npm/npx (en Windows son npm.cmd y npx.cmd)."""
    ruta = shutil.which(nombre)
    if not ruta:
        error(f"No encontré '{nombre}'. Instala Node.js LTS (README, paso 0).")
    return ruta


def correr(args, cwd, descripcion):
    """Corre un comando hasta que termine; si falla, muestra su salida y se detiene."""
    resultado = subprocess.run(args, cwd=cwd, capture_output=True, text=True, encoding="utf-8", errors="replace")
    if resultado.returncode != 0:
        salida = (resultado.stdout + resultado.stderr).strip().splitlines()
        print("\n".join("    " + linea for linea in salida[-15:]))
        error(f"Falló: {descripcion}")
    return resultado.stdout


def en_segundo_plano(args, cwd, nombre_log):
    """Lanza un proceso que sigue corriendo; su salida va a logs/<nombre_log>."""
    LOGS.mkdir(exist_ok=True)
    archivo = open(LOGS / nombre_log, "w", encoding="utf-8")
    opciones = {}
    if ES_WINDOWS:
        # Grupo propio: así el Ctrl+C de la terminal no lo mata a medias
        opciones["creationflags"] = subprocess.CREATE_NEW_PROCESS_GROUP
    else:
        opciones["start_new_session"] = True
    proceso = subprocess.Popen(
        args, cwd=cwd, stdout=archivo, stderr=subprocess.STDOUT, stdin=subprocess.DEVNULL, **opciones
    )
    proceso.archivo_log = archivo
    proceso.nombre_log = nombre_log
    procesos.append(proceso)
    return proceso


def detener(proceso):
    """Apaga un proceso y sus hijos (npm lanza node, que lanza vite...)."""
    if proceso.poll() is not None:
        return
    try:
        if ES_WINDOWS:
            subprocess.run(["taskkill", "/T", "/F", "/PID", str(proceso.pid)], capture_output=True)
        else:
            os.killpg(proceso.pid, signal.SIGTERM)
            try:
                proceso.wait(timeout=5)
            except subprocess.TimeoutExpired:
                os.killpg(proceso.pid, signal.SIGKILL)
    except (ProcessLookupError, PermissionError, OSError):
        pass


def detener_todo():
    for proceso in procesos:
        detener(proceso)
        proceso.archivo_log.close()
    procesos.clear()


def esperar_url(url, proceso, segundos=40):
    """Espera a que la URL responda. Si el proceso se cae antes, muestra su log."""
    limite = time.time() + segundos
    while time.time() < limite:
        if proceso.poll() is not None:
            proceso.archivo_log.flush()
            lineas = (LOGS / proceso.nombre_log).read_text(encoding="utf-8", errors="replace").splitlines()
            print("\n".join("    " + linea for linea in lineas[-15:]))
            error(f"Se detuvo antes de quedar listo (registro completo en logs/{proceso.nombre_log}).")
        try:
            with urllib.request.urlopen(url, timeout=2):
                return True
        except Exception:
            time.sleep(0.7)
    return False


def puerto_ocupado(puerto):
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as s:
        s.settimeout(0.5)
        return s.connect_ex(("127.0.0.1", puerto)) == 0


def evento_en_curso():
    """Id del evento en curso (para abrir su tablero). Si no hay, el primero."""
    try:
        with urllib.request.urlopen(URL_API + "eventos/?estado=en_curso", timeout=3) as respuesta:
            eventos = json.load(respuesta)
        if not eventos:
            with urllib.request.urlopen(URL_API + "eventos/", timeout=3) as respuesta:
                eventos = json.load(respuesta)
        return eventos[0]["id"] if eventos else None
    except Exception:
        return None


# ---------------------------------------------------------------------------
# Programa
# ---------------------------------------------------------------------------

def main():
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(errors="replace")

    parser = argparse.ArgumentParser(description="Levanta TorneoHub Campus (API, front y app).")
    parser.add_argument("--demo", action="store_true", help="recarga los datos de demostración (cargar_demo)")
    parser.add_argument("--expo", action="store_true", help="levanta Expo para desarrollar la app")
    parser.add_argument("--sin-navegador", action="store_true", help="no abre el navegador")
    parser.add_argument("--sin-ip", action="store_true", help="no toca la IP en los archivos de configuración")
    opciones = parser.parse_args()

    print("TorneoHub Campus — lanzador")

    if not (BACKEND / ".env").exists():
        error("Falta backend/.env. Cópialo desde backend/.env.example y complétalo (README, paso 3).")
    python = python_del_venv()

    for puerto, quien in ((8000, "Django"), (5173, "el front")):
        if puerto_ocupado(puerto):
            error(
                f"El puerto {puerto} ya está en uso: ¿quedó {quien} corriendo en otra terminal?\n"
                "  Ciérralo (Ctrl+C en esa terminal) y vuelve a intentar."
            )

    # 1. IP
    ip = ip_local()
    if opciones.sin_ip:
        paso("IP: no se toca (--sin-ip)")
    elif ip and not ip.startswith("127."):
        paso(f"IP del PC en la red: {ip}")
        actualizar_ip(ip)
    else:
        paso("IP del PC")
        aviso("No detecté una red. La app del teléfono no va a poder conectarse; el resto funciona igual.")
        ip = None

    # 2. Base de datos
    paso("Base de datos")
    correr([python, "manage.py", "check", "--database", "default"], BACKEND,
           "no se pudo conectar a la base. ¿Está corriendo MySQL/MariaDB? ¿El .env tiene la clave correcta?")
    ok("Conexión a la base OK")
    correr([python, "manage.py", "migrate", "--noinput"], BACKEND, "migrate")
    ok("Migraciones al día")
    if opciones.demo:
        correr([python, "manage.py", "cargar_demo"], BACKEND, "cargar_demo")
        ok("Datos de demostración recargados (con la fecha de hoy)")

    # 3. Dependencias de Node
    npm = comando("npm")
    paso("Dependencias del front y de la app")
    carpetas = [FRONTEND] + ([MOVIL] if opciones.expo else [])
    for carpeta in carpetas:
        if (carpeta / "node_modules").exists():
            ok(f"{carpeta.name}: ya instaladas")
        else:
            print(f"  … instalando en {carpeta.name}/ (la primera vez tarda unos minutos)", flush=True)
            correr([npm, "install"], carpeta, f"npm install en {carpeta.name}/")
            ok(f"{carpeta.name}: instaladas")
    if opciones.expo:
        faltan = [m for m in MODULOS_APK if not (MOVIL / "node_modules" / m).exists()]
        if faltan:
            correr([comando("npx"), "expo", "install", *faltan], MOVIL, "expo install")
            ok("movil: módulos de la APK instalados (" + ", ".join(faltan) + ")")

    # 4. Django y front en segundo plano
    paso("Levantando la API y el front")
    django = en_segundo_plano([python, "manage.py", "runserver", "0.0.0.0:8000"], BACKEND, "django.log")
    if not esperar_url(URL_API, django):
        error("Django no respondió a tiempo. Revisa logs/django.log.")
    ok(f"API lista: {URL_API}")

    front = en_segundo_plano([npm, "run", "dev"], FRONTEND, "front.log")
    if not esperar_url(URL_FRONT, front):
        error("El front no respondió a tiempo. Revisa logs/front.log.")
    ok(f"Front listo: {URL_FRONT}")

    # 5. Navegador
    evento = evento_en_curso()
    url_tablero = f"{URL_FRONT}/tablero/{evento}" if evento else None
    if not opciones.sin_navegador:
        webbrowser.open(f"{URL_FRONT}/jornada" + (f"?evento={evento}" if evento else ""))
        if url_tablero:
            webbrowser.open(url_tablero)

    # 6. Resumen
    print("\n" + "─" * 64)
    print(f"  Centro de control       {URL_FRONT}/jornada")
    if url_tablero:
        print(f"  Tablero del hall        {url_tablero}")
    print(f"  API navegable           {URL_API}")
    if ip:
        print(f"  API para el teléfono    http://{ip}:8000/api")
        print(f"  En la APK               Servidor → Cambiar → {ip}")
    print("  Registros               logs/django.log · logs/front.log")
    print("  Para detener TODO       Ctrl+C")
    print("─" * 64, flush=True)

    # 7. Expo en primer plano solo con --expo (si no, se usa la APK instalada)
    if not opciones.expo:
        print("\nTodo corriendo. Ctrl+C para detener.", flush=True)
        while all(p.poll() is None for p in procesos):
            time.sleep(1)
        caido = next(p for p in procesos if p.poll() is not None)
        error(f"Se detuvo un proceso: revisa logs/{caido.nombre_log}.")
    else:
        npx = comando("npx")
        print("\nAbriendo Expo: escanea el QR con la app Expo Go (no con el navegador).\n", flush=True)
        subprocess.run([npx, "expo", "start"], cwd=MOVIL)


if __name__ == "__main__":
    try:
        main()
    except KeyboardInterrupt:
        pass
    finally:
        if procesos:
            print("\nDeteniendo Django y el front…", flush=True)
            detener_todo()
            print("Listo. Todo detenido.", flush=True)
