from pathlib import Path
from dataclasses import dataclass

from src.boot.sel import SelRegister
from src.cpu.executor import _push_word, step
from src.cpu.memory import MemoryBus
from src.cpu.state import CpuState
from src.io.bus import IoBus


@dataclass
class RunStats:
    steps: int = 0
    interrupts: int = 0
    halted: bool = False


def deliver_interrupts(cpu: CpuState, mem: MemoryBus, io: IoBus) -> bool:
    priority = (cpu.psw >> 5) & 0b111
    irq = io.pop_interrupt(priority)
    if irq is None:
        return False

    old_pc = cpu.pc
    old_psw = cpu.psw
    new_pc = mem.read_word(irq.vector)
    new_psw = mem.read_word((irq.vector + 2) & 0xFFFF)

    _push_word(cpu, mem, old_psw)
    _push_word(cpu, mem, old_pc)
    cpu.pc = new_pc
    cpu.psw = new_psw
    cpu.halted = False
    cpu.cycles += 67
    return True


def run_until_halt(
    cpu: CpuState,
    mem: MemoryBus,
    sel: SelRegister,
    io: IoBus,
    max_steps: int = 100000,
    clock_period: int = 10000,
) -> RunStats:
    mem.io = io
    stats = RunStats()

    while stats.steps < max_steps:
        if deliver_interrupts(cpu, mem, io):
            stats.interrupts += 1

        if cpu.halted:
            stats.halted = True
            break

        res = step(cpu, mem, sel)
        stats.steps += 1
        io.step_clocks(res.cycles, period_cycles=clock_period)

        if res.halted:
            stats.halted = True
            break

    return stats

def boot_disk_image(image_path, load_addr=0o001000, block_size=512):
    raw = Path(image_path).read_bytes()
    io = IoBus()
    io.disk.load_image(raw, block_size=block_size)
    mem = MemoryBus(io=io)
    cpu = CpuState()
    sel = SelRegister()
    if hasattr(sel, 'clear'):
        sel.clear()
    elif hasattr(sel, 'value'):
        sel.value = 0
    try:
        from src.boot import bootstrap as _boot
        _boot(cpu, mem, sel)
    except (ImportError, AttributeError):
        pass
    block = io.disk.read_block(0, block_size=block_size)
    for off in range(0, len(block), 2):
        word = block[off] | (block[off + 1] << 8)
        mem.write_word((load_addr + off) & 0xFFFF, word)
    cpu.pc = load_addr & 0xFFFF
    cpu.sp = 0o000500
    return cpu, mem, sel, io
