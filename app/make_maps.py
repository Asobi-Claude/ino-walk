# 塗った絵地図をアプリ用にする: maps/chapter{1,2}/{large,mid}/<id>_painted.png があるものだけ、
# スマホ向けに縮めた WebP(app/maps/<id>.webp)と座標の JSON(app/maps/<id>.json)を作り、図の一覧 app/maps/index.json を書く。
# 塗った絵が増えたら、もう一度実行する:  python -X utf8 app/make_maps.py
# 小図(日本全体)は maps/chapter1/small/small_painted.png から作る(色あわせ・境目なじませは要らない。1枚だけ)。元の *_painted.png は書きかえない。
#
# アプリは同じ段の図を並べて1枚にするので、枠ごとの塗りの色あいの違いを、画像生成を使わずにここでそろえる:
#  1. 色あわせ: 陸と海(陸地マスクで分ける)それぞれ、色の平均と広がり(標準偏差)を基準の図(REF)にそろえる。
#  2. 境目なじませ: 隣に絵のある図がある辺は、境目の色を両側の中間に寄せ、内側 FEATHER px にかけて元に戻す。
import json
import math
from pathlib import Path
import numpy as np
from PIL import Image, ImageFilter

ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT / 'app' / 'maps'
MAX_PX = 1600   # 長い辺。大図はスマホでは等倍で見るので、これで足りる(1枚 数百KB)
REF = {'large': 'large-015', 'mid': 'mid-004'}  # 色の基準
SOFT_PX = 700   # 下地用のぼかした絵の幅
FEATHER = 48    # 陸の境目をなじませる幅(出力の px)
FEATHER_SEA = 240  # 海の境目をなじませる幅。海は色の差が大きく、広くなだらかに戻さないと段や帯に見える
EDGE = 2      # 縁の色が飛んでいる幅(縮める前の1画素が縮めた後に及ぶ分)
STRIP = 6       # 境目の色を測る帯の幅(px)
SMOOTH = 41     # 境目にそった色の変化をならす幅(px)。絵の中身(海岸など)の違いまで写さないため
SMOOTH_SEA = 81  # 海の境目では、もっと広くならす
MAX_SHIFT = 30  # 境目で動かす色の上限(0〜255)。陸と海がずれて向き合う所で色が大きく変わらないように
MAX_SHIFT_SEA = 40  # 海どうしの境目の上限

merc = lambda lat: math.log(math.tan(math.pi / 4 + math.radians(lat) / 2))


def load(painted, meta):
    im = Image.open(painted).convert('RGB')
    assert abs(im.width / im.height - meta['width'] / meta['height']) < 0.01, f'{painted} の縦横比が下絵と違う'
    s = MAX_PX / max(im.size)
    size = (round(im.width * s), round(im.height * s))
    rgb = np.asarray(im.resize(size, Image.LANCZOS), dtype=np.float32)
    # 塗った絵の最外周の1画素は色が飛んでいる(縁だけ明るい)。隣の図と並べると淡い筋になるので、内側の色で埋める
    rgb[:EDGE], rgb[-EDGE:], rgb[:, :EDGE], rgb[:, -EDGE:] = rgb[EDGE], rgb[-EDGE - 1], rgb[:, EDGE:EDGE + 1], rgb[:, -EDGE - 1:-EDGE]
    mask = Image.open(painted.parent / f"{meta['name']}_landmask.png").convert('L').resize(size, Image.BILINEAR)
    land = np.asarray(mask.filter(ImageFilter.GaussianBlur(3)), dtype=np.float32) / 255  # 1=陸、0=海。海岸はなめらかに
    return rgb, land


def stats(rgb, land):
    # 陸・海それぞれの色の平均と標準偏差。その分類の画素が少なすぎる(1%未満)ときは None
    out = {}
    for cls, sel in (('land', land > 0.9), ('water', land < 0.1)):
        # 数百万画素を float32 で足すと、単色に近い海ほど平均が数階調ずれる。
        pixels = rgb[sel]
        out[cls] = (pixels.mean(0, dtype=np.float64).astype(np.float32),
                    pixels.std(0, dtype=np.float64).astype(np.float32) + 1e-3) if sel.mean() > 0.01 else None
    return out


def match(rgb, land, ref):
    mine = stats(rgb, land)
    res = {}
    for cls in ('land', 'water'):
        if mine[cls] is None or ref[cls] is None:
            res[cls] = rgb
            continue
        (m, s), (rm, rs) = mine[cls], ref[cls]
        res[cls] = (rgb - m) * np.clip(rs / s, 0.8, 1.25) + rm
    a = land[..., None]
    return res['land'] * a + res['water'] * (1 - a)


def smooth(prof, win=SMOOTH):  # 辺にそった移動平均(端は短い窓)
    k = np.ones(win) / win
    num = np.stack([np.convolve(prof[:, c], k, 'same') for c in range(prof.shape[1])], 1)
    return num / np.convolve(np.ones(len(prof)), k, 'same')[:, None]


def seams(tiles):
    # tiles: {name: (meta, rgb, land)}。隣どうしの辺の色を中間に寄せる量を、元の(なじませる前の)絵から計算して足す。
    # 陸と海は別々に差を測る(海の差は大きく、広くなだらかに戻す。陸は細かい絵なので狭く戻す)
    adds = {n: np.zeros_like(t[1]) for n, t in tiles.items()}
    ramps = {c: np.linspace(1, 0, w, dtype=np.float32) for c, w in (('land', FEATHER), ('sea', FEATHER_SEA))}
    for a, (ma, A, LA) in tiles.items():
        for b, (mb, B, LB) in tiles.items():
            ba, bb = ma['bounds'], mb['bounds']
            H, W = A.shape[:2]
            ky = H / (merc(ba['north']) - merc(ba['south']))
            kx = W / (ba['east'] - ba['west'])
            # 辺を縦に直して扱う(南どなりは転置)。a の右の辺と b の左の辺をあわせる
            if abs(bb['west'] - ba['east']) < 1e-5:      # b は a の東どなり。b の行 = a の行 + d
                d = round((merc(bb['north']) - merc(ba['north'])) * ky)
                T = lambda x: x
            elif abs(bb['north'] - ba['south']) < 1e-5:  # b は a の南どなり。b の列 = a の列 + d
                d = round((ba['west'] - bb['west']) * kx)
                T = lambda x: x.swapaxes(0, 1)
            else:
                continue
            At, Bt, lat, lbt = T(A), T(B), T(LA), T(LB)
            n, nb = len(At), len(Bt)
            idx = np.arange(n) + d
            ok = (idx >= 0) & (idx < nb)
            if not ok.any():
                continue
            pa, pb = At[:, -STRIP:].mean(1), Bt[:, :STRIP].mean(1)
            wa, wb = lat[:, -STRIP:].mean(1), lbt[:, :STRIP].mean(1)
            diffs, wts = {}, {}
            for c, f in (('land', lambda x: x), ('sea', lambda x: 1 - x)):
                w = np.zeros(n, np.float32)
                w[ok] = np.minimum(f(wa[ok]), f(wb[idx[ok]]))  # 両側ともその種類の所だけ数える
                if w.sum() < 1:   # その種類が境目にほとんど無い
                    continue
                dd = np.zeros((n, 3), np.float32)
                dd[ok] = pb[idx[ok]] - pa[ok]
                dm = (dd * w[:, None]).sum(0) / w.sum()  # この種類の境目全体の平均の差
                # 場所ごとの差: 近くの同じ種類の平均。遠いほど全体の平均へなだらかに寄せる(急に切り替わると四角いムラになる)
                win = SMOOTH_SEA if c == 'sea' else SMOOTH
                num, den = smooth(dd * w[:, None], win), smooth(w[:, None], win)
                kk = 0.4 if c == 'sea' else 0.02  # 海は広く広がるので、近くに海が少ない所では全体の平均へ強く寄せる
                loc = (num + kk * dm) / (den + kk) / 2  # 半分ずつ寄せる
                cap = MAX_SHIFT_SEA if c == 'sea' else MAX_SHIFT
                diffs[c] = np.clip(loc, -cap, cap) * ok[:, None]
            addA, addB = np.zeros_like(At), np.zeros_like(Bt)
            for c, diff in diffs.items():
                r = ramps[c]
                m = len(r)
                dA = diff[:, None, :] * r[::-1][None, :, None]
                other = np.zeros((nb, 3), np.float32)
                other[idx[ok]] = -diff[ok]
                dB = other[:, None, :] * r[None, :, None]
                wA = (lat[:, -m:] if c == 'land' else 1 - lat[:, -m:])[..., None]
                wB = (lbt[:, :m] if c == 'land' else 1 - lbt[:, :m])[..., None]
                addA[:, -m:] += dA * wA
                addB[:, :m] += dB * wB
            adds[a] += T(addA)
            adds[b] += T(addB)
            print(f'  境目 {a}|{b}: ' + ' '.join(f'{c} 差 {np.abs(v[ok]).mean() * 2:.1f}' for c, v in diffs.items()))
    return {n: tiles[n][1] + adds[n] for n in tiles}


def soften(rgb, name, px=SOFT_PX, blur=2):
    # 上の段に絵の無い所に敷く下地用: 縮めてぼかした絵(拡大しても、線がぶれた粗い絵にならず、なだらかな色の地になる)
    im = Image.fromarray(np.clip(rgb + 0.5, 0, 255).astype(np.uint8))
    im = im.resize((px, round(px * im.height / im.width)), Image.LANCZOS).filter(ImageFilter.GaussianBlur(blur))
    out = name.replace('.webp', '.soft.webp')
    im.save(OUT / out, quality=70, method=6)
    return out


index = {'small': [], 'mid': [], 'large': []}
BASE = None  # 大図の基準の色。中図・小図の平均もこれにそろえる(図の段を切り替えても、海と陸の色が変わらないように)
for level in ('large', 'mid'):
    painted = sorted(p for ch in ('chapter1', 'chapter2') for p in (ROOT / 'maps' / ch / level).glob('*_painted.png'))  # 章ごとの絵を全部。無い章は飛ばす
    if not painted:
        continue
    metas = {p.name.removesuffix('_painted.png'): json.loads((p.parent / f"{p.name.removesuffix('_painted.png')}.json").read_text(encoding='utf8')) for p in painted}
    raw = {n: load(p, metas[n]) for n, p in zip(metas, painted)}
    ref = stats(*raw[REF[level] if REF[level] in raw else next(iter(raw))])
    ref = {c: (BASE[c][0], ref[c][1]) if ref[c] and BASE[c] else ref[c] for c in ref} if BASE else ref
    BASE = BASE or ref
    tiles = {n: (metas[n], match(rgb, land, ref), land) for n, (rgb, land) in raw.items()}
    for n, rgb in seams(tiles).items():
        webp = OUT / f'{n}.webp'
        Image.fromarray(np.clip(rgb + 0.5, 0, 255).astype(np.uint8)).save(webp, quality=80, method=6)
        soft = soften(rgb, webp.name) if level == 'mid' else None
        print('作った', webp.name, webp.stat().st_size // 1024, 'KB')
        keep = {k: metas[n][k] for k in ('name', 'title', 'width', 'height', 'bounds', 'meters_per_pixel_at_center')}
        (OUT / f'{n}.json').write_text(json.dumps({**keep, 'image': webp.name, **({'soft': soft} if soft else {})}, ensure_ascii=False, indent=1), encoding='utf8')
        index[level].append(f'{n}.json')

sp = ROOT / 'maps' / 'chapter1' / 'small' / 'small_painted.png'
if sp.exists():
    meta = json.loads((sp.parent / 'small.json').read_text(encoding='utf8'))
    rgb, land = load(sp, meta)
    rgb = match(rgb, land, ref)  # 中図と同じ海・陸の色に(ref は最後に処理した段=中図の基準)
    Image.fromarray(np.clip(rgb + 0.5, 0, 255).astype(np.uint8)).save(OUT / 'small.webp', quality=80, method=6)
    soft = soften(rgb, 'small.webp', 1400, 1.5)  # 小図は広い範囲を敷くので、中図よりやや細かく
    keep = {k: meta[k] for k in ('name', 'title', 'width', 'height', 'bounds', 'meters_per_pixel_at_center')}
    (OUT / 'small.json').write_text(json.dumps({**keep, 'image': 'small.webp', 'soft': soft}, ensure_ascii=False, indent=1), encoding='utf8')
    index['small'].append('small.json')
    print('作った small.webp', (OUT / 'small.webp').stat().st_size // 1024, 'KB')

(OUT / 'index.json').write_text(json.dumps(index, ensure_ascii=False, indent=1), encoding='utf8')
print({k: len(v) for k, v in index.items()})
