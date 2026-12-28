from dataclasses import dataclass, field

from src.io.bus import IoBus


@dataclass
class MemoryBus:
    data: bytearray = field(default_factory=lambda: bytearray(65536))
    io: IoBus | None = None

    def read_byte(self, addr: int) -> int:
        a = addr & 0xFFFF
        if self.io is not None and self.io.is_io_addr(a):
            word = self.io.read_word(a & 0xFFFE)
            return (word >> 8) & 0xFF if (a & 1) else (word & 0xFF)
        return self.data[a]

    def write_byte(self, addr: int, value: int) -> None:
        a = addr & 0xFFFF
        v = value & 0xFF
        if self.io is not None and self.io.is_io_addr(a):
            base = a & 0xFFFE
            cur = self.io.read_word(base)
            new_word = ((cur & 0x00FF) | (v << 8)) if (a & 1) else ((cur & 0xFF00) | v)
            self.io.write_word(base, new_word)
            return
        self.data[a] = v

    def read_word(self, addr: int) -> int:
        a = addr & 0xFFFF
        if self.io is not None and self.io.is_io_addr(a):
            return self.io.read_word(a & 0xFFFE)
        lo = self.data[a]
        hi = self.data[(a + 1) & 0xFFFF]
        return (hi << 8) | lo

    def write_word(self, addr: int, value: int) -> None:
        a = addr & 0xFFFF
        v = value & 0xFFFF
        if self.io is not None and self.io.is_io_addr(a):
            self.io.write_word(a & 0xFFFE, v)
            return
        self.data[a] = v & 0xFF
        self.data[(a + 1) & 0xFFFF] = (v >> 8) & 0xFF
