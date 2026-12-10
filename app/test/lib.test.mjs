// node --test app/test/   (依存なし)
import test from 'node:test';
import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import * as L from '../lib.js';

const geo = JSON.parse(readFileSync(new URL('../../proto/route/ino1800_hakodate_matsumae.geojson', import.meta.url), 'utf8'));
const route = L.buildRoute(geo);
const near = (a, b, tol, msg) => assert.ok(Math.abs(a - b) <= tol, `${msg}: ${a} と ${b}`);

test('距離: haversine', () => {
  near(L.haversineKm([139.7671, 35.6812], [135.4959, 34.7024]), 403, 2, '東京駅〜大阪駅の直線');
  near(L.haversineKm([140, 41], [140, 42]), 111.2, 0.2, '緯度1度');
  assert.equal(L.haversineKm([140, 41], [140, 41]), 0);
});

test('距離: 道の累積と地点の位置', () => {
  assert.ok(route.total > 80 && route.total < 120, `箱館〜松前の道 ${route.total}km`);
  assert.equal(route.places[0].name, '箱館');
  near(route.places[0].at, 0, 1e-9, '起点');
  near(route.places.at(-1).at, route.total, 1e-6, '終点');
  for (let i = 1; i < route.places.length; i++) assert.ok(route.places[i].at >= route.places[i - 1].at, '順番どおり');
  // 道の頂点にある地点は、累積距離そのものの位置になる
  const kikonai = route.places.find(p => p.name === '木古内');
  near(kikonai.at, route.cum[10], 1e-6, '木古内');
  assert.deepEqual(L.pointAt(route, route.cum[10]), route.line[10]);
  assert.deepEqual(L.pointAt(route, -5), route.line[0]);
  assert.deepEqual(L.pointAt(route, 1e6), route.line.at(-1));
});

test('歩数→距離: 70cm で 10000歩 = 7km、2倍で14km', () => {
  near(L.stepsToKm(10000, 70), 7, 1e-9, '等倍');
  near(L.stepsToKm(10000, 70, 2), 14, 1e-9, '2倍');
});

test('取り込んでいない日: 確定していない日だけ', () => {
  const at = (key, h) => L.parseDay(key).getTime() + h * 3600000;
  const days = {
    '2026-12-01': { steps: 5000, fetchedAt: at('2026-12-03', 0) },  // 次の日の終わりの後 → 確定
    '2026-12-02': { steps: 5000, fetchedAt: at('2026-12-03', 6) },  // 終わって6時間 → 時計の同期待ち、もう一度
    '2026-12-03': { steps: 900, fetchedAt: at('2026-12-03', 10) },  // その日のうち → もう一度
    // 12-04 は無い
  };
  assert.deepEqual(L.missingDays('2026-12-01', '2026-12-05', days), ['2026-12-02', '2026-12-03', '2026-12-04', '2026-12-05']);
  assert.ok(L.isSettled('2026-12-02', { fetchedAt: at('2026-12-03', 12) }), '12時間ちょうどで確定');
  assert.deepEqual(L.missingDays('2026-12-05', '2026-12-05', {}), ['2026-12-05'], '初日は今日');
});

test('取り込む範囲: 続いている日ごと、90日ずつ、年またぎ', () => {
  assert.deepEqual(L.fetchRanges(['2026-12-30', '2026-12-31', '2027-01-01', '2027-01-05']), [
    { start: '2026-12-30', end: '2027-01-02' },
    { start: '2027-01-05', end: '2027-01-06' },
  ]);
  const keys = L.dayRange('2026-01-01', '2026-12-31'); // 365日
  const r = L.fetchRanges(keys);
  assert.deepEqual(r.map(x => L.daysBetween(x.start, x.end)), [90, 90, 90, 90, 5]);
  assert.equal(r[0].start, '2026-01-01');
  assert.equal(r.at(-1).end, '2027-01-01');
});

test('日付: 月曜はじまり・夏時間でない日数', () => {
  assert.equal(L.weekStart('2026-12-13'), '2026-12-07'); // 日曜 → その週の月曜
  assert.equal(L.weekStart('2026-12-07'), '2026-12-07');
  assert.equal(L.daysBetween('2026-02-27', '2026-03-02'), 3);
});

test('倍速の記録: 変えた日から効き、前の日は変わらない', () => {
  let log = [];
  log = L.setSpeed(log, '2026-12-05', 2);
  log = L.setSpeed(log, '2026-12-05', 5);   // 同じ日に変え直す → 記録は1つ
  log = L.setSpeed(log, '2026-12-08', 1);
  log = L.setSpeed(log, '2026-12-09', 1);   // 変わらない → 足さない
  assert.deepEqual(log, [{ from: '2026-12-05', mult: 5 }, { from: '2026-12-08', mult: 1 }]);
  assert.equal(L.multFor('2026-12-04', log), 1);
  assert.equal(L.multFor('2026-12-06', log), 5);
  assert.equal(L.multFor('2026-12-10', log), 1);

  const state = { settings: { ...L.DEFAULT_SETTINGS, startDate: '2026-12-01', speedLog: log },
    days: Object.fromEntries(L.dayRange('2026-12-01', '2026-12-10').map(k => [k, { steps: 10000, fetchedAt: 0 }])) };
  near(L.dayKm(state, '2026-12-06'), 35, 1e-9, '5倍の日');
  near(L.kmThrough(state, '2026-12-10'), 7 * 7 + 35 * 3, 1e-9, '合計');
  const s = L.periodSummary(state, route, '2026-12-01', '2026-12-10');
  assert.deepEqual(s.speedDays.map(d => d.date), ['2026-12-05', '2026-12-06', '2026-12-07']);
  assert.equal(s.steps, 100000);
});

test('期間のまとめ: 通過した地名', () => {
  const state = { settings: { ...L.DEFAULT_SETTINGS, startDate: '2026-12-01' }, days: {
    '2026-12-01': { steps: 1000, fetchedAt: 0 },    // 0.7km
    '2026-12-02': { steps: 60000, fetchedAt: 0 },   // 42km
  } };
  const s = L.periodSummary(state, route, '2026-12-02', '2026-12-02');
  near(s.km, 42, 1e-9, '距離');
  assert.ok(s.passed.every(p => p.at > 0.7 && p.at <= 42.7));
  assert.ok(s.passed.some(p => p.name === '木古内') === (route.places.find(p => p.name === '木古内').at <= 42.7));
  const w = L.whereAmI(route, 42.7);
  assert.ok(w.next && w.next.at > 42.7 && ['宿泊地', '終点'].includes(w.next.kind));
  assert.ok(L.whereAmI(route, 9999).done);
});

test('書き出し→読み込みで元に戻る・おかしいファイルは断る', () => {
  const state = { settings: { strideCm: 72, startDate: '2026-12-01', speedLog: [{ from: '2026-12-03', mult: 2 }], sourceFamily: 'google-wearables' },
    days: { '2026-12-01': { steps: 8123, fetchedAt: 1765000000000, src: 'google' }, '2026-12-02': { steps: 0, fetchedAt: 1765100000000, src: 'dev' } } };
  assert.deepEqual(L.importJson(L.exportJson(state)), state);
  assert.throws(() => L.importJson('{"app":"other"}'));
  assert.throws(() => L.importJson(L.exportJson({ ...state, days: { '2026-12-01': { steps: -1 } } })));
  assert.throws(() => L.importJson(L.exportJson({ ...state, settings: { ...state.settings, strideCm: 0 } })));
  assert.throws(() => L.importJson('not json'));
});
