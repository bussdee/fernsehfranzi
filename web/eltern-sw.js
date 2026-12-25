/* FernsehFranzi 8.0.280 – Service Worker der Eltern-App (PWA).
 * - Seiten: zuerst das Netz (immer der aktuelle Stand vom Fernseher); ohne Netz die Offline-Seite.
 * - Oberfläche (CSS, JS, Schriften, App-Symbole): zuerst das Netz, gespeichert für die Offline-Seite und schwaches WLAN.
 * - /api/ und alles mit Daten (Bilder des Kindes, Medien) wird NIE gespeichert - nur Oberfläche, keine privaten Daten. */
const SPEICHER = "ff-eltern-v1";
const OFFLINE = "/eltern-offline.html";
const VORAB = [OFFLINE, "/css/eltern.css", "/css/start.css", "/icons/app/icon-192.png", "/eltern.webmanifest"];
const OBERFLAECHE = /^\/(css\/|js\/eltern|js\/gemeinsam|fonts\/|icons\/app\/)/;

self.addEventListener("install", (e) => {
  e.waitUntil(caches.open(SPEICHER).then((c) => c.addAll(VORAB)).then(() => self.skipWaiting()));
});

self.addEventListener("activate", (e) => {
  e.waitUntil(caches.keys()
    .then((alle) => Promise.all(alle.filter((n) => n !== SPEICHER).map((n) => caches.delete(n))))
    .then(() => self.clients.claim()));
});

self.addEventListener("fetch", (e) => {
  const r = e.request;
  if (r.method !== "GET") return;
  const url = new URL(r.url);
  if (url.origin !== self.location.origin || url.pathname.startsWith("/api/")) return;
  if (r.mode === "navigate") {
    e.respondWith(fetch(r).catch(() => caches.match(OFFLINE)));
    return;
  }
  if (OBERFLAECHE.test(url.pathname)) {
    /* zuerst das Netz: nach einem Update nie alte und neue Module gemischt; der Speicher hilft nur ohne Netz */
    e.respondWith(fetch(r).then((a) => {
      if (a.ok) { const kopie = a.clone(); caches.open(SPEICHER).then((c) => c.put(r, kopie)); }
      return a;
    }).catch(() => caches.match(r)));
  }
});
