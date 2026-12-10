// オフラインでも開けるように、同じ場所のファイルと Google Fonts をしまっておく。
// 先にネットを見て、だめなら しまった物を出す(更新がすぐ反映される)。歩数の API と Google のログインは触らない。
const CACHE = 'ino-walk-v1';
self.addEventListener('install', () => self.skipWaiting());
self.addEventListener('activate', e => e.waitUntil(self.clients.claim()));
self.addEventListener('fetch', e => {
  const u = new URL(e.request.url);
  if (e.request.method !== 'GET' || !(u.origin === location.origin || /fonts\.(googleapis|gstatic)\.com$/.test(u.hostname))) return;
  e.respondWith(fetch(e.request).then(res => {
    if (res.ok) { const copy = res.clone(); caches.open(CACHE).then(c => c.put(e.request, copy)); }
    return res;
  }).catch(() => caches.match(e.request).then(r => r || Response.error())));
});
