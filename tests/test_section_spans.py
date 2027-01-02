import unittest
from tools import asm1806


class TestSectionSpans(unittest.TestCase):
    def test_basic_code_data_bss_no_pass_leak(self):
        src = ". = 001000\nMOV #1, R0\n.WORD 002000\nBUF: .BLKW 4\n.END\n"
        res = asm1806.assemble_program(src)
        self.assertEqual(res["errors"], [])
        self.assertEqual(
            res["section_spans"],
            [
                (1000, 1004, "CODE"),
                (1004, 1006, "DATA"),
                (1006, 1014, "BSS"),
            ],
        )
        spans = res["section_spans"]
        self.assertEqual(asm1806.span_kind_at(spans, 1000), "CODE")
        self.assertEqual(asm1806.span_kind_at(spans, 1004), "DATA")
        self.assertEqual(asm1806.span_kind_at(spans, 1006), "BSS")
        self.assertEqual(asm1806.span_kind_at(spans, 7777), "CODE")

    def test_mixed_sections_and_gaps(self):
        src = """
. = 001000
START: MOV #1, R0
.EVEN
.BYTE 001
.EVEN
TBL: .WORD 002000, 003000
BUF: .BLKW 2
. = 002000
CODE2: INC R0
.END
"""
        res = asm1806.assemble_program(src)
        self.assertEqual(res["errors"], [])
        spans = res["section_spans"]
        self.assertIn((1000, 1004, "CODE"), spans)
        self.assertIn((2000, 2002, "CODE"), spans)
        self.assertEqual(asm1806.span_kind_at(spans, 1005), "CODE")
        self.assertEqual(asm1806.span_kind_at(spans, 1010), "BSS")

    def test_dsect_excluded_from_spans(self):
        src = """
.DSECT
HDR: .BLKW 2
.ASORG
. = 001000
MOV R0, R1
.ASCIZ "OK"
.BLKB 3
.END
"""
        res = asm1806.assemble_program(src)
        self.assertEqual(res["errors"], [])
        spans = res["section_spans"]
        self.assertEqual(spans[0], (1000, 1002, "CODE"))
        self.assertTrue(all(s >= 1000 for s, _, _ in spans))


if __name__ == "__main__":
    unittest.main()
