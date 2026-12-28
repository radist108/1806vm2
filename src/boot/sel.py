from dataclasses import dataclass


@dataclass
class SelRegister:
    value: int = 0

    def read(self) -> int:
        return self.value & 0xFFFF

    def write(self, val: int) -> None:
        self.value = val & 0xFFFF


def bootstrap(cpu, memory, sel: SelRegister, reset_vector: int = 0o177776) -> None:
    """Базовый старт: загрузка PC и PSW из вектора сброса (заглушка до сверки с docs)."""
    cpu.pc = memory.read_word(reset_vector)
    cpu.psw = memory.read_word((reset_vector + 2) & 0xFFFF)
    cpu.halted = False
    sel.write(0)