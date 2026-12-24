const CACHE = "okoscan-1aaf8abd46";
const FILES = ["./", "assets/cassava.svg", "assets/icon-192.png", "assets/icon-512.png", "assets/icon.svg", "assets/leaf-scan.svg", "assets/maize.svg", "css/styles.css", "data/advice.json", "data/confusion.png", "data/gradcam.png", "data/metrics.json", "index.html", "js/app.js", "js/i18n.js", "js/quality.js", "manifest.webmanifest", "model/group1-shard1of1.bin", "model/model.json", "samples/cassava_bacterial_blight_1.jpg", "samples/cassava_bacterial_blight_2.jpg", "samples/cassava_brown_streak_1.jpg", "samples/cassava_brown_streak_2.jpg", "samples/cassava_green_mottle_1.jpg", "samples/cassava_green_mottle_2.jpg", "samples/cassava_healthy_1.jpg", "samples/cassava_healthy_2.jpg", "samples/cassava_mosaic_1.jpg", "samples/cassava_mosaic_2.jpg", "samples/maize_blight_1.jpg", "samples/maize_blight_2.jpg", "samples/maize_fall_armyworm_1.jpg", "samples/maize_fall_armyworm_2.jpg", "samples/maize_gray_spot_1.jpg", "samples/maize_gray_spot_2.jpg", "samples/maize_healthy_1.jpg", "samples/maize_healthy_2.jpg", "vendor/tf.min.js"];

self.addEventListener("install", (e) => {
  e.waitUntil(caches.open(CACHE).then((c) => c.addAll(FILES)).then(() => self.skipWaiting()));
});

self.addEventListener("activate", (e) => {
  e.waitUntil(caches.keys().then((keys) => Promise.all(keys.filter((k) => k !== CACHE).map((k) => caches.delete(k)))).then(() => self.clients.claim()));
});

self.addEventListener("fetch", (e) => {
  if (e.request.method !== "GET") return;
  e.respondWith(caches.match(e.request, { ignoreSearch: true }).then((hit) => hit || fetch(e.request)));
});
