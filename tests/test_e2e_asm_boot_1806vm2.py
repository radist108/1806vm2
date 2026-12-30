import tempfile
import unittest
from pathlib import Path

import asm1806_core
from src.boot.sel import SelRegister, bootstrap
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
    def _assemble_and_boot(self, src: str, name: str, max_steps: int = 1000, load_addr: int = 0o1000):
        res = asm1806_core.assemble_program(src, filename=name)
        self.assertEqual(res.errors, [], f"assemble errors: {res.errors!r}")
        self.assertTrue(res.words, "expected assembled words")

        image_bytes = bytearray(512 * 16)
        for addr, word in _iter_addr_words(res.words):
            off = addr - load_addr if addr >= load_addr else addr
            if 0 <= off + 1 < len(image_bytes):
                image_bytes[off] = word & 0xFF
                image_bytes[off + 1] = (word >> 8) & 0xFF

        with tempfile.TemporaryDirectory() as tmp:
            img_path = Path(tmp) / "boot.img"
            img_path.write_bytes(bytes(image_bytes))
            cpu, mem, sel, io = boot_disk_image(img_path, load_addr=load_addr)
            self.assertEqual(sel.value, 0)
            self.assertEqual(cpu.pc, load_addr)
            stats = run_until_halt(cpu, mem, sel, io, max_steps=max_steps)
            return cpu, mem, sel, io, stats

    def test_assemble_image_boots_and_halts_with_sel_reset(self):
        src = """
        .ORG 1000
        MOV #5, R0
        ADD #7, R0
        HALT
        .END
        """
        cpu, _mem, _sel, _io, stats = self._assemble_and_boot(src, "e2e_boot.mac", max_steps=1000)
        self.assertTrue(stats.halted, f"expected halted run, stats={stats!r}")
        self.assertLess(stats.steps, 1000)
        self.assertEqual(cpu.r[0] & 0xFFFF, 12)

    def test_console_mmio_write_from_assembled_program(self):
        src = """
        .ORG 1000
        MOV #101, @#177566
        HALT
        .END
        """
        _cpu, _mem, _sel, io, stats = self._assemble_and_boot(src, "e2e_mmio.mac", max_steps=1000)
        self.assertTrue(stats.halted, f"expected halted run, stats={stats!r}")
        tx_buf = getattr(io.console, "tx_buffer", None) or getattr(io.console, "tx_data", None)
        if isinstance(tx_buf, (bytes, bytearray, list)):
            self.assertIn(0o101, tx_buf)

    def test_infinite_loop_respects_max_steps(self):
        src = """
        .ORG 1000
        LOOP: BR LOOP
        .END
        """
        _cpu, _mem, _sel, _io, stats = self._assemble_and_boot(src, "e2e_loop.mac", max_steps=25)
        self.assertFalse(stats.halted, f"expected non-halted run, stats={stats!r}")
        self.assertEqual(stats.steps, 25)

    def test_cold_bootstrap_reads_reset_vector_and_clears_sel(self):
        src = """
        .ORG 2000
        MOV #42, R0
        HALT
        .END
        """
        cpu, mem, sel, io, _stats = self._assemble_and_boot(src, "e2e_cold.mac", max_steps=1, load_addr=0o2000)
        sel.write(0o177777)
        mem.write_word(0o177776, 0o2000)
        mem.write_word((0o177776 + 2) & 0xFFFF, 0o000340)
        expected_pc = mem.read_word(0o177776)
        expected_psw = mem.read_word((0o177776 + 2) & 0xFFFF)
        bootstrap(cpu, mem, sel)
        self.assertEqual(sel.value, 0)
        self.assertEqual(cpu.pc, expected_pc)
        self.assertEqual(cpu.psw & 0xFFFF, expected_psw)
        cpu.pc = 0o2000
        stats = run_until_halt(cpu, mem, sel, io, max_steps=100)
        self.assertTrue(stats.halted, f"expected halted run, stats={stats!r}")
        self.assertEqual(cpu.r[0] & 0xFFFF, 0o42)

    def test_e2e_emt_trap_and_rti_restores_context(self):
        src = """
        .ORG 1000
        MOV #500, SP
        CLR R1
        MOV #77, R0
        EMT 1
        HALT
        .ORG 30
        .WORD ISR
        .WORD 340
        .ORG 2000
        ISR:
        INC R1
        RTI
        .END
        """
        res = asm1806_core.assemble_program(src, filename="e2e_emt.mac")
        self.assertEqual(res.errors, [], f"assemble errors: {res.errors!r}")

        image_bytes = bytearray(512 * 16)
        load_addr = 0o1000
        for addr, word in _iter_addr_words(res.words):
            off = addr - load_addr if addr >= load_addr else addr
            if 0 <= off + 1 < len(image_bytes):
                image_bytes[off] = word & 0xFF
                image_bytes[off + 1] = (word >> 8) & 0xFF

        with tempfile.TemporaryDirectory() as tmp:
            img_path = Path(tmp) / "emt.img"
            img_path.write_bytes(bytes(image_bytes))
            cpu, mem, sel, io = boot_disk_image(img_path, load_addr=load_addr)
            for addr, word in _iter_addr_words(res.words):
                mem.write_word(addr & 0xFFFF, word & 0xFFFF)
            stats = run_until_halt(cpu, mem, sel, io, max_steps=200)
            self.assertTrue(stats.halted, f"expected halted run, stats={stats!r}")
            self.assertEqual(cpu.r[0] & 0xFFFF, 0o77)
            self.assertEqual(cpu.r[1] & 0xFFFF, 1)



    def test_e2e_dl11_irq_priority_and_rti(self):
        from src.io.bus import PendingInterrupt

        src = """
        .ORG 1000
        MOV #500, SP
        CLR R1
        MOV #77, R0
        LOOP:
        TST R1
        BEQ LOOP
        HALT
        .ORG 64
        .WORD ISR
        .WORD 340
        .ORG 2000
        ISR:
        INC R1
        RTI
        .END
        """
        res = asm1806_core.assemble_program(src, filename="e2e_dl11_irq.mac")
        self.assertEqual(res.errors, [], f"assemble errors: {res.errors!r}")

        image_bytes = bytearray(512 * 16)
        load_addr = 0o1000
        for addr, word in _iter_addr_words(res.words):
            off = addr - load_addr if addr >= load_addr else addr
            if 0 <= off + 1 < len(image_bytes):
                image_bytes[off] = word & 0xFF
                image_bytes[off + 1] = (word >> 8) & 0xFF

        with tempfile.TemporaryDirectory() as tmp:
            img_path = Path(tmp) / "dl11_irq.img"
            img_path.write_bytes(bytes(image_bytes))
            cpu, mem, sel, io = boot_disk_image(img_path, load_addr=load_addr)
            for addr, word in _iter_addr_words(res.words):
                mem.write_word(addr & 0xFFFF, word & 0xFFFF)

            vec = getattr(io.console, "rx_vector", None) or getattr(io.console, "vector", None) or 0o64
            mem.write_word(vec & 0xFFFF, 0o2000)
            mem.write_word((vec + 2) & 0xFFFF, 0o340)

            # ?????? IRQ ? ??????????? 4, ?? ????????? CPU ?? ?????????? 7 (PSW = 0o340):
            # ?????????? ?? ?????? ?????????, ? ???? TST/BEQ ?? ?????? ????? ?? HALT.
            io.irq_queue.append(PendingInterrupt(vector=vec, priority=4, source="DL11"))
            cpu.psw = 0o340
            stats_masked = run_until_halt(cpu, mem, sel, io, max_steps=15)
            self.assertFalse(stats_masked.halted, f"expected masked run not to halt, stats={stats_masked!r}")
            self.assertEqual(cpu.r[1] & 0xFFFF, 0)

            # ??????? ????? (PSW = 0): IRQ ?????? ???????????, ???????????????? R1 ? ????? ? HALT.
            cpu.psw = 0o000
            stats = run_until_halt(cpu, mem, sel, io, max_steps=200)
            self.assertTrue(stats.halted, f"expected halted run, stats={stats!r}")
            self.assertGreaterEqual(stats.interrupts, 1)
            self.assertEqual(cpu.r[0] & 0xFFFF, 0o77)
            self.assertEqual(cpu.r[1] & 0xFFFF, 1)


if __name__ == "__main__":
    unittest.main()
