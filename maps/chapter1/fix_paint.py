"""塗った絵の、実際に見える2つの問題を直す(API は使わない)。
 1. 陸に描かれた偽の水(陸海マスクが陸なのに青い所。下絵に水がある所は本物の湖なので残す)を、まわりの陸の色で埋める。線や陰影は残す。
 2. 国の色の四角いかたまり: 色味(Lab の a,b)だけを陸の中で大きくぼかして境目をなだらかにする。明るさ(線・陰影)は変えない。"""
import numpy as np
from PIL import Image
from scipy import ndimage


def _nblur(x, w, s):
    """w(0/1)の重みつきガウスぼかし。w が 0 の所の値は混ざらない。"""
    num = ndimage.gaussian_filter(x * w[..., None], (s, s, 0)); den = ndimage.gaussian_filter(w, s)[..., None]
    return num / np.maximum(den, 1e-6)


def fix(img, land, guide=None, sigma=50, tint_sigma=True, disks=()):
    a = np.asarray(img.convert("RGB"), float)
    blue = np.asarray(img.convert("RGB"), int); blue = blue[..., 2] > blue[..., 0] + 15
    lake = np.zeros_like(land)
    if guide is not None:
        g = np.asarray(guide.convert("RGB"), int); lake = ndimage.binary_dilation(g[..., 2] > g[..., 0] + 15, iterations=12)
    fake = land & blue & ~lake
    yy, xx = np.mgrid[:land.shape[0], :land.shape[1]]
    for cx, cy, r in disks:  # AI が盛りすぎた火口のような輪など、形が不自然な所(中心・半径は絵の幅に対する割合)
        fake |= ((xx - cx * land.shape[1]) ** 2 + (yy - cy * land.shape[1]) ** 2 < (r * land.shape[1]) ** 2) & land
    fake = ndimage.binary_dilation(fake, iterations=3) & land & ~lake
    ok = (land & ~fake).astype(float)
    # 1. 偽の水: 色は近くの陸の色、明るさの細かい濃淡は元の絵から
    fill = _nblur(a, ok, 25)
    for _ in range(3):  # 大きな穴は、遠くの陸の色まで広げる
        miss = ndimage.gaussian_filter(ok, 25) < 0.02
        fill[miss] = _nblur(a, ok, 120)[miss]
    f = ndimage.gaussian_filter(fake.astype(float), 3)[..., None]
    if guide is not None:  # 偽の水の所は等高線が消えているので、下絵の線(明るさのへこみ)を掛け戻す
        gl = np.asarray(guide.convert("L"), float); rel = np.clip(gl / np.maximum(ndimage.gaussian_filter(gl, 6), 1), 0.5, 1.1)[..., None]
        fill = fill * rel
    a = a * (1 - f) + fill * f
    if tint_sigma:  # 明るさ(Y)はそのまま、色味(RGB-Y)だけをぼかす
        y = (a @ np.array([.299, .587, .114]))[..., None]; ch = a - y
        w = (land & ~blue).astype(float)
        sm = _nblur(ch, w, sigma)
        a = np.where((land & ~blue)[..., None], y + sm, a)
    return Image.fromarray(np.clip(a, 0, 255).astype("uint8")), float(fake.mean() * 100)


if __name__ == "__main__":  # python maps/chapter1/fix_paint.py large-047 [--sigma 80]  (API 0回。塗り済みの絵を直し、検査をやり直して paint_log.json に記録)
    import argparse, datetime, json, pathlib, sys
    HERE = pathlib.Path(__file__).resolve().parent; sys.path.insert(0, str(HERE)); sys.path.insert(0, str(HERE.parent.parent / "proto"))
    import paint_flash as pf
    from check_offset import check
    ap = argparse.ArgumentParser(); ap.add_argument("id"); ap.add_argument("--sigma", type=float, default=80); ap.add_argument("--disk", action="append", default=[], help="cx,cy,r(幅に対する割合)")
    a = ap.parse_args(); d = pf.frame_dir(a.id); fin = d / f"{a.id}_painted.png"
    work = pf.ROOT / "proto" / "out" / "paint"; raw = work / f"{a.id}_prefix.png"
    if not raw.exists(): raw.write_bytes(fin.read_bytes())  # 直す前の絵は最初の1回だけ残す
    land = np.asarray(Image.open(d / f"{a.id}_landmask.png")) > 127
    out, pct = fix(Image.open(raw), land, Image.open(d / f"{a.id}_guide.png"), sigma=a.sigma, disks=[tuple(float(v) for v in x.split(",")) for x in a.disk])
    cand = work / f"{a.id}_fixed.png"; out.save(cand)
    res = check(str(d / f"{a.id}.json"), str(cand), str(work / f"{a.id}_fixed_check.png")); res["water_mismatch_percent"] = pf.water_mismatch(land, out)
    e, m, ok = pf.judge(res); print(f"{a.id}: 偽の水 {pct:.1f}% を埋めた → 岸の線 {e}km・食い違い {m}% → {'合格' if ok else '不合格'}")
    out.save(fin); (d / f"{a.id}_check.png").write_bytes((work / f"{a.id}_fixed_check.png").read_bytes())
    (d / f"{a.id}_check.json").write_text(json.dumps(res, ensure_ascii=False, indent=2), encoding="utf-8")
    log = json.loads(pf.LOG.read_text(encoding="utf-8")); ent = log.setdefault(a.id, {"calls": 0, "usd_est": 0, "runs": []})
    ent["runs"].append({"date": datetime.date.today().isoformat(), "model": "none(fix_paint)", "sigma": a.sigma, "fake_water_percent": round(pct, 2), "attempts": [{"n": 0, "edge_p90_km": e, "mismatch_percent": m, "passed": ok}], "passed": ok, "api_calls": 0})
    pf.LOG.write_text(json.dumps(log, ensure_ascii=False, indent=1), encoding="utf-8")
