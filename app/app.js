// 画面。計算は lib.js、保存は store.js、歩数は health.js。
import * as L from './lib.js';
import * as store from './store.js';
import * as health from './health.js';

const $ = id => document.getElementById(id);
const DEV = new URLSearchParams(location.search).has('dev');
const fmtKm = km => `${km < 10 ? km.toFixed(1) : Math.round(km).toLocaleString()} km`;
const fmtDay = k => { const d = L.parseDay(k); return `${d.getMonth() + 1}/${d.getDate()}`; };
const esc = s => String(s).replace(/[&<>"']/g, c => `&#${c.charCodeAt(0)};`);

let state, chapters, chapter, chapterIdx = -1, chapterStart = 0, route, stories, candidates, mapName = 'small', autoMap = true, period = 'week';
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
const whereNow = () => L.whereAmI(route, L.kmThrough(state, L.dayKey()) - chapterStart); // いまの章の中での位置

// ---- 表示 ----
function render() {
  const today = L.dayKey(), s = state.settings;
  const total = L.kmThrough(state, today), at = L.chapterAt(chapters, total);
  if (at.index !== chapterIdx) { loadChapter(at.index).then(render).catch(e => say(`章を開けませんでした: ${e.message}`)); return; } // 次の章に進んだ(または最初)
  chapterStart = at.start;
  const w = whereNow();

  const t = state.days[today];
  $('todaySteps').textContent = t ? t.steps.toLocaleString() : '—';
  $('todayNote').textContent = t ? `今日(${new Date(t.fetchedAt).toLocaleTimeString('ja-JP', { hour: '2-digit', minute: '2-digit' })}まで)` : '今日';
  $('placeName').textContent = w.last ? w.last.name : route.places[0].name;
  $('chapterTitle').textContent = w.ferry ? `${chapter.title} ・ ${w.ferry.from || '船の出発地'}から船で渡った` : chapter.title; // 船の出口に着いたとき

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
  const pct = Math.min(100, w.walked / route.walkTotal * 100);
  $('chapterName').textContent = chapter.title;
  $('chapterPct').textContent = `${Math.floor(pct)}%`;
  $('chapterFill').style.width = `${pct}%`;
  $('chapterBar').setAttribute('aria-valuenow', Math.floor(pct));
  $('chapterDone').textContent = `${fmtKm(w.walked)} 歩いた`;
  $('chapterTotal').textContent = `全 ${fmtKm(route.walkTotal)}${route.boatKm ? `(船 ${fmtKm(route.boatKm)} は歩かず渡る)` : ''}`;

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
  renderMap(w);

  $('stride').value = s.strideCm;
  $('startDate').value = s.startDate;
  $('source').value = s.sourceFamily;
}

// いちばん最近通った候補地(candidates.json)のカード。名産・話がまだ無い所は地名だけ
function renderStories(w) {
  const places = L.cardPlaces(route, candidates, w.pos); // 船の出口に着いたら、入口のカードも残す
  if (!places.length) { $('stories').innerHTML = '<div class="story empty">最初の町に着くと、ここにカードが出ます</div>'; return; }
  $('stories').innerHTML = places.map(place => {
    const list = stories.filter(x => x.place === place.name && (x.visit == null || x.visit === place.visit) && (x.kind === '名産' || x.kind === 'エピソード'));
    return list.length
      ? list.map(x => `<button type="button" class="story" data-i="${stories.indexOf(x)}">
        <span class="k">${esc(place.name)}の${esc(x.kind)}</span><h3>${esc(x.title)}</h3><p>${esc(x.sub || '')}</p></button>`).join('')
      : `<div class="story"><span class="k">${place.visit > 1 ? 'ふたたび' : ''}着いた所</span><h3>${esc(place.name)}</h3><p>名産とエピソードは準備中です</p></div>`;
  }).join('');
}

function renderPeriod() {
  const today = L.dayKey();
  let from = L.weekStart(today), to = today;
  if (period === 'month') from = today.slice(0, 8) + '01';
  if (period === 'custom') { from = $('pFrom').value || from; to = $('pTo').value || to; }
  if (from > to) [from, to] = [to, from];
  const r = L.periodSummary(state, route, from, to, chapterStart);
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

// 今いる所の図・中心に出す。図を選ぶたびと、歩数を取り込むたびに呼ぶ
const ZOOM = { small: 3, mid: 1.6, large: 1 }; // 小図は日本全体なので、拡大して今いる所のまわりを出す
async function renderMap(w) {
  const pos = w.pos, here = L.pointAt(route, pos);
  let m;
  if (autoMap) ({ level: mapName, meta: m } = L.bestMap(metas, here));
  else m = L.mapIn(metas, mapName, here);
  document.querySelectorAll('.tabs .chip').forEach(x => x.setAttribute('aria-pressed', x.dataset.map === mapName));
  const name = mapName;
  const box = $('map'), inner = $('mapInner');
  const frame = m; // 今いる所の図(大きさの基準と、外にいるときの真ん中)
  m = L.mosaic(metas[name]); // 同じ段の絵のある図を全部並べた1枚。道・札・人形はこの上に描く
  const frameW = box.clientWidth * ZOOM[name], frameH = frameW * frame.height / frame.width; // 図1枚の画面での大きさ
  inner.style.width = `${frameW * m.width / frame.width}px`;
  inner.style.aspectRatio = `${m.width} / ${m.height}`; // 絵が読みこまれる前から高さを決め、真ん中に動かせるようにする
  box.style.height = `${Math.min(frameH, box.clientWidth * 0.95)}px`;
  if (inner.dataset.level !== name) placeTiles(m, name, frameW, frameH);
  const svg = $('mapSvg');
  svg.setAttribute('viewBox', `0 0 ${m.width} ${m.height}`);
  const u = m.width / (inner.clientWidth || 400); // 画面の 1px にあたる絵の px
  const pts = line => line.map(c => toPx(m, c).map(v => v.toFixed(1)).join(',')).join(' ');
  // 札は出発・終点・宿泊地(泊数の多い順)。画面で重なる札は出さない(拡大した図でだけ出る)
  const [fx, fy] = toPx(m, here), inside = metas[name].some(f => L.inBounds(f, here));
  // 人形と「いまここ」の所はいちばん先に場所を取り、札がかぶらないようにする
  const tagged = L.pickLabels([{ here: true, sx: fx / u, sy: fy / u + 4, h: 70, prio: Infinity }, ...route.places
    .filter(p => p.kind !== '通過点')
    .map(p => { const [x, y] = toPx(m, p.coord); return { p, x, y, sx: x / u, sy: y / u, h: p.name.length * 16 + 12,
      prio: p.kind === '宿泊地' ? p.nights || 1 : 1000 }; })
    .filter(t => t.x >= 0 && t.y >= 0 && t.x <= m.width && t.y <= m.height)], 40).filter(t => !t.here);
  svg.innerHTML = `
    <polyline points="${pts(route.line)}" fill="none" stroke="#fbf4e2" stroke-width="${4 * u}" stroke-linejoin="round" opacity=".8"/>
    <polyline points="${pts(route.line)}" fill="none" stroke="#8f2a1a" stroke-width="${1.6 * u}" stroke-dasharray="${5 * u} ${4 * u}" stroke-linejoin="round" opacity=".7"/>
    <polyline points="${pts(L.lineUpTo(route, pos))}" fill="none" stroke="#c8402a" stroke-width="${3.2 * u}" stroke-linejoin="round" stroke-linecap="round"/>
    ${route.boats.map(b => `<polyline points="${pts(L.lineBetween(route, b.fromAt, b.toAt))}" fill="none" stroke="#2f6f9a" stroke-width="${3 * u}" stroke-dasharray="${2 * u} ${5 * u}" stroke-linecap="round"/>`).join('')}
    ${tagged.map(({ x, y }) => { return `<circle cx="${x}" cy="${y}" r="${3.5 * u}" fill="#c8402a" stroke="#2b2118" stroke-width="${u}"/>`; }).join('')}
    ${inside ? `<circle cx="${fx}" cy="${fy - 10 * u}" r="0" fill="none" stroke="#c8402a" stroke-width="${3 * u}" style="animation:ping 1.6s ease-out infinite"/>
    <g transform="translate(${fx} ${fy}) scale(${1.5 * u})">${FIGURE}</g>` : ''}`;
  inner.querySelectorAll('.tag, .here, .ship').forEach(e => e.remove());
  for (const { p, x, y } of tagged) {
    const el = document.createElement('button');
    el.type = 'button';
    el.className = 'tag';
    el.textContent = p.name;
    el.setAttribute('aria-label', `${p.name}の昔と今`);
    el.style.left = `${x / m.width * 100}%`;
    el.style.top = `${y / m.height * 100}%`;
    el.onclick = () => openPlace(p);
    inner.appendChild(el);
  }
  for (const b of route.boats) { // 船の区間の真ん中に「船」(この図に入っているときだけ)
    const [x, y] = toPx(m, L.pointAt(route, (b.fromAt + b.toAt) / 2));
    if (x < 0 || y < 0 || x > m.width || y > m.height) continue;
    const el = document.createElement('div');
    el.className = 'ship';
    el.textContent = `船 ${Math.round(b.len)}km`;
    el.title = '歩数を使わず船で渡る区間';
    el.style.left = `${x / m.width * 100}%`;
    el.style.top = `${y / m.height * 100}%`;
    inner.appendChild(el);
  }
  const placeName = w.last ? w.last.name : route.places[0].name;
  $('mapNote').hidden = inside;
  $('mapNoteText').textContent = `今いる所(${placeName}あたり)は、この図の外です`;
  if (!inside) { // 近い図を真ん中に
    const b = frame.bounds, [cx, cy] = toPx(m, [(b.west + b.east) / 2, (b.south + b.north) / 2]);
    box.scrollLeft = cx / u - box.clientWidth / 2;
    box.scrollTop = cy / u - box.clientHeight / 2;
    return;
  }
  const el = document.createElement('div');
  el.className = 'here';
  el.textContent = `いまここ ${placeName}`;
  el.style.left = `${fx / m.width * 100}%`;
  el.style.top = `${(fy - 30 * u) / m.height * 100}%`;
  inner.appendChild(el);
  // 今いる所を真ん中に
  box.scrollLeft = fx / u - box.clientWidth / 2;
  box.scrollTop = fy / u - box.clientHeight / 2;
}

// 図の絵を並べる。絵は、見えている所とそのまわり(図1枚ぶん)に来たときに読みこむ
let tileWatch;
function placeTiles(mo, level, frameW, frameH) {
  const inner = $('mapInner');
  inner.dataset.level = level;
  inner.querySelectorAll('.tile').forEach(e => e.remove());
  tileWatch?.disconnect();
  tileWatch = new IntersectionObserver(es => es.forEach(e => {
    if (!e.isIntersecting) return;
    e.target.src = e.target.dataset.src;
    tileWatch.unobserve(e.target);
  }), { root: $('map'), rootMargin: `${Math.round(frameH)}px ${Math.round(frameW)}px` });
  for (const t of mo.tiles) {
    const img = document.createElement('img');
    img.className = 'tile';
    img.alt = `${t.meta.title}の絵地図`;
    img.dataset.src = t.meta.src.replace(/[^/]*$/, '') + t.meta.image;
    Object.assign(img.style, { left: `${t.left / mo.width * 100}%`, top: `${t.top / mo.height * 100}%`,
      width: `${t.width / mo.width * 100}%`, height: `${t.height / mo.height * 100}%` });
    // 隣の図が無い辺は、下に敷いた絵になだらかに溶かす(絵の端で色がすっぱり変わらないように)
    const hit = (x, y) => mo.tiles.some(o => o !== t && x >= o.left && x < o.left + o.width && y >= o.top && y < o.top + o.height);
    const open = pt => [1, 2, 3, 4, 5].every(i => !hit(...pt(i / 6)));
    const sides = [
      ['to right', open(f => [t.left - 2, t.top + t.height * f])], ['to left', open(f => [t.left + t.width + 2, t.top + t.height * f])],
      ['to bottom', open(f => [t.left + t.width * f, t.top - 2])], ['to top', open(f => [t.left + t.width * f, t.top + t.height + 2])],
    ].filter(s => s[1] && UNDER[level].length).map(s => `linear-gradient(${s[0]}, transparent, #000 56px)`);
    if (sides.length) Object.assign(img.style, { maskImage: sides.join(','), webkitMaskImage: sides.join(','), maskComposite: 'intersect', webkitMaskComposite: 'source-in' });
    inner.prepend(img);
    tileWatch.observe(img);
  }
  // 上の段に絵の無い所(道が通らない所・枠の間)が白地にならないよう、下の段の絵を敷く(中図 → 小図の順に下へ)。色は make_maps.py で段をまたいでそろえてある
  const b = mo.bounds, kx = mo.width / (b.east - b.west), ky = mo.height / (merc(b.north) - merc(b.south));
  for (const lv of UNDER[level]) for (const meta of metas[lv] || []) {
    const mb = meta.bounds;
    if (mb.east <= b.west || mb.west >= b.east || mb.north <= b.south || mb.south >= b.north) continue;
    const img = document.createElement('img');
    img.className = 'tile under';
    img.alt = '';
    img.dataset.src = meta.src.replace(/[^/]*$/, '') + (meta.soft || meta.image);
    Object.assign(img.style, { left: `${(mb.west - b.west) * kx / mo.width * 100}%`, top: `${(merc(b.north) - merc(mb.north)) * ky / mo.height * 100}%`,
      width: `${(mb.east - mb.west) * kx / mo.width * 100}%`, height: `${(merc(mb.north) - merc(mb.south)) * ky / mo.height * 100}%` });
    if (lv === 'mid') { // 重なった中図どうしの境目もなだらかに(四辺を溶かす)
      const m4 = ['to right', 'to left', 'to bottom', 'to top'].map(d => `linear-gradient(${d}, transparent, #000 90px)`).join(',');
      Object.assign(img.style, { maskImage: m4, webkitMaskImage: m4, maskComposite: 'intersect', webkitMaskComposite: 'source-in' });
    }
    inner.prepend(img);
    tileWatch.observe(img);
  }
}
const UNDER = { large: ['mid', 'small'], mid: ['small'], small: [] };

// 赤札を押したとき: その土地の「忠敬の時代」と「現在」の2面、名産・エピソード
const srcList = sources => {
  const div = document.createElement('div');
  div.className = 'src';
  if (sources?.length) div.append('出典:', ...sources.map(s => {
    const a = document.createElement('a');
    if (/^https?:\/\//.test(s)) { a.href = s; a.target = '_blank'; a.rel = 'noopener'; }
    a.textContent = s;
    return a;
  }));
  return div;
};
const block = (title, body, sources) => {
  const d = document.createElement('div'), h = document.createElement('h3'), p = document.createElement('p');
  h.textContent = title; p.textContent = body;
  d.append(...(title ? [h] : []), p, srcList(sources));
  return d;
};
function openPlace(p) {
  const sheet = L.placeSheet(stories, p.name);
  $('placeKind').textContent = p.kind === '宿泊地' ? `宿場${p.nights > 1 ? `・${p.nights}泊` : ''}` : p.kind;
  $('placeName2').textContent = p.name + (p.old_name && p.old_name !== p.name ? `(${p.old_name})` : '');
  const show = side => {
    document.querySelectorAll('#placeDlg [data-side]').forEach(b => b.setAttribute('aria-pressed', b.dataset.side === side));
    const x = sheet[side];
    $('placeSide').replaceChildren(x ? block(x.title, x.body, x.sources)
      : block('', side === 'then' ? '忠敬が通ったころ(江戸後期)のこの土地の話は、準備中です。' : 'この土地の今の話は、準備中です。'));
  };
  document.querySelectorAll('#placeDlg [data-side]').forEach(b => b.onclick = () => show(b.dataset.side));
  show('then');
  $('placeOthers').replaceChildren(...sheet.others.map(x => block(`${x.kind}: ${x.title}`, x.body, x.sources)));
  $('placeDlg').showModal();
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
    autoMap = false;
    renderMap(whereNow());
  });
  addEventListener('resize', () => route && renderMap(whereNow())); // 向きを変えたときも今いる所を真ん中に
  $('mapHereBtn').onclick = () => { autoMap = true; renderMap(whereNow()); };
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
    $('dlgSrc').replaceChildren(srcList(x.sources));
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

// 章のデータ(道・候補地・名産と話・図)を読んで、画面の「いまの章」にする。章の図の一覧が同じ(maps/index.json)なら図は読み直さない
const mapCache = {};
async function loadChapter(i) {
  const c = chapters[i];
  const [r, cands, batches] = await Promise.all([
    fetch(c.route).then(r => r.json()).then(g => L.buildRoute(g, c.distance_km)),
    fetch(c.candidates).then(r => r.json()),
    Promise.all((c.story_batches || []).map(u => fetch(u).then(r => r.json()))),
  ]);
  if (!mapCache[c.maps]) { // 図の一覧(絵のある図だけ。app/make_maps.py が作る)を読み、図ごとの JSON を読む
    const index = await (await fetch(c.maps)).json(), dir = c.maps.replace(/[^/]*$/, ''), m = {};
    await Promise.all(Object.entries(index).map(async ([level, files]) => {
      m[level] = await Promise.all(files.map(async f => ({ ...await (await fetch(dir + f)).json(), src: dir + f })));
    }));
    mapCache[c.maps] = m;
  }
  for (const k of Object.keys(metas)) delete metas[k];
  Object.assign(metas, mapCache[c.maps]);
  chapter = c; route = r; chapterIdx = i;
  stories = batches.flatMap(b => L.storiesFromBatch(b, cands));
  candidates = cands.map(x => ({ ...x, km: x.km * route.scale })).sort((a, b) => a.km - b.km);
  $('mapInner').dataset.level = ''; // 絵を並べ直す
  autoMap = true;
}

async function main() {
  [state, chapters] = await Promise.all([store.load(), fetch('chapters.json').then(r => r.json())]);
  if (!state) { state = fresh(); await store.save(state); }
  bind();
  render(); // 最初に、いま歩いている章を読む
  if (!DEV) importFromGoogle(true);
  else say('開発用: 「歩数を取り込む」で仮の歩数を入れます');
  if ('serviceWorker' in navigator && !DEV) navigator.serviceWorker.register('sw.js');
}
main().catch(e => say(`開けませんでした: ${e.message}`));
