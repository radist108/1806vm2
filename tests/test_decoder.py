import unittest

from src.cpu.memory import MemoryBus
from src.decoder.decode import decode_at


class TestDecoder(unittest.TestCase):
    def test_mov_immediate_to_reg(self):
        mem = MemoryBus()
        # MOV #0o1234, R0  ->  0o012700, слово 0o001234
        mem.write_word(0o1000, 0o012700)
        mem.write_word(0o1002, 0o001234)

        inst = decode_at(mem, 0o1000)
        self.assertEqual(inst.mnemonic, "MOV")
        self.assertEqual(inst.size, 4)
        self.assertEqual(inst.src.ext_word, 0o001234)
        self.assertEqual(inst.dst.reg, 0)

    def test_emt_and_branch(self):
        mem = MemoryBus()
        mem.write_word(0o2000, 0o104027)  # EMT 0o27
        mem.write_word(0o2002, 0o000777)  # BR -1 (в словах)

        emt = decode_at(mem, 0o2000)
        br = decode_at(mem, 0o2002)
        self.assertEqual(emt.mnemonic, "EMT")
        self.assertEqual(emt.imm8, 0o27)
        self.assertEqual(br.mnemonic, "BR")
        self.assertEqual(br.branch_offset, -1)


if __name__ == "__main__":
    unittest.main()