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
PASS_EDGE_KM, PASS_MISMATCH = 0.3, 2.0
LOG = HERE / "paint_log.json"


def frame_dir(fid):
    return HERE / ("mid" if fid.startswith("mid-") else "large")


def merc(lat):
    return np.log(np.tan(np.pi / 4 + np.radians(lat) / 2))


def tint(guide, meta, landmask):
    """陸の画素に、国ごとの淡い色をかける(墨の線は残る)。国の外は変えない。"""
    cfg = json.loads((HERE / "provinces.json").read_text(encoding="utf-8"))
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


def judge(res):
    e, m = res["edge"]["coast_to_nearest_edge"]["p90"]["km"], res["color"]["mismatch_percent"]
    return e, m, (res["warning"] is None and e <= PASS_EDGE_KM and m <= PASS_MISMATCH)


def paint(fid, style, force, prep_only):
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
    log = json.loads(LOG.read_text(encoding="utf-8")) if LOG.exists() else {}
    ent = log.setdefault(fid, {"calls": 0, "usd_est": 0, "runs": []})
    run = {"date": datetime.date.today().isoformat(), "model": MODEL, "style": style.name, "attempts": []}
    ent["runs"].append(run)
    best = None
    for n in range(1, MAX_TRIES + 1):
        ent["calls"] += 1; ent["usd_est"] = round(ent["calls"] * USD_PER_CALL, 2)
        raw = work / f"{fid}_try{n}_raw.png"
        try:
            raw.write_bytes(call_api(sq_path, style, prompt))
        except Exception as e:  # キーなどの秘密は出さない
            run["attempts"].append({"n": n, "error": type(e).__name__}); LOG.write_text(json.dumps(log, ensure_ascii=False, indent=1), encoding="utf-8"); print(f"{n}回目: API エラー {type(e).__name__}"); continue
        cand = work / f"{fid}_try{n}.png"; crop(Image.open(raw), m).save(cand)
        res = check(str(meta_path), str(cand), str(work / f"{fid}_try{n}_check.png"))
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
    ap.add_argument("--prep-only", action="store_true", help="API を呼ばず、国の色つきの下絵だけ作る"); ap.add_argument("--selftest", action="store_true")
    a = ap.parse_args()
    selftest() if a.selftest else paint(a.id, a.style, a.force, a.prep_only) if a.id else ap.print_help()
