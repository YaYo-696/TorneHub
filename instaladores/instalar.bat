<# :
@echo off
rem ======================================================================
rem  Instalador de TorneoHub Campus para Windows.
rem  Doble clic y listo: este archivo lleva adentro un script de PowerShell
rem  que hace todo (proyecto, Python, base de datos, .env, migrate, datos de
rem  demo, superusuario y servidor). No necesita nada mas al lado.
rem ======================================================================
chcp 65001 >nul
set "INSTALADOR=%~f0"
powershell -NoProfile -ExecutionPolicy Bypass -Command "iex ([IO.File]::ReadAllText($env:INSTALADOR, [Text.Encoding]::UTF8))"
set "CODIGO=%errorlevel%"
echo.
pause
exit /b %CODIGO%
#>

# ============================================================================
#  De aquí para abajo es PowerShell (Windows 10/11 ya lo trae).
# ============================================================================

$ErrorActionPreference = 'Continue'
$ProgressPreference = 'SilentlyContinue'   # las descargas van mucho más rápido
try { [Net.ServicePointManager]::SecurityProtocol = [Net.SecurityProtocolType]::Tls12 } catch {}
try { [Console]::OutputEncoding = [Text.Encoding]::UTF8 } catch {}

# --- Datos fijos -------------------------------------------------------------------------
$REPO_GIT = 'https://github.com/YaYo-696/TorneHub.git'
$REPO_ZIP = 'https://github.com/YaYo-696/TorneHub/archive/refs/heads/main.zip'
$PYTHON_URL = 'https://www.python.org/ftp/python/3.12.10/python-3.12.10-amd64.exe'
$MARIADB_VERSION = '11.4.9'
$MARIADB_URLS = @(
    "https://archive.mariadb.org/mariadb-$MARIADB_VERSION/winx64-packages/mariadb-$MARIADB_VERSION-winx64.zip",
    "https://ftp.nl.freebsd.org/pub/db/mariadb/mariadb-$MARIADB_VERSION/winx64-packages/mariadb-$MARIADB_VERSION-winx64.zip"
)
$PUERTO_WEB = 8000
$DirInstalador = Split-Path -Parent $env:INSTALADOR

# --- Ayudas para conversar con quien instala -----------------------------------------
function Titulo($texto) { Write-Host ''; Write-Host "=== $texto ===" -ForegroundColor Cyan }
function Ok($texto) { Write-Host "  [OK] $texto" -ForegroundColor Green }
function Aviso($texto) { Write-Host "  [!]  $texto" -ForegroundColor Yellow }
function Falla($texto) { Write-Host "  [X]  $texto" -ForegroundColor Red }
function Info($texto) { Write-Host "       $texto" }

function Preguntar($texto, $defecto) {
    if ($defecto) { $etiqueta = "$texto [$defecto]" } else { $etiqueta = $texto }
    $respuesta = Read-Host "  $etiqueta"
    if ([string]::IsNullOrWhiteSpace($respuesta)) { return $defecto }
    return $respuesta.Trim()
}

function SiNo($texto, $defecto) {
    if (-not $defecto) { $defecto = 'S' }
    $respuesta = Preguntar "$texto (S/N)" $defecto
    return ($respuesta -match '^[sSyY]')
}

function LeerClave($texto) {
    $segura = Read-Host "  $texto" -AsSecureString
    $puntero = [Runtime.InteropServices.Marshal]::SecureStringToBSTR($segura)
    try { return [Runtime.InteropServices.Marshal]::PtrToStringBSTR($puntero) }
    finally { [Runtime.InteropServices.Marshal]::ZeroFreeBSTR($puntero) }
}

function ClaveNueva($texto) {
    while ($true) {
        $a = LeerClave $texto
        if ([string]::IsNullOrEmpty($a)) { Aviso 'La clave no puede quedar vacía.'; continue }
        $b = LeerClave 'Repite la clave'
        if ($a -ceq $b) { return $a }
        Aviso 'No coinciden. Otra vez.'
    }
}

function Descargar($urls, $destino) {
    foreach ($url in $urls) {
        Info "Descargando $url"
        try {
            Invoke-WebRequest -Uri $url -OutFile $destino -UseBasicParsing
            if ((Test-Path $destino) -and ((Get-Item $destino).Length -gt 0)) { return $true }
        } catch { Aviso "No se pudo: $($_.Exception.Message)" }
    }
    return $false
}

function Descomprimir($zip, $destino) {
    New-Item -ItemType Directory -Force -Path $destino | Out-Null
    if (Get-Command tar.exe -ErrorAction SilentlyContinue) {
        & tar.exe -xf $zip -C $destino
        if ($LASTEXITCODE -eq 0) { return }
    }
    Expand-Archive -Path $zip -DestinationPath $destino -Force
}

function PuertoAbierto($puerto) {
    $cliente = New-Object Net.Sockets.TcpClient
    try {
        $intento = $cliente.BeginConnect('127.0.0.1', $puerto, $null, $null)
        if (-not $intento.AsyncWaitHandle.WaitOne(600)) { return $false }
        $cliente.EndConnect($intento)
        return $true
    } catch { return $false } finally { $cliente.Close() }
}

function EsperarPuerto($puerto, $segundos) {
    for ($i = 0; $i -lt $segundos; $i++) {
        if (PuertoAbierto $puerto) { return $true }
        Start-Sleep -Seconds 1
    }
    return $false
}

function EsAdministrador {
    $yo = [Security.Principal.WindowsPrincipal][Security.Principal.WindowsIdentity]::GetCurrent()
    return $yo.IsInRole([Security.Principal.WindowsBuiltInRole]::Administrator)
}

function ComillasEnv($valor) {
    # Para el .env: entre comillas dobles, escapando \ y "
    return '"' + ($valor -replace '\\', '\\' -replace '"', '\"') + '"'
}

function DetectarIP {
    $ips = @()
    try {
        $ips = @(Get-NetIPConfiguration -ErrorAction Stop |
            Where-Object { $_.IPv4DefaultGateway -ne $null -and $_.NetAdapter.Status -eq 'Up' } |
            ForEach-Object { $_.IPv4Address.IPAddress })
    } catch {}
    if ($ips.Count -eq 0) {
        try {
            $ips = @(Get-NetIPAddress -AddressFamily IPv4 -ErrorAction Stop |
                Where-Object { $_.IPAddress -notlike '127.*' -and $_.IPAddress -notlike '169.254.*' } |
                ForEach-Object { $_.IPAddress })
        } catch {}
    }
    if ($ips.Count -eq 0) {
        $ips = @(ipconfig | Select-String 'IPv4' | ForEach-Object { ($_ -split ':')[-1].Trim() } |
            Where-Object { $_ -and $_ -notlike '127.*' -and $_ -notlike '169.254.*' })
    }
    return $ips
}

# =====================================================================================
Write-Host ''
Write-Host '  ╔══════════════════════════════════════════════════════╗' -ForegroundColor Yellow
Write-Host '  ║       TorneoHub Campus · instalador para Windows       ║' -ForegroundColor Yellow
Write-Host '  ╚══════════════════════════════════════════════════════╝' -ForegroundColor Yellow
Info 'Responde las preguntas. Lo que está entre [corchetes] es la respuesta por defecto: Enter la acepta.'
if (EsAdministrador) { Ok 'Corriendo como administrador.' }
else { Aviso 'Sin permisos de administrador: igual funciona (Python para tu usuario y MariaDB portable).' }

# =====================================================================================
Titulo '1. Proyecto'
$Raiz = $null
foreach ($candidato in @((Split-Path -Parent $DirInstalador), $DirInstalador)) {
    if ($candidato -and (Test-Path (Join-Path $candidato 'manage.py'))) { $Raiz = $candidato; break }
}
if ($Raiz) {
    Info "Encontré el proyecto en: $Raiz"
    if (-not (SiNo '¿Uso este?' 'S')) { $Raiz = $null }
}
if (-not $Raiz) {
    $Raiz = Preguntar '¿En qué carpeta lo instalo?' (Join-Path ([Environment]::GetFolderPath('Desktop')) 'torneohub')
    if (Test-Path (Join-Path $Raiz 'manage.py')) {
        Ok 'Ahí ya hay un proyecto: uso ese.'
    } else {
        $listo = $false
        if ((Get-Command git -ErrorAction SilentlyContinue) -and -not (Test-Path $Raiz)) {
            Info 'Clonando el repositorio con git...'
            & git clone $REPO_GIT $Raiz
            $listo = ($LASTEXITCODE -eq 0)
        }
        if (-not $listo) {
            $zip = Join-Path $env:TEMP 'torneohub.zip'
            $local = Get-ChildItem -Path $DirInstalador -Filter 'TorneHub*.zip' -ErrorAction SilentlyContinue | Select-Object -First 1
            if ($local) { Info "Uso el zip del pendrive: $($local.Name)"; Copy-Item $local.FullName $zip -Force; $listo = $true }
            else { $listo = Descargar @($REPO_ZIP) $zip }
            if (-not $listo) { Falla 'No pude descargar el proyecto. Revisa internet o deja el zip del repo junto al instalador.'; exit 1 }
            $temporal = Join-Path $env:TEMP ('torneohub_' + [guid]::NewGuid().ToString('N'))
            Descomprimir $zip $temporal
            $carpeta = Get-ChildItem -Path $temporal -Directory | Select-Object -First 1
            New-Item -ItemType Directory -Force -Path $Raiz | Out-Null
            Copy-Item -Path (Join-Path $carpeta.FullName '*') -Destination $Raiz -Recurse -Force
            Remove-Item $temporal -Recurse -Force -ErrorAction SilentlyContinue
        }
        if (-not (Test-Path (Join-Path $Raiz 'manage.py'))) { Falla "No quedó el proyecto en $Raiz"; exit 1 }
        Ok "Proyecto listo en $Raiz"
    }
}
Set-Location $Raiz
$Entorno = Join-Path $Raiz 'entorno'
$VenvPy = Join-Path $Entorno 'Scripts\python.exe'
$ArchivoEnv = Join-Path $Raiz '.env'
$DirMariaDB = Join-Path $Raiz '.mariadb'

# =====================================================================================
#  Si ya estaba instalado: modo rápido (solo encender)
# =====================================================================================
function IniciarMariaDBPortable($puerto) {
    $carpeta = Get-ChildItem -Path $DirMariaDB -Directory -Filter 'mariadb-*' -ErrorAction SilentlyContinue | Select-Object -First 1
    if (-not $carpeta) { return $false }
    $bin = Join-Path $carpeta.FullName 'bin'
    $servidor = Join-Path $bin 'mariadbd.exe'
    if (-not (Test-Path $servidor)) { $servidor = Join-Path $bin 'mysqld.exe' }
    $datos = Join-Path $DirMariaDB 'data'
    if (-not (Test-Path $datos)) {
        $instalarDb = Join-Path $bin 'mariadb-install-db.exe'
        if (-not (Test-Path $instalarDb)) { $instalarDb = Join-Path $bin 'mysql_install_db.exe' }
        Info 'Preparando la carpeta de datos de MariaDB...'
        & $instalarDb "--datadir=$datos" | Out-Host
        if ($LASTEXITCODE -ne 0) { Falla 'No se pudo preparar MariaDB.'; return $false }
    }
    Info "Encendiendo MariaDB portable en el puerto $puerto (ventana minimizada; no la cierres)..."
    Start-Process -FilePath $servidor -WindowStyle Minimized -ArgumentList @(
        "`"--datadir=$datos`"", "--port=$puerto", '--bind-address=127.0.0.1', '--console')
    if (EsperarPuerto $puerto 40) { Ok "MariaDB encendida en el puerto $puerto."; return $true }
    Falla 'MariaDB no respondió a tiempo.'
    return $false
}

function LeerEnv {
    $valores = @{}
    if (Test-Path $ArchivoEnv) {
        foreach ($linea in [IO.File]::ReadAllLines($ArchivoEnv)) {
            if ($linea -match '^\s*([A-Z_]+)\s*=\s*(.*)$') { $valores[$Matches[1]] = $Matches[2].Trim('"') }
        }
    }
    return $valores
}

function ActualizarIPEnEnv($ip) {
    $lineas = [IO.File]::ReadAllLines($ArchivoEnv) | ForEach-Object {
        if ($_ -match '^ALLOWED_HOSTS=') { "ALLOWED_HOSTS=127.0.0.1,localhost,$ip" } else { $_ }
    }
    [IO.File]::WriteAllLines($ArchivoEnv, [string[]]$lineas, (New-Object Text.UTF8Encoding $false))
}

function ElegirIP {
    Titulo 'IP de este PC (para teléfonos y TV)'
    $ips = @(DetectarIP)
    if ($ips.Count -gt 1) { Info ('IPs encontradas: ' + ($ips -join ', ')) }
    $ip = $null
    if ($ips.Count -ge 1) {
        $ip = $ips[0]
        if (-not (SiNo "La IP de este PC es $ip. ¿Es correcta?" 'S')) { $ip = $null }
    }
    while (-not ($ip -match '^\d{1,3}(\.\d{1,3}){3}$')) {
        Info 'Mírala con "ipconfig" (Dirección IPv4) y escríbela.'
        $ip = Preguntar 'IP de este PC' $null
    }
    return $ip
}

function AbrirFirewall {
    if (EsAdministrador) {
        $regla = "TorneoHub-$PUERTO_WEB"
        $existe = netsh advfirewall firewall show rule name="$regla" 2>$null | Select-String 'TorneoHub'
        if (-not $existe) {
            netsh advfirewall firewall add rule name="$regla" dir=in action=allow protocol=TCP localport=$PUERTO_WEB | Out-Null
        }
        Ok "Firewall: puerto $PUERTO_WEB abierto para la red."
    } else {
        Aviso "Sin administrador no puedo abrir el puerto $PUERTO_WEB en el firewall."
        Info 'Si Windows pregunta por Python al encender el servidor, acepta (redes privadas y públicas).'
        Info 'Si los otros PC no llegan, el firewall lo está bloqueando: pide al encargado del laboratorio.'
    }
}

function EncenderServidor($ip) {
    Titulo 'Servidor'
    AbrirFirewall
    Write-Host ''
    Write-Host '  ┌──────────────────────────────────────────────────────────────┐' -ForegroundColor Green
    Write-Host ("  │  Panel:        http://{0}:{1}/" -f $ip, $PUERTO_WEB) -ForegroundColor Green
    Write-Host ("  │  Pantallas TV: http://{0}:{1}/tv/" -f $ip, $PUERTO_WEB) -ForegroundColor Green
    Write-Host ("  │  App móvil:    http://{0}:{1}/app/" -f $ip, $PUERTO_WEB) -ForegroundColor Green
    Write-Host ("  │  API:          http://{0}:{1}/api/" -f $ip, $PUERTO_WEB) -ForegroundColor Green
    Write-Host '  └──────────────────────────────────────────────────────────────┘' -ForegroundColor Green
    Info 'Para apagar el servidor: Ctrl+C en esta ventana.'
    Write-Host ''
    Start-Process powershell -WindowStyle Hidden -ArgumentList @('-NoProfile', '-Command',
        "for (`$i = 0; `$i -lt 60; `$i++) { try { `$c = New-Object Net.Sockets.TcpClient('127.0.0.1', $PUERTO_WEB); `$c.Close(); break } catch { Start-Sleep 1 } }; Start-Process 'http://127.0.0.1:$PUERTO_WEB/'")
    & $VenvPy manage.py runserver "0.0.0.0:$PUERTO_WEB"
}

if ((Test-Path $VenvPy) -and (Test-Path $ArchivoEnv)) {
    Titulo 'Ya está instalado'
    if (SiNo '¿Solo encender (base de datos + servidor)? Si dices N, se reinstala todo.' 'S') {
        $envActual = LeerEnv
        if ($envActual['DB_ENGINE'] -ne 'sqlite') {
            $puerto = [int]$envActual['DB_PORT']
            if (-not $puerto) { $puerto = 3306 }
            if (-not (PuertoAbierto $puerto)) {
                if (Test-Path $DirMariaDB) { IniciarMariaDBPortable $puerto | Out-Null }
                elseif (Test-Path 'C:\xampp\mysql\bin\mysqld.exe') {
                    Start-Process 'C:\xampp\mysql\bin\mysqld.exe' -WindowStyle Minimized -ArgumentList @('--defaults-file=C:\xampp\mysql\bin\my.ini', '--standalone')
                    EsperarPuerto $puerto 30 | Out-Null
                }
            }
            if (-not (PuertoAbierto $puerto)) { Falla "No hay base de datos en el puerto $puerto. Enciende MySQL o reinstala con N."; exit 1 }
        }
        $ip = ElegirIP
        ActualizarIPEnEnv $ip
        & $VenvPy manage.py migrate --noinput | Out-Host
        EncenderServidor $ip
        exit 0
    }
}

# =====================================================================================
Titulo '2. Python'
function BuscarPython {
    $candidatos = @()
    if (Get-Command py -ErrorAction SilentlyContinue) { $candidatos += , @('py', '-3') }
    foreach ($nombre in @('python', 'python3')) {
        $cmd = Get-Command $nombre -ErrorAction SilentlyContinue
        if ($cmd -and $cmd.Source -notlike '*WindowsApps*') { $candidatos += , @($cmd.Source) }
    }
    $rutas = @("$env:LOCALAPPDATA\Programs\Python\Python3*\python.exe", "$env:ProgramFiles\Python3*\python.exe", 'C:\Python3*\python.exe')
    foreach ($patron in $rutas) {
        foreach ($archivo in @(Get-ChildItem $patron -ErrorAction SilentlyContinue)) { $candidatos += , @($archivo.FullName) }
    }
    foreach ($c in $candidatos) {
        $exe = $c[0]
        $extra = @()
        if ($c.Count -gt 1) { $extra = $c[1..($c.Count - 1)] }
        $salida = & $exe @extra -c "import sys; print(sys.version_info[0], sys.version_info[1], sys.executable)" 2>$null
        if ($LASTEXITCODE -eq 0 -and $salida) {
            $partes = "$salida".Trim() -split ' ', 3
            if ([int]$partes[0] -eq 3 -and [int]$partes[1] -ge 10) { return $partes[2] }
        }
    }
    return $null
}

$Python = BuscarPython
if (-not $Python) {
    Aviso 'No hay Python 3.10 o superior. Lo instalo solo para tu usuario (no necesita administrador).'
    if (Get-Command winget -ErrorAction SilentlyContinue) {
        & winget install -e --id Python.Python.3.12 --scope user --silent --accept-package-agreements --accept-source-agreements | Out-Host
        $Python = BuscarPython
    }
    if (-not $Python) {
        $instalador = Get-ChildItem -Path $DirInstalador -Filter 'python-3*.exe' -ErrorAction SilentlyContinue | Select-Object -First 1
        if ($instalador) { $exe = $instalador.FullName; Info "Uso el instalador del pendrive: $($instalador.Name)" }
        else {
            $exe = Join-Path $env:TEMP 'python-instalador.exe'
            if (-not (Descargar @($PYTHON_URL) $exe)) { Falla 'No pude descargar Python.'; exit 1 }
        }
        Info 'Instalando Python (1 o 2 minutos)...'
        Start-Process -FilePath $exe -Wait -ArgumentList @('/quiet', 'InstallAllUsers=0', 'PrependPath=1', 'Include_test=0', 'Include_launcher=0')
        $Python = BuscarPython
    }
    if (-not $Python) { Falla 'Python no quedó instalado. Instálalo a mano desde python.org y vuelve a correr esto.'; exit 1 }
}
Ok "Python: $Python"

# =====================================================================================
Titulo '3. Entorno virtual y dependencias'
if (-not (Test-Path $VenvPy)) {
    Info 'Creando el entorno virtual "entorno"...'
    & $Python -m venv $Entorno
    if ($LASTEXITCODE -ne 0) { Falla 'No se pudo crear el entorno virtual.'; exit 1 }
}
Info 'Instalando requirements.txt (Django, DRF, PyMySQL...)...'
& $VenvPy -m pip install --disable-pip-version-check -q -r (Join-Path $Raiz 'requirements.txt')
if ($LASTEXITCODE -ne 0) { Falla 'pip install falló. Revisa la conexión a internet.'; exit 1 }
Ok 'Dependencias instaladas.'

# =====================================================================================
Titulo '4. Base de datos'
Info '1) MySQL / MariaDB  (lo que pide la rúbrica)'
Info '2) SQLite          (un archivo, sin servidor: plan B)'
$opcionBase = Preguntar 'Elige 1 o 2' '1'

$CrearBasePy = @'
import os, sys
import pymysql

e = os.environ
base, usuario, clave = e["TH_DB"], e["TH_USER"], e["TH_PASS"]
if not base.replace("_", "").isalnum():
    sys.exit("El nombre de la base solo puede tener letras, números y _")
try:
    con = pymysql.connect(host=e["TH_HOST"], port=int(e["TH_PORT"]), user=e["TH_ROOT_USER"],
                          password=e["TH_ROOT_PASS"], charset="utf8mb4", autocommit=True)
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
try:
    pymysql.connect(host=e["TH_HOST"], port=int(e["TH_PORT"]), user=usuario, password=clave, database=base).close()
except Exception as error:
    sys.exit(f"La base se creó, pero el usuario nuevo no puede entrar: {error}")
print("Base y usuario listos.")
'@

function CrearBase($datos) {
    $script = Join-Path $env:TEMP 'torneohub_crear_base.py'
    [IO.File]::WriteAllText($script, $CrearBasePy, (New-Object Text.UTF8Encoding $false))
    $env:TH_HOST = '127.0.0.1'; $env:TH_PORT = "$($datos.Puerto)"
    $env:TH_ROOT_USER = $datos.RootUsuario; $env:TH_ROOT_PASS = $datos.RootClave
    $env:TH_DB = $datos.Base; $env:TH_USER = $datos.Usuario; $env:TH_PASS = $datos.Clave
    & $VenvPy $script | Out-Host
    $ok = ($LASTEXITCODE -eq 0)
    foreach ($v in 'TH_ROOT_PASS', 'TH_PASS') { Remove-Item "Env:$v" -ErrorAction SilentlyContinue }
    Remove-Item $script -ErrorAction SilentlyContinue
    return $ok
}

function PrepararMariaDBPortable($puerto) {
    if (-not (Get-ChildItem -Path $DirMariaDB -Directory -Filter 'mariadb-*' -ErrorAction SilentlyContinue)) {
        $zip = Join-Path $env:TEMP 'mariadb-portable.zip'
        $local = Get-ChildItem -Path $DirInstalador -Filter 'mariadb-*winx64.zip' -ErrorAction SilentlyContinue | Select-Object -First 1
        if ($local) { Info "Uso el zip del pendrive: $($local.Name)"; Copy-Item $local.FullName $zip -Force }
        elseif (-not (Descargar $MARIADB_URLS $zip)) { Falla 'No pude descargar MariaDB.'; return $false }
        Info 'Descomprimiendo MariaDB (puede tardar un poco)...'
        Descomprimir $zip $DirMariaDB
    }
    return (IniciarMariaDBPortable $puerto)
}

$Base = $null
if ($opcionBase -ne '2') {
    $datos = @{ Puerto = 3306; RootUsuario = 'root'; RootClave = ''; Base = 'torneohub'; Usuario = 'torneohub'; Clave = '' }
    $hayServidor = PuertoAbierto 3306
    if (-not $hayServidor -and (Test-Path 'C:\xampp\mysql\bin\mysqld.exe')) {
        Info 'Encontré XAMPP: enciendo su MySQL...'
        Start-Process 'C:\xampp\mysql\bin\mysqld.exe' -WindowStyle Minimized -ArgumentList @('--defaults-file=C:\xampp\mysql\bin\my.ini', '--standalone')
        $hayServidor = EsperarPuerto 3306 30
    }
    $portable = $false
    if (-not $hayServidor) {
        if ((Test-Path $DirMariaDB) -or (SiNo 'No hay MySQL en este PC. ¿Uso MariaDB portable (unos 90 MB, sin instalar nada)?' 'S')) {
            $portable = PrepararMariaDBPortable 3306
        }
    }
    if ($hayServidor -or $portable) {
        if ($hayServidor) {
            Ok 'Hay un servidor MySQL/MariaDB en el puerto 3306.'
            $datos.RootUsuario = Preguntar 'Usuario administrador de la base' 'root'
            $datos.RootClave = LeerClave "Clave de $($datos.RootUsuario) (Enter si no tiene, como en XAMPP)"
        }
        $datos.Base = Preguntar 'Nombre de la base' 'torneohub'
        $datos.Usuario = Preguntar 'Usuario de la base para TorneoHub' 'torneohub'
        $datos.Clave = ClaveNueva "Clave para el usuario $($datos.Usuario)"
        $creada = CrearBase $datos
        $intentos = 0
        while (-not $creada -and $hayServidor -and $intentos -lt 2) {
            $intentos++
            if (-not (SiNo '¿Pruebo con otra clave de administrador?' 'S')) { break }
            $datos.RootClave = LeerClave "Clave de $($datos.RootUsuario)"
            $creada = CrearBase $datos
        }
        if (-not $creada -and $hayServidor -and (SiNo '¿Uso mejor una MariaDB portable propia en el puerto 3307?' 'S')) {
            if (PrepararMariaDBPortable 3307) {
                $datos.Puerto = 3307; $datos.RootUsuario = 'root'; $datos.RootClave = ''
                $creada = CrearBase $datos
            }
        }
        if ($creada) { $Base = $datos; Ok "Base '$($datos.Base)' lista con el usuario '$($datos.Usuario)'." }
    }
    if (-not $Base) {
        Falla 'No se pudo dejar lista la base MySQL/MariaDB.'
        if (-not (SiNo '¿Sigo con SQLite (plan B)?' 'S')) { exit 1 }
    }
}
if (-not $Base) { Ok 'Se usará SQLite (archivo db.sqlite3 en la carpeta del proyecto).' }

# =====================================================================================
$ip = ElegirIP

Titulo '5. Archivo .env'
if (Test-Path $ArchivoEnv) {
    Copy-Item $ArchivoEnv (Join-Path $Raiz '.env.respaldo') -Force
    Info 'El .env anterior quedó respaldado como .env.respaldo'
}
$caracteres = [char[]]'abcdefghijklmnopqrstuvwxyzABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789'
$secreto = -join (1..50 | ForEach-Object { $caracteres | Get-Random })
$lineas = @(
    '# Escrito por instaladores/instalar.bat',
    "SECRET_KEY=$secreto",
    'DEBUG=True'
)
if ($Base) {
    $lineas += @(
        'DB_ENGINE=mysql',
        "DB_NAME=$($Base.Base)",
        "DB_USER=$($Base.Usuario)",
        ('DB_PASSWORD=' + (ComillasEnv $Base.Clave)),
        'DB_HOST=127.0.0.1',
        "DB_PORT=$($Base.Puerto)"
    )
} else {
    $lineas += @('DB_ENGINE=sqlite', 'DB_NAME=torneohub', 'DB_USER=torneohub', 'DB_PASSWORD=', 'DB_HOST=127.0.0.1', 'DB_PORT=3306')
}
$lineas += @("ALLOWED_HOSTS=127.0.0.1,localhost,$ip", 'CORS_ALLOWED_ORIGINS=')
[IO.File]::WriteAllLines($ArchivoEnv, [string[]]$lineas, (New-Object Text.UTF8Encoding $false))
Ok '.env escrito.'

# =====================================================================================
Titulo '6. Tablas y datos de demostración'
& $VenvPy manage.py migrate --noinput | Out-Host
if ($LASTEXITCODE -ne 0) { Falla 'migrate falló (mira el error de arriba).'; exit 1 }
Ok 'Tablas creadas.'
if (SiNo '¿Cargo los datos de demostración (eventos, torneos, pantallas...)?' 'S') {
    $argumentos = @('manage.py', 'cargar_demo')
    if (SiNo '¿Borro antes los datos que ya hubiera (--reset)?' 'N') { $argumentos += '--reset' }
    & $VenvPy @argumentos | Out-Host
    if ($LASTEXITCODE -eq 0) { Ok 'Datos de demostración cargados.' } else { Aviso 'cargar_demo falló (mira el error de arriba).' }
}

Titulo '7. Superusuario (para /admin/)'
if (SiNo '¿Creo un superusuario?' 'S') {
    $usuarioAdmin = Preguntar 'Usuario' 'admin'
    $correoAdmin = Preguntar 'Correo (opcional)' 'admin@torneohub.local'
    $claveAdmin = ClaveNueva 'Clave del superusuario'
    $env:DJANGO_SUPERUSER_PASSWORD = $claveAdmin
    & $VenvPy manage.py createsuperuser --noinput --username $usuarioAdmin --email $correoAdmin 2>&1 | Out-Host
    if ($LASTEXITCODE -eq 0) { Ok "Superusuario '$usuarioAdmin' creado." }
    else { Aviso 'No se creó (puede que ese usuario ya exista).' }
    Remove-Item Env:DJANGO_SUPERUSER_PASSWORD -ErrorAction SilentlyContinue
}

EncenderServidor $ip
