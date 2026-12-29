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
        with self.assertRaises(KeyError) as ctx:
            asm1806.assemble_program(src, base_dir=ROOT)
        self.assertIn("MISSING_SYM", str(ctx.exception))


if __name__ == "__main__":
    unittest.main()
