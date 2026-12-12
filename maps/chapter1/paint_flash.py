"""絵地図の塗り: 下絵に国ごとの淡い色を付け、Gemini API の gemini-3.1-flash-image に塗らせる。

使い方(リポジトリの直下で。google-genai の入った Python を使う):
  python -X utf8 maps/chapter1/paint_flash.py mid-003 [--style 見本.png] [--force] [--prep-only]
  python -X utf8 maps/chapter1/paint_flash.py --selftest

流れ: <id>_guide.png に国の淡い色を付ける → 左上の海の色で余白を足して正方形にする
  → API(1枚目=下絵、2枚目=見本、3つ目=指示。1:1・2K)→ 正方形のまま元の一辺に拡大して余白を切り落とす
  → proto/check_offset.py で検査。合格(岸の線のずれ 9割が 0.3km 以内、陸と海の色の食い違い 2% 以内)まで、1枠 3回まで。
  3回とも不合格なら、いちばんよい絵を残す。API を呼んだ回数は paint_log.json に残す。
API キーは環境変数 GEMINI_API_KEY(コードにもログにも書かない)。
"""
import argparse, datetime, json, mimetypes, os, pathlib, sys
import numpy as np
from PIL import Image, ImageDraw, ImageFilter

HERE = pathlib.Path(__file__).resolve().parent
ROOT = HERE.parent.parent
sys.path.insert(0, str(ROOT / "proto"))
MODEL = "gemini-3.1-flash-image"
USD_PER_CALL = 0.101  # 2K 1枚(aistudio.google.com/docs/pricing)
MAX_TRIES = 3
PASS_EDGE_KM, PASS_MISMATCH, PASS_EDGE_PX = 0.3, 2.0, 2.5
LOG = HERE / "paint_log.json"


def frame_dir(fid):
    sub = "small" if fid == "small" else "mid" if fid.startswith("mid-") else "large"
    c2 = HERE.parent / "chapter2" / sub  # 第2章の枠(id は章をまたいで重ならない)
    return c2 if (c2 / f"{fid}.json").exists() else HERE / sub


def merc(lat):
    return np.log(np.tan(np.pi / 4 + np.radians(lat) / 2))


def tint(guide, meta, landmask):
    """陸の画素に、国ごとの淡い色をかける(墨の線は残る)。国の外は変えない。"""
    cfg = json.loads((HERE / ("provinces_small.json" if meta["name"] == "small" else "provinces.json")).read_text(encoding="utf-8"))
    b, (W, H) = meta["bounds"], guide.size
    X = lambda lon: (lon - b["west"]) / (b["east"] - b["west"]) * W
    Y = lambda lat: (merc(b["north"]) - merc(lat)) / (merc(b["north"]) - merc(b["south"])) * H
    land_c = np.array((244, 234, 206), float)  # 仮塗りの陸の色(#f4eace)
    layer, cover = Image.new("RGB", (W, H), tuple(int(v) for v in land_c)), Image.new("L", (W, H), 0)
    for p in cfg["provinces"]:
        pts = [(X(lo), Y(la)) for lo, la in p["polygon"]]
        c = tuple(int(p["color"][i:i + 2], 16) for i in (1, 3, 5))
        ImageDraw.Draw(layer).polygon(pts, fill=c); ImageDraw.Draw(cover).polygon(pts, fill=255)
    r = cfg["blur_px"]
    layer, cover = layer.filter(ImageFilter.GaussianBlur(r)), cover.filter(ImageFilter.GaussianBlur(r))
    a = np.asarray(cover, float)[..., None] / 255 * cfg["mix"] * (np.asarray(landmask) > 127)[..., None]
    col = np.asarray(layer, float)
    # 国の外(cover=0)でぼかしが生成りに混ざらないよう、色は生成りとの比で掛ける
    factor = 1 + a * (col / land_c - 1)
    return Image.fromarray(np.clip(np.asarray(guide, float) * factor, 0, 255).astype("uint8"))


def pad(im):
    """海の色(#b0cee0。mid-001 は左上が陸なので、画素でなく仮塗りの色を使う)で余白を足して正方形にする。戻り値: (正方形の絵, 切り戻しの情報)"""
    w, h = im.size; s = max(w, h)
    out = Image.new("RGB", (s, s), (176, 206, 224))
    ox, oy = (s - w) // 2, (s - h) // 2
    out.paste(im, (ox, oy))
    return out, {"w": w, "h": h, "s": s, "ox": ox, "oy": oy}


def crop(im, m):
    """正方形のまま元の一辺に拡大し(縦横比は変えない)、余白を切り落とす。"""
    im = im.convert("RGB").resize((m["s"], m["s"]), Image.LANCZOS)
    return im.crop((m["ox"], m["oy"], m["ox"] + m["w"], m["oy"] + m["h"]))


def call_api(sq_path, style_path, prompt):
    from google import genai
    from google.genai import types
    part = lambda p: types.Part.from_bytes(data=pathlib.Path(p).read_bytes(), mime_type=mimetypes.guess_type(str(p))[0] or "image/png")
    cfg = types.GenerateContentConfig(response_modalities=["IMAGE"], image_config=types.ImageConfig(aspect_ratio="1:1", image_size="2K"))
    client = genai.Client()  # 変数に持たないと、送る前に client が閉じられる
    resp = client.models.generate_content(model=MODEL, contents=[part(sq_path), part(style_path), prompt], config=cfg)
    for c in resp.candidates or []:
        for p in (c.content.parts if c.content else []) or []:
            if p.inline_data and p.inline_data.data:
                return p.inline_data.data
    raise RuntimeError("画像が返りませんでした")


def water_mismatch(land, img):
    """check_offset が色で陸と海を分けられない枠(ほぼ海・ほぼ陸)用の簡易判定。
    海岸から 20px より遠い所で、「青い(B が R より15以上大きい)=水」と陸地マスクが食い違う割合(%)。"""
    from scipy import ndimage
    a = np.asarray(img.convert("RGB"), int); blue = a[..., 2] > a[..., 0] + 15
    far = (ndimage.distance_transform_edt(land) > 20) | (ndimage.distance_transform_edt(~land) > 20)
    return round(float((blue == land)[far].mean() * 100), 2)


def far_dist(fid):
    """枠の各画素から、小図の陸地マスクの陸までの距離(枠の画素数)。枠の外の岸の影響を海の濃さに入れるため。shortcut: 小図は 1px 約1.2km なので近い所は粗い。"""
    from scipy import ndimage
    meta = json.loads((frame_dir(fid) / f"{fid}.json").read_text(encoding="utf-8")); b = meta["bounds"]; W, H = meta["width"], meta["height"]
    sm = HERE / "small"; sb = json.loads((sm / "small.json").read_text(encoding="utf-8")); sw, sh = sb["width"], sb["height"]; sbb = sb["bounds"]
    sd = ndimage.distance_transform_edt(~(np.asarray(Image.open(sm / "small_landmask.png").convert("L")) > 127)) * sb["meters_per_pixel_at_center"]
    lon = b["west"] + (np.arange(W) + .5) / W * (b["east"] - b["west"])
    my = merc(b["north"]) - (np.arange(H) + .5) / H * (merc(b["north"]) - merc(b["south"]))
    sx = np.clip(((lon - sbb["west"]) / (sbb["east"] - sbb["west"]) * sw).astype(int), 0, sw - 1)
    sy = np.clip(((merc(sbb["north"]) - my) / (merc(sbb["north"]) - merc(sbb["south"])) * sh).astype(int), 0, sh - 1)
    return sd[np.ix_(sy, sx)] / meta["meters_per_pixel_at_center"]


def synth_paint(fid, ref_id):
    """海だけ(陸が数%未満)の枠: API を呼ばず、陸は国の色つきの下絵、海は参考の枠の海で塗る。paint() と同じ検査・記録。"""
    from check_offset import check
    d = frame_dir(fid); meta_path = d / f"{fid}.json"; meta = json.loads(meta_path.read_text(encoding="utf-8"))
    work = ROOT / "proto" / "out" / "paint"; work.mkdir(parents=True, exist_ok=True)
    base = tint(Image.open(d / f"{fid}_guide.png").convert("RGB"), meta, Image.open(d / f"{fid}_landmask.png")); src = work / f"{fid}_synth_base.png"; base.save(src)
    out = resea(fid, ref_id, str(src)); cand = work / f"{fid}_synth.png"; out.save(cand)
    res = check(str(meta_path), str(cand), str(work / f"{fid}_synth_check.png"))
    res["water_mismatch_percent"] = water_mismatch(np.asarray(Image.open(d / f"{fid}_landmask.png")) > 127, out)
    e, mm, ok = judge(res); print(f"合成: 岸の線 {e}km・食い違い {mm}% → {'合格' if ok else '不合格'}(API 0回)")
    out.save(d / f"{fid}_painted.png"); (d / f"{fid}_check.png").write_bytes((work / f"{fid}_synth_check.png").read_bytes())
    (d / f"{fid}_check.json").write_text(json.dumps(res, ensure_ascii=False, indent=2), encoding="utf-8")
    log = json.loads(LOG.read_text(encoding="utf-8")) if LOG.exists() else {}
    ent = log.setdefault(fid, {"calls": 0, "usd_est": 0, "runs": []})
    ent["runs"].append({"date": datetime.date.today().isoformat(), "model": "none(synthetic sea)", "ref": ref_id, "attempts": [{"n": 0, "edge_p90_km": e, "mismatch_percent": mm, "passed": ok}], "passed": ok, "api_calls": 0})
    LOG.write_text(json.dumps(log, ensure_ascii=False, indent=1), encoding="utf-8")


def resea(fid, ref_id, src=None):
    """ほぼ海の枠で AI が海に陸を描いたときの直し(API は呼ばない)。陸と岸から8px以内は AI の絵、それより沖は
    参考の枠(塗り済み)の「岸からの距離→海の色」の中央値で塗る。shortcut: 海のむらは出ない、ほぼ海の枠だけに使う。"""
    from scipy import ndimage
    rd = lambda i, n: np.asarray(Image.open(frame_dir(i) / f"{i}_{n}.png").convert("RGB" if n == "painted" else "L"))
    ref, rland = rd(ref_id, "painted").astype(float), rd(ref_id, "landmask") > 127
    dist = ndimage.distance_transform_edt(~rland).astype(int); sea = ~rland
    nb = int(min(dist[sea].max(), 1500)) + 1
    prof = np.array([np.median(ref[sea & (np.minimum(dist, nb - 1) == k)], axis=0) if (sea & (np.minimum(dist, nb - 1) == k)).any() else [np.nan] * 3 for k in range(nb)])
    for c in range(3):  # 欠けた距離は前後から埋め、ならす
        v = prof[:, c]; ok = ~np.isnan(v); v = np.interp(np.arange(nb), np.flatnonzero(ok), v[ok]); prof[:, c] = ndimage.uniform_filter1d(v, 9)
    land = rd(fid, "landmask") > 127
    d = ndimage.distance_transform_edt(~land) if land.any() else np.full(land.shape, 1e9)
    if land.mean() < 0.05: d = np.minimum(d, far_dist(fid))  # 陸の少ない枠は、枠の外の岸(小図の陸地マスクで測る)からの距離も使う
    synth = prof[np.minimum(d.astype(int), nb - 1)]
    keep = ndimage.gaussian_filter((d <= 8).astype(float), 3)[..., None]
    ai = np.asarray(Image.open(src or frame_dir(fid) / f"{fid}_painted.png").convert("RGB"), float)
    return Image.fromarray(np.clip(ai * keep + synth * (1 - keep), 0, 255).astype("uint8"))


def judge(res):
    e, m = (res["edge"]["coast_to_nearest_edge"] or {"p90": {"km": 0.0}})["p90"]["km"], res["color"]["mismatch_percent"] if isinstance(res["color"], dict) else res["water_mismatch_percent"]
    pass_edge = max(PASS_EDGE_KM, PASS_EDGE_PX * res["meters_per_pixel"] / 1000)  # 小図は 1px が 1.2km。0.3km(中図で 2.5px)は 1px に満たず、完璧な絵でも通らないので、同じ 2.5px を使う
    if res.get("water_mismatch_percent", 0) > 6: m = max(m, res["water_mismatch_percent"])  # 海に陸を描いた絵を通さない
    return e, m, (res["warning"] is None and e <= pass_edge and m <= PASS_MISMATCH)


def paint(fid, style, force, prep_only, resea_ref=None, land_only=False):
    from check_offset import check
    d = frame_dir(fid); meta_path = d / f"{fid}.json"; final = d / f"{fid}_painted.png"
    if final.exists() and not force and not prep_only:
        sys.exit(f"{final.name} は塗り済みです。塗り直すなら --force(今の絵は上書きされます)")
    meta = json.loads(meta_path.read_text(encoding="utf-8"))
    guide = Image.open(d / f"{fid}_guide.png").convert("RGB")
    sq, m = pad(tint(guide, meta, Image.open(d / f"{fid}_landmask.png")))
    work = ROOT / "proto" / "out" / "paint"; work.mkdir(parents=True, exist_ok=True)
    sq_path = work / f"{fid}_sq.png"; sq.save(sq_path)
    if prep_only:
        print("下絵(国の色つき・正方形):", sq_path); return
    style = pathlib.Path(style or d.parent / "mid" / "mid-004_painted.png")
    prompt = (HERE / "paint_prompt.txt").read_text(encoding="utf-8")
    if fid == "small":  # 見本は縮尺の大きい図。日本全体の小図では山の陰影をひかえめに
        prompt += " The FIRST image shows the whole Japanese archipelago at a very small scale (the sample shows one small area at a large scale): keep mountain shading subtle and broad, do not paint individual hills, trees or buildings. Land outside Japan (the continent) stays plain washi paper without tints."
    if land_only:  # 内陸の枠: 盆地・平地を湖(青)にしてしまう取り違えを防ぐ
        prompt += " This FIRST image shows INLAND terrain only: there is no sea and no lake in it except the few tiny dots that are already light blue. Basins, plains and flat valleys are LAND: paint them with the province tint, never blue, never water."
    log = json.loads(LOG.read_text(encoding="utf-8")) if LOG.exists() else {}
    ent = log.setdefault(fid, {"calls": 0, "usd_est": 0, "runs": []})
    run = {"date": datetime.date.today().isoformat(), "model": MODEL, "style": style.name, "attempts": []}
    ent["runs"].append(run)
    best = None
    if final.exists():  # 塗り直し(--force)では、今の絵も候補に入れ、悪くなるなら置き換えない
        cur = work / f"{fid}_current.png"; cur.write_bytes(final.read_bytes())
        res = check(str(meta_path), str(cur), str(work / f"{fid}_current_check.png")); res["water_mismatch_percent"] = water_mismatch(np.asarray(Image.open(d / f"{fid}_landmask.png")) > 127, Image.open(cur)); e, mm, ok = judge(res)
        print(f"今の絵: 岸の線 {e}km・食い違い {mm}%"); best = (ok, -e - mm, cur, res, work / f"{fid}_current_check.png")
    for n in range(1, MAX_TRIES + 1):
        ent["calls"] += 1; ent["usd_est"] = round(ent["calls"] * USD_PER_CALL, 2)
        raw = work / f"{fid}_try{n}_raw.png"
        try:
            raw.write_bytes(call_api(sq_path, style, prompt))
        except Exception as e:  # キーなどの秘密は出さない
            run["attempts"].append({"n": n, "error": type(e).__name__}); LOG.write_text(json.dumps(log, ensure_ascii=False, indent=1), encoding="utf-8"); print(f"{n}回目: API エラー {type(e).__name__}"); continue
        cand = work / f"{fid}_try{n}.png"; crop(Image.open(raw), m).save(cand)
        if resea_ref: resea(fid, resea_ref, str(cand)).save(cand)  # ほぼ海の枠: 沖は参考の枠の海で塗り直す(AI が海に陸の模様を出すため)
        res = check(str(meta_path), str(cand), str(work / f"{fid}_try{n}_check.png"))
        if True:
            res["water_mismatch_percent"] = water_mismatch(np.asarray(Image.open(d / f"{fid}_landmask.png")) > 127, Image.open(cand))
        e, mm, ok = judge(res)
        run["attempts"].append({"n": n, "edge_p90_km": e, "mismatch_percent": mm, "passed": ok})
        print(f"{n}回目: 岸の線 {e}km・食い違い {mm}% → {'合格' if ok else '不合格'}")
        if best is None or (ok, -e - mm) > (best[0], best[1]):
            best = (ok, -e - mm, cand, res, work / f"{fid}_try{n}_check.png")
        LOG.write_text(json.dumps(log, ensure_ascii=False, indent=1), encoding="utf-8")
        if ok: break
    if best is None: sys.exit("1枚も塗れませんでした")
    ok, _, cand, res, ov = best
    Image.open(cand).save(final); pathlib.Path(d / f"{fid}_check.png").write_bytes(ov.read_bytes())
    (d / f"{fid}_check.json").write_text(json.dumps(res, ensure_ascii=False, indent=2), encoding="utf-8")
    run["passed"], run["kept"] = ok, cand.name
    LOG.write_text(json.dumps(log, ensure_ascii=False, indent=1), encoding="utf-8")
    print(("合格" if ok else "3回とも不合格(いちばんよい絵を残した)"), final)


def selftest():
    im = Image.new("RGB", (40, 20), (1, 2, 3)); im.putpixel((7, 4), (200, 100, 50))
    sq, m = pad(im); assert sq.size == (40, 40) and sq.getpixel((0, 0)) == (176, 206, 224)
    assert crop(sq, m).tobytes() == im.tobytes(), "余白を足して切り戻すと元に戻る"
    d = HERE / "mid"; meta = json.loads((d / "mid-002.json").read_text(encoding="utf-8"))
    g = Image.open(d / "mid-002_guide.png").convert("RGB"); t = tint(g, meta, Image.open(d / "mid-002_landmask.png"))
    b = meta["bounds"]; W, H = g.size
    px = lambda lon, lat: (int((lon - b["west"]) / (b["east"] - b["west"]) * W), int((merc(b["north"]) - merc(lat)) / (merc(b["north"]) - merc(b["south"])) * H))
    land_c = (244, 234, 206)
    for lon, lat, name in ((141.0, 38.9, "陸奥"), (140.3, 38.9, "出羽")):  # 水沢の西・横手あたり
        p = px(lon, lat)
        if g.getpixel(p) == land_c: assert t.getpixel(p) != land_c, name
    tm, td = np.array(t.getpixel(px(141.2, 38.9)), int), np.array(t.getpixel(px(140.2, 38.9)), int)
    assert abs(tm - td).sum() > 20, "陸奥と出羽で色が違う"
    assert t.getpixel((5, 5)) == g.getpixel((5, 5)), "海は変わらない"
    print("selftest ok")


if __name__ == "__main__":
    ap = argparse.ArgumentParser(); ap.add_argument("id", nargs="?"); ap.add_argument("--style"); ap.add_argument("--force", action="store_true")
    ap.add_argument("--prep-only", action="store_true", help="API を呼ばず、国の色つきの下絵だけ作る"); ap.add_argument("--selftest", action="store_true"); ap.add_argument("--land", action="store_true", help="内陸の枠(海・湖がほぼ無い)。湖の取り違えを防ぐ指示を足す"); ap.add_argument("--synth", help="参考の塗り済みの枠id。海だけの枠を API なしで合成する"); ap.add_argument("--resea", help="参考の塗り済みの枠id(例 large-027)。沖の海を合成する")
    a = ap.parse_args()
    selftest() if a.selftest else synth_paint(a.id, a.synth) if a.synth and a.id else paint(a.id, a.style, a.force, a.prep_only, a.resea, a.land) if a.id else ap.print_help()
