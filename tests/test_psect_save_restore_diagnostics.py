import importlib.util
import sys
import unittest
from pathlib import Path

ROOT = Path(r"C:\1806VM2")
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from core.sections_1806 import SectionStack, parse_section_tokens, validate_psect_attributes

ASM_PATH = ROOT / "tools" / "asm1806.py"
spec = importlib.util.spec_from_file_location("tools.asm1806", ASM_PATH)
asm1806 = importlib.util.module_from_spec(spec)
sys.modules["tools.asm1806"] = asm1806
spec.loader.exec_module(asm1806)


class TestPsectSaveRestoreDiagnostics(unittest.TestCase):
    def test_core_psect_conflicts_and_redeclaration(self) -> None:
        sec_name, attrs = parse_section_tokens(["SEC, RO, RW"])
        self.assertEqual(sec_name, "SEC")
        diags = validate_psect_attributes(".PSECT", attrs)
        self.assertEqual([(d.flag, d.message) for d in diags], [
            ("E", "Conflicting .PSECT attributes: RO and RW"),
        ])

        redecl = validate_psect_attributes(".PSECT", ["RW"], existing_attrs=["RO"])
        self.assertEqual([d.flag for d in redecl], ["E"])

    def test_core_section_stack_overflow_and_restore(self) -> None:
        stack = SectionStack(max_depth=64)
        for i in range(64):
            self.assertEqual(stack.push("CODE", i * 2), [])
        overflow = stack.push("CODE", 128)
        self.assertEqual([d.flag for d in overflow], ["Q"])

        popped, diags = stack.pop(has_operand=True)
        self.assertIsNotNone(popped)
        self.assertEqual([d.flag for d in diags], ["E"])

    def test_asm_blocks_save_overflow_restore_operand_and_psect_conflict(self) -> None:
        src = "\n".join([".SAVE"] * 66 + [".RESTORE 1", ".PSECT SEC, RO, RW", ".END"])
        res = asm1806.assemble_program(src, warnings_as_errors=True)
        self.assertFalse(res["ok"])
        flags = {e.get("flag") for e in res["errors"]}
        self.assertIn("Q", flags)
        self.assertIn("E", flags)


if __name__ == "__main__":
    unittest.main()