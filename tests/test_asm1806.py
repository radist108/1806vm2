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
        self.assertGreaterEqual(len(files), 9, "Expected accumulated positive .mac fixtures")

        for path in files:
            with self.subTest(fixture=path.name):
                src = path.read_text(encoding="utf-8")
                res = asm1806.assemble_program(src, base_dir=path.parent)
                self.assertGreater(len(res["code"]), 0)
                self.assertEqual(len(res["code"]) % 2, 0)
                self.assertIn("MACRO-11 LISTING", res.get("listing_text", ""))

                hex_txt = asm1806.to_intel_hex(res["code"], base_addr=0o1000)
                self.assertTrue(hex_txt.strip().endswith(":00000001FF"))

                lda = asm1806.to_lda(res["code"], load_addr=0o1000, entry_addr=res["entry"] or 0o1000)
                self.assertEqual(lda[0], 1)

    def test_error_fixtures_report_flags_in_listing(self):
        files = sorted(FIXTURES.glob("err_*.mac"))
        self.assertGreaterEqual(len(files), 7, "Expected accumulated error .mac fixtures")

        expected_flags = {
            "err_01_bad_mnem.mac": "E",
            "err_02_undef_sym.mac": "U",
            "err_03_unmatched_endc.mac": "Z",
            "err_04_branch_range.mac": "A",
            "err_05_div_zero.mac": "E",
            "err_06_unclosed_if.mac": "Z",
            "err_07_bad_operand.mac": "E",
        }

        for path in files:
            with self.subTest(fixture=path.name):
                src = path.read_text(encoding="utf-8")
                try:
                    res = asm1806.assemble_program(src, base_dir=path.parent)
                except Exception as exc:
                    flag, msg = asm1806.classify_asm_error(exc)
                    res = {
                        "listing": [],
                        "symbols": {},
                        "errors": [{"line": 0, "flag": flag, "message": msg}],
                    }
                    res["listing_text"] = asm1806.format_macro11_listing(res)

                flags = {e["flag"] for e in res.get("errors", [])}
                self.assertGreater(len(flags), 0, f"Expected errors for {path.name}")
                self.assertIn("Errors detected:", res.get("listing_text", ""))
                if path.name in expected_flags:
                    self.assertIn(expected_flags[path.name], flags, res.get("listing_text", ""))



    def test_macro_default_and_named_bindings(self):
        src = """
        .MACRO M A=10, B=20
        .WORD \\A
        .WORD \\B
        .ENDM
START:  M
        M ,5
        M <A=1, B=2>
        .END START
"""
        res = asm1806.assemble_program(src)
        self.assertEqual(res.get("errors", []), [])
        listing_lines = [row[-1] for row in res.get("listing", []) if row]
        words = [line for line in listing_lines if line.strip().startswith(".WORD")]
        self.assertEqual(words, [".WORD 10", ".WORD 20", ".WORD 10", ".WORD 5", ".WORD 1", ".WORD 2"])


if __name__ == "__main__":
    unittest.main()
