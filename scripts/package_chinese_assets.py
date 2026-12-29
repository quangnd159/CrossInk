#!/usr/bin/env python3
"""Package the Chinese release assets: dictionaries and the font/language SD bundle, separately.

  # Dictionary zips (one native CrossInk pack + one StarDict pack per language)
  python3 scripts/package_chinese_assets.py dictionary --variant en \
      --pack .cache/zhpack/out --version 1.6.1.7 --output-dir out/
  python3 scripts/package_chinese_assets.py dictionary --variant vi \
      --pack .cache/vipack/out --version 1.6.1.7 --output-dir out/

  # Fonts and Chinese menus, without any dictionary
  python3 scripts/package_chinese_assets.py sdcard --version 1.6.1.7 \
      --fonts .cache/sdcard/fonts/NotoSansSC --ui-font .cache/uifont/NotoSansSC-UI.ttf \
      --output-dir out/

--pack is a folder written by tools/dict_convert/convert_jmdict.py + scripts/gen_dict_spx.py
(vocab.idx/.dat/.spx/.title and, with --split-names, names.*). The dictionary command writes:

  crossink-dict-zh-<variant>-<version>.zip  dictionaries/zh/... for CrossInk (pinyin-aware word
                                            select, HSK, names split out)
  stardict-zh-<variant>-<version>.zip       crossink-zh-<variant>/ with .ifo/.idx/.dict: a standard
                                            StarDict 2.4.2 dictionary for other readers (Xteink
                                            Licorice's Dictionary app, KOReader, GoldenDict) and for
                                            CrossInk's own StarDict lookup

The StarDict copy merges vocab and names into one dictionary (one lookup path for readers that
only take one), stores each definition as HTML (sametypesequence=h) so line breaks survive
converters that unwrap plain text, and keeps .dict uncompressed: CrossInk's StarDict reader and
the release zip's own deflate do not need dictzip, and some readers cannot seek a plain-gzip .dz.
"""

import argparse
import html
import os
import re
import struct
import sys
import zipfile
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent
LICENSES = REPO / "tools" / "dict_convert" / "licenses"
NOTO_OFL = REPO / "lib" / "EpdFont" / "scalableFonts" / "licenses" / "NotoSansCJKsc-OFL.txt"
LANGUAGE_YAML = REPO / "lib" / "I18n" / "translations" / "chinese-simplified.yaml"
GUIDE_URL = "https://github.com/quangnd159/CrossInk/blob/main/docs/chinese.md"

RECORD = struct.Struct("<32sIHBB")  # lib/Dict/DictIndex.h DictIndexRecord, 40 bytes

VARIANTS = {
    "en": {
        "label": "Chinese-English",
        "bookname": "CC-CEDICT 汉英 (CrossInk)",
        "description": "CC-CEDICT Chinese-English with tone-marked pinyin and HSK 3.0 levels. CC BY-SA 4.0.",
        "licenses": ["zh-en.txt"],
    },
    "vi": {
        "label": "Chinese-Vietnamese",
        "bookname": "Trung-Việt (CrossInk)",
        "description": "Trung-Việt (Hán Thông / CVDICT) with pinyin, Hán-Việt and HSK 3.0 levels. CC BY-SA 4.0.",
        "licenses": ["zh-vi.txt", "hanviet-pinyin-wordlist-MIT.txt"],
    },
}


# ── CrossInk pack reader ─────────────────────────────────────────


def read_pack(idx_path: Path, dat_path: Path):
    """Yield (headword, definition_text) from a CrossInk/Matcha vocab|names .idx + .dat pair."""
    idx = idx_path.read_bytes()
    dat = dat_path.read_bytes()
    if len(idx) % RECORD.size:
        sys.exit(f"{idx_path}: size {len(idx)} is not a multiple of {RECORD.size}")
    for hw, offset, length, _priority, _pos in RECORD.iter_unpack(idx):
        word = hw.split(b"\0", 1)[0].decode("utf-8")
        yield word, dat[offset:offset + length].decode("utf-8", errors="replace")


_TAG_LINE = re.compile(r"^\[([^\]]+)\]$")


def definition_html(text: str) -> str:
    """The pack's line layout (【reading】, [HSK n], → forms, • glosses, examples) as compact HTML."""
    out = []
    for line in text.split("\n"):
        line = line.strip()
        if not line:
            continue
        esc = html.escape(line, quote=False)
        if line.startswith("【"):
            out.append(f"<b>{esc}</b>")
        elif _TAG_LINE.match(line):
            out.append(f"<i>{html.escape(_TAG_LINE.match(line).group(1), quote=False)}</i>")
        else:
            out.append(esc)
    return "<br>".join(out)


def stardict_key(word: bytes):
    # stardict_strcmp: g_ascii_strcasecmp, ties broken by strcmp. bytes.lower() folds ASCII only.
    return (word.lower(), word)


def write_stardict(pack: Path, out_dir: Path, stem: str, bookname: str, description: str) -> int:
    entries = {}  # headword -> [definition html, ...] in pack order, vocab first
    for name in ("vocab", "names"):
        idx, dat = pack / f"{name}.idx", pack / f"{name}.dat"
        if not idx.exists():
            if name == "vocab":
                sys.exit(f"{idx} not found")
            continue
        for word, text in read_pack(idx, dat):
            body = definition_html(text)
            defs = entries.setdefault(word, [])
            if body and body not in defs:
                defs.append(body)

    out_dir.mkdir(parents=True, exist_ok=True)
    stored = {}  # identical merged bodies (a word's traditional and simplified forms) share one copy
    words = sorted((w.encode("utf-8") for w, d in entries.items() if d), key=stardict_key)
    with open(out_dir / f"{stem}.dict", "wb") as dict_f, open(out_dir / f"{stem}.idx", "wb") as idx_f:
        offset = 0
        for word in words:
            body = "<br><br>".join(entries[word.decode("utf-8")]).encode("utf-8")
            hit = stored.get(body)
            if hit is None:
                dict_f.write(body)
                hit = stored[body] = (offset, len(body))
                offset += len(body)
            idx_f.write(word + b"\0" + struct.pack(">II", *hit))
    if offset >= 1 << 32:
        sys.exit("dictionary exceeds the 32-bit StarDict offset limit")

    idx_size = (out_dir / f"{stem}.idx").stat().st_size
    ifo = (
        "StarDict's dict ifo file\n"
        "version=2.4.2\n"
        f"bookname={bookname}\n"
        f"wordcount={len(words)}\n"
        f"idxfilesize={idx_size}\n"
        "sametypesequence=h\n"
        f"description={description}\n"
        f"website={GUIDE_URL}\n"
    )
    (out_dir / f"{stem}.ifo").write_text(ifo, encoding="utf-8", newline="\n")
    return len(words)


# ── Zip helpers ──────────────────────────────────────────────────


def add_file(zf: zipfile.ZipFile, src: Path, arcname: str):
    zf.write(src, arcname, compress_type=zipfile.ZIP_DEFLATED, compresslevel=9)


def add_text(zf: zipfile.ZipFile, arcname: str, text: str):
    zf.writestr(zipfile.ZipInfo(arcname, date_time=(2026, 1, 1, 0, 0, 0)), text,
                compress_type=zipfile.ZIP_DEFLATED, compresslevel=9)


def add_licenses(zf: zipfile.ZipFile, names):
    for name in names:
        add_file(zf, LICENSES / name, f"licenses/{name}")


# ── Commands ─────────────────────────────────────────────────────


def cmd_dictionary(args):
    v = VARIANTS[args.variant]
    pack = Path(args.pack)
    out = Path(args.output_dir)
    out.mkdir(parents=True, exist_ok=True)
    pack_files = sorted(p for p in pack.iterdir()
                        if re.fullmatch(r"(vocab|names)\.(idx|dat|spx|title)", p.name))
    if not any(p.name == "vocab.idx" for p in pack_files):
        sys.exit(f"{pack}: no vocab.idx")

    # 1. Native CrossInk pack.
    native = out / f"crossink-dict-zh-{args.variant}-{args.version}.zip"
    with zipfile.ZipFile(native, "w") as zf:
        for p in pack_files:
            add_file(zf, p, f"dictionaries/zh/{p.name}")
        add_licenses(zf, v["licenses"])
        add_text(zf, "README.txt", f"""CrossInk {args.version}: {v['label']} dictionary for CrossInk

Copy the dictionaries/zh folder from this zip into the dictionaries folder at
the root of the reader's SD card (create dictionaries/ if the card has none).
If the card already has a dictionaries/zh folder, replace its files: the card
holds one Chinese dictionary at a time.

Then open a Chinese book and start word select. The reader splits sentences
into words, shows pinyin and HSK levels, and can save words for Anki.

This pack is for CrossInk only. For other readers (Xteink Licorice, KOReader,
GoldenDict) use stardict-zh-{args.variant}-{args.version}.zip instead.

Guide: {GUIDE_URL}
""")

    # 2. StarDict copy.
    stem = f"crossink-zh-{args.variant}"
    stage = out / f".stardict-{args.variant}"
    count = write_stardict(pack, stage, stem, args.bookname or v["bookname"], v["description"])
    star = out / f"stardict-zh-{args.variant}-{args.version}.zip"
    with zipfile.ZipFile(star, "w") as zf:
        for ext in ("ifo", "idx", "dict"):
            add_file(zf, stage / f"{stem}.{ext}", f"{stem}/{stem}.{ext}")
        add_licenses(zf, v["licenses"])
        add_text(zf, "README.txt", f"""CrossInk {args.version}: {v['label']} dictionary in StarDict format

The {stem} folder is a standard StarDict dictionary (.ifo, .idx, .dict):
{count:,} headwords, simplified and traditional, with pinyin and HSK levels.

Xteink Licorice (stock X4 Pro firmware), Dictionary mini app:
  Open the app's converter page,
  https://omer-faruq-xteink.github.io/touch-licorice-apps/tools/dictionary/
  and give it this zip, or run on a computer
    python stardict2shards.py {stem} out --prefix zh{args.variant}
  Then, in USB mode, copy everything it made into XTApps/dict/files/ on the card.

KOReader: copy the {stem} folder into koreader/data/dict/.

CrossInk / CrossPoint: copy the {stem} folder into dictionaries/ on the card
and pick it in the dictionary settings. On CrossInk the crossink-dict-zh-*.zip
pack is better for Chinese books: it adds word splitting and Save Word.

Guide: {GUIDE_URL}
""")
    for p in stage.iterdir():
        p.unlink()
    stage.rmdir()
    print(f"{native} ({native.stat().st_size / 1e6:.1f} MB)")
    print(f"{star} ({star.stat().st_size / 1e6:.1f} MB, {count:,} headwords)")


def cmd_sdcard(args):
    fonts = Path(args.fonts)
    ui_font = Path(args.ui_font)
    yaml = Path(args.language_yaml)
    for p in (fonts, ui_font, yaml, NOTO_OFL):
        if not p.exists():
            sys.exit(f"{p} not found")
    cpfonts = sorted(fonts.glob("*.cpfont"))
    if not cpfonts:
        sys.exit(f"{fonts}: no .cpfont files")
    out = Path(args.output_dir)
    out.mkdir(parents=True, exist_ok=True)
    zpath = out / f"crossink-chinese-sdcard-{args.version}.zip"
    with zipfile.ZipFile(zpath, "w") as zf:
        for p in cpfonts:
            add_file(zf, p, f"fonts/{fonts.name}/{p.name}")
        add_file(zf, yaml, ".crossink/languages/chinese-simplified.yaml")
        add_file(zf, ui_font, f".crossink/languages/fonts/Noto Sans SC/{ui_font.name}")
        add_file(zf, NOTO_OFL, "licenses/Noto-Sans-CJK-OFL.txt")
        add_text(zf, "README.txt", f"""CrossInk {args.version}: Chinese fonts and menus

The dictionary is a separate download: crossink-dict-zh-en-{args.version}.zip
(Chinese-English) or crossink-dict-zh-vi-{args.version}.zip (Chinese-Vietnamese).

Put the reader's SD card in your computer and open it. Copy each item below
into the matching place on the card. Create any folder the card does not have.

  This zip                                         Copy into, on the card
  fonts/{fonts.name:<42} fonts/
      Chinese reading font
  .crossink/languages/chinese-simplified.yaml      .crossink/languages/
      Chinese menus
  .crossink/languages/fonts/Noto Sans SC           .crossink/languages/fonts/
      UI Font for rare characters (X4 Classic, X4 Pro, Sticky)

Do not drag the whole .crossink or fonts folder onto the card. On a Mac,
Finder then offers to Replace the card's folder, and Replace deletes your
other languages, hyphenation packs and fonts.

Before CrossInk 2.x these files went into .crosspoint/languages. The reader no
longer looks there. Leave the .crosspoint folder itself alone: it holds your
settings and reading progress.

.crossink is hidden because its name starts with a dot. To see it:
  Mac: press Cmd+Shift+. in Finder
  Windows: View > Show > Hidden items in File Explorer

Then on the reader:
  1. Settings > System > Device > Language > 简体中文
  2. Settings > System > Device > UI Fallback Font > Noto Sans SC   (not on X3/X4)
  3. Settings > Reader > Font Options > Font Family > {fonts.name}

After replacing chinese-simplified.yaml, select 简体中文 again to apply it.

Guide: {GUIDE_URL}
""")
    print(f"{zpath} ({zpath.stat().st_size / 1e6:.1f} MB)")


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="command", required=True)

    d = sub.add_parser("dictionary", help="native CrossInk and StarDict zips for one dictionary pack")
    d.add_argument("--variant", choices=sorted(VARIANTS), required=True)
    d.add_argument("--pack", required=True, help="folder with vocab.idx/.dat (and names.*)")
    d.add_argument("--version", required=True)
    d.add_argument("--output-dir", required=True)
    d.add_argument("--bookname", help="StarDict bookname (default depends on --variant)")
    d.set_defaults(func=cmd_dictionary)

    s = sub.add_parser("sdcard", help="Chinese fonts, menus and UI font, without a dictionary")
    s.add_argument("--version", required=True)
    s.add_argument("--fonts", required=True, help="folder of .cpfont files, e.g. .../fonts/NotoSansSC")
    s.add_argument("--ui-font", required=True, help="NotoSansSC-UI.ttf")
    s.add_argument("--language-yaml", default=str(LANGUAGE_YAML))
    s.add_argument("--output-dir", required=True)
    s.set_defaults(func=cmd_sdcard)

    args = ap.parse_args()
    args.func(args)


if __name__ == "__main__":
    main()
