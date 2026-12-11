# 塗った絵地図をアプリ用にする: maps/chapter1/{large,mid}/<id>_painted.png があるものだけ、
# スマホ向けに縮めた WebP(app/maps/<id>.webp)と座標の JSON(app/maps/<id>.json)を作り、図の一覧 app/maps/index.json を書く。
# 塗った絵が増えたら、もう一度実行する:  python -X utf8 app/make_maps.py
# 小図はまだ試作の proto/painted/small(app/maps/small.jpg)を使う。元の *_painted.png は書きかえない。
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
FEATHER = 48    # 境目をなじませる幅(出力の px)
STRIP = 6       # 境目の色を測る帯の幅(px)
SMOOTH = 41     # 境目にそった色の変化をならす幅(px)。絵の中身(海岸など)の違いまで写さないため
MAX_SHIFT = 30  # 境目で動かす色の上限(0〜255)。陸と海がずれて向き合う所で色が大きく変わらないように

merc = lambda lat: math.log(math.tan(math.pi / 4 + math.radians(lat) / 2))


def load(painted, meta):
    im = Image.open(painted).convert('RGB')
    assert abs(im.width / im.height - meta['width'] / meta['height']) < 0.01, f'{painted} の縦横比が下絵と違う'
    s = MAX_PX / max(im.size)
    size = (round(im.width * s), round(im.height * s))
    rgb = np.asarray(im.resize(size, Image.LANCZOS), dtype=np.float32)
    mask = Image.open(painted.parent / f"{meta['name']}_landmask.png").convert('L').resize(size, Image.BILINEAR)
    land = np.asarray(mask.filter(ImageFilter.GaussianBlur(3)), dtype=np.float32) / 255  # 1=陸、0=海。海岸はなめらかに
    return rgb, land


def stats(rgb, land):
    # 陸・海それぞれの色の平均と標準偏差。その分類の画素が少なすぎる(1%未満)ときは None
    out = {}
    for cls, sel in (('land', land > 0.9), ('water', land < 0.1)):
        out[cls] = (rgb[sel].mean(0), rgb[sel].std(0) + 1e-3) if sel.mean() > 0.01 else None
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


def smooth(prof):  # 辺にそった移動平均(端は短い窓)
    k = np.ones(SMOOTH) / SMOOTH
    num = np.stack([np.convolve(prof[:, c], k, 'same') for c in range(3)], 1)
    return num / np.convolve(np.ones(len(prof)), k, 'same')[:, None]


def seams(tiles):
    # tiles: {name: (meta, rgb)}。隣どうしの辺の色を中間に寄せる量を、元の(なじませる前の)絵から計算して足す
    adds = {n: np.zeros_like(rgb) for n, (_, rgb) in tiles.items()}
    ramp = np.linspace(1, 0, FEATHER, dtype=np.float32)  # 境目で1、内側へ0
    for a, (ma, A) in tiles.items():
        for b, (mb, B) in tiles.items():
            ba, bb = ma['bounds'], mb['bounds']
            H, W = A.shape[:2]
            ky = H / (merc(ba['north']) - merc(ba['south']))
            kx = W / (ba['east'] - ba['west'])
            if abs(bb['west'] - ba['east']) < 1e-5:      # b は a の東どなり。b の行 = a の行 + d
                d = round((merc(bb['north']) - merc(ba['north'])) * ky)
                pa, pb, off = A[:, -STRIP:].mean(1), B[:, :STRIP].mean(1), d
                side = 'east'
            elif abs(bb['north'] - ba['south']) < 1e-5:  # b は a の南どなり。b の列 = a の列 + d
                d = round((ba['west'] - bb['west']) * kx)
                pa, pb, off = A[-STRIP:].mean(0), B[:STRIP].mean(0), d
                side = 'south'
            else:
                continue
            n = len(pa)
            idx = np.arange(n) + off
            ok = (idx >= 0) & (idx < len(pb))
            if not ok.any():
                continue
            diff = np.zeros((n, 3), np.float32)
            diff[ok] = (smooth(pb)[idx[ok]] - smooth(pa)[ok]) / 2
            diff = np.clip(diff, -MAX_SHIFT, MAX_SHIFT)
            other = np.zeros((len(pb), 3), np.float32)
            other[idx[ok]] = -diff[ok]
            if side == 'east':
                adds[a][:, -FEATHER:] += diff[:, None] * ramp[::-1][None, :, None]
                adds[b][:, :FEATHER] += other[:, None] * ramp[None, :, None]
            else:
                adds[a][-FEATHER:] += diff[None, :] * ramp[::-1][:, None, None]
                adds[b][:FEATHER] += other[None, :] * ramp[:, None, None]
            print(f'  境目 {a}|{b}: 色の差 平均 {np.abs(diff[ok]).mean() * 2:.1f}')
    return {n: tiles[n][1] + adds[n] for n in tiles}


index = {'small': ['small.json'], 'mid': [], 'large': []}
for level in ('mid', 'large'):
    painted = sorted((ROOT / 'maps' / 'chapter1' / level).glob('*_painted.png'))
    if not painted:
        continue
    metas = {p.name.removesuffix('_painted.png'): json.loads((p.parent / f"{p.name.removesuffix('_painted.png')}.json").read_text(encoding='utf8')) for p in painted}
    raw = {n: load(p, metas[n]) for n, p in zip(metas, painted)}
    ref = stats(*raw[REF[level] if REF[level] in raw else next(iter(raw))])
    tiles = {n: (metas[n], match(rgb, land, ref)) for n, (rgb, land) in raw.items()}
    for n, rgb in seams(tiles).items():
        webp = OUT / f'{n}.webp'
        Image.fromarray(np.clip(rgb + 0.5, 0, 255).astype(np.uint8)).save(webp, quality=80, method=6)
        print('作った', webp.name, webp.stat().st_size // 1024, 'KB')
        keep = {k: metas[n][k] for k in ('name', 'title', 'width', 'height', 'bounds', 'meters_per_pixel_at_center')}
        (OUT / f'{n}.json').write_text(json.dumps({**keep, 'image': webp.name}, ensure_ascii=False, indent=1), encoding='utf8')
        index[level].append(f'{n}.json')

(OUT / 'index.json').write_text(json.dumps(index, ensure_ascii=False, indent=1), encoding='utf8')
print({k: len(v) for k, v in index.items()})
