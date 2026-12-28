from dataclasses import dataclass, field


@dataclass
class CpuState:
    r: list[int] = field(default_factory=lambda: [0] * 8)
    psw: int = 0
    cycles: int = 0
    halted: bool = False

    @property
    def sp(self) -> int:
        return self.r[6]

    @sp.setter
    def sp(self, value: int) -> None:
        self.r[6] = value & 0xFFFF

    @property
    def pc(self) -> int:
        return self.r[7]

    @pc.setter
    def pc(self, value: int) -> None:
        self.r[7] = value & 0xFFFF