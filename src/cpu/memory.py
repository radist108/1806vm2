from dataclasses import dataclass, field


@dataclass
class MemoryBus:
    size: int = 0x10000
    data: bytearray = field(init=False)

    def __post_init__(self) -> None:
        self.data = bytearray(self.size)

    def read_byte(self, addr: int) -> int:
        return self.data[addr & (self.size - 1)]

    def write_byte(self, addr: int, value: int) -> None:
        self.data[addr & (self.size - 1)] = value & 0xFF

    def read_word(self, addr: int) -> int:
        lo = self.read_byte(addr)
        hi = self.read_byte(addr + 1)
        return (hi << 8) | lo

    def write_word(self, addr: int, value: int) -> None:
        self.write_byte(addr, value & 0xFF)
        self.write_byte(addr + 1, (value >> 8) & 0xFF)