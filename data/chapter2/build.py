"""第2次測量(伊能忠敬、享和元年 1801-05-14〜1802-01-10)の「だいたいの道」を作る。
作り方は第1次(data/chapter1/build.py)と同じ。章ごとに違う所だけここで差し替えて、第1次の main() を呼ぶ。
入力: stops.txt  出力: route.geojson, candidates.json, stats.json
使い方: proto/.venv/Scripts/python -X utf8 data/chapter2/build.py   (問い合わせ結果は cache/ に保存)
"""
import importlib.util, os
from datetime import date

HERE = os.path.dirname(os.path.abspath(__file__))
spec = importlib.util.spec_from_file_location("build1", os.path.join(HERE, "..", "chapter1", "build.py"))
b = importlib.util.module_from_spec(spec)
spec.loader.exec_module(b)

b.HERE, b.CACHE = HERE, os.path.join(HERE, "cache")
b.ROUTE_NAME = "第2次測量 相模・伊豆〜本州東海岸(房総・常陸・陸前・三陸・下北)〜江戸 だいたいの道"
b.DIARY_SOURCE = "InoPedia 第2次 伊能忠敬測量(測量日記 第4巻)"
b.GEO_NAME = "ino1801_chapter2"

# 享和元年の月の初日(西暦)。表の「宿泊日」と西暦の対応から求めた(4月2日=1801-05-14)
MONTHS = [("4", date(1801, 5, 13)), ("5", date(1801, 6, 11)), ("6", date(1801, 7, 11)), ("7", date(1801, 8, 9)),
          ("8", date(1801, 9, 8)), ("9", date(1801, 10, 8)), ("10", date(1801, 11, 6)), ("11", date(1801, 12, 6)),
          ("12", date(1802, 1, 4)), ("13", date(1802, 2, 3))]


def wareki(d):
    for (m, start), (_, nxt) in zip(MONTHS, MONTHS[1:]):
        if start <= d < nxt:
            return f"享和元年{m}月{(d - start).days + 1}日"
    raise ValueError(d)


assert wareki(date(1801, 5, 14)) == "享和元年4月2日" and wareki(date(1801, 7, 29)) == "享和元年6月19日"
assert wareki(date(1801, 12, 5)) == "享和元年10月30日" and wareki(date(1802, 1, 10)) == "享和元年12月7日"
b.wareki = wareki

def leg_of(n, s, stops):
    """前半 = 最初の出発から深川に帰るまで(2度目の深川黒江町まで)、後半の往路 = 三厩まで、あとは帰路"""
    home = [i for i, t in enumerate(stops) if t["name"] == "深川黒江町"][1]
    if n <= home:
        return "前半(相模・伊豆)"
    return "後半・往路" if n <= next(i for i, t in enumerate(stops) if t["name"] == "三厩") else "後半・帰路"


b.leg_of = leg_of
b.SOURCES = {
    "宿泊表": "伊能忠敬研究会 InoPedia「第2次 伊能忠敬測量」(伊能忠敬測量日記 第4巻 享和元年4月2日〜12月7日の宿泊地・中食地の表) https://www.inopedia.tokyo/database/diary/survey.php?id=4 (2026-12-12 は本サイトで開けず、Internet Archive の 2025-09-16 の写しで確認 https://web.archive.org/web/2025/https://www.inopedia.tokyo/database/diary/survey.php?id=4 )",
    "測量日記": "伊能忠敬『測量日記』(享和元年、著作権切れ)。原本・翻刻そのものは未確認",
    "概要": "InoPedia 伊能忠敬・測量の概要(第2次: 相模伊豆 64日 572.29km + 本州東海岸 166日 2,550.09km = 測量全歩程 3,122.38km) https://www.u-sol.co.jp/inopedia/about/index.html",
    **{k: v for k, v in b.SOURCES.items() if k in ("座標", "道筋", "海の検査")},
}

if __name__ == "__main__":
    b.main()
