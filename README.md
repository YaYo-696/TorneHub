# TorneoHub Campus

> Evaluación N°4 — Backend · Ingeniería Informática · INACAP sede Puerto Montt
>
> **Estado:** fase 0 (estructura y conexión a la base de datos). Este README se completa en la fase 7.

## El problema

La sede organiza seguido torneos de ajedrez, Magic, juegos de mesa, tenis de mesa y, próximamente, cubo Rubik. Varios corren el mismo día, comparten mesas y jugadores, y los resultados se centralizan a mano. Ningún sistema maneja juntos los torneos de **enfrentamiento** (1 vs 1) y los de **marca por tiempo** (speedcubing).

## La solución

Un gestor de jornadas con varios torneos en paralelo: el organizador lo arma desde el **front web**, los jueces cargan resultados y tiempos desde la **app móvil**, los jugadores ven su agenda y su llamado a mesa, y un **tablero público** se actualiza solo en el hall. Todo pasa por una **API REST en Django + DRF**; solo el backend toca la base de datos.

## Integrantes

| Nombre | Qué hizo |
|---|---|
| _(completar)_ | _(completar)_ |
| _(completar)_ | _(completar)_ |
| _(completar)_ | _(completar)_ |

## Estructura del repositorio

```
.
├── backend/            API Django + DRF (config/ y app torneos/)
├── frontend/           Front web React + Vite        (fase 5)
├── movil/              App Expo                        (fase 6)
├── coleccion/TorneoHub Colección de Bruno              (fase 4)
├── docs/               Arquitectura, modelo de datos y defensa (fase 7)
└── README.md
```

---

## Instalación — fase 0 (base de datos + backend)

Requisitos: **Python 3.12 o superior**, **MySQL 8** (Windows) o **MariaDB 10.6+** (Linux) y **git**.

### 1. Motor de base de datos

**Windows (PowerShell):** instala MySQL 8 con el MySQL Installer y deja el servicio corriendo.

**Arch Linux (bash):**

```bash
sudo pacman -S --needed mariadb
sudo mariadb-install-db --user=mysql --basedir=/usr --datadir=/var/lib/mysql
sudo systemctl enable --now mariadb
```

**Linux Mint / Ubuntu (bash):**

```bash
sudo apt install mariadb-server
sudo systemctl enable --now mariadb
```

### 2. Crear la base y el usuario

Entra a la consola como administrador:

| PowerShell | bash |
|---|---|
| `mysql -u root -p` | `sudo mariadb` |

Y ejecuta (cambia la clave):

```sql
CREATE DATABASE torneohub CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci;
CREATE USER 'torneohub'@'localhost' IDENTIFIED BY 'cambia_esta_clave';
GRANT ALL PRIVILEGES ON torneohub.* TO 'torneohub'@'localhost';
-- Permiso para que "manage.py test" cree y borre la base de pruebas
GRANT ALL PRIVILEGES ON test_torneohub.* TO 'torneohub'@'localhost';
FLUSH PRIVILEGES;
EXIT;
```

> Se usa `utf8mb4_unicode_ci` porque existe tanto en MySQL 8 como en MariaDB.

### 3. Dependencias de sistema para `mysqlclient`

- **Windows:** nada; `pip` descarga el wheel ya compilado.
- **Arch:** `sudo pacman -S --needed base-devel pkgconf mariadb-libs`
- **Linux Mint / Ubuntu:** `sudo apt install python3-dev python3-venv build-essential pkg-config libmariadb-dev`

### 4. Entorno virtual e instalación

| Paso | PowerShell | bash |
|---|---|---|
| Entrar al backend | `cd backend` | `cd backend` |
| Crear el venv | `python -m venv venv` | `python3 -m venv venv` |
| Activarlo | `.\venv\Scripts\Activate.ps1` | `source venv/bin/activate` |
| Instalar | `pip install -r requirements.txt` | `pip install -r requirements.txt` |

> Si PowerShell no deja activar el venv: `Set-ExecutionPolicy -Scope CurrentUser RemoteSigned` (una sola vez).

### 5. Archivo `.env`

| PowerShell | bash |
|---|---|
| `Copy-Item .env.example .env` | `cp .env.example .env` |

Genera una `SECRET_KEY` (el comando es igual en ambos):

```
python -c "from django.core.management.utils import get_random_secret_key; print(get_random_secret_key())"
```

Y completa `backend/.env`, por ejemplo:

```
SECRET_KEY=<la que generaste>
DEBUG=True
DB_NAME=torneohub
DB_USER=torneohub
DB_PASSWORD=cambia_esta_clave
DB_HOST=127.0.0.1
DB_PORT=3306
ALLOWED_HOSTS=127.0.0.1,localhost
CORS_ALLOWED_ORIGINS=http://localhost:5173,http://127.0.0.1:5173
```

### 6. Verificar y levantar

Con el venv activo, dentro de `backend/` (iguales en PowerShell y bash):

```
python manage.py check --database default
python manage.py migrate
python manage.py runserver
```

Abre <http://127.0.0.1:8000/api/> (raíz navegable de la API, vacía por ahora) y <http://127.0.0.1:8000/admin/>.

Para entrar al admin: `python manage.py createsuperuser`.

---

_Pendiente para las fases siguientes: modelos y API (F1–F2), datos de demostración y tabla de ids del fixture (F3), colección de Bruno (F4), front (F5), app y cambio de IP para la demo (F6), documentación final (F7)._
