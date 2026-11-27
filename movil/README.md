# TorneoHub — App móvil (Expo)

App de terreno de TorneoHub Campus, con tres pestañas: **Jugador**, **Juez** y **Check-in**. Consume la misma API REST que el front web.

La instalación, el cambio de IP y la explicación de cada pestaña están en el [README principal](../README.md#8-app-móvil).

Resumen:

```
npm install        # solo la primera vez
npx expo start     # abre Expo Go en el teléfono y escanea el QR
```

| Archivo | Qué es |
|---|---|
| `src/config.js` | Único lugar con la URL de la API (la IP del PC en la Wi-Fi) |
| `src/api.js` | Único wrapper de `fetch`: timeout, errores de DRF por campo y estado de conexión |
| `src/app/` | Pantallas (Expo Router): `_layout.jsx` (pestañas), `index.jsx` (Jugador), `juez.jsx`, `checkin.jsx` |
| `src/JuezPartidas.jsx`, `src/JuezCubo.jsx` | Los dos modos de la pestaña Juez |
| `src/BuscarRut.jsx`, `src/ui.jsx`, `src/formato.js` | Piezas compartidas |
