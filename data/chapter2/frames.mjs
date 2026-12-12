// 第2次測量の道を覆う大図・中図の枠を決める。画像は作らない(作るのは maps/chapter2/make_maps.py)。
// 第1次(data/chapter1/largemaps.json・midmaps.json)の枠と重なる所は、その枠を使い回す(新しい枠は作らない)。
//  大図: 第1次と同じ格子(試作の大図を基準)。道が通る格子の枠のうち、第1次に同じ枠があれば使い回し、無ければ新しい枠(large-027〜)
//  中図: 第1次の中図 mid-001〜005 が覆わない所だけ、新しい枠(mid-006〜)。mid-001 と同じ画素の並びに、128px ずつ重ねて置く
//        (本州の中図 mid-001〜003 と同じ置き方)。覆い方は「まだ覆っていない点がいちばん多い枠」から順に選ぶ
// 使い方: node data/chapter2/frames.mjs  → largemaps.json, midmaps.json
import { readFileSync, writeFileSync, existsSync } from 'node:fs';
import { buildRoute, pointAt } from '../../app/lib.js';

const here = p => new URL(p, import.meta.url);
const read = p => JSON.parse(readFileSync(here(p), 'utf8'));
const geo = read('route.geojson');
const route = buildRoute(geo);
const { boat_legs = [] } = geo.features.find(f => f.geometry.type === 'LineString').properties;

const merc = lat => Math.log(Math.tan(Math.PI / 4 + lat * Math.PI / 360));
const lat = m => (2 * Math.atan(Math.exp(m)) - Math.PI / 2) * 180 / Math.PI;
const r = (v, n = 4) => Number(v.toFixed(n));

// 道(船の区間を除く)を 0.5km ごとに調べた点
const pts = [];
for (let km = 0; km <= route.total; km += 0.5) {
  if (boat_legs.some(l => km > l.from_km && km < l.to_km)) continue;
  pts.push({ km, ll: pointAt(route, km) });
}
const same = (a, b) => Math.abs(a.west - b.west) < 1e-3 && Math.abs(a.north - b.north) < 1e-3;
const inBox = (b, [lon, la]) => lon >= b.west && lon < b.east && la >= b.south && la < b.north;
const stays = box => [...new Set(route.places.filter(p => p.kind !== '通過点' && inBox(box, p.coord)).map(p => p.name))];
const old = kind => read(`../chapter1/${kind}maps.json`).frames.map(f => ({ ...f, built: existsSync(here(`../../maps/chapter1/${kind}/${f.id}.json`)) }));
const nextId = (kind, frames) => Math.max(...frames.map(f => +f.id.split('-')[1])) + 1;
const label = (kind, n) => `${kind}-${String(n).padStart(3, '0')}`;

function finish(kind, found, olds) {
  // found: [{box, kms, overlap_px?}] → 第1次に同じ枠があれば使い回し、無ければ新しい枠の番号を付ける(道を通る順)
  let n = nextId(kind, olds);
  const list = found.sort((a, b) => a.kms[0] - b.kms[0]).map(({ box, kms, overlap_px }) => {
    const o = olds.find(f => same(f, box));
    return {
      id: o ? o.id : label(kind, n++), reused_from_chapter1: o ? { id: o.id, built: o.built } : undefined,
      region: '本州', chapter_label: '第2次測量編', ...box, km_on_route: r(kms.length * 0.5, 1), first_km: r(kms[0], 1), stays: stays(box),
      ...(overlap_px ? { overlap_px } : {}),
    };
  });
  return list;
}

// ---- 大図: 第1次と同じ格子 ----
function large() {
  const meta = read('../../proto/basemaps/large.json'), olds = old('large');
  const dLon = meta.bounds.east - meta.bounds.west, dM = merc(meta.bounds.north) - merc(meta.bounds.south);
  const cells = new Map();
  for (const { km, ll } of pts) {
    const i = Math.floor((ll[0] - meta.bounds.west) / dLon), j = Math.floor((merc(meta.bounds.north) - merc(ll[1])) / dM);
    const c = cells.get(`${i},${j}`) || cells.set(`${i},${j}`, { i, j, kms: [] }).get(`${i},${j}`);
    c.kms.push(km);
  }
  const found = [...cells.values()].map(c => {
    const west = meta.bounds.west + c.i * dLon, n0 = merc(meta.bounds.north) - c.j * dM;
    return { kms: c.kms, box: { west: r(west, 6), east: r(west + dLon, 6), south: r(lat(n0 - dM), 6), north: r(lat(n0), 6) } };
  });
  return { meta, list: finish('large', found, olds) };
}

// ---- 中図: 第1次の中図が覆わない所だけ ----
function mid() {
  const meta = read('../../proto/basemaps/mid.json'), olds = old('mid');
  const dLon = meta.bounds.east - meta.bounds.west, dM = merc(meta.bounds.north) - merc(meta.bounds.south);
  const m1 = olds.find(f => f.id === 'mid-001'), OVERLAP = m1.overlap_px;
  const stepLon = dLon * (meta.width - OVERLAP) / meta.width, stepM = dM * (meta.height - OVERLAP) / meta.height;
  const boxAt = (c, row) => { // mid-001 を (0,0) として、c 列東・row 行南
    const west = m1.west + c * stepLon, n0 = merc(m1.north) - row * stepM;
    return { west: r(west, 6), east: r(west + dLon, 6), south: r(lat(n0 - dM), 6), north: r(lat(n0), 6) };
  };
  let rest = pts.filter(p => !olds.some(f => inBox(f, p.ll)));
  const covered = pts.length - rest.length, found = [];
  while (rest.length) {
    let best = null;
    for (let c = -4; c <= 4; c++) for (let row = -2; row <= 6; row++) {
      const box = boxAt(c, row), hit = rest.filter(p => inBox(box, p.ll));
      if (!best || hit.length > best.hit.length) best = { box, hit };
    }
    found.push({ box: best.box, kms: best.hit.map(p => p.km), overlap_px: OVERLAP });
    rest = rest.filter(p => !best.hit.includes(p));
  }
  // 中図は、第1次の中図が覆う道も含めて、使い回し(mid-001〜005)を一覧に入れる
  const reuse = olds.map(f => ({ box: f, kms: pts.filter(p => inBox(f, p.ll)).map(p => p.km) })).filter(x => x.kms.length);
  const list = finish('mid', [...reuse.map(x => ({ ...x, box: { west: x.box.west, east: x.box.east, south: x.box.south, north: x.box.north } })), ...found], olds);
  return { meta, list, covered_by_chapter1: covered };
}

const out = (kind, { meta, list, covered_by_chapter1 }) => {
  const fresh = list.filter(f => !f.reused_from_chapter1);
  const body = {
    note: `第2次測量の道(船の区間を除く、0.5kmごとに調べた点)を覆う${kind === 'large' ? '大図' : '中図'}の枠。画像の大きさは第1次と同じ(${meta.width}×${meta.height}px、1px 約 ${meta.meters_per_pixel_at_center}m)。reused_from_chapter1 がある枠は第1次の枠をそのまま使い回す(新しく作らない。built は第1次で下絵を作ってあるか)。stays はその枠の宿泊地・出発・終点`,
    count: list.length, new: fresh.length, reused: list.length - fresh.length,
    ...(covered_by_chapter1 != null ? { points_covered_by_chapter1_mid: covered_by_chapter1, points_total: pts.length } : {}),
    frames: list,
  };
  writeFileSync(here(`${kind}maps.json`), JSON.stringify(body, null, 1));
  console.log(kind === 'large' ? '大図' : '中図', `全${list.length}枠 = 使い回し${list.length - fresh.length} + 新しい${fresh.length}`,
    '新しい枠:', fresh.map(f => f.id).join(' '));
};
out('large', large());
out('mid', mid());
