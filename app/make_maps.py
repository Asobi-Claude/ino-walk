# 塗った絵地図をアプリ用にする: maps/chapter1/{large,mid}/<id>_painted.png があるものだけ、
# スマホ向けに縮めた WebP(app/maps/<id>.webp)と座標の JSON(app/maps/<id>.json)を作り、図の一覧 app/maps/index.json を書く。
# 塗った絵が増えたら、もう一度実行する:  python -X utf8 app/make_maps.py
# 小図はまだ試作の proto/painted/small(app/maps/small.jpg)を使う。
import json
from pathlib import Path
from PIL import Image

ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT / 'app' / 'maps'
MAX_PX = 1600  # 長い辺。大図はスマホでは等倍で見るので、これで足りる(1枚 数百KB)

index = {'small': ['small.json'], 'mid': [], 'large': []}
for level in ('mid', 'large'):
    for painted in sorted((ROOT / 'maps' / 'chapter1' / level).glob('*_painted.png')):
        name = painted.name.removesuffix('_painted.png')
        meta = json.loads((painted.parent / f'{name}.json').read_text(encoding='utf8'))
        webp = OUT / f'{name}.webp'
        if not webp.exists() or webp.stat().st_mtime < painted.stat().st_mtime:
            im = Image.open(painted).convert('RGB')
            assert abs(im.width / im.height - meta['width'] / meta['height']) < 0.01, f'{painted} の縦横比が下絵と違う'
            s = MAX_PX / max(im.size)
            im.resize((round(im.width * s), round(im.height * s)), Image.LANCZOS).save(webp, quality=80, method=6)
            print('作った', webp.name, webp.stat().st_size // 1024, 'KB')
        keep = {k: meta[k] for k in ('name', 'title', 'width', 'height', 'bounds', 'meters_per_pixel_at_center')}
        (OUT / f'{name}.json').write_text(json.dumps({**keep, 'image': webp.name}, ensure_ascii=False, indent=1), encoding='utf8')
        index[level].append(f'{name}.json')

(OUT / 'index.json').write_text(json.dumps(index, ensure_ascii=False, indent=1), encoding='utf8')
print({k: len(v) for k, v in index.items()})
