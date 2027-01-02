const CACHE_NAME = "qurio-app-shell-v11";
const APP_SHELL = [
  "./assets/logo.svg",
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
  "./onboarding.html",
  "./learning.html",
  "./flashcards.html",
  "./mindmaps.html",
  "./exams.html",
  "./coding.html",
  "./career.html",
  "./rooms.html",
  "./community.html",
  "./twin.html",
  "./classrooms.html",
  "./admin.html",
  "./privacy.html",
  "./terms.html",
  "./manifest.webmanifest",
  "./css/style.css",
  "./css/responsive.css",
  "./css/dashboard.css",
  "./css/components.css",
  "./css/auth.css",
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
  ,"./js/onboarding.js",
  "./js/learning.js",
  "./js/flashcards.js",
  "./js/mindmaps.js",
  "./js/exams.js",
  "./js/coding.js",
  "./js/career.js",
  "./js/rooms.js",
  "./js/community.js",
  "./js/twin.js",
  "./js/classrooms.js",
  "./js/admin.js"
];

self.addEventListener("install", event => {
  const shellRequests = APP_SHELL.map(path =>
    new Request(new URL(path, self.location.href), { cache: "reload" })
  );
  event.waitUntil(caches.open(CACHE_NAME).then(cache => cache.addAll(shellRequests)));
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
      const response = await fetch(request, { cache: "reload" });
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
