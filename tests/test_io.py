import unittest

from src.io.bus import IoBus


class TestIoBus(unittest.TestCase):
    def test_console_tx_rx_and_irq_priority(self):
        bus = IoBus()
        bus.write_word(0o177564, 0o100)  # TX IE
        bus.write_word(0o177566, ord("A"))
        self.assertEqual(bus.console.tx_log, [ord("A")])

        bus.write_word(0o177560, 0o100)  # RX IE
        bus.feed_console_rx(ord("K"))
        bus.step_clocks(20000, period_cycles=10000)
        bus.write_word(0o177546, 0o100)  # KW11-L IE
        bus.step_clocks(10000, period_cycles=10000)

        # Приоритет 6 (KW11-L) должен выйти раньше приоритета 4 (DL11)
        irq1 = bus.pop_interrupt(cpu_priority=0)
        self.assertIsNotNone(irq1)
        self.assertEqual(irq1.vector, 0o000100)

        irq2 = bus.pop_interrupt(cpu_priority=0)
        self.assertIsNotNone(irq2)
        self.assertEqual(irq2.vector, 0o000064)

        # При приоритете CPU=5 прерывание DL11 (4) откладывается
        self.assertIsNone(bus.pop_interrupt(cpu_priority=5))

        # Чтение RBUF сбрасывает бит Done (0o200)
        self.assertEqual(bus.read_word(0o177562), ord("K"))
        self.assertEqual(bus.console.rcsr & 0o200, 0)

    def test_disk_csr_irq(self):
        bus = IoBus()
        bus.write_word(0o177170, 0o101)
        irq = bus.pop_interrupt(cpu_priority=0)
        self.assertIsNotNone(irq)
        self.assertEqual(irq.vector, 0o000264)


if __name__ == "__main__":
    unittest.main()
