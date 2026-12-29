"""Check scripts/package_chinese_assets.py against the CJK dictionary fixture pack."""
from pathlib import Path
import re
import struct
import subprocess
import sys
import tempfile
import unittest
import zipfile

ROOT = Path(__file__).resolve().parents[1]
SCRIPT = ROOT / "scripts/package_chinese_assets.py"
FIXTURE = ROOT / "test/cjk_dictionary/fixture/zh"


def read_stardict(folder: Path, stem: str):
    ifo = dict(line.split("=", 1) for line in (folder / f"{stem}.ifo").read_text("utf-8").splitlines()[1:])
    idx = (folder / f"{stem}.idx").read_bytes()
    blob = (folder / f"{stem}.dict").read_bytes()
    words, i = [], 0
    while i < len(idx):
        j = idx.index(b"\0", i)
        off, size = struct.unpack_from(">II", idx, j + 1)
        words.append((idx[i:j], blob[off:off + size].decode("utf-8")))
        i = j + 9
    return ifo, idx, words


class PackageChineseAssetsTest(unittest.TestCase):
    def test_dictionary_zips(self):
        with tempfile.TemporaryDirectory() as tmp:
            out = Path(tmp)
            subprocess.run([sys.executable, str(SCRIPT), "dictionary", "--variant", "en", "--pack", str(FIXTURE),
                            "--version", "9.9.9", "--output-dir", str(out)], check=True, capture_output=True)
            self.assertEqual(sorted(p.name for p in out.iterdir()),
                             ["crossink-dict-zh-en-9.9.9.zip", "stardict-zh-en-9.9.9.zip"])

            with zipfile.ZipFile(out / "crossink-dict-zh-en-9.9.9.zip") as zf:
                names = set(zf.namelist())
                for f in FIXTURE.iterdir():
                    self.assertEqual(zf.read(f"dictionaries/zh/{f.name}"), f.read_bytes())
                self.assertIn("licenses/zh-en.txt", names)
                self.assertFalse(any(n.startswith(("fonts/", ".crossink/", ".crosspoint/")) for n in names))

            with zipfile.ZipFile(out / "stardict-zh-en-9.9.9.zip") as zf:
                zf.extractall(out / "star")
            ifo, idx, words = read_stardict(out / "star/crossink-zh-en", "crossink-zh-en")
            self.assertEqual(ifo["sametypesequence"], "h")
            self.assertEqual(int(ifo["wordcount"]), len(words))
            self.assertEqual(int(ifo["idxfilesize"]), len(idx))
            keys = [w for w, _ in words]
            self.assertEqual(keys, sorted(keys, key=lambda w: (w.lower(), w)))
            self.assertEqual(len(keys), len(set(keys)))
            fixture_words = {r[0].split(b"\0", 1)[0] for r in struct.iter_unpack("<32sIHBB", (FIXTURE / "vocab.idx").read_bytes())}
            self.assertEqual(set(keys), fixture_words)
            for _, body in words:
                self.assertTrue(body.startswith("<b>【"), body)
                self.assertNotIn("\n", body)

    def test_sdcard_zip_uses_the_folders_the_firmware_reads(self):
        header = (ROOT / "lib/LanguageCache/LanguageCache.h").read_text("utf-8")
        languages = re.search(r'DIRECTORY\[\] = "/([^"]+)"', header).group(1)
        header = (ROOT / "src/FilenameFontSystem.h").read_text("utf-8")
        ui_fonts = re.search(r'FONT_DIR = "/([^"]+)"', header).group(1)
        with tempfile.TemporaryDirectory() as tmp:
            out = Path(tmp)
            fonts = out / "NotoSansSC"
            fonts.mkdir()
            (fonts / "NotoSansSC_12.cpfont").write_bytes(b"font")
            (out / "UI.ttf").write_bytes(b"ui")
            subprocess.run([sys.executable, str(SCRIPT), "sdcard", "--version", "9.9.9", "--fonts", str(fonts),
                            "--ui-font", str(out / "UI.ttf"), "--output-dir", str(out)], check=True, capture_output=True)
            with zipfile.ZipFile(out / "crossink-chinese-sdcard-9.9.9.zip") as zf:
                self.assertEqual(set(zf.namelist()), {
                    "fonts/NotoSansSC/NotoSansSC_12.cpfont",
                    f"{languages}/chinese-simplified.yaml",
                    f"{ui_fonts}/Noto Sans SC/UI.ttf",
                    "licenses/Noto-Sans-CJK-OFL.txt",
                    "README.txt",
                })
                self.assertNotIn(".crosspoint/languages/chinese", zf.read("README.txt").decode("utf-8"))


if __name__ == "__main__":
    unittest.main()
