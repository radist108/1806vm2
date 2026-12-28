import tempfile
import unittest
from pathlib import Path
from src.monitor.runner import boot_disk_image, run_until_halt

class TestDiskBoot(unittest.TestCase):
    def test_boot_block_loads_and_halts(self):
        img = bytearray(1024)
        img[0:2] = (0o012700).to_bytes(2, 'little')
        img[2:4] = (0o0042).to_bytes(2, 'little')
        img[4:6] = (0o000000).to_bytes(2, 'little')
        img[512:514] = b'RT'
        with tempfile.TemporaryDirectory() as td:
            p = Path(td) / 'rt11.dsk'
            p.write_bytes(bytes(img))
            cpu, mem, sel, io = boot_disk_image(p, load_addr=0o1000)
            self.assertEqual(io.disk.read_block(1)[:2], b'RT')
            stats = run_until_halt(cpu, mem, sel, io, max_steps=10)
            self.assertTrue(stats.halted)
            self.assertEqual(cpu.r[0], 0o0042)

if __name__ == '__main__':
    unittest.main()
