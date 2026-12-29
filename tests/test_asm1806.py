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

    def test_cyrillic_allowlist_encoding_and_determinism(self):
        mnemonics = (
            "\u041f\u0423\u0421\u041a",
            "\u0428\u0410\u0413",
            "\u0427\u041f\u0422",
            "\u0427\u0427\u041f",
            "\u0427\u041a\u0421\u041a",
            "\u0427\u041a\u0421\u041f",
            "\u0417\u0427\u041f",
            "\u0417\u041a\u0421\u041a",
            "\u0417\u041a\u0421\u041f",
        )
        for mnemonic in mnemonics:
            source = f"START: {mnemonic}\n.END START\n"
            first = asm1806.assemble_program(source)
            second = asm1806.assemble_program(source)
            self.assertEqual(first["errors"], [], mnemonic)
            self.assertEqual(len(first["code"]), 2, mnemonic)
            self.assertIn(mnemonic, first["listing_text"], mnemonic)
            self.assertEqual(first["code"], second["code"], mnemonic)
            self.assertEqual(first["listing_text"], second["listing_text"], mnemonic)

    def test_cyrillic_allowlist_and_diag_dedup(self):
        from tools import asm1806

        allowed = (
            "\u041f\u0423\u0421\u041a",
            "\u0428\u0410\u0413",
            "\u0427\u041f\u0422",
            "\u0427\u0427\u041f",
            "\u0427\u041a\u0421\u041a",
            "\u0427\u041a\u0421\u041f",
            "\u0417\u0427\u041f",
            "\u0417\u041a\u0421\u041a",
            "\u0417\u041a\u0421\u041f",
        )
        for mnem in allowed:
            res = asm1806.assemble_program(f"START: {mnem}\n.END START\n")
            bad = [e for e in res.get("errors", []) if "Unsupported mnemonic" in e.get("message", "")]
            self.assertFalse(bad, f"Allowed mnemonic rejected: {mnem} -> {bad}")

        bad_res = asm1806.assemble_program("START: \u041e\u0428\u0418\u0411\u041a\u0410\n.END START\n")
        self.assertTrue(
            any("Unsupported mnemonic" in e.get("message", "") for e in bad_res.get("errors", [])),
            "Expected rejection for non-allowlisted Cyrillic mnemonic",
        )

        macro_src = (
            ".MACRO M_TMP X\n"
            "        MOV X, R0\n"
            ".ENDM\n"
            ".MDELETE M_TMP\n"
            "START:  M_TMP #1\n"
            "        .END START\n"
        )
        errs = asm1806.assemble_program(macro_src).get("errors", [])
        keys = [(e.get("flag"), e.get("line"), e.get("message")) for e in errs]
        self.assertEqual(len(keys), len(set(keys)), f"Duplicate diagnostics: {keys}")
        for e in errs:
            msg = str(e.get("message", ""))
            self.assertNotIn("Unknown symbol in .:", msg)
            self.assertFalse(msg.startswith("'") and msg.endswith("'"), f"Quoted diag: {msg}")

if __name__ == "__main__":
    unittest.main()
