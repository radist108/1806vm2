import unittest

from src.boot.sel import SelRegister
from src.cpu.executor import step
from src.cpu.memory import MemoryBus
from src.cpu.state import CpuState


class TestExecutor(unittest.TestCase):
    def test_mov_add_beq_halt(self):
        mem = MemoryBus()
        cpu = CpuState()
        cpu.pc = 0o1000
        sel = SelRegister()

        # 0o1000: MOV #0o0005, R0
        mem.write_word(0o1000, 0o012700)
        mem.write_word(0o1002, 0o0005)
        # 0o1004: ADD #0o177773, R0  (-5 -> R0=0, Z=1)
        mem.write_word(0o1004, 0o062700)
        mem.write_word(0o1006, 0o177773)
        # 0o1010: BEQ +1 -> прыжок на 0o1014
        mem.write_word(0o1010, 0o001401)
        # 0o1012: INC R0 (должно быть пропущено)
        mem.write_word(0o1012, 0o005200)
        # 0o1014: HALT
        mem.write_word(0o1014, 0o000000)

        r1 = step(cpu, mem, sel)
        self.assertEqual(r1.inst.mnemonic, "MOV")
        self.assertEqual(cpu.r[0], 5)

        r2 = step(cpu, mem, sel)
        self.assertEqual(r2.inst.mnemonic, "ADD")
        self.assertEqual(cpu.r[0], 0)
        self.assertTrue(bool((cpu.psw >> 2) & 1))

        r3 = step(cpu, mem, sel)
        self.assertEqual(r3.inst.mnemonic, "BEQ")
        self.assertEqual(cpu.pc, 0o1014)

        r4 = step(cpu, mem, sel)
        self.assertTrue(r4.halted)
        self.assertTrue(cpu.halted)


if __name__ == "__main__":
    unittest.main()