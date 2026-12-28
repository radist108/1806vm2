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

        mem.write_word(0o1000, 0o012700)
        mem.write_word(0o1002, 0o0005)
        mem.write_word(0o1004, 0o062700)
        mem.write_word(0o1006, 0o177773)
        mem.write_word(0o1010, 0o001401)
        mem.write_word(0o1012, 0o005200)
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
        self.assertGreater(cpu.cycles, 0)

    def test_jsr_rts_and_emt_rti(self):
        mem = MemoryBus()
        cpu = CpuState()
        cpu.sp = 0o0600
        cpu.pc = 0o1000
        sel = SelRegister()

        # Вектор EMT (0o30) -> PC=0o2000, PSW=0o340
        mem.write_word(0o0030, 0o2000)
        mem.write_word(0o0032, 0o340)

        # 0o1000: JSR R5, 0o1010
        mem.write_word(0o1000, 0o004567)
        mem.write_word(0o1002, 0o000004)
        # 0o1004: HALT
        mem.write_word(0o1004, 0o000000)
        # 0o1010: EMT 0o1
        mem.write_word(0o1010, 0o104001)
        # 0o1012: RTS R5
        mem.write_word(0o1012, 0o000205)
        # 0o2000: RTI
        mem.write_word(0o2000, 0o000002)

        step(cpu, mem, sel)  # JSR
        self.assertEqual(cpu.pc, 0o1010)

        step(cpu, mem, sel)  # EMT
        self.assertEqual(cpu.pc, 0o2000)
        self.assertEqual(cpu.psw, 0o340)

        step(cpu, mem, sel)  # RTI
        self.assertEqual(cpu.pc, 0o1012)

        step(cpu, mem, sel)  # RTS R5
        self.assertEqual(cpu.pc, 0o1004)

    def test_xor_mtps_mfps(self):
        mem = MemoryBus()
        cpu = CpuState()
        cpu.pc = 0o1000
        cpu.r[1] = 0o005555
        cpu.r[2] = 0o003333
        sel = SelRegister()

        # XOR R1, R2 -> 0o074102
        mem.write_word(0o1000, 0o074102)
        # MTPS #0o12 -> 0o106427, 0o0012
        mem.write_word(0o1002, 0o106427)
        mem.write_word(0o1004, 0o0012)
        # MFPS R3 -> 0o106703
        mem.write_word(0o1006, 0o106703)

        step(cpu, mem, sel)
        self.assertEqual(cpu.r[2], 0o006666)

        step(cpu, mem, sel)
        self.assertEqual(cpu.psw & 0xFF, 0o012)

        step(cpu, mem, sel)
        self.assertEqual(cpu.r[3], 0o012)



    def test_eis_mul_div_ash_ashc(self):
        mem = MemoryBus()
        cpu = CpuState()
        cpu.pc = 0o1000
        sel = SelRegister()

        cpu.r[0] = 6
        # MUL R0, #7 -> 0o070027, 0o0007
        mem.write_word(0o1000, 0o070027)
        mem.write_word(0o1002, 0o0007)
        step(cpu, mem, sel)
        self.assertEqual((cpu.r[0], cpu.r[1]), (0, 42))

        # DIV R0, #6 -> 0o071027, 0o0006
        mem.write_word(0o1004, 0o071027)
        mem.write_word(0o1006, 0o0006)
        step(cpu, mem, sel)
        self.assertEqual((cpu.r[0], cpu.r[1]), (7, 0))

        # ASH #2, R0 -> 0o072027, 0o0002 (24 такта)
        mem.write_word(0o1010, 0o072027)
        mem.write_word(0o1012, 0o0002)
        r_ash = step(cpu, mem, sel)
        self.assertEqual(cpu.r[0], 28)
        self.assertEqual(r_ash.cycles, 24)

        # ASHC #-1, R0 -> 0o073027, 0o0077 (28 тактов)
        mem.write_word(0o1014, 0o073027)
        mem.write_word(0o1016, 0o0077)
        r_ashc = step(cpu, mem, sel)
        self.assertEqual(r_ashc.cycles, 28)
        self.assertEqual(cpu.r[0], 14)


if __name__ == "__main__":
    unittest.main()