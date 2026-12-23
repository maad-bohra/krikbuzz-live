const SHELL = "krik-shell-v1";
const DATA = "krik-data-v1";
const LIVE_DATA = /\/matches\/[^/]+\/(scorecard|scoreboard|statistics)$/;

self.addEventListener("install", (event) => {
  event.waitUntil(caches.open(SHELL).then((c) => c.addAll(["/", "/manifest.webmanifest", "/icon-192.png"])).then(() => self.skipWaiting()));
});
self.addEventListener("activate", (event) => {
  event.waitUntil(caches.keys().then((names) => Promise.all(names.filter((n) => ![SHELL, DATA].includes(n)).map((n) => caches.delete(n)))).then(() => clients.claim()));
});
self.addEventListener("message", (event) => {  // the page tells us which built files it loaded
  if (event.data?.cache) event.waitUntil(caches.open(SHELL).then((c) => c.addAll(event.data.cache)).catch(() => {}));
});

async function networkFirst(request, name, fallbackKey) {
  const cache = await caches.open(name);
  try {
    const response = await fetch(request);
    if (response.ok) cache.put(fallbackKey || request, response.clone());
    return response;
  } catch (err) {
    const saved = await cache.match(fallbackKey || request);
    if (saved) return saved;
    throw err;
  }
}

self.addEventListener("fetch", (event) => {
  const request = event.request;
  if (request.method !== "GET") return;
  const url = new URL(request.url);
  if (LIVE_DATA.test(url.pathname)) return event.respondWith(networkFirst(request, DATA));  // last known scorecard
  if (url.origin !== location.origin) return;
  if (request.mode === "navigate") return event.respondWith(networkFirst(request, SHELL, "/"));
  if (url.pathname.startsWith("/assets/")) {
    event.respondWith(caches.match(request).then((hit) => hit || fetch(request).then((res) => {
      caches.open(SHELL).then((c) => c.put(request, res.clone()));
      return res;
    })));
  }
});

self.addEventListener("push", (event) => {
  const data = event.data ? event.data.json() : {};
  event.waitUntil(self.registration.showNotification(data.title || "Krikbuzz Live", {
    body: data.body, icon: "/icon-192.png", badge: "/icon-192.png", data: { url: data.url || "/live" } }));
});
self.addEventListener("notificationclick", (event) => {
  event.notification.close();
  event.waitUntil(clients.matchAll({ type: "window" }).then((open) =>
    open.length ? open[0].focus() : clients.openWindow(event.notification.data.url)));
});
