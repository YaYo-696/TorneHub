#!/usr/bin/env bash
# ==============================================================================
#  Instalador de TorneoHub Campus para Linux (Arch, Debian/Ubuntu, Fedora).
#  Uso:  bash instalar.sh
#  Hace todo: proyecto, Python, base de datos (MariaDB o SQLite), .env, IP,
#  migrate, datos de demo, superusuario, firewall y servidor.
# ==============================================================================

set -u

REPO_GIT="https://github.com/YaYo-696/TorneHub.git"
REPO_ZIP="https://github.com/YaYo-696/TorneHub/archive/refs/heads/main.zip"
PUERTO_WEB=8000
DIR_INSTALADOR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"

# --- Ayudas -------------------------------------------------------------------------------
c_cian=$'\e[36m'; c_verde=$'\e[32m'; c_amarillo=$'\e[33m'; c_rojo=$'\e[31m'; c_fin=$'\e[0m'
titulo() { printf '\n%s=== %s ===%s\n' "$c_cian" "$1" "$c_fin"; }
ok()     { printf '  %s[OK]%s %s\n' "$c_verde" "$c_fin" "$1"; }
aviso()  { printf '  %s[!]%s  %s\n' "$c_amarillo" "$c_fin" "$1"; }
falla()  { printf '  %s[X]%s  %s\n' "$c_rojo" "$c_fin" "$1"; }
info()   { printf '       %s\n' "$1"; }

preguntar() {  # preguntar "texto" "defecto" -> deja la respuesta en $REPLY
    local texto="$1" defecto="${2:-}" respuesta
    if [ -n "$defecto" ]; then read -r -p "  $texto [$defecto]: " respuesta; else read -r -p "  $texto: " respuesta; fi
    REPLY="${respuesta:-$defecto}"
}
si_no() {  # si_no "texto" "S|N" -> 0 si es sí
    preguntar "$1 (S/N)" "${2:-S}"
    [[ "$REPLY" =~ ^[sSyY] ]]
}
leer_clave() {  # deja la clave en $REPLY
    local clave
    read -r -s -p "  $1: " clave; echo
    REPLY="$clave"
}
clave_nueva() {
    local a b
    while true; do
        leer_clave "$1"; a="$REPLY"
        if [ -z "$a" ]; then aviso "La clave no puede quedar vacía."; continue; fi
        leer_clave "Repite la clave"; b="$REPLY"
        if [ "$a" == "$b" ]; then REPLY="$a"; return; fi
        aviso "No coinciden. Otra vez."
    done
}
puerto_abierto() { (exec 3<>"/dev/tcp/127.0.0.1/$1") 2>/dev/null; }
esperar_puerto() {
    local i
    for ((i = 0; i < $2; i++)); do puerto_abierto "$1" && return 0; sleep 1; done
    return 1
}
comillas_env() {  # "valor" con \ y " escapados
    local v="${1//\\/\\\\}"; v="${v//\"/\\\"}"; printf '"%s"' "$v"
}

SUDO=""
if [ "$(id -u)" -ne 0 ]; then
    if command -v sudo >/dev/null 2>&1; then SUDO="sudo"; fi
fi
GESTOR=""
for g in pacman apt-get dnf zypper; do command -v "$g" >/dev/null 2>&1 && { GESTOR="$g"; break; }; done

instalar_paquetes() {  # instalar_paquetes <nombres según gestor...>
    if [ -z "$SUDO" ] && [ "$(id -u)" -ne 0 ]; then return 1; fi
    case "$GESTOR" in
        pacman) $SUDO pacman -S --needed --noconfirm "$@" ;;
        apt-get) $SUDO apt-get update -qq && $SUDO apt-get install -y "$@" ;;
        dnf) $SUDO dnf install -y "$@" ;;
        zypper) $SUDO zypper --non-interactive install "$@" ;;
        *) return 1 ;;
    esac
}

printf '\n%s  TorneoHub Campus · instalador para Linux%s\n' "$c_amarillo" "$c_fin"
info "Responde las preguntas. Lo que está entre [corchetes] es la respuesta por defecto: Enter la acepta."

# ==============================================================================================
titulo "1. Proyecto"
RAIZ=""
for candidato in "$(dirname "$DIR_INSTALADOR")" "$DIR_INSTALADOR"; do
    if [ -f "$candidato/manage.py" ]; then RAIZ="$candidato"; break; fi
done
if [ -n "$RAIZ" ]; then
    info "Encontré el proyecto en: $RAIZ"
    si_no "¿Uso este?" "S" || RAIZ=""
fi
if [ -z "$RAIZ" ]; then
    preguntar "¿En qué carpeta lo instalo?" "$HOME/torneohub"; RAIZ="$REPLY"
    if [ -f "$RAIZ/manage.py" ]; then
        ok "Ahí ya hay un proyecto: uso ese."
    else
        if command -v git >/dev/null 2>&1 && [ ! -e "$RAIZ" ]; then
            info "Clonando el repositorio con git..."
            git clone "$REPO_GIT" "$RAIZ" || true
        fi
        if [ ! -f "$RAIZ/manage.py" ]; then
            zip_tmp="$(mktemp -d)/torneohub.zip"
            zip_local="$(ls "$DIR_INSTALADOR"/TorneHub*.zip 2>/dev/null | head -n 1)"
            if [ -n "$zip_local" ]; then cp "$zip_local" "$zip_tmp"
            elif command -v curl >/dev/null 2>&1; then curl -fL "$REPO_ZIP" -o "$zip_tmp"
            else wget -O "$zip_tmp" "$REPO_ZIP"; fi
            [ -s "$zip_tmp" ] || { falla "No pude descargar el proyecto."; exit 1; }
            temporal="$(mktemp -d)"
            python3 -c "import sys, zipfile; zipfile.ZipFile(sys.argv[1]).extractall(sys.argv[2])" "$zip_tmp" "$temporal" \
                || unzip -q "$zip_tmp" -d "$temporal"
            mkdir -p "$RAIZ"
            cp -a "$temporal"/*/. "$RAIZ"/
            rm -rf "$temporal"
        fi
        [ -f "$RAIZ/manage.py" ] || { falla "No quedó el proyecto en $RAIZ"; exit 1; }
        ok "Proyecto listo en $RAIZ"
    fi
fi
cd "$RAIZ" || exit 1
ENTORNO="$RAIZ/entorno"
VENV_PY="$ENTORNO/bin/python"
ARCHIVO_ENV="$RAIZ/.env"

# --- Funciones que usan las rutas del proyecto ---------------------------------------------------
elegir_ip() {
    titulo "IP de este PC (para teléfonos y TV)"
    local ip=""
    ip="$(ip -4 route get 1.1.1.1 2>/dev/null | awk '{for (i = 1; i <= NF; i++) if ($i == "src") print $(i + 1)}' | head -n 1)"
    [ -z "$ip" ] && ip="$(hostname -I 2>/dev/null | awk '{print $1}')"
    if [ -n "$ip" ]; then si_no "La IP de este PC es $ip. ¿Es correcta?" "S" || ip=""; fi
    while ! [[ "$ip" =~ ^[0-9]{1,3}(\.[0-9]{1,3}){3}$ ]]; do
        info 'Mírala con "ip -4 addr" y escríbela.'
        preguntar "IP de este PC" ""; ip="$REPLY"
    done
    IP="$ip"
}

abrir_firewall() {
    if command -v ufw >/dev/null 2>&1 && $SUDO ufw status 2>/dev/null | grep -q "Status: active"; then
        $SUDO ufw allow "$PUERTO_WEB/tcp" >/dev/null && ok "ufw: puerto $PUERTO_WEB abierto."
    elif command -v firewall-cmd >/dev/null 2>&1 && $SUDO firewall-cmd --state >/dev/null 2>&1; then
        $SUDO firewall-cmd --add-port="$PUERTO_WEB/tcp" >/dev/null && ok "firewalld: puerto $PUERTO_WEB abierto (hasta reiniciar)."
    else
        info "No hay firewall activo (ufw/firewalld): no hay nada que abrir."
    fi
}

encender_servidor() {
    titulo "Servidor"
    abrir_firewall
    printf '\n%s' "$c_verde"
    printf '  Panel:        http://%s:%s/\n' "$IP" "$PUERTO_WEB"
    printf '  Pantallas TV: http://%s:%s/tv/\n' "$IP" "$PUERTO_WEB"
    printf '  App móvil:    http://%s:%s/app/\n' "$IP" "$PUERTO_WEB"
    printf '  API:          http://%s:%s/api/\n' "$IP" "$PUERTO_WEB"
    printf '%s\n' "$c_fin"
    info "Para apagar el servidor: Ctrl+C."
    if command -v xdg-open >/dev/null 2>&1; then
        ( esperar_puerto "$PUERTO_WEB" 60 && xdg-open "http://127.0.0.1:$PUERTO_WEB/" >/dev/null 2>&1 ) &
    fi
    exec "$VENV_PY" manage.py runserver "0.0.0.0:$PUERTO_WEB"
}

encender_mariadb() {
    puerto_abierto 3306 && return 0
    if command -v systemctl >/dev/null 2>&1; then
        $SUDO systemctl start mariadb 2>/dev/null || $SUDO systemctl start mysql 2>/dev/null || $SUDO systemctl start mysqld 2>/dev/null
    fi
    esperar_puerto 3306 20
}

# ==============================================================================================
if [ -x "$VENV_PY" ] && [ -f "$ARCHIVO_ENV" ]; then
    titulo "Ya está instalado"
    if si_no "¿Solo encender (base de datos + servidor)? Si dices N, se reinstala todo." "S"; then
        if ! grep -q '^DB_ENGINE=sqlite' "$ARCHIVO_ENV"; then
            encender_mariadb || { falla "No hay base de datos en el puerto 3306. Enciéndela o reinstala con N."; exit 1; }
        fi
        elegir_ip
        sed -i "s/^ALLOWED_HOSTS=.*/ALLOWED_HOSTS=127.0.0.1,localhost,$IP/" "$ARCHIVO_ENV"
        "$VENV_PY" manage.py migrate --noinput
        encender_servidor
    fi
fi

# ==============================================================================================
titulo "2. Python"
PYTHON=""
for p in python3.13 python3.12 python3.11 python3.10 python3 python; do
    if command -v "$p" >/dev/null 2>&1 && "$p" -c 'import sys; sys.exit(0 if sys.version_info >= (3, 10) else 1)' 2>/dev/null; then
        PYTHON="$(command -v "$p")"; break
    fi
done
if [ -z "$PYTHON" ]; then
    aviso "No hay Python 3.10 o superior. Lo instalo con $GESTOR (pide tu clave de sudo)."
    case "$GESTOR" in
        pacman) instalar_paquetes python ;;
        apt-get) instalar_paquetes python3 python3-venv python3-pip ;;
        dnf|zypper) instalar_paquetes python3 python3-pip ;;
    esac
    PYTHON="$(command -v python3 || true)"
    [ -n "$PYTHON" ] || { falla "Instala Python 3.10+ a mano y vuelve a correr esto."; exit 1; }
fi
ok "Python: $PYTHON"

# ==============================================================================================
titulo "3. Entorno virtual y dependencias"
if [ ! -x "$VENV_PY" ]; then
    info 'Creando el entorno virtual "entorno"...'
    if ! "$PYTHON" -m venv "$ENTORNO"; then
        aviso "Falta el módulo venv; lo instalo."
        [ "$GESTOR" = "apt-get" ] && instalar_paquetes python3-venv
        "$PYTHON" -m venv "$ENTORNO" || { falla "No se pudo crear el entorno virtual."; exit 1; }
    fi
fi
info "Instalando requirements.txt (Django, DRF, PyMySQL...)..."
"$VENV_PY" -m pip install --disable-pip-version-check -q -r "$RAIZ/requirements.txt" \
    || { falla "pip install falló. Revisa la conexión a internet."; exit 1; }
ok "Dependencias instaladas."

# ==============================================================================================
titulo "4. Base de datos"
info "1) MySQL / MariaDB  (lo que pide la rúbrica)"
info "2) SQLite          (un archivo, sin servidor: plan B)"
preguntar "Elige 1 o 2" "1"; OPCION_BASE="$REPLY"

crear_base_py() {  # usa TH_* del entorno; crea base y usuario con PyMySQL
    "$VENV_PY" - <<'PY'
import os, sys
import pymysql

e = os.environ
base, usuario, clave = e["TH_DB"], e["TH_USER"], e["TH_PASS"]
if not base.replace("_", "").isalnum():
    sys.exit("El nombre de la base solo puede tener letras, números y _")
try:
    con = pymysql.connect(host="127.0.0.1", port=3306, user=e["TH_ROOT_USER"], password=e["TH_ROOT_PASS"],
                          charset="utf8mb4", autocommit=True)
except Exception as error:
    sys.exit(f"No pude entrar como administrador de la base: {error}")
with con.cursor() as cur:
    cur.execute(f"CREATE DATABASE IF NOT EXISTS `{base}` CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci")
    for host in ("localhost", "127.0.0.1"):
        cur.execute("CREATE USER IF NOT EXISTS %s@%s IDENTIFIED BY %s", (usuario, host, clave))
        cur.execute("ALTER USER %s@%s IDENTIFIED BY %s", (usuario, host, clave))
        cur.execute(f"GRANT ALL PRIVILEGES ON `{base}`.* TO %s@%s", (usuario, host))
        cur.execute(f"GRANT ALL PRIVILEGES ON `test_{base}`.* TO %s@%s", (usuario, host))
    cur.execute("FLUSH PRIVILEGES")
con.close()
PY
}

crear_base_sudo() {  # root de MariaDB por socket (unix_socket): sudo mariadb
    local clave_sql="${DB_CLAVE//\\/\\\\}"; clave_sql="${clave_sql//\'/\\\'}"
    local cliente="mariadb"; command -v mariadb >/dev/null 2>&1 || cliente="mysql"
    $SUDO "$cliente" <<SQL
CREATE DATABASE IF NOT EXISTS \`$DB_NOMBRE\` CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci;
CREATE USER IF NOT EXISTS '$DB_USUARIO'@'localhost' IDENTIFIED BY '$clave_sql';
ALTER USER '$DB_USUARIO'@'localhost' IDENTIFIED BY '$clave_sql';
CREATE USER IF NOT EXISTS '$DB_USUARIO'@'127.0.0.1' IDENTIFIED BY '$clave_sql';
ALTER USER '$DB_USUARIO'@'127.0.0.1' IDENTIFIED BY '$clave_sql';
GRANT ALL PRIVILEGES ON \`$DB_NOMBRE\`.* TO '$DB_USUARIO'@'localhost';
GRANT ALL PRIVILEGES ON \`test_$DB_NOMBRE\`.* TO '$DB_USUARIO'@'localhost';
GRANT ALL PRIVILEGES ON \`$DB_NOMBRE\`.* TO '$DB_USUARIO'@'127.0.0.1';
GRANT ALL PRIVILEGES ON \`test_$DB_NOMBRE\`.* TO '$DB_USUARIO'@'127.0.0.1';
FLUSH PRIVILEGES;
SQL
}

probar_usuario() {
    TH_USER="$DB_USUARIO" TH_PASS="$DB_CLAVE" TH_DB="$DB_NOMBRE" "$VENV_PY" -c '
import os, pymysql
pymysql.connect(host="127.0.0.1", port=3306, user=os.environ["TH_USER"], password=os.environ["TH_PASS"], database=os.environ["TH_DB"]).close()
' 2>/dev/null
}

USAR_MYSQL=0
if [ "$OPCION_BASE" != "2" ]; then
    if ! encender_mariadb; then
        if si_no "No hay MariaDB/MySQL corriendo. ¿Instalo MariaDB con $GESTOR (pide sudo)?" "S"; then
            case "$GESTOR" in
                pacman)
                    instalar_paquetes mariadb
                    if [ ! -d /var/lib/mysql/mysql ]; then
                        $SUDO mariadb-install-db --user=mysql --basedir=/usr --datadir=/var/lib/mysql >/dev/null
                    fi
                    $SUDO systemctl enable --now mariadb ;;
                apt-get) instalar_paquetes mariadb-server && $SUDO systemctl enable --now mariadb ;;
                dnf|zypper) instalar_paquetes mariadb-server && $SUDO systemctl enable --now mariadb ;;
            esac
            esperar_puerto 3306 30
        fi
    fi
    if puerto_abierto 3306; then
        ok "MariaDB/MySQL corriendo en el puerto 3306."
        preguntar "Nombre de la base" "torneohub"; DB_NOMBRE="$REPLY"
        preguntar "Usuario de la base para TorneoHub" "torneohub"; DB_USUARIO="$REPLY"
        clave_nueva "Clave para el usuario $DB_USUARIO"; DB_CLAVE="$REPLY"
        if [ -n "$SUDO" ] || [ "$(id -u)" -eq 0 ]; then
            info "Creando la base con el root de MariaDB (sudo)..."
            crear_base_sudo >/dev/null 2>&1 || true
        fi
        intentos=0
        until probar_usuario; do
            if [ "$intentos" -ge 3 ]; then break; fi
            intentos=$((intentos + 1))
            aviso "Necesito el usuario administrador de la base para crear la base y el usuario."
            preguntar "Usuario administrador" "root"; ROOT_USUARIO="$REPLY"
            leer_clave "Clave de $ROOT_USUARIO (Enter si no tiene)"; ROOT_CLAVE="$REPLY"
            TH_ROOT_USER="$ROOT_USUARIO" TH_ROOT_PASS="$ROOT_CLAVE" TH_DB="$DB_NOMBRE" TH_USER="$DB_USUARIO" TH_PASS="$DB_CLAVE" \
                crear_base_py || true
        done
        if probar_usuario; then USAR_MYSQL=1; ok "Base '$DB_NOMBRE' lista con el usuario '$DB_USUARIO'."; fi
    fi
    if [ "$USAR_MYSQL" -eq 0 ]; then
        falla "No se pudo dejar lista la base MySQL/MariaDB."
        si_no "¿Sigo con SQLite (plan B)?" "S" || exit 1
    fi
fi
[ "$USAR_MYSQL" -eq 0 ] && ok "Se usará SQLite (archivo db.sqlite3 en la carpeta del proyecto)."

# ==============================================================================================
elegir_ip

titulo "5. Archivo .env"
if [ -f "$ARCHIVO_ENV" ]; then cp "$ARCHIVO_ENV" "$RAIZ/.env.respaldo"; info "El .env anterior quedó como .env.respaldo"; fi
SECRETO="$("$VENV_PY" -c 'import secrets, string; print("".join(secrets.choice(string.ascii_letters + string.digits) for _ in range(50)))')"
{
    echo "# Escrito por instaladores/instalar.sh"
    echo "SECRET_KEY=$SECRETO"
    echo "DEBUG=True"
    if [ "$USAR_MYSQL" -eq 1 ]; then
        echo "DB_ENGINE=mysql"
        echo "DB_NAME=$DB_NOMBRE"
        echo "DB_USER=$DB_USUARIO"
        echo "DB_PASSWORD=$(comillas_env "$DB_CLAVE")"
    else
        echo "DB_ENGINE=sqlite"
        echo "DB_NAME=torneohub"
        echo "DB_USER=torneohub"
        echo "DB_PASSWORD="
    fi
    echo "DB_HOST=127.0.0.1"
    echo "DB_PORT=3306"
    echo "ALLOWED_HOSTS=127.0.0.1,localhost,$IP"
    echo "CORS_ALLOWED_ORIGINS="
} > "$ARCHIVO_ENV"
chmod 600 "$ARCHIVO_ENV"
ok ".env escrito."

# ==============================================================================================
titulo "6. Tablas y datos de demostración"
"$VENV_PY" manage.py migrate --noinput || { falla "migrate falló (mira el error de arriba)."; exit 1; }
ok "Tablas creadas."
if si_no "¿Cargo los datos de demostración (eventos, torneos, pantallas...)?" "S"; then
    if si_no "¿Borro antes los datos que ya hubiera (--reset)?" "N"; then
        "$VENV_PY" manage.py cargar_demo --reset
    else
        "$VENV_PY" manage.py cargar_demo
    fi
fi

titulo "7. Superusuario (para /admin/)"
if si_no "¿Creo un superusuario?" "S"; then
    preguntar "Usuario" "admin"; USUARIO_ADMIN="$REPLY"
    preguntar "Correo (opcional)" "admin@torneohub.local"; CORREO_ADMIN="$REPLY"
    clave_nueva "Clave del superusuario"
    if DJANGO_SUPERUSER_PASSWORD="$REPLY" "$VENV_PY" manage.py createsuperuser --noinput \
        --username "$USUARIO_ADMIN" --email "$CORREO_ADMIN"; then
        ok "Superusuario '$USUARIO_ADMIN' creado."
    else
        aviso "No se creó (puede que ese usuario ya exista)."
    fi
fi

encender_servidor
