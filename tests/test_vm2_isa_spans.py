import importlib.util
from pathlib import Path
import sys
import unittest


def _load_mod(name: str, rel: str):
    root = Path(__file__).resolve().parent.parent
    target = root / rel
    spec = importlib.util.spec_from_file_location(name, target)
    assert spec is not None and spec.loader is not None
    mod = importlib.util.module_from_spec(spec)
    sys.modules[name] = mod
    spec.loader.exec_module(mod)
    return mod


vm2_isa = _load_mod("tools_vm2_isa", "tools/vm2_isa.py")
tools_asm = _load_mod("tools_asm1806", "tools/asm1806.py")
core_asm = _load_mod("asm1806_core", "asm1806_core.py")


class TestVm2IsaSpans(unittest.TestCase):
    def test_special_69_77_eis_and_ext_words(self):
        words = [0o000010, 0o000022, 0o000037, 0o070001, 0o106400, 0o106701, 0o012726, 0o001234]
        code = b"".join(w.to_bytes(2, "little") for w in words)
        items = vm2_isa.disassemble_with_spans(code, [(0, len(code), "CODE")], base_addr=0o1000)
        texts = [it.text.split(" ; ")[0] for it in items]
        self.assertEqual(
            texts,
            [
                "ПУСК",
                "ЧКСК",
                "ЗКСП",
                "MUL R1, R0",
                "MTPS R0",
                "MFPS R1",
                "MOV #0o001234, (SP)+",
            ],
        )
        self.assertEqual(items[-1].ext_words, (0o001234,))

    def test_unclosed_if_blocks_even_without_warnings_as_errors(self):
        res = tools_asm.assemble_program(".IF 1\nHALT\n", warnings_as_errors=False)
        self.assertFalse(res["ok"])
        self.assertGreaterEqual(res["error_count"], 1)
        self.assertTrue(any(e.get("flag") == "Z" for e in res["errors"]))

    def test_radix_caret_valid_unsupported_and_invalid(self):
        ok_res = tools_asm.assemble_program(
            ".PSECT CODE, RW, I\nMOV R0, R1\nHALT\n.PSECT DATA, RW, D\n.WORD ^R16#1234, ^R8#77, ^R10#255, ^R2#1010\n"
        )
        self.assertTrue(ok_res["ok"])
        self.assertEqual(ok_res["error_count"], 0)

        bad_r = tools_asm.assemble_program(".PSECT CODE, RW, I\nHALT\n.PSECT DATA, RW, D\n.WORD ^R123#1\n")
        self.assertFalse(bad_r["ok"])
        self.assertTrue(any(e.get("flag") == "R" for e in bad_r["errors"]))

        bad_e = tools_asm.assemble_program(".PSECT CODE, RW, I\nHALT\n.PSECT DATA, RW, D\n.WORD ^R16#ZZZZ\n")
        self.assertFalse(bad_e["ok"])
        self.assertTrue(any(e.get("flag") == "E" for e in bad_e["errors"]))

    def test_core_and_tools_section_spans_parity(self):
        src = (
            ".PSECT CODE, RW, I\nMOV R0, R1\nHALT\n"
            '.PSECT DATA, RW, D\n.WORD 0o1234\n.RAD50 "ABC"\n'
            ".PSECT BSS, RW, D\n.BLKW 2\n"
        )
        r_core = core_asm.assemble_program(src)
        r_tools = tools_asm.assemble_program(src)
        self.assertEqual(list(r_core.section_spans), list(r_tools["section_spans"]))


if __name__ == "__main__":
    unittest.main()
