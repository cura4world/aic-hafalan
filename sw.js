// Ayat Hafalan — offline cache. Naikkan VERSION setiap kali isi diubah.
const VERSION = "v18"; // samakan dengan APPV di index.html
const AUDIO_CACHE = "audio-v3"; // suara ayat; tidak dihapus saat VERSION naik
const CORE = ["./", "./index.html", "./manifest.webmanifest", "./icons/icon-192.png", "./icons/icon-512.png", "./icons/apple-touch-icon.png"];
self.addEventListener("install", e => {
  e.waitUntil(caches.open(VERSION).then(c => c.addAll(CORE.map(u => new Request(u, { cache: "reload" })))).then(() => self.skipWaiting()));
});
self.addEventListener("activate", e => {
  e.waitUntil(caches.keys().then(keys => Promise.all(keys.filter(k => k !== VERSION && k !== AUDIO_CACHE).map(k => caches.delete(k)))).then(() => self.clients.claim()));
});
// suara: simpan utuh sekali, lalu layani juga permintaan "Range" (dibutuhkan Safari/Chrome untuk <audio>)
async function audioResponse(req) {
  const url = req.url.split("#")[0].split("?")[0];
  const cache = await caches.open(AUDIO_CACHE);
  let res = await cache.match(url);
  if (!res) {
    let net;
    try { net = await fetch(url); } catch (err) { return new Response("", { status: 504 }); }
    if (!net.ok) return net;
    await cache.put(url, net.clone());
    res = net;
  }
  const range = req.headers.get("range");
  if (!range) return res;
  const buf = await res.arrayBuffer();
  const total = buf.byteLength;
  const m = /bytes=(\d*)-(\d*)/.exec(range);
  let start = 0, end = total - 1;
  if (m) {
    if (m[1] === "" && m[2] !== "") { start = Math.max(0, total - Number(m[2])); }
    else { start = Number(m[1] || 0); if (m[2] !== "") end = Math.min(Number(m[2]), total - 1); }
  }
  if (start >= total) return new Response("", { status: 416, headers: { "Content-Range": "bytes */" + total } });
  return new Response(buf.slice(start, end + 1), { status: 206, headers: {
    "Content-Type": "audio/mpeg", "Accept-Ranges": "bytes",
    "Content-Range": "bytes " + start + "-" + end + "/" + total, "Content-Length": String(end - start + 1) } });
}
self.addEventListener("fetch", e => {
  const req = e.request;
  if (req.method !== "GET") return;
  const url = new URL(req.url);
  if (url.origin === location.origin && /\/audio\/[^/]+\.mp3$/.test(url.pathname)) {
    e.respondWith(audioResponse(req));
  } else if (url.origin === location.origin) {
    // halaman: coba jaringan dulu supaya versi baru cepat terlihat, cadangan dari cache
    // no-cache: selalu tanya server, jangan pakai salinan browser (GitHub Pages menyimpan 10 menit)
    e.respondWith(fetch(req, { cache: "no-cache" }).then(res => { if (res.ok) { const copy = res.clone(); caches.open(VERSION).then(c => c.put(req, copy)); } return res; }).catch(() => caches.match(req).then(r => r || caches.match("./index.html"))));
  } else if (/fonts\.(googleapis|gstatic)\.com|cdn\.jsdelivr\.net/.test(url.host)) {
    // huruf: cache dulu
    e.respondWith(caches.match(req).then(r => r || fetch(req).then(res => { const copy = res.clone(); caches.open(VERSION).then(c => c.put(req, copy)); return res; })));
  }
});
