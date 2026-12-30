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





    def test_encode_operand_pc_indirect_and_double_at_diag(self):
        import importlib
        core = importlib.import_module("asm1806_core")

        errs = []
        mode, ext = core.encode_operand(
            "@TARGET", {"TARGET": 0o1020}, 8, 0o1002, False, False, errs, "t.mac", 1
        )
        self.assertEqual(mode, 0o77)
        self.assertEqual(len(ext), 1)
        self.assertEqual(errs, [])

        errs_dbl = []
        mode_dbl, _ = core.encode_operand(
            "@@R0", {}, 8, 0o1002, False, False, errs_dbl, "t.mac", 2
        )
        self.assertTrue(any(e.flag == "E" for e in errs_dbl))


    def test_ntype_directive_addressing_modes(self):
        import importlib
        core = importlib.import_module("asm1806_core")

        src = """
        .NTYPE M0, R2
        .NTYPE M1, (R3)
        .NTYPE M2, #10
        .NTYPE M6, LAB
        .NTYPE M7, @LAB
        LAB: .WORD 0
        .END
        """
        res = core.assemble_program(src, filename="ntype.mac")
        self.assertEqual(res.symbols.get("M0"), 0o02)
        self.assertEqual(res.symbols.get("M1"), 0o13)
        self.assertEqual(res.symbols.get("M2"), 0o27)
        self.assertEqual(res.symbols.get("M6"), 0o67)
        self.assertEqual(res.symbols.get("M7"), 0o77)


    def test_encode_operand_is_byte_warnings(self):
        import importlib
        core = importlib.import_module("asm1806_core")

        errs_dec = []
        mode_dec, _ = core.encode_operand(
            "-(SP)", {}, 8, 0o1002, True, False, errs_dec, "t.mac", 10
        )
        self.assertEqual(mode_dec, 0o46)
        self.assertTrue(any(e.flag == "W" for e in errs_dec))

        errs_imm = []
        mode_imm, ext_imm = core.encode_operand(
            "#1000", {}, 8, 0o1002, True, False, errs_imm, "t.mac", 11
        )
        self.assertEqual(mode_imm, 0o27)
        self.assertEqual(ext_imm, [0o1000])
        self.assertTrue(any(e.flag == "W" for e in errs_imm))

    def test_ntype_missing_operand_reports_error(self):
        import importlib
        core = importlib.import_module("asm1806_core")

        res = core.assemble_program(".NTYPE ONLY_ONE\n.END\n", filename="ntype_err.mac")
        self.assertTrue(any(e.flag == "E" for e in res.errors))

    def test_mark_emt_trap_boundary_diagnostics(self):
        import importlib
        core = importlib.import_module("asm1806_core")

        cases = [
            ("MARK -1\n.END\n", "mark_neg.mac"),
            ("MARK 100\n.END\n", "mark_hi.mac"),
            ("EMT -1\n.END\n", "emt_neg.mac"),
            ("EMT 400\n.END\n", "emt_hi.mac"),
            ("TRAP -1\n.END\n", "trap_neg.mac"),
            ("TRAP 400\n.END\n", "trap_hi.mac"),
        ]
        for src, fname in cases:
            with self.subTest(src=src.splitlines()[0]):
                res = core.assemble_program(src, filename=fname)
                self.assertTrue(
                    any(e.flag == "E" for e in res.errors),
                    f"expected E for {src!r}, got {res.errors!r}",
                )

    def test_narg_and_nchr_directives(self):
        import importlib
        core = importlib.import_module("asm1806_core")

        src = """
.MACRO SAMPLE A, B, C
.NARG CNT
.NCHR LEN, <ABCDEF>
.WORD CNT
.WORD LEN
.ENDM
SAMPLE R0, R1
.END
"""
        res = core.assemble_program(src, filename="narg_nchr_ok.mac")
        self.assertEqual(res.symbols.get("LEN"), 6)
        self.assertIn("CNT", res.symbols)
        self.assertFalse(any(e.flag == "E" for e in res.errors), f"unexpected errors: {res.errors!r}")

    def test_narg_and_nchr_missing_operands_report_error(self):
        import importlib
        core = importlib.import_module("asm1806_core")

        for src in (".NARG\n.END\n", ".NCHR ONLYSYM\n.END\n"):
            with self.subTest(src=src):
                res = core.assemble_program(src, filename="narg_nchr_err.mac")
                self.assertTrue(any(e.flag == "E" for e in res.errors), f"expected E, got {res.errors!r}")

    def test_macro_mc_gen_uniqueness_and_mexit(self):
        import importlib
        core = importlib.import_module("asm1806_core")

        src = """
.MACRO SPIN
L'.MC_GEN:
.IF 1
.MEXIT
.ENDC
.WORD 0
.ENDM
SPIN
SPIN
.END
"""
        res = core.assemble_program(src, filename="mc_gen_mexit.mac")
        self.assertFalse(any(e.flag == "E" for e in res.errors), f"unexpected errors: {res.errors!r}")
        gen_syms = [k for k in res.symbols if k.startswith("L300") and k.endswith("$")]
        self.assertEqual(len(gen_syms), 2, f"expected 2 unique generated labels, got {gen_syms!r}")
        self.assertEqual(len(set(gen_syms)), 2)

    def test_macro_blank_args_and_mexit_in_rept(self):
        import importlib
        core = importlib.import_module("asm1806_core")

        src = """
.MACRO PICK A, B=42, C=99
.NARG ARGC
.WORD B
.WORD C
.ENDM
PICK , , 7

.MACRO ESC_TEST X
.WORD ^RX
.ENDM
ESC_TEST 123

.MACRO LOOP_EXIT
.REPT 4
.IF 1
.MEXIT
.ENDC
.WORD 1
.ENDR
.ENDM
LOOP_EXIT
.END
"""
        res = core.assemble_program(src, filename="macro_edge.mac")
        self.assertFalse(any(e.flag == "E" for e in res.errors), f"unexpected errors: {res.errors!r}")
        self.assertIn("ARGC", res.symbols)
        self.assertEqual(res.symbols.get("ARGC"), 3)
        word_map = dict(res.words)
        self.assertEqual(word_map.get(0), 0o42)
        self.assertEqual(word_map.get(2), 7)

    def test_macro_mexit_loops_and_caret_escape_contract(self):
        import importlib
        core = importlib.import_module("asm1806_core")

        src_escape = """
.MACRO ESC_TEST X
.WORD ^RX
.ENDM
ESC_TEST 123
.END
"""
        res_esc = core.assemble_program(src_escape, filename="lzk_caret_escape.mac")
        self.assertTrue(any(e.flag == "U" for e in res_esc.errors), f"expected U on ^RX: {res_esc.errors!r}")

        src_loops = """
.MACRO LOOP_EXIT
.REPT 4
.WORD 1
.MEXIT
.ENDR
.ENDM
LOOP_EXIT

.MACRO IRP_EXIT
.IRP V, 10, 20, 30
.WORD V
.MEXIT
.ENDR
.ENDM
IRP_EXIT

.MACRO IRPC_EXIT
.IRPC CH, ABC
.WORD 5
.MEXIT
.ENDR
.ENDM
IRPC_EXIT

.WORD 77
.END
"""
        res = core.assemble_program(src_loops, filename="lzk_mexit_loops.mac")
        self.assertFalse(any(e.flag == "E" for e in res.errors), f"unexpected E: {res.errors!r}")
        words = dict(res.words)
        self.assertEqual(words.get(0), 1, f"LOOP_EXIT must emit single .WORD 1: {words!r}")
        self.assertEqual(words.get(2), 8, f"IRP_EXIT must stop at octal 10 (8): {words!r}")
        self.assertEqual(words.get(4), 5, f"IRPC_EXIT must stop at 5: {words!r}")
        self.assertEqual(words.get(6), 63, f"outer tail must be octal 77 (63): {words!r}")
        self.assertEqual(len(words), 4, f"unexpected trailing words: {words!r}")

if __name__ == "__main__":
    unittest.main()
