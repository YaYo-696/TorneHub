/*
 * Service worker de TorneoHub (panel y app móvil).
 *
 * Guarda una copia de las pantallas y los archivos estáticos. Si Django está
 * apagado, la pantalla carga desde esa copia y muestra "No hay conexión con la
 * API". Las respuestas de /api/ NUNCA se guardan: así nunca se muestran datos viejos.
 */
const CACHE = "torneohub-v1";
const PRECARGA = [
  "/sin-conexion/",
  "/tv/",
  "{{ static_prefix }}comun/api.js",
  "{{ static_prefix }}web/panel.css",
  "{{ static_prefix }}movil/app.css",
  "{{ static_prefix }}movil/app.js",
];

self.addEventListener("install", (evento) => {
  evento.waitUntil(
    caches.open(CACHE).then((cache) => Promise.all(PRECARGA.map((url) => cache.add(url).catch(() => null))))
  );
  self.skipWaiting();
});

self.addEventListener("activate", (evento) => {
  evento.waitUntil(
    caches.keys().then((nombres) => Promise.all(nombres.filter((n) => n !== CACHE).map((n) => caches.delete(n))))
  );
  self.clients.claim();
});

self.addEventListener("fetch", (evento) => {
  const peticion = evento.request;
  const url = new URL(peticion.url);
  if (peticion.method !== "GET" || url.origin !== self.location.origin) return;
  // La API, el admin y el login de DRF van siempre directo al servidor.
  if (url.pathname.startsWith("/api") || url.pathname.startsWith("/admin")) return;

  // Primero la red; si falla, la copia guardada.
  evento.respondWith(
    fetch(peticion)
      .then((respuesta) => {
        if (respuesta.ok) {
          const copia = respuesta.clone();
          caches.open(CACHE).then((cache) => cache.put(peticion, copia));
        }
        return respuesta;
      })
      .catch(() => copiaGuardada(peticion))
  );
});

async function copiaGuardada(peticion) {
  const guardada = await caches.match(peticion);
  if (guardada) return guardada;
  if (peticion.mode === "navigate") {
    const aviso = await caches.match("/sin-conexion/");
    if (aviso) return aviso;
  }
  return new Response("Sin conexión", { status: 503, headers: { "X-Sin-Conexion": "1" } });
}
