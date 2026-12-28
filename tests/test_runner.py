import unittest

from src.boot.sel import SelRegister
from src.cpu.memory import MemoryBus
from src.cpu.state import CpuState
from src.io.bus import IoBus
from src.monitor.runner import run_until_halt


class TestRunner(unittest.TestCase):
    def test_console_mmio_and_interrupt_handler(self):
        io = IoBus()
        mem = MemoryBus(io=io)
        cpu = CpuState()
        cpu.sp = 0o0600
        cpu.pc = 0o1000
        sel = SelRegister()

        mem.write_word(0o0060, 0o2000)
        mem.write_word(0o0062, 0o340)

        mem.write_word(0o2000, 0o013700)
        mem.write_word(0o2002, 0o177562)
        mem.write_word(0o2004, 0o010037)
        mem.write_word(0o2006, 0o177566)
        mem.write_word(0o2010, 0o000002)

        mem.write_word(0o1000, 0o106427)
        mem.write_word(0o1002, 0o000000)
        mem.write_word(0o1004, 0o000001)
        mem.write_word(0o1006, 0o000000)

        io.write_word(0o177560, 0o100)
        io.feed_console_rx(ord("Z"))

        stats = run_until_halt(cpu, mem, sel, io, max_steps=20)
        self.assertTrue(stats.halted)
        self.assertEqual(stats.interrupts, 1)
        self.assertEqual(cpu.r[0], ord("Z"))
        self.assertEqual(io.console.tx_log, [ord("Z")])


if __name__ == "__main__":
    unittest.main()
