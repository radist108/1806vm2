import tempfile
import unittest
from pathlib import Path

import asm1806_core
from src.boot.sel import bootstrap
from src.monitor.runner import boot_disk_image, run_until_halt


def _iter_addr_words(words):
    for item in words:
        if isinstance(item, dict):
            yield int(item["addr"]), int(item["word"])
        elif hasattr(item, "addr") and hasattr(item, "word"):
            yield int(item.addr), int(item.word)
        else:
            addr, word = item[0], item[1]
            yield int(addr), int(word)


class TestE2EAsmBoot1806VM2(unittest.TestCase):
    def test_assemble_image_boots_and_halts_with_sel_reset(self):
        src = """
        .ORG 1000
        MOV #5, R0
        ADD #7, R0
        HALT
        .END
        """
        res = asm1806_core.assemble_program(src, filename="e2e_boot.mac")
        self.assertEqual(res.errors, [], f"assemble errors: {res.errors!r}")
        self.assertTrue(res.words, "expected assembled words")

        image_bytes = bytearray(512 * 16)
        for addr, word in _iter_addr_words(res.words):
            if 0 <= addr + 1 < len(image_bytes):
                image_bytes[addr] = word & 0xFF
                image_bytes[addr + 1] = (word >> 8) & 0xFF

        with tempfile.TemporaryDirectory() as tmp:
            img_path = Path(tmp) / "boot.img"
            img_path.write_bytes(bytes(image_bytes))
            cpu, mem, sel, io = boot_disk_image(img_path, load_addr=0o1000)
            bootstrap(cpu, mem, sel)
            self.assertEqual(sel.value, 0)
            stats = run_until_halt(cpu, mem, sel, io, max_steps=1000)
            self.assertTrue(stats.halted, f"expected halted run, stats={stats!r}")
            self.assertLess(stats.steps, 1000)


if __name__ == "__main__":
    unittest.main()
