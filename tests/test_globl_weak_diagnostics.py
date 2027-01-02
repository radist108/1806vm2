from pathlib import Path
import importlib.util
import sys
import unittest


def _load_asm_tool():
    p = Path(__file__).resolve().parents[1] / "tools" / "asm1806.py"
    name = "asm1806_tool"
    spec = importlib.util.spec_from_file_location(name, p)
    mod = importlib.util.module_from_spec(spec)
    sys.modules[name] = mod
    spec.loader.exec_module(mod)
    return mod


class TestGloblWeakDiagnostics(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.asm = _load_asm_tool()

    def test_globl_empty_and_invalid_symbols(self):
        src = ".GLOBL\n.GLOBAL 1BAD\n.END\n"
        res = self.asm.assemble_program(src)
        flags_msgs = [(e["flag"], e["message"]) for e in res["errors"]]
        self.assertTrue(any(f == "E" and "Missing symbol" in m for f, m in flags_msgs))
        self.assertTrue(any(f == "E" and "Invalid symbol" in m for f, m in flags_msgs))

    def test_globl_weak_symmetric_conflicts(self):
        src_gw = ".GLOBL SYM1\n.WEAK SYM1\nSYM1: NOP\n.END\n"
        src_wg = ".WEAK SYM2\n.GLOBL SYM2\nSYM2: NOP\n.END\n"
        for src, sym in ((src_gw, "SYM1"), (src_wg, "SYM2")):
            res = self.asm.assemble_program(src)
            self.assertTrue(
                any(e["flag"] == "W" and sym in e["message"] for e in res["errors"]),
                f"Expected W conflict for {sym}, got {res['errors']}",
            )

    def test_crc_scan_with_globl_start(self):
        src = """
        .TITLE  CRC_SCAN
CSR     =       177560
BUF     =       1000
BUFLEN  =       20
        .MACRO  NEXT_PTR REG, STEP
        ADD     #STEP, REG
        .ENDM
        .PSECT  CODE, RW, REL, LCL, ALIGN=1
        .GLOBL  START
START:
        MOV     #BUF, R1
        MOV     #BUFLEN, R2
        CLR     R0
LOOP$:
        ADD     (R1), R0
        ADC     R0
        NEXT_PTR R1, 2
        SOB     R2, LOOP$
        MOV     R0, CSR+2
        HALT
        .END    START
"""
        res = self.asm.assemble_program(src)
        self.assertFalse(any(e.get("flag") == "O" for e in res.get("errors", [])))
        self.assertIn("START", res.get("symbols", {}))


if __name__ == "__main__":
    unittest.main()
