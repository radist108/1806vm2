import unittest
from concurrent.futures import ThreadPoolExecutor
from tools import asm1806


class TestAssemblerIsolation(unittest.TestCase):
    def test_mdelete_errors_do_not_leak_across_calls_and_threads(self):
        bad_src = ".MDELETE\n. = 001000\nHALT\n.END\n"
        good_src = ". = 001000\nMOV #1, R0\n.END\n"

        base_bad = asm1806.assemble_program(bad_src)
        base_good = asm1806.assemble_program(good_src)
        self.assertTrue(len(base_bad["errors"]) > 0)
        self.assertEqual(base_good["errors"], [])

        tasks = [good_src if i % 2 == 0 else bad_src for i in range(16)]
        with ThreadPoolExecutor(max_workers=4) as pool:
            results = list(pool.map(asm1806.assemble_program, tasks))

        for i, res in enumerate(results):
            if i % 2 == 0:
                self.assertEqual(res["errors"], [], f"Thread leak into good call {i}: {res['errors']}")
                self.assertEqual(res["section_spans"], base_good["section_spans"])
            else:
                self.assertTrue(len(res["errors"]) > 0, f"Expected error on bad call {i}")


if __name__ == "__main__":
    unittest.main()
