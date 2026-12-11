// 全行程を大図・中図で覆うのに何枚要るかの見積もり。画像は作らない。
// 枠の大きさは試作の大図・中図(proto/basemaps/large.json, mid.json)と同じ Web メルカトルの範囲。
// 試作の図を基準にした格子に並べ、道(船の区間を除く)が通る枠を数える。
// 使い方: node data/chapter1/frames.mjs  → largemaps.json, midmaps.json
import { readFileSync, writeFileSync } from 'node:fs';
import { buildRoute, pointAt } from '../../app/lib.js';

const here = p => new URL(p, import.meta.url);
const geo = JSON.parse(readFileSync(here('route.geojson'), 'utf8'));
const route = buildRoute(geo);
const { boat_legs } = geo.features.find(f => f.geometry.type === 'LineString').properties;
const ezo = [boat_legs[0].to_km, boat_legs[1].from_km]; // 吉岡に上陸〜松前から船出 = 蝦夷地

const merc = lat => Math.log(Math.tan(Math.PI / 4 + lat * Math.PI / 360));
const lat = m => (2 * Math.atan(Math.exp(m)) - Math.PI / 2) * 180 / Math.PI;
const r = (v, n = 4) => Number(v.toFixed(n));

// 格子のずらし(画素単位なので、ずらしても隣の枠と画素の並びがそろう)。dx: 全体を東へ。dy: 列ごとに北へ
// 中図: 東へ300px・東の列だけ北へずらすと、蝦夷地の道が2枚に収まる(ずらさないと5枚。端の3枚は道が少ししか通らない)
const SHIFT = { large: { dx: 0, dy: {} }, mid: { dx: 300, dy: { 1: 455 } } };
// 本州の中図(行き帰りの奥州街道、千住〜三厩)は格子の枠でなく、同じ画素の並びの上に3枚を縦に置く。
// 西へ100px(東京が端に寄らないよう)、隣の枠(と蝦夷地の mid-004)と OVERLAP px ずつ重ねる
const HONSHU_MID = { dx: 200, overlap: 128, count: 3 };

function frames(name) {
  const meta = JSON.parse(readFileSync(here(`../../proto/basemaps/${name}.json`), 'utf8'));
  const dLon = meta.bounds.east - meta.bounds.west, dM = merc(meta.bounds.north) - merc(meta.bounds.south);
  const s = SHIFT[name], west0 = meta.bounds.west + s.dx / meta.width * dLon;
  const north = i => lat(merc(meta.bounds.north) + (s.dy[i] || 0) / meta.height * dM);
  const b = { west: west0, north: north(0) };
  const cells = new Map();
  for (let km = 0; km <= route.total; km += 0.5) {
    if (boat_legs.some(l => km > l.from_km && km < l.to_km)) continue;
    const [lon, la] = pointAt(route, km);
    const i = Math.floor((lon - b.west) / dLon), j = Math.floor((merc(north(i)) - merc(la)) / dM);
    const key = `${i},${j}`;
    const c = cells.get(key) || cells.set(key, { i, j, kms: [] }).get(key);
    c.kms.push(km);
  }
  const describe = (box, kms) => {
    const stays = route.places.filter(p => p.kind !== '通過点' &&
      p.coord[0] >= box.west && p.coord[0] < box.east && p.coord[1] >= box.south && p.coord[1] < box.north);
    return {
      region: kms.some(k => k > ezo[0] && k < ezo[1]) ? '蝦夷地' : '本州',
      ...box,
      km_on_route: r(kms.length * 0.5, 1),
      first_km: r(kms[0], 1),
      stays: [...new Set(stays.map(p => p.name))],
    };
  };
  let list = [...cells.values()].sort((a, b2) => a.kms[0] - b2.kms[0]).map(c => {
    const west = b.west + c.i * dLon, n0 = merc(north(c.i));
    const box = { west: r(west, 6), east: r(west + dLon, 6), south: r(lat(n0 - (c.j + 1) * dM), 6), north: r(lat(n0 - c.j * dM), 6) };
    return { ...describe(box, c.kms), same_as_prototype: c.i === 0 && c.j === 0 && !s.dx && !s.dy[0] || undefined };
  });
  if (name === 'mid') {
    const h = HONSHU_MID, pxM = dM / meta.height, west = meta.bounds.west + h.dx / meta.width * dLon;
    const top = merc(meta.bounds.north) - (meta.height - h.overlap) * pxM; // いちばん北の枠の北端 = mid-004 の南端より overlap px 北
    const honshu = [...Array(h.count)].map((_, k) => {
      const n0 = top - k * (meta.height - h.overlap) * pxM;
      const box = { west: r(west, 6), east: r(west + dLon, 6), south: r(lat(n0 - dM), 6), north: r(lat(n0), 6) };
      const kms = [];
      for (let km = 0; km <= route.total; km += 0.5) {
        if (km > ezo[0] && km < ezo[1] || boat_legs.some(l => km > l.from_km && km < l.to_km)) continue;
        const [lo, la] = pointAt(route, km);
        if (lo >= box.west && lo < box.east && la >= box.south && la < box.north) kms.push(km);
      }
      return { ...describe(box, kms), overlap_px: h.overlap };
    }).sort((a, b2) => a.first_km - b2.first_km);
    list = [...honshu, ...list.filter(f => f.region === '蝦夷地')];
  }
  list = list.map((f, n) => ({ id: `${name}-${String(n + 1).padStart(3, '0')}`, ...f }));
  const count = reg => list.filter(f => f.region === reg).length;
  return {
    shift_px: s,
    note: `試作の${meta.title}と同じ大きさ(経度 ${r(dLon, 3)}° × メルカトルの高さ同じ、画像 ${meta.width}×${meta.height}px、1px 約 ${meta.meters_per_pixel_at_center}m)の枠を、試作の図を基準にした格子に並べ、道(船の区間を除く)が通る枠を数えた。region は蝦夷地の道を含むか。stays はその枠の宿泊地・出発・終点`,
    count: list.length, by_region: { 本州: count('本州'), 蝦夷地: count('蝦夷地') },
    frames: list,
  };
}

const large = frames('large'), mid = frames('mid');
writeFileSync(here('largemaps.json'), JSON.stringify(large, null, 1));
writeFileSync(here('midmaps.json'), JSON.stringify(mid, null, 1));
console.log('大図', large.count, large.by_region, '中図', mid.count, mid.by_region);
console.log('試作と同じ枠:', large.frames.find(f => f.same_as_prototype)?.id, mid.frames.find(f => f.same_as_prototype)?.id);
