import importlib.util
from pathlib import Path
import sys
import unittest


def _load_tools_asm1806():
    root = Path(__file__).resolve().parent.parent
    tools_dir = str(root / "tools")
    target = root / "tools" / "asm1806.py"
    mod_name = "tools_asm1806"

    added_path = False
    if tools_dir not in sys.path:
        sys.path.insert(0, tools_dir)
        added_path = True

    spec = importlib.util.spec_from_file_location(mod_name, target)
    assert spec is not None and spec.loader is not None
    mod = importlib.util.module_from_spec(spec)
    sys.modules[mod_name] = mod
    try:
        spec.loader.exec_module(mod)
    except Exception:
        sys.modules.pop(mod_name, None)
        raise
    finally:
        if added_path and tools_dir in sys.path:
            sys.path.remove(tools_dir)
    return mod


tools_asm1806 = _load_tools_asm1806()


class TestDisasmSectionSpans(unittest.TestCase):
    def test_non_code_spans_never_decoded_as_instructions(self):
        code = bytes([
            0x00, 0x00,
            0xA0, 0x00,
            0x00, 0x00,
            0x00, 0x00,
            0x00, 0x00,
        ])
        spans = [
            (0, 4, "CODE"),
            (4, 6, "DATA"),
            (6, 8, "RAD50"),
            (8, 10, "BSS"),
        ]
        rows = tools_asm1806.disassemble_with_spans(code, spans)
        self.assertEqual(rows[0][1], "CODE")
        self.assertEqual(rows[0][2], "HALT")
        self.assertEqual(rows[1][1], "CODE")
        self.assertEqual(rows[1][2], "NOP")
        self.assertEqual(rows[2][1], "DATA")
        self.assertTrue(rows[2][2].startswith(".WORD"))
        self.assertEqual(rows[3][1], "RAD50")
        self.assertTrue(rows[3][2].startswith(".WORD"))
        self.assertEqual(rows[4][1], "BSS")
        self.assertTrue(rows[4][2].startswith(".BLKW"))

    def test_non_code_span_wins_on_overlap(self):
        code = bytes([0x00, 0x00, 0x00, 0x00])
        spans = [
            (0, 4, "CODE"),
            (0, 2, "DSECT"),
        ]
        rows = tools_asm1806.disassemble_with_spans(code, spans)
        self.assertEqual(rows[0][1], "DSECT")
        self.assertEqual(rows[1][1], "CODE")

    def test_gap_outside_spans_is_not_decoded_as_code(self):
        code = bytes([0x00, 0x00, 0xA0, 0x00])
        spans = [(0, 2, "CODE")]
        rows = tools_asm1806.disassemble_with_spans(code, spans)
        self.assertEqual(rows[0][1], "CODE")
        self.assertEqual(rows[1][1], "GAP")
        self.assertTrue(rows[1][2].startswith(".BLKW"))


if __name__ == "__main__":
    unittest.main()
