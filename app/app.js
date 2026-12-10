// 画面。計算は lib.js、保存は store.js、歩数は health.js。
import * as L from './lib.js';
import * as store from './store.js';
import * as health from './health.js';

const $ = id => document.getElementById(id);
const DEV = new URLSearchParams(location.search).has('dev');
const fmtKm = km => `${km < 10 ? km.toFixed(1) : Math.round(km).toLocaleString()} km`;
const fmtDay = k => { const d = L.parseDay(k); return `${d.getMonth() + 1}/${d.getDate()}`; };
const esc = s => String(s).replace(/[&<>"']/g, c => `&#${c.charCodeAt(0)};`);

let state, chapter, route, stories, candidates, mapName = 'large', period = 'week';
const metas = {};

// ---- 歩数の取り込み ----
async function importMissing(fetcher, src) {
  const today = L.dayKey();
  const keys = L.missingDays(state.settings.startDate, today, state.days);
  if (!keys.length) return say('取り込む日はありません');
  say(`${keys.length} 日分を取り込んでいます…`);
  const steps = await fetcher(keys);
  const now = Date.now();
  for (const k of keys) state.days[k] = { steps: steps[k] || 0, fetchedAt: now, src };
  await store.save(state);
  say(`${keys.length} 日分を取り込みました(${new Date(now).toLocaleTimeString('ja-JP', { hour: '2-digit', minute: '2-digit' })})`);
  render();
}
const googleFetcher = keys => health.fetchSteps(keys, state.settings.sourceFamily);

// 開発用: 日付から決まる仮の歩数(何度やっても同じ値)
const devFetcher = async keys => Object.fromEntries(keys.map(k => {
  const h = [...k].reduce((a, c) => (a * 31 + c.charCodeAt(0)) % 9973, 7);
  return [k, k === L.dayKey() ? 4820 : 3000 + (h * 37) % 11000];
}));

async function importFromGoogle(auto) {
  const btn = $('importBtn');
  btn.disabled = true;
  try {
    await health.initAuth();
    if (!auto) say('Google にログインしています…');
    await health.login();
    await importMissing(googleFetcher, 'google');
  } catch (e) {
    say(auto ? '「歩数を取り込む」を押してください' : e.message);
  } finally { btn.disabled = false; }
}
const say = msg => { $('syncMsg').textContent = msg; };

// ---- 表示 ----
function render() {
  const today = L.dayKey(), s = state.settings;
  const km = L.kmThrough(state, today), w = L.whereAmI(route, km);

  const t = state.days[today];
  $('todaySteps').textContent = t ? t.steps.toLocaleString() : '—';
  $('todayNote').textContent = t ? `今日(${new Date(t.fetchedAt).toLocaleTimeString('ja-JP', { hour: '2-digit', minute: '2-digit' })}まで)` : '今日';
  $('placeName').textContent = w.last ? w.last.name : route.places[0].name;
  $('chapterTitle').textContent = chapter.title;

  // 倍速
  const mult = L.multFor(today, s.speedLog);
  document.querySelectorAll('#speedBtns button').forEach(b => b.setAttribute('aria-pressed', Number(b.dataset.mult) === mult));
  $('speedNote').textContent = mult === 1 ? '歩いたぶんだけ進みます' : `今日は歩いた ${mult} 倍進みます`;

  // 今週
  const ws = L.weekStart(today), week = L.dayRange(ws, L.addDays(ws, 6));
  const kms = week.map(k => L.dayKm(state, k)), max = Math.max(5, ...kms);
  $('weekTotal').textContent = fmtKm(kms.reduce((a, b) => a + b, 0));
  $('weekBars').innerHTML = week.map((k, i) => {
    const m = state.days[k] ? L.multFor(k, s.speedLog) : 1;
    return `<div class="bar${k === today ? ' today' : ''}" title="${fmtDay(k)} ${fmtKm(kms[i])}">
      <span class="x">${m > 1 ? `${m}×` : ''}</span>
      <div class="t"><div class="f" style="height:${kms[i] / max * 100}%"></div></div>
      <span>${'月火水木金土日'[i]}</span></div>`;
  }).join('');

  // 章
  const pct = Math.min(100, w.pos / route.total * 100);
  $('chapterName').textContent = chapter.title;
  $('chapterPct').textContent = `${Math.floor(pct)}%`;
  $('chapterFill').style.width = `${pct}%`;
  $('chapterBar').setAttribute('aria-valuenow', Math.floor(pct));
  $('chapterDone').textContent = `${fmtKm(w.pos)} 歩いた`;
  $('chapterTotal').textContent = `全 ${fmtKm(route.total)}`;

  // 次の宿場
  if (w.next) {
    $('nextName').textContent = w.next.name;
    $('nextDist').textContent = `あと ${fmtKm(w.toNext)}`;
    const steps = Math.ceil(w.toNext * 100000 / s.strideCm / mult);
    $('nextSub').textContent = `約 ${steps.toLocaleString()} 歩${mult > 1 ? `(${mult}倍速)` : ''}・${w.next.kind}`;
  } else {
    $('nextName').textContent = '';
    $('nextDist').textContent = w.done ? '章を歩き終えました' : '';
    $('nextSub').textContent = w.done ? '次の章は準備中です' : '';
  }

  renderStories(w);
  renderPeriod();
  renderMap(w.pos);

  $('stride').value = s.strideCm;
  $('startDate').value = s.startDate;
  $('source').value = s.sourceFamily;
}

// いちばん最近通った候補地(candidates.json)のカード。名産・話がまだ無い所は地名だけ
function renderStories(w) {
  const place = candidates.filter(c => c.km <= w.pos).at(-1);
  if (!place) { $('stories').innerHTML = '<div class="story empty">最初の町に着くと、ここにカードが出ます</div>'; return; }
  const list = stories.filter(x => x.place === place.name && (x.visit == null || x.visit === place.visit));
  $('stories').innerHTML = list.length
    ? list.map(x => `<button type="button" class="story" data-i="${stories.indexOf(x)}">
        <span class="k">${esc(place.name)}の${esc(x.kind)}</span><h3>${esc(x.title)}</h3><p>${esc(x.sub || '')}</p></button>`).join('')
    : `<div class="story"><span class="k">${place.visit > 1 ? 'ふたたび' : ''}着いた所</span><h3>${esc(place.name)}</h3><p>名産とエピソードは準備中です</p></div>`;
}

function renderPeriod() {
  const today = L.dayKey();
  let from = L.weekStart(today), to = today;
  if (period === 'month') from = today.slice(0, 8) + '01';
  if (period === 'custom') { from = $('pFrom').value || from; to = $('pTo').value || to; }
  if (from > to) [from, to] = [to, from];
  const r = L.periodSummary(state, route, from, to);
  $('periodOut').innerHTML = `
    <p class="meta">${fmtDay(from)} 〜 ${fmtDay(to)}</p>
    <p><span class="big">${fmtKm(r.km)}</span>  ${r.steps.toLocaleString()} 歩</p>
    ${r.passed.length ? `<p>通った所:</p><ol>${r.passed.map(p => `<li>${esc(p.name)}${p.kind === '宿泊地' ? '(宿)' : ''}</li>`).join('')}</ol>` : '<p class="meta">通った地名はありません</p>'}
    ${r.speedDays.length ? `<p class="meta">倍速を使った日: ${r.speedDays.map(d => `${fmtDay(d.date)}(${d.mult}×)`).join('、')}</p>` : ''}`;
}

// ---- 地図(絵の上に、緯度経度から道・人形・札を重ねる。座標の式は maps/*.json) ----
const merc = lat => Math.log(Math.tan(Math.PI / 4 + lat * Math.PI / 360));
function toPx(m, [lon, lat]) {
  const b = m.bounds;
  return [(lon - b.west) / (b.east - b.west) * m.width, (merc(b.north) - merc(lat)) / (merc(b.north) - merc(b.south)) * m.height];
}

async function renderMap(pos) {
  const name = mapName;
  const m = metas[name] ||= await (await fetch(chapter.maps[name])).json();
  if (name !== mapName) return;
  const base = chapter.maps[name].replace(/[^/]*$/, '');
  $('mapImg').src = base + m.image;
  $('mapImg').alt = `${m.title}の絵地図`;
  const svg = $('mapSvg');
  svg.setAttribute('viewBox', `0 0 ${m.width} ${m.height}`);
  const u = m.width / ($('map').clientWidth || 400); // 画面の 1px にあたる絵の px
  const pts = line => line.map(c => toPx(m, c).map(v => v.toFixed(1)).join(',')).join(' ');
  const [fx, fy] = toPx(m, L.pointAt(route, pos));
  // 札は出発・終点・宿泊地(泊数の多い順)。画面で重なる札は出さない(拡大した図でだけ出る)
  const tagged = L.pickLabels(route.places
    .filter(p => p.kind !== '通過点')
    .map(p => { const [x, y] = toPx(m, p.coord); return { p, x, y, sx: x / u, sy: y / u, h: p.name.length * 16 + 12,
      prio: p.kind === '宿泊地' ? p.nights || 1 : 1000 }; })
    .filter(t => t.x >= 0 && t.y >= 0 && t.x <= m.width && t.y <= m.height));
  svg.innerHTML = `
    <polyline points="${pts(route.line)}" fill="none" stroke="#fbf4e2" stroke-width="${4 * u}" stroke-linejoin="round" opacity=".8"/>
    <polyline points="${pts(route.line)}" fill="none" stroke="#8f2a1a" stroke-width="${1.6 * u}" stroke-dasharray="${5 * u} ${4 * u}" stroke-linejoin="round" opacity=".7"/>
    <polyline points="${pts(L.lineUpTo(route, pos))}" fill="none" stroke="#c8402a" stroke-width="${3.2 * u}" stroke-linejoin="round" stroke-linecap="round"/>
    ${tagged.map(({ x, y }) => { return `<circle cx="${x}" cy="${y}" r="${3.5 * u}" fill="#c8402a" stroke="#2b2118" stroke-width="${u}"/>`; }).join('')}
    <g transform="translate(${fx} ${fy}) scale(${u})">${FIGURE}</g>`;
  document.querySelectorAll('#map .tag').forEach(e => e.remove());
  for (const { p, x, y } of tagged) {
    const el = document.createElement('div');
    el.className = 'tag';
    el.textContent = p.name;
    el.style.left = `${x / m.width * 100}%`;
    el.style.top = `${y / m.height * 100}%`;
    $('map').appendChild(el);
  }
}
// 笠をかぶって杖を持つ人形(足もとが原点)
const FIGURE = `<ellipse cx="0" cy="2" rx="9" ry="3" fill="#28241e" opacity=".25"/>
  <line x1="8" y1="-24" x2="10" y2="1" stroke="#6b3a1a" stroke-width="2" stroke-linecap="round"/>
  <line x1="-3" y1="-7" x2="-5" y2="1" stroke="#28241e" stroke-width="2.4" stroke-linecap="round"/>
  <line x1="3" y1="-7" x2="5" y2="1" stroke="#28241e" stroke-width="2.4" stroke-linecap="round"/>
  <path d="M-6.5 -18 L6.5 -18 L8 -6 L-8 -6 Z" fill="#28241e"/><path d="M-6.5 -18 L6.5 -18 L5 -12 L-5 -12 Z" fill="#c8402a"/>
  <circle cx="0" cy="-21" r="3.6" fill="#f1ece3" stroke="#28241e"/>
  <path d="M-11 -22 Q0 -31 11 -22 Z" fill="#f2ca63" stroke="#6b3a1a" stroke-width="1.3" stroke-linejoin="round"/>`;

// ---- 操作 ----
async function update(fn) { fn(state.settings); await store.save(state); render(); }

function bind() {
  $('importBtn').onclick = () => DEV ? importMissing(devFetcher, 'dev').catch(e => say(e.message)) : importFromGoogle(false);
  document.querySelectorAll('.tabs .chip').forEach(b => b.onclick = () => {
    mapName = b.dataset.map;
    document.querySelectorAll('.tabs .chip').forEach(x => x.setAttribute('aria-pressed', x === b));
    renderMap(Math.min(L.kmThrough(state, L.dayKey()), route.total));
  });
  document.querySelectorAll('#speedBtns button').forEach(b => b.onclick = () =>
    update(s => { s.speedLog = L.setSpeed(s.speedLog, L.dayKey(), Number(b.dataset.mult)); }));
  document.querySelectorAll('#periodBtns button').forEach(b => b.onclick = () => {
    period = b.dataset.period;
    document.querySelectorAll('#periodBtns button').forEach(x => x.setAttribute('aria-pressed', x === b));
    $('customRange').hidden = period !== 'custom';
    renderPeriod();
  });
  $('pFrom').onchange = $('pTo').onchange = renderPeriod;
  $('stories').onclick = e => {
    const x = stories[e.target.closest('.story[data-i]')?.dataset.i];
    if (!x) return;
    $('dlgTag').textContent = `${x.place}の${x.kind}`;
    $('dlgTitle').textContent = x.title;
    $('dlgBody').textContent = x.body;
    $('dlgSrc').replaceChildren(...(x.sources.length ? ['出典:', ...x.sources.map(u => {
      const el = document.createElement('a');
      if (/^https?:\/\//.test(u)) { el.href = u; el.target = '_blank'; el.rel = 'noopener'; }
      el.textContent = u;
      return el;
    })] : []));
    $('storyDlg').showModal();
  };
  $('stride').onchange = e => { const v = Number(e.target.value); if (v >= 30 && v <= 150) update(s => { s.strideCm = v; }); else render(); };
  $('startDate').onchange = e => e.target.value && update(s => { s.startDate = e.target.value; });
  $('source').onchange = e => update(s => { s.sourceFamily = e.target.value; });
  $('refetchBtn').onclick = async () => {
    for (const d of Object.values(state.days)) d.fetchedAt = 0; // 次の取り込みで全部の日を取り直す
    await store.save(state);
    say('次に取り込むとき、全部の日を取り直します');
  };
  $('compareBtn').onclick = compareSources;
  $('exportBtn').onclick = () => {
    const a = document.createElement('a');
    a.href = URL.createObjectURL(new Blob([L.exportJson(state)], { type: 'application/json' }));
    a.download = `ino-walk-${L.dayKey()}.json`;
    a.click();
    URL.revokeObjectURL(a.href);
  };
  $('importFile').onchange = async e => {
    const f = e.target.files[0];
    e.target.value = '';
    if (!f) return;
    try {
      const next = L.importJson(await f.text());
      if (!confirm(`${Object.keys(next.days).length} 日分の記録を読み込みます。今の記録は置きかわります。よいですか?`)) return;
      state = next; await store.save(state); render(); say('読み込みました');
    } catch (err) { alert(`読み込めませんでした: ${err.message}`); }
  };
  if (DEV) {
    $('devPanel').hidden = false;
    $('devFill').onclick = () => importMissing(devFetcher, 'dev');
    $('devBack').onclick = () => update(s => { s.startDate = L.addDays(L.dayKey(), -10); });
    $('devClear').onclick = async () => { if (confirm('記録をすべて消します')) { state = fresh(); await store.save(state); render(); } };
  }
}

// 出どころごとの直近14日の歩数を並べる(スマホのアプリとのずれを調べる用。保存はしない)
async function compareSources() {
  const keys = L.dayRange(L.addDays(L.dayKey(), -13), L.dayKey());
  try {
    await health.initAuth(); await health.login();
    const cols = L.SOURCES;
    const res = [];
    for (const c of cols) res.push(await health.fetchSteps(keys, c));
    $('compareOut').innerHTML = `<table><tr><th>日</th><th>すべて</th><th>時計だけ</th><th>Google</th></tr>
      ${keys.reverse().map(k => `<tr><td>${fmtDay(k)}</td>${res.map(r => `<td>${r[k].toLocaleString()}</td>`).join('')}</tr>`).join('')}</table>
      <p class="meta">スマホの Google Health アプリの数に近い列を「歩数の出どころ」に選んでください。</p>`;
  } catch (e) { $('compareOut').textContent = e.message; }
}

const fresh = () => ({ settings: { ...L.DEFAULT_SETTINGS, startDate: L.dayKey() }, days: {} });

async function main() {
  [state, [chapter]] = await Promise.all([store.load(), fetch('chapters.json').then(r => r.json())]);
  if (!state) { state = fresh(); await store.save(state); }
  [route, candidates, stories] = await Promise.all([
    fetch(chapter.route).then(r => r.json()).then(g => L.buildRoute(g, chapter.distance_km)),
    fetch(chapter.candidates).then(r => r.json()),
    Promise.all((chapter.story_batches || []).map(u => fetch(u).then(r => r.json()))),
  ]);
  stories = stories.flatMap(b => L.storiesFromBatch(b, candidates));
  // 最初に出す図: 今いる所が入っている、いちばん細かい図
  await Promise.all(Object.keys(chapter.maps).map(async n => { metas[n] ||= await (await fetch(chapter.maps[n])).json(); }));
  const [lon, lat] = L.pointAt(route, Math.min(L.kmThrough(state, L.dayKey()), route.total));
  mapName = ['large', 'mid', 'small'].find(n => { const b = metas[n]?.bounds; return b && lon >= b.west && lon <= b.east && lat >= b.south && lat <= b.north; }) || 'small';
  document.querySelectorAll('.tabs .chip').forEach(x => x.setAttribute('aria-pressed', x.dataset.map === mapName));
  candidates = candidates.map(c => ({ ...c, km: c.km * route.scale })).sort((a, b) => a.km - b.km);
  bind();
  render();
  if (!DEV) importFromGoogle(true);
  else say('開発用: 「歩数を取り込む」で仮の歩数を入れます');
  if ('serviceWorker' in navigator && !DEV) navigator.serviceWorker.register('sw.js');
}
main().catch(e => say(`開けませんでした: ${e.message}`));
