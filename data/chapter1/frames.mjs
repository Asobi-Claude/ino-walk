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

function frames(name) {
  const meta = JSON.parse(readFileSync(here(`../../proto/basemaps/${name}.json`), 'utf8'));
  const b = meta.bounds, dLon = b.east - b.west, dM = merc(b.north) - merc(b.south);
  const cells = new Map();
  for (let km = 0; km <= route.total; km += 0.5) {
    if (boat_legs.some(l => km > l.from_km && km < l.to_km)) continue;
    const [lon, la] = pointAt(route, km);
    const i = Math.floor((lon - b.west) / dLon), j = Math.floor((merc(b.north) - merc(la)) / dM);
    const key = `${i},${j}`;
    const c = cells.get(key) || cells.set(key, { i, j, kms: [] }).get(key);
    c.kms.push(km);
  }
  const list = [...cells.values()].sort((a, b2) => a.kms[0] - b2.kms[0]).map((c, n) => {
    const west = b.west + c.i * dLon, north = lat(merc(b.north) - c.j * dM);
    const box = { west: r(west), east: r(west + dLon), south: r(lat(merc(b.north) - (c.j + 1) * dM)), north: r(north) };
    const stays = route.places.filter(p => p.kind !== '通過点' &&
      p.coord[0] >= box.west && p.coord[0] < box.east && p.coord[1] >= box.south && p.coord[1] < box.north);
    return {
      id: `${name}-${String(n + 1).padStart(3, '0')}`,
      region: c.kms.some(k => k > ezo[0] && k < ezo[1]) ? '蝦夷地' : '本州',
      ...box,
      km_on_route: r(c.kms.length * 0.5, 1),
      first_km: r(c.kms[0], 1),
      stays: [...new Set(stays.map(p => p.name))],
      same_as_prototype: c.i === 0 && c.j === 0 || undefined,
    };
  });
  const count = reg => list.filter(f => f.region === reg).length;
  return {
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
