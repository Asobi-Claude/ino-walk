"""AI が塗った絵地図と本当の海岸線のずれを調べる。

使い方:
  proto/.venv/Scripts/python -X utf8 proto/check_offset.py basemaps/large.json 塗った絵.png [出力.png]
  proto/.venv/Scripts/python -X utf8 proto/check_offset.py --selftest

出すもの:
  - 確認用の画像: 塗った絵の上に、本当の海岸線(赤)を半透明で重ねる。陸と海の取り違えも色で示す
    (陸なのに海の色 = 青の網、海なのに陸の色 = 橙の網)。
  - 数値:
    1) 色の判定: 塗った絵の色から陸・海を見分け、本当の陸地と比べる。
       境目の距離(本当の海岸線から、絵の陸と海の境目まで)の中央値・90%・最大を px と km で出す。
    2) 線の距離: 本当の海岸線から、絵のいちばん近い「色の境目(エッジ)」までの距離。
       川・山の線もエッジとして数えるので、甘めに出る。補助として使う。
"""
import json, os, sys
import numpy as np
from PIL import Image, ImageFilter
from scipy import ndimage

HERE = os.path.dirname(os.path.abspath(__file__))


def load(meta_path, painted_path):
    meta = json.load(open(meta_path, encoding="utf-8"))
    base = os.path.dirname(meta_path)
    land = np.asarray(Image.open(os.path.join(base, meta["landmask"]))) > 127
    img = Image.open(painted_path).convert("RGB")
    W, H = meta["width"], meta["height"]
    warn = None
    if img.size != (W, H):
        if abs(img.size[0] / img.size[1] - W / H) > 0.01:
            warn = f"縦横比が下絵と違います({img.size} と {(W, H)})。引き伸ばして比べたので、数値は当てになりません"
        img = img.resize((W, H), Image.LANCZOS)
    return meta, land, img, warn


def coast_of(mask):
    return mask & ~ndimage.binary_erosion(mask, border_value=1)


def classify(rgb, land, far_px):
    """本当の海岸から far_px 以上はなれた所の色を手本にして、各画素を陸・海に分ける。
    手本の色がほぼ同じ(白黒の下絵など)なら None を返す。"""
    dist_in = ndimage.distance_transform_edt(land)
    dist_out = ndimage.distance_transform_edt(~land)
    sure_land, sure_sea = dist_in > far_px, dist_out > far_px
    if sure_land.sum() < 100 or sure_sea.sum() < 100:
        return None
    px = rgb.reshape(-1, 3).astype(np.float32)
    rng = np.random.default_rng(0)
    # 手本の画素で小さな k-means をし、色のかたまりごとに「陸の手本が多いか」を数える。
    # 墨の線のように陸にも海にもある色は、多いほうに入る(あとで細かいゴミとして消える)。
    idx = np.flatnonzero((sure_land | sure_sea).ravel())
    idx = idx[rng.choice(len(idx), min(len(idx), 30000), replace=False)]
    s, is_land = px[idx], land.ravel()[idx]
    k = 8
    c = s[rng.choice(len(s), k, replace=False)]
    for _ in range(20):
        lab = ((s[:, None] - c[None]) ** 2).sum(-1).argmin(1)
        c = np.array([s[lab == i].mean(0) if (lab == i).any() else c[i] for i in range(k)])
    frac = np.array([is_land[lab == i].mean() if (lab == i).any() else 0.5 for i in range(k)])
    purity = np.mean(np.where(frac[lab] > 0.5, is_land, ~is_land))
    if purity < 0.85:
        return None  # 色で陸と海を見分けられない(白黒の下絵など)
    lab_all = np.concatenate([((px[i:i + 500000, None] - c[None]) ** 2).sum(-1).argmin(1)
                              for i in range(0, len(px), 500000)])
    pred = (frac[lab_all] > 0.5).reshape(land.shape)
    # 線・字・点などの細かいゴミを消す
    return ndimage.binary_opening(ndimage.binary_closing(pred, iterations=2), iterations=2)


def stats(d, mpp):
    if d.size == 0:
        return None
    p = np.percentile(d, [50, 90, 100])
    return {k: {"px": round(float(v), 1), "km": round(float(v) * mpp / 1000, 2)} for k, v in zip(["median", "p90", "max"], p)}


def check(meta_path, painted_path, out_path=None):
    meta, land, img, warn = load(meta_path, painted_path)
    rgb = np.asarray(img)
    mpp = meta["meters_per_pixel_at_center"]
    coast = coast_of(land)
    # 画像のふちは海岸線ではないので外す
    coast[[0, -1], :] = coast[:, [0, -1]] = False
    far = max(15, int(0.02 * max(land.shape)))
    result = {"map": meta["name"], "painted": os.path.basename(painted_path), "meters_per_pixel": mpp, "warning": warn}

    pred = classify(rgb, land, far)
    if pred is None:
        result["color"] = "色で陸と海を見分けられませんでした(白黒の絵など)"
    else:
        pc = coast_of(pred)
        pc[[0, -1], :] = pc[:, [0, -1]] = False
        d = ndimage.distance_transform_edt(~pc)[coast]
        result["color"] = {"coast_to_painted_border": stats(d, mpp),
                           "mismatch_percent": round(float((pred != land).mean() * 100), 2)}

    gray = np.asarray(img.convert("L").filter(ImageFilter.FIND_EDGES)).astype(np.float32)
    edges = gray > 40
    d2 = ndimage.distance_transform_edt(~edges)[coast]
    result["edge"] = {"coast_to_nearest_edge": stats(d2, mpp)}

    # 確認用の画像
    over = rgb.astype(np.float32).copy()
    if pred is not None:
        hatch = ((np.add.outer(np.arange(land.shape[0]), np.arange(land.shape[1])) // 4) % 2 == 0)
        for m, col in [(land & ~pred & hatch, (40, 90, 255)), (~land & pred & hatch, (255, 140, 0))]:
            over[m] = over[m] * 0.4 + np.array(col) * 0.6
    thick = ndimage.binary_dilation(coast, iterations=1)
    over[thick] = over[thick] * 0.35 + np.array([230, 0, 0]) * 0.65
    out_path = out_path or os.path.join(HERE, "out", f"check_{meta['name']}_{os.path.splitext(os.path.basename(painted_path))[0]}.png")
    os.makedirs(os.path.dirname(out_path), exist_ok=True)
    Image.fromarray(over.clip(0, 255).astype(np.uint8)).save(out_path)
    result["overlay"] = out_path
    return result


def selftest():
    """下絵そのものと、下絵から作ったにせの「塗った絵」(正しい / 20px ずらし)で確かめる。"""
    meta_path = os.path.join(HERE, "basemaps", "large.json")
    meta = json.load(open(meta_path, encoding="utf-8"))
    land = np.asarray(Image.open(os.path.join(HERE, "basemaps", meta["landmask"]))) > 127
    lines = np.asarray(Image.open(os.path.join(HERE, "basemaps", meta["image"])).convert("RGB")).astype(np.float32)
    os.makedirs(os.path.join(HERE, "out"), exist_ok=True)

    def fake(mask, name, shift=0):  # 陸=黄土、海=青 に塗り、下絵の線を重ねる(絵全体を東へ shift px ずらせる)
        col = np.where(mask[..., None], [214, 196, 150], [120, 160, 200]).astype(np.float32)
        p = os.path.join(HERE, "out", name)
        Image.fromarray(np.roll(col * lines / 255, shift, axis=1).astype(np.uint8)).save(p)
        return p

    r0 = check(meta_path, os.path.join(HERE, "basemaps", meta["image"]))
    print(json.dumps(r0, ensure_ascii=False))
    assert isinstance(r0["color"], str) and r0["edge"]["coast_to_nearest_edge"]["p90"]["px"] <= 2

    r1 = check(meta_path, fake(land, "selftest_good.png"))
    print(json.dumps(r1, ensure_ascii=False))
    assert r1["color"]["coast_to_painted_border"]["median"]["px"] <= 2, r1

    r2 = check(meta_path, fake(land, "selftest_shift20.png", shift=20))  # 東へ 20px ずらす
    print(json.dumps(r2, ensure_ascii=False))
    # 東西のずれは南北向きの海岸でしか測れないので、90% の値が 20px に近ければよい
    assert 15 <= r2["color"]["coast_to_painted_border"]["p90"]["px"] <= 21, r2
    assert r2["edge"]["coast_to_nearest_edge"]["p90"]["px"] >= 8, r2
    print("selftest ok")


if __name__ == "__main__":
    if sys.argv[1:] == ["--selftest"]:
        selftest()
    elif len(sys.argv) in (3, 4):
        print(json.dumps(check(*sys.argv[1:]), ensure_ascii=False, indent=2))
    else:
        print(__doc__)
