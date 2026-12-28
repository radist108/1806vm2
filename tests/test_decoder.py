import unittest

from src.cpu.memory import MemoryBus
from src.decoder.decode import decode_at


class TestDecoder(unittest.TestCase):
    def test_mov_immediate_to_reg(self):
        mem = MemoryBus()
        mem.write_word(0o1000, 0o012700)
        mem.write_word(0o1002, 0o001234)

        inst = decode_at(mem, 0o1000)
        self.assertEqual(inst.mnemonic, "MOV")
        self.assertEqual(inst.size, 4)
        self.assertEqual(inst.src.ext_word, 0o001234)
        self.assertEqual(inst.dst.reg, 0)

    def test_emt_and_branch(self):
        mem = MemoryBus()
        mem.write_word(0o2000, 0o104027)
        mem.write_word(0o2002, 0o000777)

        emt = decode_at(mem, 0o2000)
        br = decode_at(mem, 0o2002)
        self.assertEqual(emt.mnemonic, "EMT")
        self.assertEqual(emt.imm8, 0o27)
        self.assertEqual(br.mnemonic, "BR")
        self.assertEqual(br.branch_offset, -1)

    def test_1806vm2_special_eis_and_control(self):
        mem = MemoryBus()
        mem.write_word(0o3000, 0o000010)  # ПУСК
        mem.write_word(0o3002, 0o000014)  # ШАГ
        mem.write_word(0o3004, 0o000205)  # RTS R5
        mem.write_word(0o3006, 0o074102)  # XOR R1, R2
        mem.write_word(0o3010, 0o070001)  # MUL R1, R0
        mem.write_word(0o3012, 0o072227)  # ASH #N, R2
        mem.write_word(0o3014, 0o000004)
        mem.write_word(0o3016, 0o077102)  # SOB R1, -2

        self.assertEqual(decode_at(mem, 0o3000).mnemonic, "ПУСК")
        self.assertEqual(decode_at(mem, 0o3002).mnemonic, "ШАГ")
        self.assertEqual(decode_at(mem, 0o3004).mnemonic, "RTS")
        self.assertEqual(decode_at(mem, 0o3006).mnemonic, "XOR")
        self.assertEqual(decode_at(mem, 0o3010).mnemonic, "MUL")
        ash = decode_at(mem, 0o3012)
        self.assertEqual(ash.mnemonic, "ASH")
        self.assertEqual(ash.size, 4)
        sob = decode_at(mem, 0o3016)
        self.assertEqual(sob.mnemonic, "SOB")
        self.assertEqual(sob.branch_offset, -2)


if __name__ == "__main__":
    unittest.main()