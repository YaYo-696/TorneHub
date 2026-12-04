// URL por defecto de la API (la APK permite cambiarla desde la entrada: "Servidor").
//
// El teléfono NO puede usar 127.0.0.1: esa dirección es el propio teléfono.
// Hay que poner la IP del PC donde corre Django, en la misma red Wi-Fi:
//   Windows: ipconfig        (Dirección IPv4)
//   Linux:   ip -4 addr      (la de wlan0 / wlp...)
// y levantar Django con: python manage.py runserver 0.0.0.0:8000
//
// Es solo el valor por defecto: en la APK la dirección se cambia desde la
// pantalla de entrada ("Servidor") y queda guardada en el teléfono (servidor.js).
export const API_URL = "http://10.158.254.7:8000/api";
