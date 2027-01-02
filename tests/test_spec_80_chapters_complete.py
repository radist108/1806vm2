import importlib.util
from pathlib import Path
import sys
import unittest


def _load(name: str, rel: str):
    root = Path(__file__).resolve().parent.parent
    spec = importlib.util.spec_from_file_location(name, root / rel)
    assert spec is not None and spec.loader is not None
    mod = importlib.util.module_from_spec(spec)
    sys.modules[name] = mod
    spec.loader.exec_module(mod)
    return mod


tools_asm = _load("tools_asm1806", "tools/asm1806.py")


class TestSpec80ChaptersComplete(unittest.TestCase):
    def test_ch14_33_eis_register_pair_parity(self):
        for mnem in ("MUL", "DIV", "ASHC"):
            with self.subTest(mnem=mnem, reg="R1"):
                res = tools_asm.assemble_program(f".PSECT CODE, RW, I\n{mnem} R2, R1\nHALT\n")
                self.assertFalse(res["ok"])
                self.assertTrue(any(e.get("flag") == "E" for e in res["errors"]))
        for mnem, reg in (("MUL", "R0"), ("DIV", "R2"), ("ASH", "R3"), ("XOR", "R1")):
            with self.subTest(mnem=mnem, reg=reg):
                res = tools_asm.assemble_program(f".PSECT CODE, RW, I\n{mnem} R2, {reg}\nHALT\n")
                self.assertTrue(res["ok"], res["errors"])

    def test_ch01_08_rem_save_restore_and_macro_narg_if(self):
        src = (
            ".REM /\nignored HALT\n/\n"
            ".MACRO CALL_N ADDR, VAL\n"
            ".IF GT, .NARG - 1\n"
            "MOV VAL, R0\n"
            ".ENDC\n"
            "JSR PC, ADDR\n"
            ".ENDM\n"
            ".PSECT S1, RW, I\n"
            "NOP\n"
            ".SAVE\n"
            ".PSECT S2, RW, D\n"
            ".WORD 1\n"
            ".RESTORE\n"
            "CALL_N SUB, #5\n"
            "HALT\n"
            "SUB: RTS PC\n"
        )
        res = tools_asm.assemble_program(src)
        self.assertTrue(res["ok"], res["errors"])


    def test_ch03_diagnostics_cascade_and_cyrillic_reject(self):
        cases = [
            (".PSECT CODE, RW, I\nSOB R9, 100\nHALT\n", "R", None),
            (".PSECT CODE, RW, I\nMARK NO_SUCH_SYM\nHALT\n", "U", None),
            (".PSECT CODE, RW, I\n\u041d\u0415\u0422\u041a\u041e\u041c\nHALT\n", "E", None),
        ]
        for src, expected_flag, forbidden_flag in cases:
            with self.subTest(expected_flag=expected_flag):
                res = tools_asm.assemble_program(src)
                self.assertFalse(res["ok"])
                flags = [e.get("flag") for e in res["errors"]]
                self.assertIn(expected_flag, flags)
                if forbidden_flag:
                    self.assertNotIn(forbidden_flag, flags)
        sob_res = tools_asm.assemble_program(".PSECT CODE, RW, I\nSOB R9, 100\nHALT\n")
        self.assertNotIn("U", [e.get("flag") for e in sob_res["errors"]])


    def test_ch06_13_symbol_binding_validation_and_conflicts(self):
        from core.diagnostics import validate_symbol_binding_directive
        from core.sections_1806 import AssemblyTracker

        declared = {}
        syms, diags = validate_symbol_binding_directive("GLOBL", "start, sym_1", 10, declared)
        self.assertEqual(syms, ["START", "SYM_1"])
        self.assertEqual(diags, [])

        _, empty_diags = validate_symbol_binding_directive("GLOBL", "   ", 11, declared)
        self.assertTrue(any(d.severity == "E" for d in empty_diags))

        _, bad_diags = validate_symbol_binding_directive("WEAK", "123BAD", 12, declared)
        self.assertTrue(any(d.severity == "E" for d in bad_diags))

        _, conflict_diags = validate_symbol_binding_directive("WEAK", "START", 13, declared)
        self.assertTrue(any(d.severity == "W" and d.code == "W_GLOBL_WEAK_CONFLICT" for d in conflict_diags))

        tracker = AssemblyTracker()
        rec_g = tracker.declare_binding("SYM", "GLOBAL", line=1)
        rec_w = tracker.declare_binding("SYM", "WEAK", line=2)
        self.assertIs(rec_g, rec_w)
        self.assertTrue(rec_w.conflict)
        self.assertEqual(rec_w.binding, "GLOBAL")

    def test_ch14_55_decoder_special_1806vm2_and_eis_parity(self):
        from src.decoder.decode import decode_at

        class _Mem:
            def __init__(self, words):
                self.words = words
            def read_word(self, addr):
                return self.words.get(addr, 0)

        mem = _Mem({
            0o1000: 0o000010,  # ПУСК
            0o1002: 0o000021,  # ЧЧП
            0o1004: 0o000037,  # ЗКСП
            0o1006: 0o070000,  # MUL R0, R0
            0o1010: 0o077002,  # SOB R0, -2
            0o1012: 0o177777,  # UNKNOWN
        })
        self.assertEqual(decode_at(mem, 0o1000).mnemonic, "ПУСК")
        self.assertEqual(decode_at(mem, 0o1002).mnemonic, "ЧЧП")
        self.assertEqual(decode_at(mem, 0o1004).mnemonic, "ЗКСП")
        self.assertEqual(decode_at(mem, 0o1006).mnemonic, "MUL")
        self.assertEqual(decode_at(mem, 0o1010).mnemonic, "SOB")
        self.assertEqual(decode_at(mem, 0o1010).branch_offset, -2)
        self.assertEqual(decode_at(mem, 0o1012).mnemonic, "UNKNOWN")


if __name__ == "__main__":
    unittest.main()
