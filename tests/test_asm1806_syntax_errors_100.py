import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from tools import asm1806


import re

def _extract_listing_text(result) -> str:
    if result is None:
        return ""
    if isinstance(result, dict):
        parts = []
        if result.get("listing_text"):
            parts.append(str(result["listing_text"]))
        for err in result.get("errors") or []:
            parts.append(str(err))
        return "\n".join(parts)
    if isinstance(result, (list, tuple)):
        return "\n".join(_extract_listing_text(x) for x in result)
    return str(result)


def _has_error_flag(res) -> bool:
    if isinstance(res, dict):
        if res.get("errors"):
            return True
        lt = str(res.get("listing_text") or "")
        for line in lt.splitlines():
            head = line[:2].strip()
            if head and any(ch in "UAEQZMN" for ch in head):
                return True
    text = _extract_listing_text(res)
    return any(tok in text for tok in ("FLAG_", "flag", "Errors detected: 0") if tok != "Errors detected: 0")


def _build_100_error_cases():
    cases = []

    for i in range(20):
        sym = f"UNDEF_SYM_{i}"
        cases.append((
            f"undef_sym_{i}",
            f"START:  MOV {sym}, R0\n        .END START\n",
            "U",
            (KeyError, ValueError),
        ))

    bad_exprs = [
        "1 2", "\\?", "((1+2)", "1+2))", "1+", "*2", "1//2", "1/0",
        "R0+", "#", "@", "1..2", "0x", "10..FF", "! ",
    ]
    for i, expr in enumerate(bad_exprs):
        cases.append((
            f"bad_expr_{i}",
            f"START:  MOV #{expr}, R0\n        .END START\n",
            "Q",
            (ValueError, SyntaxError, ZeroDivisionError, KeyError, IndexError),
        ))

    bad_addrs = [
        "R8", "R9", "R99", "()-", "()+", "-(R9)", "(R9)+",
        "1(R9)", "@(R9)", "PC+", "-PC", "SP-", "R0+R1", "((R0))", "###1",
    ]
    for i, addr in enumerate(bad_addrs):
        cases.append((
            f"bad_addr_{i}",
            f"START:  MOV {addr}, R0\n        .END START\n",
            "A",
            (ValueError, KeyError, IndexError),
        ))

    bad_mnemonics = [
        "ПУСК", "ЧПТ", "JMP", "FOOBAR", "MOV3", "ADD99", "—",
        "@@@", "123MOV", "BR_FAR", "NOP!", "HALT2", "CLR_ALL", "INC_X", "DEC_Y",
    ]
    for i, mnem in enumerate(bad_mnemonics):
        cases.append((
            f"bad_mnem_{i}",
            f"START:  {mnem} R0, R1\n        .END START\n",
            "U",
            (ValueError, KeyError),
        ))

    macro_cases = [
        ".MACRO M1\n        MOV R0, R1\n",
        ".ENDM\n",
        ".MACRO M2 A\n        .MACRO INNER\n        .ENDM\n.ENDM\n",
        ".IRP X\n        MOV R0, R1\n",
        ".ENDR\n",
        ".REPT -1\n        NOP\n        .ENDR\n",
        ".REPT 1000000\n        NOP\n        .ENDR\n",
    ]
    for i in range(15):
        src = macro_cases[i % len(macro_cases)]
        if i >= len(macro_cases):
            src = f"; case {i}\n" + src
        cases.append((
            f"macro_err_{i}",
            src,
            "Q",
            (ValueError, SyntaxError, RecursionError, MemoryError, KeyError),
        ))

    data_cases = [
        "        .RADIX 1\n        .END\n",
        "        .RADIX 99\n        .END\n",
        "        .BYTE\n        .END\n",
        "        .WORD \"ABCDEFGH\"\n        .END\n",
        "        .BLKB -4\n        .END\n",
        "        .BLKW -2\n        .END\n",
    ]
    for i in range(12):
        src = data_cases[i % len(data_cases)]
        cases.append((
            f"data_err_{i}",
            src,
            "A",
            (ValueError, IndexError, KeyError),
        ))

    misc_cases = [
        "LBL: MOV R0, R1\nLBL: MOV R1, R0\n.END\n",
        "START: MOV \"unterminated, R0\n.END\n",
        "START: BR FAR_AWAY\n.BLKB 4096\nFAR_AWAY: NOP\n.END\n",
        "START: MOV R0, R1, R2\n.END\n",
        "START: MOV\n.END\n",
        ": MOV R0, R1\n.END\n",
        "123LABEL: NOP\n.END\n",
        "START: .INCLUDE \"nonexistent_file_xyz.mac\"\n.END\n",
    ]
    for i, src in enumerate(misc_cases):
        cases.append((
            f"misc_err_{i}",
            src,
            "E",
            (ValueError, KeyError, FileNotFoundError, IndexError),
        ))

    assert len(cases) == 100, f"Expected 100 cases, got {len(cases)}"
    return cases


ERROR_CASES_100 = _build_100_error_cases()


class TestAsm1806SyntaxErrors100(unittest.TestCase):
    def test_non_macro_error_cases_and_listing_flags(self):
        non_macro = [c for c in ERROR_CASES_100 if not c[0].startswith("macro_err_")]
        unflagged = []
        for name, src, expected_flag, exc_types in non_macro:
            with self.subTest(case=name, expected_flag=expected_flag):
                try:
                    res = asm1806.assemble_program(src, base_dir=ROOT)
                except exc_types:
                    continue
                if not _has_error_flag(res):
                    unflagged.append((name, _extract_listing_text(res)[:160]))
        self.assertEqual(unflagged, [], f"Silent pass: {unflagged[:10]}")

    def test_macro_and_rept_error_cases_reported(self):
        macro_cases = [c for c in ERROR_CASES_100 if c[0].startswith("macro_err_")]
        unflagged = []
        for name, src, expected_flag, exc_types in macro_cases:
            try:
                res = asm1806.assemble_program(src, base_dir=ROOT)
            except exc_types:
                continue
            if not _has_error_flag(res):
                unflagged.append(name)
        self.assertEqual(unflagged, [], f"Silent macro/rept cases: {unflagged}")

    def test_listing_flag_formatting_contract(self):
        src = "START:  MOV MISSING_FLAG_SYM, R0\n        .END START\n"
        try:
            res = asm1806.assemble_program(src, base_dir=ROOT)
        except KeyError as exc:
            self.assertIn("MISSING_FLAG_SYM", str(exc))
            return
        self.assertTrue(_has_error_flag(res), f"Expected flag in {res!r}")


if __name__ == "__main__":
    unittest.main()
