"""白黒の下絵(小図・中図・大図)を作る。

出典: 国土地理院 標高タイル(dem_png / 地球地図全球版を含む)と ベクトルタイル(experimental_bvmap の river 層)。
海岸線 = 標高タイルの「データなし(海)」との境目。山 = 等高線。川 = ベクトルタイルの河川中心線。
使い方: proto/.venv/Scripts/python -X utf8 proto/make_basemaps.py
"""
import io, json, math, os, urllib.request
import numpy as np
from PIL import Image, ImageDraw
from scipy import ndimage
import contourpy
import mapbox_vector_tile

HERE = os.path.dirname(os.path.abspath(__file__))
CACHE = os.path.join(HERE, "cache")
OUT = os.path.join(HERE, "basemaps")
GSI = "https://cyberjapandata.gsi.go.jp/xyz"

# 範囲は経度・緯度(度)。dem_z は標高タイルのズーム、river_z は川のベクトルタイルのズーム。
MAPS = {
    "small": dict(title="小図(日本全体)", west=122.5, east=149.0, south=24.0, north=46.0,
                  long_edge=2048, dem_z=7, river_z=6, levels=[500, 1000, 2000], index_every=1000, smooth=1.0,
                  coast_w=2.0, river_w=1.0, contour_w=0.7),
    "mid": dict(title="中図(北海道南部・道南)", west=139.2, east=142.2, south=41.2, north=43.2,
                long_edge=2048, dem_z=10, river_z=9, levels=list(range(200, 2001, 200)), index_every=1000, smooth=1.5,
                coast_w=2.5, river_w=1.3, contour_w=0.7),
    "large": dict(title="大図(函館〜松前)", west=139.95, east=140.85, south=41.33, north=41.88,
                  long_edge=2048, dem_z=12, river_z=11, levels=list(range(100, 1501, 100)), index_every=500, smooth=2.0,
                  coast_w=3.0, river_w=1.6, contour_w=0.7),
}
SS = 2  # 2倍で描いて縮める(線をなめらかにする)


def lon2x(lon, z):  # 0..2^z*256 の世界ピクセル座標(Web メルカトル)
    return (lon + 180) / 360 * 256 * 2 ** z


def lat2y(lat, z):
    s = math.log(math.tan(math.pi / 4 + math.radians(lat) / 2))
    return (1 - s / math.pi) / 2 * 256 * 2 ** z


def fetch(path):
    fn = os.path.join(CACHE, path.replace("/", "_"))
    if not os.path.exists(fn):
        try:
            data = urllib.request.urlopen(f"{GSI}/{path}", timeout=30).read()
        except urllib.error.HTTPError as e:
            if e.code != 404:
                raise
            data = b""  # 404 = その場所にタイルが無い(海など)
        with open(fn, "wb") as f:
            f.write(data)
    with open(fn, "rb") as f:
        return f.read()


def dem_mosaic(m, z):
    """範囲を覆う標高(m)。海・データなしは NaN。戻り値は(配列, 左上の世界ピクセル座標)。"""
    x0, x1 = int(lon2x(m["west"], z) // 256), int(lon2x(m["east"], z) // 256)
    y0, y1 = int(lat2y(m["north"], z) // 256), int(lat2y(m["south"], z) // 256)
    arr = np.full(((y1 - y0 + 1) * 256, (x1 - x0 + 1) * 256), np.nan, dtype=np.float32)
    for ty in range(y0, y1 + 1):
        for tx in range(x0, x1 + 1):
            # z8 以下は地球地図全球版(demgm_png)、それより細かいのは dem_png(日本のみ)
            data = fetch(f"{'demgm_png' if z <= 8 else 'dem_png'}/{z}/{tx}/{ty}.png")
            if not data:
                continue
            rgb = np.asarray(Image.open(io.BytesIO(data)).convert("RGB")).astype(np.int64)
            v = rgb[..., 0] * 65536 + rgb[..., 1] * 256 + rgb[..., 2]
            h = np.where(v < 2 ** 23, v, v - 2 ** 24) * 0.01
            h = np.where(v == 2 ** 23, np.nan, h)
            arr[(ty - y0) * 256:(ty - y0 + 1) * 256, (tx - x0) * 256:(tx - x0 + 1) * 256] = h
    return arr, x0 * 256, y0 * 256


def rivers(m, z):
    """川の線を世界ピクセル座標(ズーム z)のリストで返す。"""
    x0, x1 = int(lon2x(m["west"], z) // 256), int(lon2x(m["east"], z) // 256)
    y0, y1 = int(lat2y(m["north"], z) // 256), int(lat2y(m["south"], z) // 256)
    lines = []
    for ty in range(y0, y1 + 1):
        for tx in range(x0, x1 + 1):
            data = fetch(f"experimental_bvmap/{z}/{tx}/{ty}.pbf")
            if not data:
                continue
            layer = mapbox_vector_tile.decode(data, default_options={"y_coord_down": True}).get("river")
            if not layer:
                continue
            ext = layer.get("extent", 4096)
            for f in layer["features"]:
                g = f["geometry"]
                parts = [g["coordinates"]] if g["type"] == "LineString" else g["coordinates"] if g["type"] == "MultiLineString" else []
                for p in parts:
                    lines.append([(tx * 256 + px / ext * 256, ty * 256 + py / ext * 256) for px, py in p])
    return lines


def build(name, m):
    z = m["dem_z"]
    # 出力画像の大きさ(メルカトルの縦横比のまま、長い辺を long_edge に)
    wx0, wx1 = lon2x(m["west"], z), lon2x(m["east"], z)
    wy0, wy1 = lat2y(m["north"], z), lat2y(m["south"], z)
    k = m["long_edge"] / max(wx1 - wx0, wy1 - wy0)
    W, H = round((wx1 - wx0) * k), round((wy1 - wy0) * k)

    dem, ox, oy = dem_mosaic(m, z)
    # 出力の画素へ並べ直す(最近傍)
    ys = ((np.arange(H) + 0.5) / k + wy0 - oy).astype(int)
    xs = ((np.arange(W) + 0.5) / k + wx0 - ox).astype(int)
    dem = dem[np.ix_(ys, xs)]
    land = ~np.isnan(dem)
    # 島の点や湖の小さな穴を消し、なめらかにした陸の割合 0..1
    landf = ndimage.gaussian_filter(land.astype(np.float32), m["smooth"])
    landmask = landf >= 0.5
    elev = ndimage.gaussian_filter(np.nan_to_num(dem, nan=0.0), m["smooth"])

    img = Image.new("L", (W * SS, H * SS), 255)
    d = ImageDraw.Draw(img)

    def draw_lines(lines, width):
        w = max(1, round(width * SS))
        for ln in lines:
            if len(ln) >= 2:
                d.line([(x * SS, y * SS) for x, y in ln], fill=0, width=w, joint="curve")

    def contour(field, level):
        gen = contourpy.contour_generator(z=field, line_type="Separate")
        return [[(x + 0.5, y + 0.5) for x, y in seg] for seg in gen.lines(level)]

    for lv in m["levels"]:
        draw_lines(contour(np.where(landmask, elev, 0), lv), m["contour_w"] * (1.8 if lv % m["index_every"] == 0 else 1))
    rz = m["river_z"]
    kr = k * 2 ** (z - rz)  # 川のタイルの世界ピクセル → 出力ピクセル
    rx0, ry0 = lon2x(m["west"], rz), lat2y(m["north"], rz)
    rl = [[((x - rx0) * kr, (y - ry0) * kr) for x, y in ln] for ln in rivers(m, rz)]
    # 海の上の川(タイルのずれ)は描かない
    rl = [[p for p in ln if 0 <= p[0] < W and 0 <= p[1] < H and landmask[int(p[1]), int(p[0])]] for ln in rl]
    draw_lines(rl, m["river_w"])
    coast = contour(landf, 0.5)
    draw_lines(coast, m["coast_w"])
    # 外枠
    d.rectangle([0, 0, W * SS - 1, H * SS - 1], outline=0, width=2 * SS)

    os.makedirs(OUT, exist_ok=True)
    img.resize((W, H), Image.LANCZOS).save(os.path.join(OUT, f"{name}.png"), optimize=True)
    Image.fromarray(np.where(landmask, 255, 0).astype(np.uint8)).save(os.path.join(OUT, f"{name}_landmask.png"), optimize=True)

    lat_c = (m["north"] + m["south"]) / 2
    mpp = 2 * math.pi * 6378137 / (256 * 2 ** z) / k * math.cos(math.radians(lat_c))
    meta = {
        "name": name, "title": m["title"], "image": f"{name}.png", "landmask": f"{name}_landmask.png",
        "width": W, "height": H,
        "projection": "EPSG:3857 Web Mercator(緯線・経線はまっすぐ。経度は横に比例、緯度はメルカトル)",
        "bounds": {"west": m["west"], "east": m["east"], "south": m["south"], "north": m["north"]},
        "to_pixel": "x = (lon - west) / (east - west) * width;  y = (merc(north) - merc(lat)) / (merc(north) - merc(south)) * height;  merc(lat) = ln(tan(pi/4 + lat_rad/2))",
        "to_lonlat": "lon = west + x / width * (east - west);  lat = degrees(2*atan(exp(m)) - pi/2),  m = merc(north) - y / height * (merc(north) - merc(south))",
        "meters_per_pixel_at_center": round(mpp, 1),
        "lines": {"coast_px": m["coast_w"], "river_px": m["river_w"], "contour_px": m["contour_w"],
                  "contour_levels_m": m["levels"], "index_contour_every_m": m["index_every"]},
        "sources": {"dem": f"国土地理院 標高タイル {'demgm_png' if z <= 8 else 'dem_png'} z{z}",
                    "river": f"国土地理院 ベクトルタイル experimental_bvmap river z{rz}"},
    }
    with open(os.path.join(OUT, f"{name}.json"), "w", encoding="utf-8") as f:
        json.dump(meta, f, ensure_ascii=False, indent=2)
    print(name, W, H, f"{mpp:.0f} m/px", "rivers", len(rl), "coast", len(coast))


def to_pixel(meta, lon, lat):
    b = meta["bounds"]
    merc = lambda a: math.log(math.tan(math.pi / 4 + math.radians(a) / 2))
    return ((lon - b["west"]) / (b["east"] - b["west"]) * meta["width"],
            (merc(b["north"]) - merc(lat)) / (merc(b["north"]) - merc(b["south"])) * meta["height"])


if __name__ == "__main__":
    os.makedirs(CACHE, exist_ok=True)
    for n, m in MAPS.items():
        build(n, m)
    # 自己確認: 函館山(陸)と津軽海峡(海)が大図のマスクで正しく出るか
    meta = json.load(open(os.path.join(OUT, "large.json"), encoding="utf-8"))
    mask = np.asarray(Image.open(os.path.join(OUT, "large_landmask.png")))
    for (lon, lat), want in [((140.704, 41.759), 255), ((140.45, 41.45), 0), ((140.11, 41.44), 255)]:
        x, y = to_pixel(meta, lon, lat)
        assert mask[int(y), int(x)] == want, (lon, lat, mask[int(y), int(x)])
    print("self-check ok")
