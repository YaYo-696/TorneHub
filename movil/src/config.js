// Único lugar donde aparece la URL de la API.
//
// El teléfono NO puede usar 127.0.0.1: esa dirección es el propio teléfono.
// Hay que poner la IP del PC donde corre Django, en la misma red Wi-Fi:
//   Windows: ipconfig        (Dirección IPv4)
//   Linux:   ip -4 addr      (la de wlan0 / wlp...)
// y levantar Django con: python manage.py runserver 0.0.0.0:8000
//
// El día de la presentación se cambia por la IP del PC en la red del docente.
export const API_URL = "http://192.168.1.10:8000/api";
