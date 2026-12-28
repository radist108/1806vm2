from dataclasses import dataclass, field


@dataclass
class PendingInterrupt:
    vector: int
    priority: int = 4
    source: str = ""


@dataclass
class DL11Console:
    """Консольный интерфейс DL11/KL11 (177560-177566)."""
    base: int = 0o177560
    rcsr: int = 0
    rbuf: int = 0
    xcsr: int = 0o200  # Ready по умолчанию
    xbuf: int = 0
    tx_log: list[int] = field(default_factory=list)
    irq_pending: bool = False

    def handles(self, addr: int) -> bool:
        return self.base <= (addr & 0xFFFE) <= self.base + 6

    def feed_rx(self, byte: int) -> PendingInterrupt | None:
        self.rbuf = byte & 0x7F
        self.rcsr |= 0o200  # Done
        if self.rcsr & 0o100:  # IE
            self.irq_pending = True
            return PendingInterrupt(vector=0o000060, priority=4, source="DL11_RX")
        return None

    def read_word(self, addr: int) -> int:
        off = (addr & 0xFFFE) - self.base
        if off == 0:
            return self.rcsr & 0xFFFF
        if off == 2:
            val = self.rbuf & 0xFF
            self.rcsr &= ~0o200
            return val
        if off == 4:
            return self.xcsr & 0xFFFF
        if off == 6:
            return self.xbuf & 0xFF
        return 0

    def write_word(self, addr: int, value: int) -> PendingInterrupt | None:
        off = (addr & 0xFFFE) - self.base
        if off == 0:
            self.rcsr = (self.rcsr & ~0o100) | (value & 0o100)
        elif off == 4:
            self.xcsr = (self.xcsr & ~0o100) | (value & 0o100)
            if (self.xcsr & 0o100) and (self.xcsr & 0o200):
                self.irq_pending = True
                return PendingInterrupt(vector=0o000064, priority=4, source="DL11_TX")
        elif off == 6:
            b = value & 0xFF
            self.xbuf = b
            self.tx_log.append(b)
            self.xcsr |= 0o200
            if self.xcsr & 0o100:
                self.irq_pending = True
                return PendingInterrupt(vector=0o000064, priority=4, source="DL11_TX")
        return None


@dataclass
class KW11LClock:
    """Системный таймер KW11-L (177546)."""
    addr: int = 0o177546
    csr: int = 0
    ticks: int = 0

    def handles(self, addr: int) -> bool:
        return (addr & 0xFFFE) == self.addr

    def read_word(self, addr: int) -> int:
        return self.csr & 0xFFFF

    def write_word(self, addr: int, value: int) -> None:
        self.csr = (self.csr & ~0o100) | (value & 0o100)
        if not (value & 0o200):
            self.csr &= ~0o200

    def tick(self, cycles: int, period_cycles: int = 10000) -> PendingInterrupt | None:
        self.ticks += cycles
        if self.ticks >= period_cycles:
            self.ticks -= period_cycles
            self.csr |= 0o200
            if self.csr & 0o100:
                return PendingInterrupt(vector=0o000100, priority=6, source="KW11L")
        return None


@dataclass
class DY11Disk:
    """Контроллер гибких дисков DY11 (177170-177172)."""
    base: int = 0o177170
    csr: int = 0o200
    dbuf: int = 0
    sectors: dict[int, bytes] = field(default_factory=dict)

    def handles(self, addr: int) -> bool:
        return self.base <= (addr & 0xFFFE) <= self.base + 2

    def read_word(self, addr: int) -> int:
        off = (addr & 0xFFFE) - self.base
        if off == 0:
            return self.csr & 0xFFFF
        return self.dbuf & 0xFFFF

    def write_word(self, addr: int, value: int) -> PendingInterrupt | None:
        off = (addr & 0xFFFE) - self.base
        if off == 0:
            self.csr = (value & 0xFFFF) | 0o200
            if self.csr & 0o100:
                return PendingInterrupt(vector=0o000264, priority=5, source="DY11")
        else:
            self.dbuf = value & 0xFFFF
        return None

    def load_image(self, data: bytes, block_size: int = 512) -> None:
        self.sectors.clear()
        total = (len(data) + block_size - 1) // block_size
        for blk in range(total):
            chunk = data[blk * block_size : (blk + 1) * block_size]
            self.sectors[blk] = chunk + bytes(block_size - len(chunk))

    def read_block(self, block: int, block_size: int = 512) -> bytes:
        return self.sectors.get(block, bytes(block_size))

    def write_block(self, block: int, data: bytes, block_size: int = 512) -> None:
        chunk = data[:block_size]
        self.sectors[block] = chunk + bytes(block_size - len(chunk))

@dataclass
class IoBus:
    console: DL11Console = field(default_factory=DL11Console)
    clock: KW11LClock = field(default_factory=KW11LClock)
    disk: DY11Disk = field(default_factory=DY11Disk)
    irq_queue: list[PendingInterrupt] = field(default_factory=list)

    def is_io_addr(self, addr: int) -> bool:
        a = addr & 0xFFFF
        return a >= 0o160000

    def read_word(self, addr: int) -> int:
        a = addr & 0xFFFE
        if self.console.handles(a):
            return self.console.read_word(a)
        if self.clock.handles(a):
            return self.clock.read_word(a)
        if self.disk.handles(a):
            return self.disk.read_word(a)
        return 0

    def write_word(self, addr: int, value: int) -> None:
        a = addr & 0xFFFE
        v = value & 0xFFFF
        irq = None
        if self.console.handles(a):
            irq = self.console.write_word(a, v)
        elif self.clock.handles(a):
            self.clock.write_word(a, v)
        elif self.disk.handles(a):
            irq = self.disk.write_word(a, v)
        if irq is not None:
            self.irq_queue.append(irq)

    def feed_console_rx(self, byte: int) -> None:
        irq = self.console.feed_rx(byte)
        if irq is not None:
            self.irq_queue.append(irq)

    def step_clocks(self, cycles: int, period_cycles: int = 10000) -> None:
        irq = self.clock.tick(cycles, period_cycles=period_cycles)
        if irq is not None:
            self.irq_queue.append(irq)

    def pop_interrupt(self, cpu_priority: int) -> PendingInterrupt | None:
        eligible = [i for i, item in enumerate(self.irq_queue) if item.priority > cpu_priority]
        if not eligible:
            return None
        best_idx = max(eligible, key=lambda i: self.irq_queue[i].priority)
        return self.irq_queue.pop(best_idx)
