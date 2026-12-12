"""第2次測量編の大図・中図の下絵を作る。作り方は maps/chapter1/make_maps.py と同じ(それを読み込んで使う)。

枠は data/chapter2/largemaps.json・midmaps.json のうち、第1次の枠の使い回し(reused_from_chapter1)でないもの。
第1次の枠と重なる所は、第1次の枠(maps/chapter1/)をそのまま使うので、ここでは作らない。
1枚ごとに <id>.png / <id>.json / <id>_landmask.png / <id>_guide.png を maps/chapter2/{large,mid}/ に作る(中身は maps/chapter1/README.md)。
使い方: proto/.venv/Scripts/python -X utf8 maps/chapter2/make_maps.py [枠のid ...]
"""
import importlib.util, json, os, sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.join(HERE, "..", "..")
spec = importlib.util.spec_from_file_location("make_maps1", os.path.join(HERE, "..", "chapter1", "make_maps.py"))
m1 = importlib.util.module_from_spec(spec)
spec.loader.exec_module(m1)

# 自己確認: (枠の種類, 経度, 緯度, 陸=255 / 水=0)。その点を含む、作った枠だけ調べる
CHECKS = [("石廊崎", 138.846, 34.605, 255), ("駿河湾", 138.60, 34.80, 0), ("館山", 139.87, 34.99, 255), ("外房の海", 140.55, 35.00, 0),
          ("犬吠埼", 140.869, 35.707, 255), ("利根川の河口の海", 140.95, 35.70, 0), ("金華山", 141.58, 38.29, 255), ("牡鹿半島の東の海", 141.80, 38.35, 0)]


def selfcheck():
    n = 0
    for kind in ("large", "mid"):
        d = os.path.join(HERE, kind)
        for fn in sorted(os.listdir(d)) if os.path.isdir(d) else []:
            if not fn.endswith(".json") or fn.endswith("_check.json"):
                continue
            meta = json.load(open(os.path.join(d, fn), encoding="utf-8"))
            b = meta["bounds"]
            for label, lon, lat, want in CHECKS:
                if b["west"] <= lon < b["east"] and b["south"] <= lat < b["north"]:
                    got = m1.at(os.path.join(d, fn), lon, lat)
                    assert got == want, (fn, label, got, want)
                    n += 1
    print("self-check ok", n, "点")


if __name__ == "__main__":
    want = set(sys.argv[1:])
    for kind in ("large", "mid"):
        out_dir = os.path.join(HERE, kind)
        os.makedirs(out_dir, exist_ok=True)
        frames = json.load(open(os.path.join(ROOT, "data", "chapter2", f"{kind}maps.json"), encoding="utf-8"))["frames"]
        for fr in frames:
            if not fr.get("reused_from_chapter1") and (not want or fr["id"] in want):
                m1.build(kind, fr, out_dir)
    selfcheck()
