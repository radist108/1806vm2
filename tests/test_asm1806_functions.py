import unittest
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from tools import asm1806


class TestAsm1806Functions(unittest.TestCase):
    def test_parse_number_radixes(self):
        self.assertEqual(asm1806.parse_number("10", 8), 8)
        self.assertEqual(asm1806.parse_number("10", 10), 10)
        self.assertEqual(asm1806.parse_number("10.", 8), 10)
        self.assertEqual(asm1806.parse_number("FF", 16), 255)

    def test_eval_expr_unary_bang_and_guards(self):
        symbols = {"SYM": 0x12, "NARG": 3}
        self.assertEqual(asm1806.eval_expr("!0", symbols, pc=0x100, radix=8), ~0)
        self.assertEqual(asm1806.eval_expr("SYM | 1", symbols, pc=0x100, radix=16), 0x13)
        self.assertEqual(asm1806.eval_expr(". + 4", symbols, pc=0x100, radix=16), 0x104)
        self.assertEqual(asm1806.eval_expr("NARG", symbols, pc=0x100, radix=8), 3)

        with self.assertRaises(ValueError):
            asm1806.eval_expr("1 2", symbols, pc=0x100, radix=8)

        with self.assertRaises(ValueError):
            asm1806.eval_expr("\\?", symbols, pc=0x100, radix=8)

    def test_encode_operand_addressing_modes(self):
        symbols = {"BUF": 0x200}
        mode, ext = asm1806.encode_operand("R1", symbols, pc=0x100, radix=8, pass_num=2)
        self.assertEqual(mode & 0o77, 0o01)
        self.assertEqual(ext, [])

        mode_inc, _ = asm1806.encode_operand("(R2)+", symbols, pc=0x100, radix=8, pass_num=2)
        self.assertEqual(mode_inc & 0o77, 0o22)

        mode_dec, _ = asm1806.encode_operand("-(R2)", symbols, pc=0x100, radix=8, pass_num=2)
        self.assertEqual(mode_dec & 0o77, 0o42)

        with self.assertRaises(ValueError):
            asm1806.encode_operand("- (R0)", symbols, pc=0x100, radix=8, pass_num=2)

        with self.assertRaises(ValueError):
            asm1806.encode_operand("R8", symbols, pc=0x100, radix=8, pass_num=2)

    def test_assemble_program_basic_mov_and_branch(self):
        src = (
            "START:  MOV R0, R1\n"
            "        BR START\n"
            "        .END START\n"
        )
        res = asm1806.assemble_program(src, base_dir=ROOT)
        self.assertFalse(res.get("errors"))
        code = res.get("code") or res.get("bytes") or b""
        self.assertGreaterEqual(len(code), 4)

    def test_assemble_program_data_directives(self):
        src = (
            "        .RADIX 16\n"
            "        .BYTE 01, 02\n"
            "        .EVEN\n"
            "        .WORD 1234, !0\n"
            "        .END\n"
        )
        res = asm1806.assemble_program(src, base_dir=ROOT)
        self.assertFalse(res.get("errors"))

    def test_assemble_program_macro_expansion(self):
        src = (
            "        .MACRO ADD2 A, B\n"
            "        MOV A, B\n"
            "        .ENDM\n"
            "START:  ADD2 R0, R2\n"
            "        .END START\n"
        )
        res = asm1806.assemble_program(src, base_dir=ROOT)
        self.assertFalse(res.get("errors"))

    def test_assemble_program_reports_unknown_symbol(self):
        src = (
            "START:  MOV MISSING_SYM, R0\n"
            "        .END START\n"
        )
        res = asm1806.assemble_program(src, base_dir=ROOT)
        errs = res.get("errors") or []
        self.assertTrue(any(e.get("flag") == "U" and "MISSING_SYM" in str(e.get("message", "")) for e in errs))




    def test_eval_py_expr_isolation_and_guards(self):
        symbols = {}
        self.assertEqual(asm1806.eval_expr("1 + 2 * 3", symbols, pc=0, radix=10), 7)
        with self.assertRaises((KeyError, ValueError, SyntaxError, NameError, TypeError)):
            asm1806.eval_expr("__import__('os')", symbols, pc=0, radix=10)

    def test_eval_expr_macro_counter_and_bang_variants(self):
        symbols = {"BASE": 0x10, "NARG": 2}
        self.assertEqual(asm1806.eval_expr("!1", symbols, pc=0x100, radix=8), ~1)
        self.assertEqual(asm1806.eval_expr("BASE | 0x05", symbols, pc=0x100, radix=16), 0x15)
        with self.assertRaises(ValueError):
            asm1806.eval_expr("\\? + 1", symbols, pc=0x100, radix=8)
        with self.assertRaises(ValueError):
            asm1806.eval_expr("10 20", symbols, pc=0x100, radix=8)

    def test_encode_operand_autodecrement_edge_cases(self):
        symbols = {}
        mode_sp_dec, ext = asm1806.encode_operand("-(SP)", symbols, pc=0x100, radix=8, pass_num=2)
        self.assertEqual(mode_sp_dec & 0o77, 0o46)
        self.assertEqual(ext, [])
        with self.assertRaises(ValueError):
            asm1806.encode_operand("- (R1)", symbols, pc=0x100, radix=8, pass_num=2)

    def test_assemble_program_listing_contract_and_macro_diagnostics(self):
        ok_res = asm1806.assemble_program("START: NOP\n.END START\n", base_dir=ROOT)
        self.assertIsInstance(ok_res, dict)
        self.assertIn("listing_text", ok_res)
        self.assertEqual(ok_res.get("errors") or [], [])

        unclosed_res = asm1806.assemble_program(".MACRO UNCLOSED\nMOV R0, R1\n", base_dir=ROOT)
        self.assertTrue(unclosed_res.get("errors"), unclosed_res)
        self.assertIn(".ENDM", unclosed_res.get("listing_text", "") + str(unclosed_res.get("errors")))

    def test_lzk_diagnostic_regressions(self):
        cases = [
            ("57727cc31bed_LZK-569.asm", ".WORD <1+2\n.END\n", "Unbalanced angle brackets"),
            ("6c2f030510e5_LZK-831.asm", ".MACRO M\nMOV R0 R1\n.ENDM\nM\n.END\n", "Expected two operands"),
            ("0e227017659c_LZK-826.asm", ".MACRO R\nR\n.ENDM\nR\n.END\n", "nesting depth"),
            ("0f5400edf540_LZK-559.asm", ".WORD 1/0\n.END\n", "division by zero"),
        ]
        corpus_dir = Path(__file__).resolve().parents[1] / "corpus" / "lzk_master" / "cases"
        for filename, fallback_src, expected_substr in cases:
            with self.subTest(case=filename):
                path = corpus_dir / filename
                source = path.read_text(encoding="utf-8", errors="replace") if path.exists() else fallback_src
                res = asm1806.assemble_program(source, base_dir=corpus_dir.parent.parent if path.exists() else None)
                errs = res.get("errors") or []
                self.assertTrue(errs, f"Expected diagnostics for {filename}")
                e_errs = [e for e in errs if e.get("flag") == "E"]
                self.assertTrue(e_errs, f"Expected E flag for {filename}, got {errs}")
                keys = [(e.get("flag"), str(e.get("line")), e.get("message")) for e in errs]
                self.assertEqual(len(keys), len(set(keys)), f"Duplicate errors for {filename}: {errs}")
                self.assertTrue(
                    any(expected_substr.lower() in str(e.get("message", "")).lower() for e in e_errs),
                    f"Missing {expected_substr!r} in {e_errs}",
                )
                if filename.endswith("LZK-831.asm"):
                    u_msgs = [e.get("message", "") for e in errs if e.get("flag") == "U"]
                    self.assertFalse(any("R0 R1" in m for m in u_msgs), f"Secondary U leaked: {u_msgs}")


if __name__ == "__main__":
    unittest.main()
