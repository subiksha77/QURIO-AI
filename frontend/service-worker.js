const CACHE_NAME = "qurio-app-shell-v3";
const APP_SHELL = [
  "./index.html",
  "./login.html",
  "./register.html",
  "./forgot-password.html",
  "./reset-password.html",
  "./dashboard.html",
  "./assistant.html",
  "./documents.html",
  "./notes.html",
  "./planner.html",
  "./quizzes.html",
  "./games.html",
  "./motivation.html",
  "./progress.html",
  "./security.html",
  "./settings.html",
  "./css/style.css",
  "./css/responsive.css",
  "./css/dashboard.css",
  "./css/components.css",
  "./css/auth.css",
  "./assets/logo.svg",
  "./js/config.js",
  "./js/api.js",
  "./js/app.js",
  "./js/offline-lessons.js",
  "./js/assistant.js",
  "./js/auth.js",
  "./js/notes.js",
  "./js/motivation.js",
  "./js/games.js",
  "./js/documents.js",
  "./js/dashboard.js",
  "./js/quizzes.js",
  "./js/progress.js",
  "./js/planner.js",
  "./js/security.js",
  "./js/settings.js"
];

self.addEventListener("install", event => {
  event.waitUntil(caches.open(CACHE_NAME).then(cache => cache.addAll(APP_SHELL)));
  self.skipWaiting();
});

self.addEventListener("activate", event => {
  event.waitUntil(
    caches.keys().then(keys => Promise.all(
      keys.filter(key => key.startsWith("qurio-app-shell-") && key !== CACHE_NAME)
        .map(key => caches.delete(key))
    ))
  );
  self.clients.claim();
});

self.addEventListener("fetch", event => {
  const request = event.request;
  const url = new URL(request.url);
  if (request.method !== "GET" || url.origin !== self.location.origin || url.pathname.startsWith("/api/")) return;
  if (request.mode !== "navigate" && !["script", "style", "image", "font"].includes(request.destination)) return;

  event.respondWith((async () => {
    const cache = await caches.open(CACHE_NAME);
    try {
      const response = await fetch(request);
      if (response.ok) await cache.put(request, response.clone());
      return response;
    } catch {
      const cached = await cache.match(request, { ignoreSearch: true });
      if (cached) return cached;
      if (request.mode === "navigate") {
        const fallback = await cache.match("./index.html");
        if (fallback) return fallback;
      }
      return Response.error();
    }
  })());
});
