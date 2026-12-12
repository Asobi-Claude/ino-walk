// 第2章(第2次測量編)の絵地図を、第1章を歩き終えた状態で撮る(デスクトップ幅とスマホ幅)。
// 前もって: リポジトリ直下で python -m http.server 8123、
//           chrome --headless=new --remote-debugging-port=9335 --user-data-dir=<空のフォルダ>
// 使い方: node app/test/shots_ch2.mjs   → docs/screens/ch2-*.png
// 第1章を歩き終えた状態の作り方: ?dev=1 で開き、旅の始まりを10日前にして、その日の歩数を
//   「第1章の歩く長さ + 第2章の道の上の位置」になる値にする(store.save で IndexedDB に書いて reload)。
import { writeFileSync } from 'node:fs';

const BASE = process.env.BASE || 'http://localhost:8123/app/?dev=1';
const OUT = new URL('../../docs/screens/', import.meta.url);
const tab = await (await fetch('http://localhost:9335/json/new?about:blank', { method: 'PUT' })).json();
const ws = new WebSocket(tab.webSocketDebuggerUrl);
await new Promise(r => ws.onopen = r);
let id = 0; const waits = {};
ws.onmessage = e => { const m = JSON.parse(e.data); waits[m.id]?.(m); };
const cmd = (method, params = {}) => new Promise((res, rej) => {
  waits[++id] = m => m.error ? rej(new Error(JSON.stringify(m.error))) : res(m.result);
  ws.send(JSON.stringify({ id, method, params }));
});
const sleep = ms => new Promise(r => setTimeout(r, ms));
const js = async expr => (await cmd('Runtime.evaluate', { expression: expr, awaitPromise: true, returnByValue: true })).result.value;
const VIEWS = { m: { width: 390, height: 844, deviceScaleFactor: 2, mobile: true }, d: { width: 1280, height: 900, deviceScaleFactor: 1, mobile: false } };
async function shot(name) {
  await sleep(1200);
  const { data } = await cmd('Page.captureScreenshot', { format: 'png' });
  writeFileSync(new URL(name, OUT), Buffer.from(data, 'base64'));
  console.log('撮った', name);
}

// [名前, 経度, 緯度, 図の指定(省略=自動で今いる所の図)]
const TARGETS = process.env.TARGETS ? JSON.parse(process.env.TARGETS) : process.env.ONLY ?[["sanriku", 141.9, 39.3]] : [
  ['sagami', 139.2, 35.25], ['boso', 140.0, 35.2], ['choshi', 140.75, 35.74], ['iwaki', 141.0, 36.9],
  ['sanriku', 141.9, 39.3], ['shimokita', 141.2, 41.5], ['nojima', 139.9, 34.9], ['izu', 138.9, 34.7],
];
await cmd('Emulation.setDeviceMetricsOverride', VIEWS.m);
await cmd('Page.navigate', { url: BASE });
await sleep(2500);
for (const [name, lon, lat] of TARGETS) {
  // 第1章の歩く長さ + 第2章の道の上で (lon,lat) にいちばん近い点まで、を1日分の歩数にする
  const info = await js(`(async () => {
    const L = await import('./lib.js'), store = await import('./store.js');
    const chs = await (await fetch('chapters.json')).json();
    const ch1 = chs[0].distance_km - (chs[0].boat_km || 0);
    const rt = L.buildRoute(await (await fetch(chs[1].route)).json(), chs[1].distance_km);
    let best = 0, bd = 1e9;
    rt.line.forEach((p, i) => { const d = Math.hypot((p[0] - ${lon}) * Math.cos(${lat} * Math.PI / 180), p[1] - ${lat}); if (d < bd) { bd = d; best = i; } });
    const s = await store.load();
    s.settings.startDate = L.addDays(L.dayKey(), -10); s.settings.speedLog = []; s.days = {};
    s.days[s.settings.startDate] = { steps: Math.round((ch1 + rt.cum[best]) / (s.settings.strideCm / 100000)), fetchedAt: Date.now(), src: 'dev' };
    await store.save(s);
    return { km: rt.cum[best], off_deg: bd, at: rt.line[best] };
  })()`);
  console.log(name, JSON.stringify(info));
  for (const [v, vm] of Object.entries(VIEWS)) {
    await cmd('Emulation.setDeviceMetricsOverride', vm);
    await cmd('Page.reload');
    await sleep(Number(process.env.WAIT||3500));
    await js(`document.querySelector('.map-panel').scrollIntoView()`);
    console.log(' 未読込の図:', await js(`[...document.querySelectorAll('#mapInner .tile')].filter(i => !i.complete || !i.naturalWidth).map(i => i.dataset.src.split('/').pop()).join(',')`));
    await shot(`ch2-${name}-${v}.png`);
    console.log(' 章名:', await js(`document.getElementById('chapterTitle').textContent`), '/ 今いる所:', await js(`document.getElementById('placeName').textContent`), '/ 地図の注:', await js(`document.getElementById('mapNoteText').textContent`));
    if (process.env.LEVELS || name === 'sagami' || name === 'sanriku') for (const lv of (process.env.LEVELS ? JSON.parse(process.env.LEVELS) : ['mid', 'small'])) {
      await js(`document.querySelector('[data-map=${lv}]').click()`);
      await shot(`ch2-${name}-${lv}-${v}.png`);
    }
  }
}
console.log('エラー表示:', await js(`document.getElementById('syncMsg').textContent`));
ws.close();
