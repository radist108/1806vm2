from pathlib import Path
import importlib, importlib.util, sys, unittest

ROOT = Path(__file__).resolve().parent.parent
CURATED = ROOT / "tests" / "corpus_curated"

def _load_core():
    name = "asm1806_core"
    if name in sys.modules:
        return sys.modules[name]
    spec = importlib.util.spec_from_file_location(name, ROOT / "asm1806_core.py")
    mod = importlib.util.module_from_spec(spec)
    sys.modules[name] = mod
    spec.loader.exec_module(mod)
    return mod

class TestCorpusCurated(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.pipe = importlib.import_module("core.pipeline_1806")
        cls.core = _load_core()

    def _run_v2(self, name: str):
        src = (CURATED / name).read_text(encoding="utf-8", errors="replace")
        return self.pipe.assemble_v2(src)

    def test_err_cases_fail_in_v2_and_core(self):
        err_files = sorted(p.name for p in CURATED.glob("*_err_*.mac"))
        self.assertGreater(len(err_files), 0)
        for name in err_files:
            with self.subTest(case=name):
                ok, _, _ = self._run_v2(name)
                src = (CURATED / name).read_text(encoding="utf-8", errors="replace")
                res = self.core.assemble_program(src, filename=name)
                self.assertFalse(ok, f"{name}: assemble_v2 unexpectedly succeeded")
                self.assertGreater(len(getattr(res, "errors", []) or []), 0, f"{name}: core had 0 errors")

    def test_parity_green_cases(self):
        for name in (
            "02_macro_basic.mac",
            "07_13_local_labels_nested.mac",
            "29_modes_1806.mac",
        ):
            with self.subTest(case=name):
                ok, _, _ = self._run_v2(name)
                src = (CURATED / name).read_text(encoding="utf-8", errors="replace")
                res = self.core.assemble_program(src, filename=name)
                self.assertTrue(ok)
                self.assertEqual(len(getattr(res, "errors", []) or []), 0)

    def test_v2_ok_but_core_has_diagnostics(self):
        for name in ("20_03_irp_irpc.mac", "25_07_addr_modes.mac"):
            with self.subTest(case=name):
                ok, _, _ = self._run_v2(name)
                src = (CURATED / name).read_text(encoding="utf-8", errors="replace")
                res = self.core.assemble_program(src, filename=name)
                self.assertTrue(ok)
                self.assertGreater(len(getattr(res, "errors", []) or []), 0)

    def test_rept_expr_in_macro_passes_v2(self):
        ok, _, _ = self._run_v2("04_12_rept_irp_irpc_nested.mac")
        self.assertTrue(ok)

    @unittest.expectedFailure
    def test_known_globl_and_double_colon_bug(self):
        ok, _, _ = self._run_v2("15_csect_and_globals.mac")
        self.assertTrue(ok)

if __name__ == "__main__":
    unittest.main()
