# 名産・エピソード 全218か所の見直し(2026-12)

対象は `data/chapter1/stories/batch01.json` から `batch07.json` まで。見直す前の版は 19cae91 です。

## まとめ

| 種類 | 数 | 中身 |
| --- | --- | --- |
| 名産の差し替え | 22 | 名所・祭り・市場・港・産業が入っていた所に、その土地の食べ物・工芸品・地酒を置いた(144 室蘭・194 仙台は、中身はそのままで見出しだけ名物に直した。203 矢吹は下の出典の修正) |
| 名所・祭りをエピソードへ移す | 16 | 移した先のエピソード欄はどれも空だった。13か所は文と出典をそのまま移し、29 高清水・32 有壁・189 築館は出典を足して書き直した。ほかに 190 高清水に「高清水互市」を新しく書いた |
| エピソードの書き足し(宿泊地) | 47 | エピソードの無かった宿泊地に、測量日記の記録(InoPedia の日ごとのページ)から、泊まった日・前の宿・昼食をとった所・宿の名・出来事を書いた |
| 出典の修正 | 2 | 14 矢吹(往き)、203 矢吹(帰り)。下の「出典を直した所」 |
| 忠敬の時代の区別 | 1 | 4 幸手の塩がま。始まりの文政年間(1818〜1830)は忠敬が通った後なので、そう書き添えた |
| 削除 | 2 | 193 七北田の「広瀬川の水」(七北田とつながりが薄い)、190 高清水の「栗駒山麓ジオパーク」(名所。エピソードには同じ町の高清水互市を置いた) |

`node --test app/test/` は通っています(17件)。

## 確かめ方

- 400本の出典 URL をすべて開きました。Internet Archive 以外の331本は全部 200 で、消えたページはありませんでした(Internet Archive の写しは 429 の制限で一度には開けませんでした。中身は下の「確かめられなかった所」)。
- 開けたページ(PDF は文字を取り出して)の本文に、名産の見出しの言葉が入っているかを機械で照らし、入っていない所は人の目で読みました。
- 126 庶野の出典 URL は末尾が `/テスト/` ですが、中身はえりもの春ウニのページで、本文と合っていたのでそのままにしました。

## 出典を直した所

- **203 矢吹(帰り)**: 「町内に酒造会社の大木代吉本店がある」の出典が Wikipedia の矢吹町でしたが、そのページの「大木代吉」は2代目の町長の名前で、酒蔵のことは書かれていませんでした。蔵元が出している通信(PDF)に差し替え、「自然郷」の酒蔵として書き直しました。
  - https://www.securite.jp/data/blog/pdf/bc038f44ceb332383f25eb144c3518d1.pdf
  - https://ousu.securite.jp/data/blog/pdf/026687c3a525ff971c79a49eba73c3a9.pdf
- **14 矢吹(往き)**: 銘柄「楽器正宗」は出典で確かめられなかったので外し、「自然郷」の出典として同じ2つの PDF を足しました。

## 宿泊地のエピソード(47か所)の書き方

- もとは InoPedia の日ごとのページ `https://www.inopedia.tokyo/database/searchName/entry.php?id=N` です。サイトが移転したため、Internet Archive の写しを使いました(id は 1800-06-10 から数えた日数)。出典にはその写しの URL と、宿泊表 `survey.php?id=3` の写しを入れています。
- 書いたのは、日付・前の宿・中食地(昼食をとった所)・宿の名や種類・泊数・特記事項だけです。日記の本文は写していません。
- 特記事項から書いたもの: 37 花巻(南部家の軍学者 向井宦治の来訪)、83 新冠(雨で逗留)、155 箱館(先触の写しを役人に渡す)、204 白河(行きの宿の主人が佐原で酒造りをしていた人で、もてなしを受けた)。
- 175 一戸は、同じ日の話(雪の日にはぐれた弟子を待つ)が 174 金田一にすでにあるので書いていません。
- 210 宇都宮は、中食地が「依之宮ノ宿」と記されていて地名が確かめられなかったので、中食地を書いていません。
- 155 箱館の最初の夜(9月11日)のページは写しが無かったので、日付は宿泊表から、12日の出来事は12日のページから書きました。

## 名産の差し替え一覧

| # | 地名 | 欄 | 種類 | 前 → 後 | 出典 |
| --- | --- | --- | --- | --- | --- |
| 4 | 幸手 | 名産 | 修正 | 幸手名物 塩がま → 幸手名物 塩がま | http://www.tmo-satte.org/itsuzai/ishida.html |
| 10 | 喜連川 | 名産 | 差し替え | 喜連川温泉 → 喜連川の鮎と温泉パン | https://rurubu.jp/andmore/article/22428<br>https://www.tochinavi.net/spot/home/?id=22329 |
| 14 | 矢吹 | 名産 | 修正 | 矢吹の漬物「いいなづけ」と地酒 → 矢吹の漬物「いいなづけ」と地酒 | https://www.takusan.net/link/furusato/fukushima/07057.html<br>https://www.securite.jp/data/blog/pdf/bc038f44ceb332383f25eb144c3518d1.pdf<br>https://ousu.securite.jp/data/blog/pdf/026687c3a525ff971c79a49eba73c3a9.pdf |
| 29 | 高清水 | 名産 | 差し替え | 桂葉清水（日本名水百選） → 高清水の地酒「桂泉」 | https://visit-kurihara.travel/spots/46 |
| 30 | 築館 | 名産 | 差し替え | つきだて薬師まつりと栗原の地酒 → 栗原の漬物「栗駒漬」としそ巻 | https://visit-kurihara.travel/spots/52 |
| 31 | 金成 | 名産 | 差し替え | あぐりっこ金成の直売品と栗原の地酒 → 金成の朝採り野菜と餅菓子 | https://visit-kurihara.travel/spots/64 |
| 32 | 有壁 | 名産 | 差し替え | 旧有壁宿本陣 → 有壁の地酒(萩野酒造) | https://visit-kurihara.travel/spots/42 |
| 41 | 渋民 | 名産 | 差し替え | 石川啄木のふるさとと記念館 → 盛岡の餅菓子 | https://ja.wikipedia.org/wiki/盛岡市 |
| 116 | 大楽毛 | 名産 | 差し替え | 北洋漁業の基地 釧路港 → 釧路のザンギとスパカツ | https://ja.wikipedia.org/wiki/釧路市 |
| 124 | 広尾 | 名産 | 差し替え | サンタランドの「ひろおサンタカード」 → 広尾の日高昆布 | https://hitosara.com/contents/oishii_nippon/eating/12/<br>https://www.pref.hokkaido.lg.jp/sr/gid/gok032.html |
| 139 | 白老 | 名産 | 差し替え | 白老港の朝市夕市 → 白老の原木しいたけとたまご | https://www.town.shiraoi.hokkaido.jp/docs/greeting.html |
| 142 | 東室蘭 | 名産 | 差し替え | 室蘭漁協の多種多様な漁 → 室蘭の魚クロソイ | https://ja.wikipedia.org/wiki/室蘭市 |
| 143 | 絵鞆 | 名産 | 差し替え | 「鉄のまち」室蘭 → 室蘭のうずら卵 | https://ja.wikipedia.org/wiki/室蘭市 |
| 144 | 本輪西 | 名産 | 差し替え | 「むろらん産直市場」の旬の海産物 → 室蘭漁協の旬の海産物 | https://www.pref.hokkaido.lg.jp/sr/gid/gok025.html |
| 183 | 鬼柳 | 名産 | 差し替え | 北上の鬼剣舞 → 北上コロッケと地酒「喜久盛」 | https://ja.wikipedia.org/wiki/北上市 |
| 184 | 金ケ崎 | 名産 | 差し替え | 城内諏訪小路の町並み → いわて奥州牛 | https://ja.wikipedia.org/wiki/金ケ崎町<br>https://www.tohokukanko.jp/attractions/detail_1009139.html |
| 189 | 築館 | 名産 | 差し替え | 伊豆沼・内沼 → くりこま高原いちご | https://visit-kurihara.travel/spots/142<br>https://visit-kurihara.travel/spots/24 |
| 190 | 高清水 | 名産 | 差し替え | 栗駒山麓ジオパーク → 宮城県北の伝統菓子「しんこもち」 | https://visit-kurihara.travel/spots/54 |
| 192 | 吉岡(大和) | 名産 | 差し替え | 七ツ森 → 七ツ森の菌床しいたけ | https://www.pref.miyagi.jp/soshiki/sdsgsin-n/cyokubaijyo-sn-nanatumorikinsyou.html |
| 193 | 七北田 | 名産 | 差し替え | 広瀬川の水 → 仙台の堤焼 | https://www.pref.miyagi.jp/soshiki/shinsan/05tutumiyaki.html |
| 194 | 仙台 | 名産 | 差し替え | 仙台の芋煮会 → 仙台の芋煮 | https://ja.wikipedia.org/wiki/仙台市 |
| 196 | 船迫 | 名産 | 差し替え | 白石川堤一目千本桜 → 柴田町のゆずと味噌 | https://www.pref.miyagi.jp/documents/23612/19shibata.pdf |
| 202 | 須賀川 | 名産 | 差し替え | 須賀川の松明あかし → 須賀川の日本なし | https://www.pref.fukushima.lg.jp/uploaded/attachment/295296.pdf |
| 203 | 矢吹 | 名産 | 差し替え | 矢吹の酒蔵 → 矢吹の地酒「自然郷」 | https://www.securite.jp/data/blog/pdf/bc038f44ceb332383f25eb144c3518d1.pdf<br>https://ousu.securite.jp/data/blog/pdf/026687c3a525ff971c79a49eba73c3a9.pdf<br>https://ja.wikipedia.org/wiki/矢吹町 |

## エピソードの書き足し・移動一覧

| # | 地名 | 欄 | 種類 | 前 → 後 | 出典 |
| --- | --- | --- | --- | --- | --- |
| 10 | 喜連川 | エピソード | 書き足し | (なし) → 日本三大美肌の湯・喜連川温泉 | https://sakura-navi.net/onsen-shukuhaku/kitsuregawa-springs/ |
| 29 | 高清水 | エピソード | 書き足し | (なし) → 奥州街道の旅人がのどをうるおした桂葉清水 | https://www.kuriharacity.jp/map/230/20180802142100.html<br>https://visit-kurihara.travel/spots/166 |
| 30 | 築館 | エピソード | 書き足し | (なし) → 平泉藤原氏の故事を伝える薬師まつり | https://visit-kurihara.travel/events/30 |
| 32 | 有壁 | エピソード | 書き足し | (なし) → 有壁宿に泊まる | https://web.archive.org/web/20250615053049/https://www.inopedia.tokyo/database/diary/survey.php?id=3<br>https://visit-kurihara.travel/spots/89 |
| 34 | 水沢 | エピソード | 書き足し | (なし) → 水沢宿に泊まる | https://web.archive.org/web/20241004170913/https://www.inopedia.tokyo/database/searchName/entry.php?id=12<br>https://web.archive.org/web/20250615053049/https://www.inopedia.tokyo/database/diary/survey.php?id=3 |
| 37 | 花巻 | エピソード | 書き足し | (なし) → 軍学者の来訪を受けた花巻宿 | https://web.archive.org/web/20241004183434/https://www.inopedia.tokyo/database/searchName/entry.php?id=13<br>https://web.archive.org/web/20250615053049/https://www.inopedia.tokyo/database/diary/survey.php?id=3 |
| 40 | 盛岡 | エピソード | 書き足し | (なし) → 盛岡城下に泊まる | https://web.archive.org/web/20190920120256/https://www.inopedia.tokyo/database/searchName/entry.php?id=14<br>https://web.archive.org/web/20250615053049/https://www.inopedia.tokyo/database/diary/survey.php?id=3 |
| 41 | 渋民 | エピソード | 書き足し | (なし) → 石川啄木のふるさと渋民 | https://www.mfca.jp/takuboku/top/information |
| 42 | 沼宮内 | エピソード | 書き足し | (なし) → 沼宮内宿に泊まる | https://web.archive.org/web/20241004185140/https://www.inopedia.tokyo/database/searchName/entry.php?id=15<br>https://web.archive.org/web/20250615053049/https://www.inopedia.tokyo/database/diary/survey.php?id=3 |
| 45 | 福岡 | エピソード | 書き足し | (なし) → 福岡宿に泊まる | https://web.archive.org/web/20241004175202/https://www.inopedia.tokyo/database/searchName/entry.php?id=16<br>https://web.archive.org/web/20250615053049/https://www.inopedia.tokyo/database/diary/survey.php?id=3 |
| 47 | 五戸 | エピソード | 書き足し | (なし) → 五ノ戸宿に泊まる | https://web.archive.org/web/20241004165831/https://www.inopedia.tokyo/database/searchName/entry.php?id=17<br>https://web.archive.org/web/20250615053049/https://www.inopedia.tokyo/database/diary/survey.php?id=3 |
| 77 | 白老 | エピソード | 書き足し | (なし) → 白老に泊まる | https://web.archive.org/web/20190920072314/https://www.inopedia.tokyo/database/searchName/entry.php?id=60<br>https://web.archive.org/web/20241004171429/https://www.inopedia.tokyo/database/searchName/entry.php?id=61<br>https://web.archive.org/web/20250615053049/https://www.inopedia.tokyo/database/diary/survey.php?id=3 |
| 81 | 門別 | エピソード | 書き足し | (なし) → サルモン別に泊まる | https://web.archive.org/web/20260414041024/https://www.inopedia.tokyo/database/searchName/entry.php?id=64<br>https://web.archive.org/web/20250615053049/https://www.inopedia.tokyo/database/diary/survey.php?id=3 |
| 83 | 新冠 | エピソード | 書き足し | (なし) → 雨で足止めの新冠 | https://web.archive.org/web/20241004180102/https://www.inopedia.tokyo/database/searchName/entry.php?id=65<br>https://web.archive.org/web/20190917225002/https://www.inopedia.tokyo/database/searchName/entry.php?id=66<br>https://web.archive.org/web/20250615053049/https://www.inopedia.tokyo/database/diary/survey.php?id=3 |
| 84 | 三石 | エピソード | 書き足し | (なし) → 三石に泊まる | https://web.archive.org/web/20241008093648/https://www.inopedia.tokyo/database/searchName/entry.php?id=67<br>https://web.archive.org/web/20241004172153/https://www.inopedia.tokyo/database/searchName/entry.php?id=68<br>https://web.archive.org/web/20250615053049/https://www.inopedia.tokyo/database/diary/survey.php?id=3 |
| 86 | 向別 | エピソード | 書き足し | (なし) → ムクチに泊まる | https://web.archive.org/web/20260414033333/https://www.inopedia.tokyo/database/searchName/entry.php?id=69<br>https://web.archive.org/web/20250615053049/https://www.inopedia.tokyo/database/diary/survey.php?id=3 |
| 97 | 大津 | エピソード | 書き足し | (なし) → 大津内に泊まる | https://web.archive.org/web/20241004180552/https://www.inopedia.tokyo/database/searchName/entry.php?id=86<br>https://web.archive.org/web/20190920113950/https://www.inopedia.tokyo/database/searchName/entry.php?id=87<br>https://web.archive.org/web/20250615053049/https://www.inopedia.tokyo/database/diary/survey.php?id=3 |
| 103 | 昆布森 | エピソード | 書き足し | (なし) → 昆布森に泊まる | https://web.archive.org/web/20241004183229/https://www.inopedia.tokyo/database/searchName/entry.php?id=95<br>https://web.archive.org/web/20260414023403/https://www.inopedia.tokyo/database/searchName/entry.php?id=96<br>https://web.archive.org/web/20250615053049/https://www.inopedia.tokyo/database/diary/survey.php?id=3 |
| 114 | 昆布森 | エピソード | 書き足し | (なし) → 昆布森に泊まる | https://web.archive.org/web/20190917223839/https://www.inopedia.tokyo/database/searchName/entry.php?id=113<br>https://web.archive.org/web/20250615053049/https://www.inopedia.tokyo/database/diary/survey.php?id=3 |
| 115 | クスリ | エピソード | 書き足し | (なし) → クスリに泊まる | https://web.archive.org/web/20190917141903/https://www.inopedia.tokyo/database/searchName/entry.php?id=114<br>https://web.archive.org/web/20250615053049/https://www.inopedia.tokyo/database/diary/survey.php?id=3 |
| 116 | 大楽毛 | エピソード | 書き足し | (なし) → 北洋漁業の基地・釧路港 | https://www.pref.hokkaido.lg.jp/sr/gid/gok036.html |
| 117 | 白糠 | エピソード | 書き足し | (なし) → 白糠に泊まる | https://web.archive.org/web/20241008090253/https://www.inopedia.tokyo/database/searchName/entry.php?id=115<br>https://web.archive.org/web/20250615053049/https://www.inopedia.tokyo/database/diary/survey.php?id=3 |
| 120 | 大津 | エピソード | 書き足し | (なし) → 大津内に泊まる | https://web.archive.org/web/20241004174018/https://www.inopedia.tokyo/database/searchName/entry.php?id=118<br>https://web.archive.org/web/20250615053049/https://www.inopedia.tokyo/database/diary/survey.php?id=3 |
| 122 | 当縁 | エピソード | 書き足し | (なし) → トウブイに泊まる | https://web.archive.org/web/20190920080643/https://www.inopedia.tokyo/database/searchName/entry.php?id=119<br>https://web.archive.org/web/20250615053049/https://www.inopedia.tokyo/database/diary/survey.php?id=3 |
| 124 | 広尾 | エピソード | 書き足し | (なし) → 日本でただ一つのサンタランド | https://www.chisou.go.jp/tiiki/tiikisaisei/nintei_furusato/plan/01642.pdf |
| 125 | 猿留 | エピソード | 書き足し | (なし) → 猿留に泊まる | https://web.archive.org/web/20190915202829/https://www.inopedia.tokyo/database/searchName/entry.php?id=121<br>https://web.archive.org/web/20250615053049/https://www.inopedia.tokyo/database/diary/survey.php?id=3 |
| 127 | 幌泉 | エピソード | 書き足し | (なし) → 幌泉に泊まる | https://web.archive.org/web/20250717060456/https://www.inopedia.tokyo/database/searchName/entry.php?id=122<br>https://web.archive.org/web/20250615053049/https://www.inopedia.tokyo/database/diary/survey.php?id=3 |
| 129 | 様似 | エピソード | 書き足し | (なし) → 様似に泊まる | https://web.archive.org/web/20190917231935/https://www.inopedia.tokyo/database/searchName/entry.php?id=123<br>https://web.archive.org/web/20260415063314/https://www.inopedia.tokyo/database/searchName/entry.php?id=124<br>https://web.archive.org/web/20250615053049/https://www.inopedia.tokyo/database/diary/survey.php?id=3 |
| 130 | 向別 | エピソード | 書き足し | (なし) → ムクチに泊まる | https://web.archive.org/web/20190917233041/https://www.inopedia.tokyo/database/searchName/entry.php?id=125<br>https://web.archive.org/web/20250615053049/https://www.inopedia.tokyo/database/diary/survey.php?id=3 |
| 135 | 門別 | エピソード | 書き足し | (なし) → サルモン別に泊まる | https://web.archive.org/web/20190917223701/https://www.inopedia.tokyo/database/searchName/entry.php?id=128<br>https://web.archive.org/web/20250615053049/https://www.inopedia.tokyo/database/diary/survey.php?id=3 |
| 137 | 勇払 | エピソード | 書き足し | (なし) → 勇払に泊まる | https://web.archive.org/web/20241004185526/https://www.inopedia.tokyo/database/searchName/entry.php?id=129<br>https://web.archive.org/web/20250615053049/https://www.inopedia.tokyo/database/diary/survey.php?id=3 |
| 139 | 白老 | エピソード | 書き足し | (なし) → 白老港の朝市夕市 | https://www.pref.hokkaido.lg.jp/sr/gid/gok026.html |
| 142 | 東室蘭 | エピソード | 書き足し | (なし) → 北海道の魚がほとんどとれる室蘭の浜 | https://www.pref.hokkaido.lg.jp/sr/gid/gok025.html |
| 143 | 絵鞆 | エピソード | 書き足し | (なし) → 「鉄のまち」室蘭 | https://ja.wikipedia.org/wiki/室蘭市 |
| 146 | 虻田 | エピソード | 書き足し | (なし) → 虻田に泊まる | https://web.archive.org/web/20190915200705/https://www.inopedia.tokyo/database/searchName/entry.php?id=134<br>https://web.archive.org/web/20250615053049/https://www.inopedia.tokyo/database/diary/survey.php?id=3 |
| 147 | 礼文華 | エピソード | 書き足し | (なし) → 礼文華に泊まる | https://web.archive.org/web/20190916102200/https://www.inopedia.tokyo/database/searchName/entry.php?id=135<br>https://web.archive.org/web/20250615053049/https://www.inopedia.tokyo/database/diary/survey.php?id=3 |
| 149 | 長万部 | エピソード | 書き足し | (なし) → 長万部に泊まる | https://web.archive.org/web/20191019150023/https://www.inopedia.tokyo/database/searchName/entry.php?id=136<br>https://web.archive.org/web/20250615053049/https://www.inopedia.tokyo/database/diary/survey.php?id=3 |
| 150 | 山越内 | エピソード | 書き足し | (なし) → 山越内に泊まる | https://web.archive.org/web/20241008091018/https://www.inopedia.tokyo/database/searchName/entry.php?id=137<br>https://web.archive.org/web/20250615053049/https://www.inopedia.tokyo/database/diary/survey.php?id=3 |
| 152 | 鷲ノ木 | エピソード | 書き足し | (なし) → 鷲ノ木村に泊まる | https://web.archive.org/web/20250717063437/https://www.inopedia.tokyo/database/searchName/entry.php?id=138<br>https://web.archive.org/web/20250615053049/https://www.inopedia.tokyo/database/diary/survey.php?id=3 |
| 155 | 箱館 | エピソード | 書き足し | (なし) → 帰りの箱館に3晩 | https://web.archive.org/web/20260415070044/https://www.inopedia.tokyo/database/searchName/entry.php?id=141<br>https://web.archive.org/web/20241008084911/https://www.inopedia.tokyo/database/searchName/entry.php?id=142<br>https://web.archive.org/web/20250615053049/https://www.inopedia.tokyo/database/diary/survey.php?id=3 |
| 159 | 知内 | エピソード | 書き足し | (なし) → 知内に泊まる | https://web.archive.org/web/20190915205512/https://www.inopedia.tokyo/database/searchName/entry.php?id=144<br>https://web.archive.org/web/20250615053049/https://www.inopedia.tokyo/database/diary/survey.php?id=3 |
| 165 | 平舘 | エピソード | 書き足し | (なし) → 平館村に泊まる | https://web.archive.org/web/20241004170111/https://www.inopedia.tokyo/database/searchName/entry.php?id=149<br>https://web.archive.org/web/20250615053049/https://www.inopedia.tokyo/database/diary/survey.php?id=3 |
| 169 | 小湊 | エピソード | 書き足し | (なし) → 小湊に泊まる | https://web.archive.org/web/20241008101024/https://www.inopedia.tokyo/database/searchName/entry.php?id=152<br>https://web.archive.org/web/20250615053049/https://www.inopedia.tokyo/database/diary/survey.php?id=3 |
| 170 | 野辺地 | エピソード | 書き足し | (なし) → 野辺地に泊まる | https://web.archive.org/web/20260415082214/https://www.inopedia.tokyo/database/searchName/entry.php?id=153<br>https://web.archive.org/web/20250615053049/https://www.inopedia.tokyo/database/diary/survey.php?id=3 |
| 171 | 七戸 | エピソード | 書き足し | (なし) → 七ノ戸宿に泊まる | https://web.archive.org/web/20190920074946/https://www.inopedia.tokyo/database/searchName/entry.php?id=154<br>https://web.archive.org/web/20250615053049/https://www.inopedia.tokyo/database/diary/survey.php?id=3 |
| 172 | 五戸 | エピソード | 書き足し | (なし) → 五ノ戸宿に泊まる | https://web.archive.org/web/20260414033503/https://www.inopedia.tokyo/database/searchName/entry.php?id=155<br>https://web.archive.org/web/20250615053049/https://www.inopedia.tokyo/database/diary/survey.php?id=3 |
| 173 | 三戸 | エピソード | 書き足し | (なし) → 三ノ戸宿に泊まる | https://web.archive.org/web/20241004184249/https://www.inopedia.tokyo/database/searchName/entry.php?id=156<br>https://web.archive.org/web/20250615053049/https://www.inopedia.tokyo/database/diary/survey.php?id=3 |
| 177 | 沼宮内 | エピソード | 書き足し | (なし) → 沼宮内宿に泊まる | https://web.archive.org/web/20190920082637/https://www.inopedia.tokyo/database/searchName/entry.php?id=158<br>https://web.archive.org/web/20250615053049/https://www.inopedia.tokyo/database/diary/survey.php?id=3 |
| 182 | 花巻 | エピソード | 書き足し | (なし) → 花巻宿に泊まる | https://web.archive.org/web/20190916105810/https://www.inopedia.tokyo/database/searchName/entry.php?id=161<br>https://web.archive.org/web/20250615053049/https://www.inopedia.tokyo/database/diary/survey.php?id=3 |
| 183 | 鬼柳 | エピソード | 書き足し | (なし) → 北上の鬼剣舞 | https://ja.wikipedia.org/wiki/鬼剣舞 |
| 184 | 金ケ崎 | エピソード | 書き足し | (なし) → 城内諏訪小路の町並み | https://ja.wikipedia.org/wiki/金ケ崎町 |
| 185 | 水沢 | エピソード | 書き足し | (なし) → 水沢宿に泊まる | https://web.archive.org/web/20191019031405/https://www.inopedia.tokyo/database/searchName/entry.php?id=162<br>https://web.archive.org/web/20250615053049/https://www.inopedia.tokyo/database/diary/survey.php?id=3 |
| 187 | 一関 | エピソード | 書き足し | (なし) → 一関町に泊まる | https://web.archive.org/web/20241004180131/https://www.inopedia.tokyo/database/searchName/entry.php?id=163<br>https://web.archive.org/web/20250615053049/https://www.inopedia.tokyo/database/diary/survey.php?id=3 |
| 189 | 築館 | エピソード | 書き足し | (なし) → 白鳥の来る伊豆沼・内沼 | https://visit-kurihara.travel/spots/16 |
| 190 | 高清水 | エピソード | 書き足し | (なし) → 高清水互市 | https://visit-kurihara.travel/spots/127 |
| 192 | 吉岡(大和) | エピソード | 書き足し | (なし) → 七ツ森 | https://ja.wikipedia.org/wiki/大和町 |
| 196 | 船迫 | エピソード | 書き足し | (なし) → 白石川堤一目千本桜 | https://ja.wikipedia.org/wiki/柴田町 |
| 198 | 越河 | エピソード | 書き足し | (なし) → 越河に泊まる | https://web.archive.org/web/20190917142516/https://www.inopedia.tokyo/database/searchName/entry.php?id=169<br>https://web.archive.org/web/20250615053049/https://www.inopedia.tokyo/database/diary/survey.php?id=3 |
| 200 | 二本松 | エピソード | 書き足し | (なし) → 二本松城下に泊まる | https://web.archive.org/web/20191019021001/https://www.inopedia.tokyo/database/searchName/entry.php?id=171<br>https://web.archive.org/web/20250615053049/https://www.inopedia.tokyo/database/diary/survey.php?id=3 |
| 202 | 須賀川 | エピソード | 書き足し | (なし) → 須賀川の松明あかし | https://ja.wikipedia.org/wiki/松明あかし |
| 204 | 白河 | エピソード | 書き足し | (なし) → 行きの白河で出会った佐原の人 | https://web.archive.org/web/20190920115808/https://www.inopedia.tokyo/database/searchName/entry.php?id=173<br>https://web.archive.org/web/20241004183511/https://www.inopedia.tokyo/database/searchName/entry.php?id=5<br>https://web.archive.org/web/20250615053049/https://www.inopedia.tokyo/database/diary/survey.php?id=3 |
| 208 | 喜連川 | エピソード | 書き足し | (なし) → 喜連川に泊まる | https://web.archive.org/web/20241004190546/https://www.inopedia.tokyo/database/searchName/entry.php?id=175<br>https://web.archive.org/web/20250615053049/https://www.inopedia.tokyo/database/diary/survey.php?id=3 |
| 210 | 宇都宮 | エピソード | 書き足し | (なし) → 宇都宮城下に泊まる | https://web.archive.org/web/20190916104649/https://www.inopedia.tokyo/database/searchName/entry.php?id=176<br>https://web.archive.org/web/20250615053049/https://www.inopedia.tokyo/database/diary/survey.php?id=3 |
| 213 | 間々田 | エピソード | 書き足し | (なし) → 間々田宿に泊まる | https://web.archive.org/web/20190915204128/https://www.inopedia.tokyo/database/searchName/entry.php?id=177<br>https://web.archive.org/web/20250615053049/https://www.inopedia.tokyo/database/diary/survey.php?id=3 |

## 確かめられなかった所・残した所

- **エピソードが無いまま残した宿泊地**: 17 本宮と 23 大河原(往き)、132 三石(帰り)。その日の InoPedia のページの写しが Internet Archive に無く、日記の中身を確かめられませんでした。
- **Internet Archive の写しを出典にしている既存の話**(往き帰りの宿泊地の多く): 今回は 429 の制限で、もとからある分は開いて中身を照らしていません(今回書き足した 47 か所の分は開いて確かめました)。
- **名産が短い所**: 211 石橋(下野市のウコンとホウレン草)、215 杉戸、205 芦野(那須高原ビール)、188 金成などは1〜2文です。出典(Wikipedia の市町村のページ)には品目の名前しかなく、それ以上は書けませんでした。
- **出典が市町村の Wikipedia だけの名産**(帰り道に多い): 内容は合っていましたが、もっと確かな出典(市町村や県の公式ページ)にはまだ替えていません。
- 202 須賀川の「日本なし」は、福島県の農林事務所の催しの報告(PDF)が出典で、須賀川の梨の詳しい話(歴史や量)は確かめられませんでした。
