from pathlib import Path
import sys
import unittest

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from tools import asm1806

FIXTURES = ROOT / "tests" / "fixtures_asm"


class TestAsm1806Corpus(unittest.TestCase):
    def test_positive_fixtures_corpus(self):
        files = sorted(p for p in FIXTURES.glob("*.mac") if not p.name.startswith("err_"))
        self.assertGreater(len(files), 0, "No positive .mac fixtures found")

        for path in files:
            with self.subTest(fixture=path.name):
                src = path.read_text(encoding="utf-8")
                res = asm1806.assemble_program(src, base_dir=path.parent)
                self.assertGreater(len(res["code"]), 0)
                self.assertEqual(len(res["code"]) % 2, 0)

                hex_txt = asm1806.to_intel_hex(res["code"], base_addr=0o1000)
                self.assertTrue(hex_txt.strip().endswith(":00000001FF"))

                lda = asm1806.to_lda(res["code"], load_addr=0o1000, entry_addr=res["entry"] or 0o1000)
                self.assertEqual(lda[0], 1)

    def test_error_fixtures_currently_raise(self):
        files = sorted(FIXTURES.glob("err_*.mac"))
        self.assertGreater(len(files), 0, "No error .mac fixtures found")

        for path in files:
            with self.subTest(fixture=path.name):
                src = path.read_text(encoding="utf-8")
                with self.assertRaises(Exception):
                    asm1806.assemble_program(src, base_dir=path.parent)


if __name__ == "__main__":
    unittest.main()
