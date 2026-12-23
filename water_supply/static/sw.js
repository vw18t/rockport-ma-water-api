"use strict";

// Network first for everything, so a new release or new figures show as soon as there is a connection.
// The saved copy is only used when the network or the server fails.
const CACHE = "rockport-water-v1";
const SHELL = ["./", "app.css", "app.js", "manifest.webmanifest", "icons/icon-192.png"];

self.addEventListener("install", (event) => {
  event.waitUntil(caches.open(CACHE).then((cache) => cache.addAll(SHELL)).then(() => self.skipWaiting()));
});

self.addEventListener("activate", (event) => {
  event.waitUntil(
    caches.keys()
      .then((keys) => Promise.all(keys.filter((key) => key !== CACHE).map((key) => caches.delete(key))))
      .then(() => self.clients.claim()),
  );
});

async function savedCopy(request) {
  const saved = await caches.match(request);
  if (!saved) return undefined;
  const headers = new Headers(saved.headers);
  headers.set("X-Saved-On-Device", "1");
  return new Response(saved.body, { status: saved.status, headers });
}

async function networkFirst(request) {
  try {
    const response = await fetch(request);
    if (response.ok) {
      const cache = await caches.open(CACHE);
      await cache.put(request, response.clone());
      return response;
    }
    return (await savedCopy(request)) ?? response;
  } catch (error) {
    const saved = await savedCopy(request);
    if (saved) return saved;
    throw error;
  }
}

self.addEventListener("fetch", (event) => {
  const url = new URL(event.request.url);
  if (event.request.method !== "GET" || url.origin !== location.origin) return;
  event.respondWith(networkFirst(event.request));
});
