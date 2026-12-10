# 伊能歩記 アプリ本体(PWA)

サーバーなしの静的ファイルだけで動く。依存・ビルドなし。パスはすべて相対なので、GitHub Pages(リポジトリ直下を公開)でもそのまま動く想定。**公開はまだしない。**

## 動かし方

```sh
cd C:\Users\Hiraku\projects\tools\ino-walk
python -m http.server 8000
```

- 本番の流れ: http://localhost:8000/app/ (Google Cloud で承認した生成元が `http://localhost:8000` なので、このポートで)。開くと Google のログインをボタン無しで試し、通ればまだ取り込んでいない日の歩数を取り込む。止められたら「歩数を取り込む」を押す。
- 開発用: http://localhost:8000/app/?dev=1 。ログインせず、「歩数を取り込む」で日付から決まる仮の歩数を入れる。紫の「開発用」の欄で、旅の始まりを10日前にする・記録を消す、ができる。
- テスト: `node --test app/test/`(距離・取り込んでいない日・90日ごとの分け方・倍速の記録・期間のまとめ・書き出し→読み込みの往復)
- スクリーンショット: `app/test/shots.mjs` の先頭の手順(サーバーと headless Chrome)のあと `node app/test/shots.mjs` → `docs/screens/`

## ファイル

| ファイル | 中身 |
| --- | --- |
| `index.html` `style.css` `app.js` | 画面(見本Aの並び: 今日の歩数と今いる所、地図、倍速、今週、章の進み、次の宿場、名産とエピソードのカード、期間の進み、設定と記録) |
| `lib.js` | 計算だけ(距離、道の上の位置、取り込んでいない日、倍速、期間のまとめ、書き出し・読み込み) |
| `health.js` | Google Identity Services(トークンモデル)と dailyRollUp。トークンはメモリだけ |
| `store.js` | IndexedDB(`ino-walk` / `kv` / `state`)。記録は端末の中だけ |
| `sw.js` `manifest.webmanifest` `icon.svg` | PWA(ホーム画面に置ける、オフラインでも前に開いた物は出る) |
| `chapters.json` | 章の一覧と、各章のデータの場所 |
| `maps/` | 小図・中図・大図の絵(**仮置き**: `proto/painted/` を 1400px の JPEG にしたもの)と、座標の式の JSON(`proto/basemaps/` の写し) |
| `sample/stories.json` | 名産・エピソードの**仮のカード** |

## 決まりごと

- **距離** = 歩数 × 歩幅(初期値 70cm)× その日の倍率。歩幅を変えると過去の日も新しい歩幅で計算し直す(歩幅は歩く人の値なので)。
- **倍速**: `settings.speedLog` に「この日からこの倍率」を記録する。変えた日(今日)から効き、前の日は変わらない。同じ日に何度変えても記録は1つ。週の棒と期間のまとめに「倍速を使った日」を出す。
- **取り込んでいない日**: 旅の始まりの日〜今日のうち、「その日が終わって12時間たってから取った値」が無い日。今日・昨日は取るたびに取り直す(時計の同期が遅れて、夜の分があとから足されるため)。続いている日ごとにまとめ、**90日ずつ**に分けて dailyRollUp を呼ぶ。記録の無い日は 0 歩。
- **書き出し・読み込み**: 設定と記録の JSON(`{"app":"ino-walk","version":1,"settings":{…},"days":{"YYYY-MM-DD":{"steps","fetchedAt","src"}}}`)。読み込みは形を確かめてから、確認のうえ今の記録と置きかえる。
- 章の終わりまで歩くと、そこで止まる(次の章のデータができたら続ける作りにする。今は1章だけ)。

## データの形(data/chapter1/ を作る担当へ)

`chapters.json` の1項目が1章。今は仮の道を指しているので、データができたら `route` と `stories` を `../data/chapter1/…` に向けかえるだけでよい。

```jsonc
{
  "id": "chapter1",
  "title": "第1次測量・蝦夷地編",
  "route": "../data/chapter1/route.geojson",
  "stories": "../data/chapter1/stories.json",
  "maps": { "small": "maps/small.json", "mid": "maps/mid.json", "large": "maps/large.json" },
  // 省略できる。図ごとに札を出す地名と、札を点の左右どちらに出すか("" = 上, "west", "east")。
  // 省略すると、小図は札なし、中図・大図は宿泊地と終点すべて
  "labels": { "mid": { "箱館": "east", "松前": "west" } }
}
```

### route.geojson(`proto/route/ino1800_hakodate_matsumae.geojson` と同じ形)

- `LineString` を**1本**: 歩く順に並べた道 `[経度, 緯度]`。章の距離はこの線の長さ(大圏距離の合計)。
- `Point` を地点の数だけ。アプリが使う `properties`:

| 項目 | 必須 | 意味 |
| --- | --- | --- |
| `name` | ○ | 札・画面に出す名前(今の表記でも昔の表記でも、画面に出したい方) |
| `kind` | ○ | `宿泊地` / `通過点` / `終点`。「次の宿場」は `宿泊地` と `終点` だけを数える |
| `old_name` `certainty` `note` `outbound_stay_date` ほか | | アプリは使わない(確かめ用にそのまま持っておいてよい) |

- 地点の「道の上の位置」は、アプリが点にいちばん近い線の上の位置を計算する。点は線の頂点に置くのがいちばん確実。
- 線を通る順(往路と帰路など)は線の並びで決める。同じ所を2回通る道なら、地点も2つ置く。

### stories.json(名産とエピソードのカード)

```json
[
  { "place": "木古内", "kind": "名産", "title": "…", "sub": "一行の説明", "body": "本文", "sources": ["出典1", "出典2"] }
]
```

- `place` は route の地点の `name` と同じ文字にする。`kind` は `名産` か `エピソード`(画面に「木古内の名産」と出る)。
- いちばん最近通った地点のうち、カードのある所のカードを出す。

### 地図の JSON(`maps/*.json`)

`proto/basemaps/*.json` の形のまま(`image`, `width`, `height`, `bounds`、Web メルカトル)。アプリは `image` を JSON と同じフォルダから読む。絵の大きさは JSON の `width`/`height` と縦横比が同じなら、何 px でもよい。

## 歩数が Google Health アプリと数%ずれる件

原因は**確かめきれていない**。調べて分かったこと:

- **日の区切り(タイムゾーン)が原因の見込みは低い**。dailyRollUp には時間帯の項目が無く、日の区切りは「歩数の記録ごとに残っている UTC からのずれ」を使った、その人の時計の上の日(civil time)で決まる、と説明されている。アプリは端末の日付(`YYYY-MM-DD`)をそのまま送っている。
- **データの出どころが疑わしい**。`dataSourceFamily` を省くと `all-sources`(スマホが推定した歩数や手入力も含めて、重なりをまとめた値)になる。`google-wearables` は時計などの機器だけ(スマホの推定と手入力を除く)。どちらが Google Health アプリの数と同じかは、ドキュメントに書かれていない。また、着けていない時間に機器が数えた分は除かれる。
- **その日のうちの値・同期の遅れ**: 今日や昨日の分は、時計の同期の前だと少なく出る。アプリはこれらを確定させず、次に開いたとき取り直す。
- 対応: 設定の「**出どころを比べる(直近14日)**」で、3つの出どころの歩数を並べて見られる(保存はしない)。Google Health アプリの数にいちばん近い列を「歩数の出どころ」に選び、「全部の日を取り込み直す」を押す。オーナーに一度試してもらいたい。
- 根拠: https://developers.google.com/health/reference/rest/v4/users.dataTypes.dataPoints/dailyRollUp 、https://developers.google.com/health/aggregate-data 、https://developers.google.com/health/filters

## 残っていること

- オーナーの実機での確かめ: 自動ログイン、取り込み、出どころの比べ(上の件)、スマホ(Android Chrome)でのボタン無しログインが止められるか。
- data/chapter1/ ができたら `chapters.json` を向けかえる。蝦夷地編の大図・中図の絵ができたら `maps/` を差しかえる(中図の札の重なりは、絵と地点が決まってから `labels` で直す)。
- 公開するとき: GitHub Pages の生成元(`https://<ユーザー名>.github.io`)を Google Cloud に足す。公開リポジトリはオーナーの OK を取ってから。
- 2章目以降へ続ける仕組み(今は1章で止まる)。
