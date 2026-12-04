#!/usr/bin/env bash
# Genera la APK de TorneoHub EN ESTE PC (Linux Mint / Ubuntu / Debian).
# Sin cuentas ni nube: todo se compila aquí.
#
#   cd movil
#   bash generar_apk.sh
#
# La primera vez descarga e instala lo que Android exige para compilar
# (JDK 17 y las herramientas del SDK de Android, en ~/Android/Sdk). Las
# siguientes veces solo compila. Al final deja el archivo en movil/TorneoHub.apk
# y, si hay un teléfono conectado por USB con "Depuración USB", lo instala.
set -euo pipefail
cd "$(dirname "$0")"

paso() { printf '\n\033[1;34m==> %s\033[0m\n' "$1"; }

# --- 1. Java 17 ------------------------------------------------------------
paso "Java 17"
JDK17="$(ls -d /usr/lib/jvm/java-17-openjdk-* 2>/dev/null | head -n1 || true)"
if [ -z "$JDK17" ]; then
  echo "Falta el JDK 17: se instala con apt (pide tu clave)."
  sudo apt-get update
  sudo apt-get install -y openjdk-17-jdk-headless unzip curl
  JDK17="$(ls -d /usr/lib/jvm/java-17-openjdk-* | head -n1)"
fi
export JAVA_HOME="$JDK17"
export PATH="$JAVA_HOME/bin:$PATH"
echo "OK: $JAVA_HOME"

# --- 2. SDK de Android -----------------------------------------------------
paso "SDK de Android"
export ANDROID_HOME="${ANDROID_HOME:-$HOME/Android/Sdk}"
export ANDROID_SDK_ROOT="$ANDROID_HOME"
SDKMANAGER="$ANDROID_HOME/cmdline-tools/latest/bin/sdkmanager"
if [ ! -x "$SDKMANAGER" ]; then
  echo "Descargando las herramientas de línea de comandos de Android (~150 MB)…"
  command -v unzip >/dev/null || sudo apt-get install -y unzip
  temporal="$(mktemp -d)"
  curl -fL --progress-bar -o "$temporal/herramientas.zip" \
    https://dl.google.com/android/repository/commandlinetools-linux-11076708_latest.zip
  unzip -q "$temporal/herramientas.zip" -d "$temporal"
  mkdir -p "$ANDROID_HOME/cmdline-tools"
  rm -rf "$ANDROID_HOME/cmdline-tools/latest"
  mv "$temporal/cmdline-tools" "$ANDROID_HOME/cmdline-tools/latest"
  rm -rf "$temporal"
fi
# Aceptar las licencias permite que Gradle baje solo la plataforma que necesita.
yes | "$SDKMANAGER" --licenses >/dev/null 2>&1 || true
[ -x "$ANDROID_HOME/platform-tools/adb" ] || "$SDKMANAGER" "platform-tools"
echo "OK: $ANDROID_HOME"

# --- 3. Dependencias de la app ---------------------------------------------
paso "Dependencias de la app"
[ -d node_modules ] || npm install
for modulo in @react-native-async-storage/async-storage expo-build-properties; do
  [ -d "node_modules/$modulo" ] || { npm install; break; }
done
echo "OK"

# --- 4. Proyecto Android nativo (se regenera desde app.json) ---------------
paso "Proyecto Android"
rm -rf android
CI=1 npx expo prebuild --platform android --no-install
echo "sdk.dir=$ANDROID_HOME" > android/local.properties

# --- 5. Compilar -------------------------------------------------------------
paso "Compilando la APK (la primera vez tarda 10 a 20 minutos)"
compilar() { (cd android && ./gradlew assembleRelease --no-daemon); }
if ! compilar; then
  # Casi siempre es una descarga cortada (Gradle baja ~1 GB la primera vez).
  echo "Falló la compilación: se reintenta una vez, retomando lo ya descargado…"
  compilar
fi
cp android/app/build/outputs/apk/release/app-release.apk TorneoHub.apk

# --- 6. Instalar en el teléfono si está conectado por USB --------------------
ADB="$ANDROID_HOME/platform-tools/adb"
if "$ADB" devices | awk 'NR>1 && $2=="device"' | grep -q .; then
  paso "Instalando en el teléfono conectado"
  "$ADB" install -r TorneoHub.apk
fi

paso "Listo: $(pwd)/TorneoHub.apk"
echo "Pásalo al teléfono (cable, Drive, Telegram…) y ábrelo para instalarlo."
