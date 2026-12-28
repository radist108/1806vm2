import unittest

from src.boot.sel import SelRegister, bootstrap
from src.cpu.memory import MemoryBus
from src.cpu.state import CpuState


class TestCorePrimitives(unittest.TestCase):
    def test_memory_word_wrap(self):
        mem = MemoryBus()
        mem.write_word(0o1000, 0o123456)
        self.assertEqual(mem.read_word(0o1000), 0o123456)
        self.assertEqual(mem.read_byte(0o1000), 0o056)
        self.assertEqual(mem.read_byte(0o1001), 0o247)

    def test_bootstrap_loads_vectors_and_clears_sel(self):
        mem = MemoryBus()
        cpu = CpuState(halted=True)
        sel = SelRegister(value=0o177777)
        mem.write_word(0o177776, 0o2000)
        mem.write_word((0o177776 + 2) & 0xFFFF, 0o340)

        bootstrap(cpu, mem, sel)

        self.assertEqual(cpu.pc, 0o2000)
        self.assertEqual(cpu.psw, 0o340)
        self.assertFalse(cpu.halted)
        self.assertEqual(sel.read(), 0)


if __name__ == "__main__":
    unittest.main()