import tempfile
import unittest
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

from asm1806_core import assemble_program, to_bin, to_hex, to_lda


class Spec80CoreTests(unittest.TestCase):
    def test_expr_and_radix(self):
        src = """
        .ORG 1000
START:  MOV #BUF+14, R2
        MOV -2(R2), R0
        MOV #^D10, R1
        MOV #^X1F, R3
        HALT
BUF:    .WORD 1, 2, 3, 4, 5, 6, 7
        .END START
        """
        res = assemble_program(src)
        self.assertEqual(res.errors, [])
        self.assertEqual(res.entry, 0o1000)

    def test_zero_div_and_cascade(self):
        src = """
        .ORG 1000
        .WORD 10/0
        MOV UNDEF_SYM, R0
        .END
        """
        res = assemble_program(src)
        flags = {(e.line, e.flag) for e in res.errors}
        self.assertIn((3, "E"), flags)
        self.assertIn((4, "U"), flags)

    def test_macros_rept_and_sections(self):
        src = """
        .MACRO PUSH2 A, B
        MOV A, -(SP)
        MOV B, -(SP)
        .ENDM
        .PSECT CODE, REL, RW
START:  PUSH2 #1, #2
        .REPT 3
        NOP
        .ENDR
        .SAVE
        .ASECT
        .ORG 2000
VEC:    .WORD START
        .RESTORE
        HALT
        .END START
        """
        res = assemble_program(src)
        self.assertEqual(res.errors, [])
        self.assertEqual(res.symbols.get("VEC"), 0o2000)

    def test_include_cycle_guard(self):
        with tempfile.TemporaryDirectory() as td:
            p = Path(td)
            (p / "a.mac").write_text('.INCLUDE "b.mac"\n', encoding="utf-8")
            (p / "b.mac").write_text('.INCLUDE "a.mac"\n', encoding="utf-8")
            res = assemble_program('.INCLUDE "a.mac"\n', base_dir=p)
            self.assertTrue(any(e.flag == "E" and "циклический" in e.message for e in res.errors))

    def test_thread_pool_determinism(self):
        src = """
        .ORG 1000
START:  MOV #5, R0
LOOP:   DEC R0
        BNE LOOP
        HALT
        .END START
        """
        with ThreadPoolExecutor(max_workers=4) as pool:
            results = list(pool.map(lambda _: assemble_program(src), range(8)))
        for r in results[1:]:
            self.assertEqual(r.words, results[0].words)
            self.assertEqual(r.errors, results[0].errors)

    def test_formats_output(self):
        src = ".ORG 1000\nSTART: MOV #1, R0\nHALT\n.END START\n"
        res = assemble_program(src)
        self.assertEqual(res.errors, [])
        self.assertGreater(len(to_bin(res)), 0)
        self.assertIn(":00000001FF", to_hex(res))
        self.assertGreater(len(to_lda(res)), 0)



    def test_eis_sob_mark_emt_and_concat(self):
        src = """
        .ORG 1000
        .MACRO DEF_SYM P
SYM_'P:  .WORD ^D10
        .ENDM
        DEF_SYM 1
START:  MOV #5, R0
LOOP:   MUL #2, R1
        DIV #2, R1
        ASH #1, R0
        ASHC #-1, R2
        MARK 2
        EMT 37
        TRAP 1
        SOB R0, LOOP
        HALT
        .END START
        """
        res = assemble_program(src)
        self.assertEqual(res.errors, [])
        self.assertIn("SYM_1", res.symbols)
        opcodes = [w for _, w in res.words]
        self.assertTrue(any((w & 0o177000) == 0o077000 for w in opcodes))
        self.assertTrue(any((w & 0o177700) == 0o006400 for w in opcodes))
        self.assertIn(0o104037, opcodes)
        self.assertIn(0o104401, opcodes)

    def test_sob_range_and_odd_target_diag(self):
        odd_src = """
        .ORG 1000
        .BYTE 1
ODD:    .BYTE 1
        .EVEN
START:  SOB R0, ODD
        .END START
        """
        res_odd = assemble_program(odd_src)
        self.assertTrue(any(e.flag == "E" and "нечётный" in e.message for e in res_odd.errors))

        far_src = """
        .ORG 1000
FAR:    HALT
        .BLKW 100
START:  SOB R0, FAR
        .END START
        """
        res_far = assemble_program(far_src)
        self.assertTrue(any(e.flag == "E" and "пределы" in e.message for e in res_far.errors))

if __name__ == "__main__":
    unittest.main()