import csv
import json
import subprocess
import sys
import unittest
from pathlib import Path

ROOT = Path(r"C:\1806VM2")
sys.path.insert(0, str(ROOT / "tools"))
import asm1806  # noqa: E402


def _extract_code(res) -> bytes:
    if isinstance(res, dict):
        for k in ("code", "bytes", "image", "binary"):
            if k in res and res[k] is not None:
                val = res[k]
                return bytes(val) if not isinstance(val, bytes) else val
        raise AssertionError(f"Code key not found in result dict: {list(res.keys())}")
    return bytes(res.code)


def _extract_errors(res) -> list:
    if isinstance(res, dict):
        for k in ("errors", "pass_errors", "diag_errors"):
            if k in res and res[k] is not None:
                return list(res[k])
        return []
    return list(getattr(res, "errors", []))


class TestCheckpointAsm1806(unittest.TestCase):
    def test_listing_directives_are_noop(self):
        src = "\n".join([
            ".TITLE Demo",
            ".SBTTL Sub",
            ".IDENT /V1/",
            ".PAGE ; comment",
            ".NLIST",
            ".LIST",
            "START: NOP",
            "       .END START",
        ]) + "\n"
        res = asm1806.assemble_program(src)
        self.assertEqual(_extract_errors(res), [])
        code = _extract_code(res)
        self.assertGreater(len(code), 0)

    def test_byte_and_word_quoted_literals_and_irpc_chars(self):
        src = "\n".join([
            "START: .IRPC X,ABC",
            "       .BYTE \\X",
            "       .ENDR",
            '       .BYTE "AB"',
            '       .WORD "CD"',
            "       .END START",
        ]) + "\n"
        res = asm1806.assemble_program(src)
        self.assertEqual(_extract_errors(res), [])
        code = _extract_code(res)
        self.assertEqual(list(code[:3]), [ord("A"), ord("B"), ord("C")])
        self.assertEqual(list(code[3:5]), [ord("A"), ord("B")])
        self.assertEqual(list(code[5:7]), [ord("C"), ord("D")])

    def test_word_string_too_long_raises(self):
        src = 'START: .WORD "ABC"\n       .END START\n'
        with self.assertRaises(ValueError):
            asm1806.assemble_program(src)

    def test_corpus_audit_checkpoint_baseline(self):
        summary_path = ROOT / r"reports\corpus_audit\summary.json"
        results_path = ROOT / r"reports\corpus_audit\results.csv"
        if not summary_path.exists() or not results_path.exists():
            self.skipTest("Corpus audit artifacts are not generated yet")

        summary = json.loads(summary_path.read_text(encoding="utf-8"))
        counts = summary.get("counts", summary)
        total = sum(int(counts.get(k, 0)) for k in ("OK", "EXC", "ASM_ERR", "BAD_CODE"))
        self.assertEqual(total, 8405)
        self.assertGreaterEqual(int(counts.get("OK", 0)), 4400)
        self.assertLessEqual(int(counts.get("BAD_CODE", 0)), 400)

        with results_path.open(encoding="utf-8", errors="replace") as f:
            sigs = [r.get("sig", "") for r in csv.DictReader(f)]
        int8_errors = sum(1 for s in sigs if "invalid literal for int() with base 8:" in s)
        # Контрольная точка: было 56 в топ-15, допускаем единичный остаток до разбора
        self.assertLessEqual(int8_errors, 5)

    def test_fuzzer_checkpoint_smoke(self):
        fuzzer = ROOT / r"reports\fuzz_listings_pdp11.py"
        if not fuzzer.exists():
            self.skipTest("Fuzzer script not found")
        proc = subprocess.run(
            [sys.executable, str(fuzzer), "--seeds", "101,202,303", "--repeats", "1"],
            cwd=str(ROOT),
            capture_output=True,
            text=True,
            check=False,
        )
        self.assertEqual(proc.returncode, 0, msg=proc.stdout + "\n" + proc.stderr)
        self.assertIn("15/15 passed", proc.stdout)


if __name__ == "__main__":
    unittest.main()
