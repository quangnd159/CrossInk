# Reading Chinese

This fork is set up for learning Mandarin by reading: tap through a Chinese
book a word at a time, see pinyin, meanings and HSK level, and save the words
you want to study into a file you can import into Anki.

## Quick start with the release downloads

Each [release](https://github.com/quangnd159/CrossInk/releases) has the
dictionary and the fonts as separate downloads:

| Download | What it is |
| --- | --- |
| `crossink-dict-zh-en-*.zip` | Chinese–English dictionary for CrossInk |
| `crossink-dict-zh-vi-*.zip` | Chinese–Vietnamese dictionary for CrossInk |
| `crossink-chinese-sdcard-*.zip` | Chinese reading font, Chinese menus and UI Font |
| `stardict-zh-en-*.zip`, `stardict-zh-vi-*.zip` | The same dictionaries in StarDict format, for other firmware and apps |

Pick one dictionary. Unzip it and copy its `dictionaries/zh` folder into
`dictionaries/` on the card, creating that folder if the card does not have it.
That is all lookups need.

For the font and menus, unzip the SD bundle and copy each item into the
matching place on the card:

| In the zip | Copy into, on the card |
| --- | --- |
| `fonts/NotoSansSC` | `fonts/` |
| `.crossink/languages/chinese-simplified.yaml` | `.crossink/languages/` |
| `.crossink/languages/fonts/Noto Sans SC` | `.crossink/languages/fonts/` |

Do not drag the whole `.crossink` or `fonts` folder onto the card. On a Mac,
Finder offers to Replace the card's folder, which deletes your other languages,
hyphenation packs and fonts. `.crossink` is hidden; show it with Cmd+Shift+. in Finder,
or View > Show > Hidden items in Windows File Explorer.

### StarDict format (Xteink Licorice, KOReader)

`stardict-zh-*.zip` holds a standard StarDict dictionary (`.ifo`, `.idx`,
`.dict`) with the same entries: pinyin (and Hán-Việt), HSK level and meanings,
under both simplified and traditional forms, with proper names merged in.

- **Xteink stock firmware (XTOS Licorice) on the X4 Pro**: install the
  [Dictionary mini app](https://github.com/omer-faruq-xteink/touch-licorice-apps),
  give the zip to its
  [converter page](https://omer-faruq-xteink.github.io/touch-licorice-apps/tools/dictionary/)
  (or run its `stardict2shards.py` on the `crossink-zh-*` folder), and copy
  the output into `XTApps/dict/files/` on the card in USB mode. The English
  pack converts to 100 files and the Vietnamese one to 127, within the app's
  512-file limit.
- **KOReader**: copy the `crossink-zh-*` folder into `koreader/data/dict/`.
- **CrossInk**: the StarDict copy works as a regular dictionary in
  `dictionaries/`, but the `crossink-dict-zh-*` pack is better for Chinese
  books: it splits sentences into words and offers Save Word.

## What you need on the SD card

| What | Where on the card |
| --- | --- |
| A Chinese dictionary pack (see below) | `/dictionaries/zh/` (or the hidden `/.dictionaries/zh/`) |
| A font with Chinese characters | `/fonts/<Family name>/` |

**Font.** Any font that covers Chinese works, for example Noto Sans SC.

- X3 and X4: use a `.cpfont` family (see [SD Card Fonts](sd-card-fonts.md)).
- X4 Classic, X4 Pro and Sticky: a `.cpfont` family works, and so does a
  static `.ttf` or `.otf` file (see [Scalable fonts](scalable-fonts.md)).

Then choose the family in **Settings > Reader > Font Options > Font Family**.

## Chinese menus and file names

Chinese file names, folder names and book titles display without any setup. The
firmware has Chinese glyphs built in for the menu fonts: the ~3,650 most common
simplified characters, including every HSK 3.0 character. X3 and X4 use one
glyph size for all menu text, to fit in their flash.

To switch the menus to Chinese:

1. Copy `chinese-simplified.yaml` from `lib/I18n/translations/` (or from the
   release's language ZIP) to `/.crossink/languages/` on the card.
2. On the reader, open **Settings > System > Device > Language** and choose
   **简体中文**. The reader restarts in Chinese.

Versions before CrossInk 2.x read these files from `/.crosspoint/languages/`. If
yours are still there, copy them to `/.crossink/languages/`: the reader no longer
looks in the old folder. Leave the rest of `.crosspoint` alone; it holds your
settings and reading progress.

After a firmware update, replace this YAML with the current release’s file and
select **简体中文** again, even if it is already selected. Firmware updates keep
the previously installed language cache; copying the file or restarting alone
does not apply it. If **Save Word** still appears in English, reapplying the
updated file changes it to **保存生词**. Dictionaries and fonts do not need replacing.

**Rare and traditional characters (X4 Classic, X4 Pro, Sticky).** Characters
outside the built-in set show as ◆ until you add a UI Font. Make one from the
Noto Sans CJK source in this repository:

```sh
python3 lib/EpdFont/scripts/make-cjk-ui-ttf.py
```

Copy the resulting `NotoSansSC-UI.ttf` (about 9 MB) to
`/.crossink/languages/fonts/Noto Sans SC/`, then choose **Noto Sans SC** in
**Settings > System > Device > UI Fallback Font**. The built-in glyphs still draw the
common characters; the UI Font only fills in the rest.

## Looking words up

Open a Chinese book and start word select. Chinese has no spaces between words,
so the reader splits each sentence into dictionary words: the cursor moves one
word (他们, 读书) at a time rather than one character, and Confirm looks up the
whole word. Multi-select still lets you pick any span by hand.

The definition shows the word, its pinyin, its HSK level, the senses and any
traditional/simplified note. Lookups that the Chinese pack cannot answer fall
through to your regular dictionary, if you have one.

## Vocabulary log for Anki

Looking a word up does not save it. To keep a word, press **Save Word** in the
definition popup (on touch readers it sits next to **Switch Dictionary**; on
button readers press Right). The button then shows the word is saved, and one line
is added to `/vocab/mandarin.tsv`:

| Word | Reading | Meaning | Sentence | Book | Level |
| --- | --- | --- | --- | --- | --- |
| 第一 | dì yī | first; most important; primary | **第一**章 去银行 | my_book | HSK 1 |

The sentence is the one on the page around the word, with the word in bold.

To study the words:

1. Download the file from the web interface's file manager (or copy it off the card).
2. In Anki, choose **File > Import** and pick the file. The first lines of the
   file tell Anki it is tab-separated, contains HTML and what the columns are, so
   you only need to map the columns to your note type's fields.
3. Delete or rename the file on the card when you have imported it, so the next
   import only has new words.

## Building the dictionary pack

The pack is built on a computer from free data:

- [CC-CEDICT](https://www.mdbg.net/chinese/dictionary?page=cedict)
  (`cedict_1_0_ts_utf-8_mdbg.txt`, CC BY-SA 4.0): words, pinyin and meanings.
- [jieba](https://github.com/fxsjy/jieba) `dict.txt` (MIT): word frequencies, so
  common senses come first and sentences split the way a reader would split them.
- [hsk30](https://github.com/ivankra/hsk30) `hsk30.csv` (MIT): HSK 3.0 levels.

```sh
python3 tools/dict_convert/convert_jmdict.py --lang zh \
  --input cedict_1_0_ts_utf-8_mdbg.txt --frequency dict.txt --split-names \
  --levels hsk30.csv --level-name HSK --title "CC-CEDICT" \
  --output-dir out/zh
python3 scripts/gen_dict_spx.py out/zh
```

Copy the `out/zh` folder to the card as `/dictionaries/zh/`, or package it as
the release does (see [Packaging a release](#packaging-a-release)). `--split-names`
moves proper nouns into a separate names dictionary so they do not crowd out
ordinary words. The pack is about 18 MB, and every entry is indexed under both
its simplified and traditional form, so it also works for traditional books.

### Chinese–Vietnamese (Trung-Việt)

For Vietnamese speakers there is a pack with Vietnamese meanings and the
Sino-Vietnamese (Hán-Việt) reading of every word, shown after the pinyin:
学习 【xué xí · HỌC TẬP】 học; tìm hiểu. The vocabulary log's Reading column
carries the Hán-Việt too. It is built from:

- [Hán Thông](https://github.com/DucThanhNguyen/han-thong) `data/dict.u8`
  (CC BY-SA 4.0): [CVDICT](https://github.com/teefan/CVDICT) by Phong Phan, about
  123,000 CC-CEDICT entries translated into Vietnamese and then reviewed, with Hán Thông's
  corrections and per-word Hán-Việt. CVDICT's meanings started as machine
  translations, so rare words can read awkwardly.
- [hanviet-pinyin-wordlist](https://github.com/brianhuster/hanviet-pinyin-wordlist)
  `hanviet.csv` (MIT): Hán-Việt for each character and pinyin, filling the words
  Hán Thông leaves without one.
- jieba and hsk30, as above.

```sh
python3 tools/dict_convert/convert_jmdict.py --lang zh \
  --input dict.u8 --hanviet hanviet.csv --frequency dict.txt --split-names \
  --levels hsk30.csv --level-name HSK --title "Trung-Việt" --names-title "Tên riêng" \
  --output-dir out/zh
python3 scripts/gen_dict_spx.py out/zh
```

It goes in the same `/dictionaries/zh/` folder, in place of the English pack.

### Packaging a release

`scripts/package_chinese_assets.py` builds the release downloads. For each
dictionary pack it writes the CrossInk zip and the StarDict zip; the `sdcard`
command writes the font and menu bundle, without a dictionary:

```sh
python3 scripts/package_chinese_assets.py dictionary --variant en \
  --pack out/zh --version 1.6.1.7 --output-dir release/
python3 scripts/package_chinese_assets.py dictionary --variant vi \
  --pack out/zh-vi --version 1.6.1.7 --output-dir release/
python3 scripts/package_chinese_assets.py sdcard --version 1.6.1.7 \
  --fonts path/to/fonts/NotoSansSC --ui-font NotoSansSC-UI.ttf --output-dir release/
```

License notices for the zips live in `tools/dict_convert/licenses/`.

The pack format and converter come from
[Matcha Reader](https://github.com/eszter007/matcha-reader) (MIT), so packs built
for Matcha Reader work here too.

## Memory use

The pack is read from the card as you look words up; only a small index (about
9 KB) stays in memory while word select is open, and it is released when you
close it. This keeps lookup working on the X3 and X4, which have no PSRAM.
