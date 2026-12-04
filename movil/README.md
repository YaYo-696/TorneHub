# TorneoHub — App móvil (APK de Android)

App de terreno de TorneoHub Campus para **jugadores, jueces y porteros**. Se instala como **APK propia** (`cl.inacap.torneohub`, con su ícono y su nombre), no se abre dentro de Expo Go. Consume la misma API REST que el front web.

La explicación de cada pantalla está en el [README principal](../README.md#app-móvil-movil).

## Generar la APK

```
bash generar_apk.sh
```

Se compila **en el PC**, sin cuentas y sin nube. El script:
1. Instala el JDK 17 con `apt` si falta (pide la clave).
2. Descarga las herramientas del SDK de Android en `~/Android/Sdk` si faltan y acepta sus licencias.
3. Instala las dependencias de la app si faltan.
4. Genera el proyecto Android nativo desde `app.json` (`expo prebuild`, en local) y lo compila con Gradle.
5. Deja **`TorneoHub.apk`** en esta carpeta y, si hay un teléfono conectado por USB con *Depuración USB*, lo instala.

La primera vez descarga unos 3 GB y tarda de 10 a 20 minutos; después solo compila. La APK va firmada con la llave de depuración: sirve para instalarla, no para la Play Store. La carpeta `android/` se genera en cada compilación y está en `.gitignore`.

## Instalarla y conectarla

1. Pasa el `.apk` al teléfono (cable, Drive o Telegram) y ábrelo. Android pide permitir "instalar apps desconocidas" la primera vez.
2. En el PC, levanta la API con `python iniciar.py` (o `python manage.py runserver 0.0.0.0:8000`). El script muestra la IP del PC.
3. En la app, abajo en la entrada: **Servidor: … · Cambiar** → escribe la IP (por ejemplo `192.168.1.50`) → **Probar y guardar**. La app prueba que la API responda y la deja guardada en el teléfono: no hay que volver a compilar cuando cambia la red.

## Desarrollo con Expo Go

Para programar sin compilar en cada cambio: `npx expo start` (o `python iniciar.py --expo`) y escanear el QR con Expo Go.

## Archivos

| Archivo | Qué es |
|---|---|
| `app.json` | Nombre, ícono, paquete de Android (`cl.inacap.torneohub`), permiso de vibración y `usesCleartextTraffic` (la API va por `http://` en la red local) |
| `generar_apk.sh` | Compila la APK en el PC (Linux) |
| `src/config.js` | URL por defecto de la API (la escribe `iniciar.py`) |
| `src/servidor.js` | La URL en uso: se cambia desde la entrada y se guarda en el teléfono (AsyncStorage) |
| `src/api.js` | Único wrapper de `fetch`: timeout, token, errores de DRF por campo y estado de conexión |
| `src/sesion.jsx` | Quién entró (persona, rol y token) y a qué pantallas va |
| `src/app/` | Pantallas (Expo Router): `index.jsx` (entrada con RUT y PIN), `(jugador)/`, `(juez)/`, `(portero)/` |
| `src/Teclado.jsx`, `src/CargaMarca.jsx`, `src/Servidor.jsx`, `src/ui.jsx`, `src/formato.js` | Piezas compartidas |
