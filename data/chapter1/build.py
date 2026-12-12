"""蝦夷地編(伊能忠敬 第1次測量、1800年)の「だいたいの道」を作る。

stops.txt(宿泊地・中食地・推定の通過点)を順に、
  1. 国土地理院の住所検索で緯度経度にする
  2. となり同士を、歩く道の経路(OpenStreetMap の道、FOSSGIS の OSRM car)でつなぐ。船の区間は直線
  3. 国土地理院の標高タイルで、線が海の上を通っていないか確かめる
  4. 起点からの距離を測り、名産・エピソードの候補地(約15kmごと、宿泊地を優先)を選ぶ
出力: route.geojson, candidates.json, stats.json
使い方: proto/.venv/Scripts/python -X utf8 data/chapter1/build.py   (問い合わせ結果は cache/ に保存)
"""
import io, json, math, os, sys, time, urllib.parse, urllib.request
from datetime import date, timedelta

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, "..", "..", "proto"))
from make_basemaps import fetch, lon2x, lat2y  # 標高タイルの取得(proto/cache に保存)と座標変換
import numpy as np
from PIL import Image

CACHE = os.path.join(HERE, "cache")
UA = {"User-Agent": "ino-walk-route-builder/1.0 (personal, non-commercial)"}
OSRM = "https://routing.openstreetmap.de/routed-car/route/v1/driving/"
GEOCODE = "https://msearch.gsi.go.jp/address-search/AddressSearch?q="
KIND = {"始": "出発", "宿": "宿泊地", "終": "終点", "食": "通過点", "通": "通過点"}
CERT = {"始": "日記に記録", "宿": "日記に宿泊の記録", "終": "日記に記録", "食": "日記に中食(昼食)・小休の記録", "通": "推定(街道の宿場・海ぞいの集落を順に置いた)"}


def km(a, b):  # app/lib.js の haversineKm と同じ式
    r = math.pi / 180
    dlat, dlon = (b[1] - a[1]) * r, (b[0] - a[0]) * r
    h = math.sin(dlat / 2) ** 2 + math.cos(a[1] * r) * math.cos(b[1] * r) * math.sin(dlon / 2) ** 2
    return 2 * 6371.0088 * math.asin(math.sqrt(h))


# 寛政12年の月の初日(西暦)。閏4月19日=1800-06-11 から 10月21日=1800-12-07 まで(InoPedia の表で確かめた)
MONTHS = [("閏4", date(1800, 5, 24)), ("5", date(1800, 6, 22)), ("6", date(1800, 7, 22)), ("7", date(1800, 8, 20)),
          ("8", date(1800, 9, 19)), ("9", date(1800, 10, 18)), ("10", date(1800, 11, 17)), ("11", date(1800, 12, 31))]


def wareki(d):
    for (m, start), (_, nxt) in zip(MONTHS, MONTHS[1:]):
        if start <= d < nxt:
            return f"寛政12年{m}月{(d - start).days + 1}日"
    raise ValueError(d)


assert wareki(date(1800, 6, 11)) == "寛政12年閏4月19日" and wareki(date(1800, 9, 25)) == "寛政12年8月7日"
assert wareki(date(1800, 12, 7)) == "寛政12年10月21日" and wareki(date(1800, 10, 17)) == "寛政12年8月29日"


# 章ごとに違う所。data/chapter2/build.py が差し替えて main() を呼ぶ
ROUTE_NAME = "第1次測量 江戸〜蝦夷地西別〜江戸 だいたいの道"
DIARY_SOURCE = "InoPedia 第1次 伊能忠敬測量(測量日記 第3巻)"
GEO_NAME = "ino1800_chapter1"


def leg_of(n, s, stops):
    return "往路" if s["date"] <= date(1800, 9, 26) and n <= next(i for i, t in enumerate(stops) if t["name"] == "西別") else "帰路"


def cached_json(key, url):
    os.makedirs(CACHE, exist_ok=True)
    fn = os.path.join(CACHE, key + ".json")
    if not os.path.exists(fn):
        time.sleep(1)  # 無料の公開サービスなので、1秒に1回まで
        try:
            data = urllib.request.urlopen(urllib.request.Request(url, headers=UA), timeout=60).read()
        except urllib.error.HTTPError as e:
            if e.code != 400:  # OSRM は「経路なし」を 400 + JSON で返す
                raise
            data = e.read()
        with open(fn, "wb") as f:
            f.write(data)
    with open(fn, encoding="utf-8") as f:
        return json.load(f)


def read_stops():
    stops, boat = [], False
    for line in open(os.path.join(HERE, "stops.txt"), encoding="utf-8"):
        line = line.strip()
        if not line or line.startswith("#"):
            continue
        if line == "船":
            boat = True
            continue
        f = line.split("|")
        k, snap = f[0].rstrip("~"), f[0].endswith("~")
        if k in "始宿終":
            s = dict(k=k, name=f[1], old=f[2], date=date.fromisoformat(f[3]), q=f[4], note=f[5] if len(f) > 5 else "")
        elif k == "食":
            s = dict(k=k, name=f[1], old=f[2], date=None, q=f[3], note=f[4] if len(f) > 4 else "")
        elif k == "通":
            s = dict(k=k, name=f[1], old=None, date=None, q=f[2], note=f[3] if len(f) > 3 else "")
        else:
            raise ValueError(line)
        s["boat_in"], s["snap"], boat = boat, snap, False
        stops.append(s)
    # 通過点の日付 = 次の宿に着いた日。宿の泊数 = 次の宿までの日数
    nxt = None
    for s in reversed(stops):
        if s["k"] in "始宿終":
            s["nights"] = (nxt - s["date"]).days if nxt and s["k"] == "宿" else 0
            nxt = s["date"]
        else:
            s["date"] = nxt
    for a, b in zip(stops, stops[1:]):
        assert b["date"] >= a["date"], (a["name"], b["name"])
    return stops


def geocode(s):
    if s["q"].startswith("@"):
        return [float(v) for v in s["q"][1:].split(",")]
    res = cached_json("geo_" + s["q"], GEOCODE + urllib.parse.quote(s["q"]))
    if not res:
        raise SystemExit(f"住所検索で見つからない: {s['name']} {s['q']}")
    s["geo_title"] = res[0]["properties"]["title"]
    return res[0]["geometry"]["coordinates"]


def simplify(pts, tol_m=15):
    """Douglas-Peucker(端は残す)。緯度で縮めた平面で測る"""
    if len(pts) < 3:
        return pts
    k = math.cos(math.radians(pts[0][1])) * 111320
    xy = [(p[0] * k, p[1] * 110540) for p in pts]
    keep, stack = {0, len(pts) - 1}, [(0, len(pts) - 1)]
    while stack:
        i, j = stack.pop()
        (ax, ay), (bx, by) = xy[i], xy[j]
        dx, dy = bx - ax, by - ay
        L = math.hypot(dx, dy) or 1e-9
        best, bi = -1, None
        for m in range(i + 1, j):
            d = abs(dy * (xy[m][0] - ax) - dx * (xy[m][1] - ay)) / L
            if d > best:
                best, bi = d, m
        if best > tol_m:
            keep.add(bi)
            stack += [(i, bi), (bi, j)]
    return [pts[i] for i in sorted(keep)]


def snap_into(seg, p):
    """seg(線)の上で p にいちばん近い所を、頂点として seg に入れる。(入れた位置, 距離km)を返す"""
    k = math.cos(math.radians(p[1]))
    best = (float("inf"), 0, 0.0)
    for j in range(len(seg) - 1):
        (ax, ay), (bx, by) = seg[j], seg[j + 1]
        dx, dy = (bx - ax) * k, by - ay
        L2 = dx * dx + dy * dy
        tt = max(0.0, min(1.0, (((p[0] - ax) * k) * dx + (p[1] - ay) * dy) / L2)) if L2 else 0.0
        q = [ax + tt * (bx - ax), ay + tt * (by - ay)]
        d = km(p, q)
        if d < best[0]:
            best = (d, j, tt, q)
    d, j, tt, q = best
    if tt == 0.0:
        return j, d, seg[j]
    if tt == 1.0:
        return j + 1, d, seg[j + 1]
    seg.insert(j + 1, q)
    return j + 1, d, q


def walk_leg(a, b):
    key = "leg_%.5f,%.5f_%.5f,%.5f" % (*a, *b)
    url = OSRM + "%.6f,%.6f;%.6f,%.6f?overview=full&geometries=geojson" % (*a, *b)
    r = cached_json(key, url)
    if r.get("code") != "Ok":
        return None, None
    snaps = [w["distance"] for w in r["waypoints"]]
    return r["routes"][0]["geometry"]["coordinates"], snaps


_tiles = {}


def is_sea(lon, lat, z=12):
    """国土地理院 標高タイル(dem_png)で「データなし」= 海。湖や川は標高があるので陸になる"""
    px, py = lon2x(lon, z), lat2y(lat, z)
    t = (int(px // 256), int(py // 256))
    if t not in _tiles:
        data = fetch(f"dem_png/{z}/{t[0]}/{t[1]}.png")
        if not data:
            _tiles[t] = None  # タイルが無い = 全部海
        else:
            rgb = np.asarray(Image.open(io.BytesIO(data)).convert("RGB")).astype(np.int64)
            _tiles[t] = (rgb[..., 0] * 65536 + rgb[..., 1] * 256 + rgb[..., 2]) == 2 ** 23
    m = _tiles[t]
    return True if m is None else bool(m[int(py % 256), int(px % 256)])


def sea_runs(line, step_km=0.05, min_km=0.3):
    """線を step_km ごとに調べ、海の上が min_km 以上つづく所を返す [(起点km, 長さkm, 経度, 緯度)]"""
    runs, start, pos = [], None, 0.0
    for a, b in zip(line, line[1:]):
        d = km(a, b)
        n = max(1, int(d / step_km))
        for i in range(n):
            t = i / n
            p = (a[0] + t * (b[0] - a[0]), a[1] + t * (b[1] - a[1]))
            here = pos + t * d
            if is_sea(*p):
                if start is None:
                    start = (here, p)
            elif start is not None:
                if here - start[0] >= min_km:
                    runs.append((round(start[0], 2), round(here - start[0], 2), *[round(v, 5) for v in start[1]]))
                start = None
        pos += d
    return runs


def pick_candidates(points, every=15.0, lo=10.0, hi=22.0):
    """約 every km ごとに1か所。lo〜hi km 先の中から 宿泊地 > 中食地 > 通過点 の順、同じなら every に近い所。3泊以上の宿は必ず入れる"""
    rank = {"始": 0, "宿": 0, "終": 0, "食": 1, "通": 2}
    out, last = [points[0]], points[0]["km"]
    for p in points[1:]:
        p["_r"] = rank[p["k"]]
    i = 1
    while i < len(points):
        must = [p for p in points[i:] if p.get("nights", 0) >= 3 and p["km"] - last <= hi]
        if must:  # 3泊以上した所(三厩・箱館・広尾など)は必ず入れる
            out.append(must[0])
            last = must[0]["km"]
            i = points.index(must[0]) + 1
            continue
        win = [p for p in points[i:] if lo <= p["km"] - last <= hi]
        if not win:  # 間が空いている(船など)ときは次の地点
            win = [next(p for p in points[i:] if p["km"] - last >= lo)] if points[-1]["km"] - last >= lo else []
        if not win:
            break
        best = min(win, key=lambda p: (p["_r"], abs(p["km"] - last - every)))
        out.append(best)
        last = best["km"]
        i = points.index(best) + 1
    if out[-1] is not points[-1]:
        out.append(points[-1])  # 終点は必ず入れる
    return out


def main():
    stops = read_stops()
    for s in stops:
        s["geo"] = geocode(s)
    line, warn, boat_legs = [], [], []
    # 「~」の付いた点は道の形に使わず、前後の点を結んだ線の上に寄せる(住所検索の点が山の中に出て遠回りになるため)
    anchors = [s for s in stops if not s["snap"]]
    between = {id(s): [] for s in anchors}
    cur = None
    for s in stops:
        if s["snap"]:
            between[id(cur)].append(s)
        else:
            cur = s
    for a, b in zip(anchors, anchors[1:]):
        if b["boat_in"]:
            seg = [a["geo"], b["geo"]]
        else:
            seg, snaps = walk_leg(a["geo"], b["geo"])
            if seg is None:
                warn.append(f"経路が引けず直線: {a['name']}→{b['name']}")
                seg = [a["geo"], b["geo"]]
            else:
                if max(snaps) > 800:
                    warn.append(f"道から遠い点({max(snaps):.0f}m): {a['name']}→{b['name']}")
                seg = [a["geo"]] + seg + [b["geo"]]  # 点そのものから始まり点で終わる
                seg = simplify(seg)
                direct = km(a["geo"], b["geo"])
                walked = sum(km(p, q) for p, q in zip(seg, seg[1:]))
                if direct > 1 and walked / direct > 2.0:
                    warn.append(f"遠回り(直線{direct:.1f}km→道{walked:.1f}km): {a['name']}→{b['name']}")
        last = 0
        for s in between[id(a)]:
            j, d, q = snap_into(seg, s["geo"])
            if d > 3:
                warn.append(f"線から遠い点({d:.1f}km)を線に寄せた: {s['name']}")
            if j < last:
                warn.append(f"順番が前後する: {s['name']}")
            last = j
            s["geo"], s["moved_km"] = q, round(d, 2)
        if not line:
            line.append(seg[0])
        a_idx = len(line) - 1
        line += seg[1:]
        if b["boat_in"]:
            boat_legs.append((a, b, a_idx))
    cum = [0.0]
    for p, q in zip(line, line[1:]):
        cum.append(cum[-1] + km(p, q))
    # 各地点の km は、線の上の頂点(区間の端)の位置。行ったり来たりの道でも取り違えない
    idx = 0
    for s in stops:
        while line[idx] != s["geo"]:
            idx += 1
        s["km"], s["idx"] = round(cum[idx], 3), idx
    total = cum[-1]
    boat_km = sum(b["km"] - a["km"] for a, b, _ in boat_legs)

    # 海の上を通っていないか(船の区間はのぞく)
    sea = []
    for a, b in zip(stops, stops[1:]):
        if b["boat_in"]:
            continue
        for r in sea_runs(line[a["idx"]:b["idx"] + 1]):
            sea.append(dict(leg=f"{a['name']}→{b['name']}", at_km=round(a["km"] + r[0], 2), length_km=r[1], lon=r[2], lat=r[3]))

    feats = [{
        "type": "Feature",
        "geometry": {"type": "LineString", "coordinates": [[round(x, 6), round(y, 6)] for x, y in line]},
        "properties": {
            "name": ROUTE_NAME, "kind": "route",
            "total_km": round(total, 2), "boat_km": round(boat_km, 2),
            "boat_legs": [dict(from_=a["name"], to=b["name"], from_km=a["km"], to_km=b["km"]) for a, b, _ in boat_legs],
            "certainty": "推定。宿泊地・中食地の順は日記どおり。その間の道筋は今の歩ける道(OpenStreetMap)で代用。船の区間は直線",
        }}]
    for n, s in enumerate(stops):
        props = {
            "order": n, "name": s["name"], "old_name": s["old"] or s["name"], "kind": KIND[s["k"]],
            "km": s["km"], "date": s["date"].isoformat(), "wareki": wareki(s["date"]),
            "date_certainty": "日記どおり" if s["k"] in "始宿終食" else "推定(次の宿に着いた日)",
            "nights": s.get("nights", 0), "certainty": CERT[s["k"]], "estimated": s["k"] == "通",
            "position": ("道の線に寄せた位置(元の点から %.1fkm)。" % s["moved_km"] if "moved_km" in s else "") + "今の地名の代表点(国土地理院 住所検索: %s)。昔の村の正確な位置ではない" % s.get("geo_title", s["q"]),
            "source": DIARY_SOURCE if s["k"] != "通" else "推定",
            "leg": leg_of(n, s, stops),
            "note": s["note"],
        }
        if s["boat_in"]:
            props["arrive_by"] = "船"
        feats.append({"type": "Feature", "geometry": {"type": "Point", "coordinates": [round(v, 6) for v in s["geo"]]}, "properties": props})
    geo = {"type": "FeatureCollection", "name": GEO_NAME, "sources": SOURCES, "features": feats}
    with open(os.path.join(HERE, "route.geojson"), "w", encoding="utf-8") as f:
        json.dump(geo, f, ensure_ascii=False, separators=(",", ":"))

    cands = pick_candidates(stops)
    seen = {}
    cj = []
    for c in cands:
        seen[c["name"]] = seen.get(c["name"], 0) + 1
        cj.append({"name": c["name"], "old_name": c["old"] or c["name"], "kind": KIND[c["k"]],
                   "lon": round(c["geo"][0], 6), "lat": round(c["geo"][1], 6), "km": round(c["km"], 1),
                   "date": c["date"].isoformat(), "nights": c.get("nights", 0),
                   "diary": c["k"] != "通", "visit": seen[c["name"]]})
    with open(os.path.join(HERE, "candidates.json"), "w", encoding="utf-8") as f:
        json.dump(cj, f, ensure_ascii=False, indent=1)

    gaps = [round(b["km"] - a["km"], 1) for a, b in zip(cj, cj[1:])]
    est = []  # 推定の多い区間: 宿泊地と宿泊地の間で、推定の通過点の数
    prev = None
    for s in stops:
        if s["k"] in "始宿終":
            if prev is not None:
                n_est = sum(1 for t in stops[prev + 1:stops.index(s)] if t["k"] == "通")
                est.append((stops[prev]["name"], s["name"], round(s["km"] - stops[prev]["km"], 1), n_est))
            prev = stops.index(s)
    stats = {
        "total_km": round(total, 1), "walk_km": round(total - boat_km, 1), "boat_km": round(boat_km, 1),
        "points": len(stops), "line_vertices": len(line),
        "kinds": {k: sum(1 for s in stops if KIND[s["k"]] == k) for k in ("出発", "宿泊地", "通過点", "終点")},
        "diary_points": sum(1 for s in stops if s["k"] != "通"), "estimated_points": sum(1 for s in stops if s["k"] == "通"),
        "days_at_8000_steps": math.ceil(total / (8000 * 0.7 / 1000)),
        "candidates": len(cj), "candidate_gap_km": {"min": min(gaps), "median": sorted(gaps)[len(gaps) // 2], "max": max(gaps)},
        "candidates_diary": sum(1 for c in cj if c["diary"]),
        "longest_stay_legs": sorted(est, key=lambda e: -e[2])[:8],
        "sea_runs": sea, "warnings": warn,
    }
    with open(os.path.join(HERE, "stats.json"), "w", encoding="utf-8") as f:
        json.dump(stats, f, ensure_ascii=False, indent=1)
    for s in stops:
        if s.get("geo_title") and s["q"].replace("北海道", "").replace("一丁目", "")[-3:] not in s["geo_title"]:
            print("住所検索の結果が文字列と違う:", s["name"], s["q"], "→", s["geo_title"])
    print(json.dumps({k: v for k, v in stats.items() if k not in ("sea_runs",)}, ensure_ascii=False, indent=1))
    print("海の上:", len(sea), "か所")
    for r in sea:
        print(" ", r)


SOURCES = {
    "宿泊表": "伊能忠敬研究会 InoPedia「第1次 伊能忠敬測量」(伊能忠敬測量日記 第3巻 寛政12年閏4月19日〜10月28日の宿泊地・中食地の表) https://www.inopedia.tokyo/database/diary/survey.php?id=3 (2026-12-11 は本サイトで開けず、Internet Archive の 2025-06-15 の写しで確認 https://web.archive.org/web/20250615053049/https://www.inopedia.tokyo/database/diary/survey.php?id=3 )",
    "測量日記": "伊能忠敬『測量日記』(寛政12年、著作権切れ)。原本・翻刻そのものは未確認",
    "概要": "InoPedia 伊能忠敬・測量の概要(第1次: 奥州道中・蝦夷東海岸、180日、測量全歩程 3,224.89km) https://www.u-sol.co.jp/inopedia/about/index.html",
    "座標": "国土地理院 住所検索API(今の地名の代表点)",
    "道筋": "宿と宿の間の線は、今の歩ける道で代用: OSRM(FOSSGIS routing.openstreetmap.de、車の経路。区間が短いので街道・海ぞいの道をたどる)。地図データ © OpenStreetMap contributors(ODbL 1.0)",
    "海の検査": "国土地理院 標高タイル(dem_png ズーム12)。データなし=海",
}

if __name__ == "__main__":
    main()
