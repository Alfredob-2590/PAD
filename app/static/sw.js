const CACHE_NAME = "pad-pointage-v1";
const urlsToCache = [
    "/",
    "/static/css/pad.css",
    "/static/js/camera.js",
    "/static/js/pwa.js"
];

self.addEventListener("install", event => {
    event.waitUntil(
        caches.open(CACHE_NAME).then(cache => cache.addAll(urlsToCache))
    );
});

self.addEventListener("fetch", event => {
    event.respondWith(
        caches.match(event.request).then(response => response || fetch(event.request))
    );
});