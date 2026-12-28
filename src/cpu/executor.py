from dataclasses import dataclass

from src.boot.sel import SelRegister
from src.cpu.memory import MemoryBus
from src.cpu.state import CpuState
from src.decoder.decode import DecodedInstruction, Operand, decode_at


@dataclass
class StepResult:
    inst: DecodedInstruction
    cycles: int
    halted: bool = False


def _set_nz(cpu: CpuState, value: int, byte_op: bool) -> None:
    mask = 0xFF if byte_op else 0xFFFF
    sign = 0x80 if byte_op else 0x8000
    val = value & mask
    n = 1 if (val & sign) else 0
    z = 1 if val == 0 else 0
    cpu.psw = (cpu.psw & ~0b1100) | (n << 3) | (z << 2)


def _set_c(cpu: CpuState, carry: bool) -> None:
    cpu.psw = (cpu.psw & ~1) | (1 if carry else 0)


def _set_v(cpu: CpuState, overflow: bool) -> None:
    cpu.psw = (cpu.psw & ~2) | (1 << 1 if overflow else 0)


def _get_flag(cpu: CpuState, bit: int) -> bool:
    return bool((cpu.psw >> bit) & 1)


def _resolve_read(cpu: CpuState, mem: MemoryBus, op: Operand, byte_op: bool, is_write_target: bool = False) -> tuple[int, int | None]:
    """Возвращает (значение, адрес_в_памяти_или_None_если_регистр)."""
    reg = op.reg
    mode = op.mode
    step_sz = 1 if (byte_op and reg not in (6, 7)) else 2

    if mode == 0:
        return (cpu.r[reg] & 0xFF) if byte_op else cpu.r[reg], None

    if mode == 1:
        addr = cpu.r[reg]
        val = mem.read_byte(addr) if byte_op else mem.read_word(addr)
        return val, addr

    if mode == 2:
        if reg == 7 and op.ext_word is not None:
            val = (op.ext_word & 0xFF) if byte_op else (op.ext_word & 0xFFFF)
            return val, None
        addr = cpu.r[reg]
        val = mem.read_byte(addr) if byte_op else mem.read_word(addr)
        if not is_write_target:
            cpu.r[reg] = (addr + step_sz) & 0xFFFF
        return val, addr

    if mode == 3:
        ptr = cpu.r[reg]
        addr = mem.read_word(ptr)
        if not is_write_target:
            cpu.r[reg] = (ptr + 2) & 0xFFFF
        val = mem.read_byte(addr) if byte_op else mem.read_word(addr)
        return val, addr

    if mode == 4:
        addr = (cpu.r[reg] - step_sz) & 0xFFFF
        if not is_write_target:
            cpu.r[reg] = addr
        val = mem.read_byte(addr) if byte_op else mem.read_word(addr)
        return val, addr

    if mode == 5:
        ptr = (cpu.r[reg] - 2) & 0xFFFF
        if not is_write_target:
            cpu.r[reg] = ptr
        addr = mem.read_word(ptr)
        val = mem.read_byte(addr) if byte_op else mem.read_word(addr)
        return val, addr

    if mode == 6:
        disp = op.ext_word or 0
        addr = (cpu.r[reg] + disp) & 0xFFFF
        val = mem.read_byte(addr) if byte_op else mem.read_word(addr)
        return val, addr

    if mode == 7:
        disp = op.ext_word or 0
        ptr = (cpu.r[reg] + disp) & 0xFFFF
        addr = mem.read_word(ptr)
        val = mem.read_byte(addr) if byte_op else mem.read_word(addr)
        return val, addr

    raise ValueError(f"Unsupported addressing mode: {mode}")


def _write_dst(cpu: CpuState, mem: MemoryBus, op: Operand, addr: int | None, value: int, byte_op: bool) -> None:
    if op.mode == 0:
        if byte_op:
            cpu.r[op.reg] = (cpu.r[op.reg] & ~0xFF) | (value & 0xFF)
        else:
            cpu.r[op.reg] = value & 0xFFFF
        return
    if addr is None:
        return
    if byte_op:
        mem.write_byte(addr, value & 0xFF)
    else:
        mem.write_word(addr, value & 0xFFFF)


def step(cpu: CpuState, mem: MemoryBus, sel: SelRegister) -> StepResult:
    if cpu.halted:
        inst = DecodedInstruction(opcode=0, mnemonic="HALT", size=0)
        return StepResult(inst=inst, cycles=0, halted=True)

    pc_start = cpu.pc
    inst = decode_at(mem, pc_start)
    cpu.pc = (pc_start + inst.size) & 0xFFFF
    mnem = inst.mnemonic

    if mnem == "NOP":
        return StepResult(inst=inst, cycles=(getattr(inst, "cycles", None) or 12))

    if mnem == "HALT":
        cpu.halted = True
        return StepResult(inst=inst, cycles=0, halted=True)

    # Очистка / установка флагов CC
    flag_ops = {
        "CLC": (0, False),
        "CLV": (1, False),
        "CLZ": (2, False),
        "CLN": (3, False),
        "SEC": (0, True),
        "SEV": (1, True),
        "SEZ": (2, True),
        "SEN": (3, True),
    }
    if mnem in flag_ops:
        bit, state = flag_ops[mnem]
        mask = 1 << bit
        cpu.psw = (cpu.psw | mask) if state else (cpu.psw & ~mask)
        return StepResult(inst=inst, cycles=(getattr(inst, "cycles", None) or 12))

    if mnem == "CCC":
        cpu.psw &= ~0xF
        return StepResult(inst=inst, cycles=(getattr(inst, "cycles", None) or 12))

    if mnem == "SCC":
        cpu.psw |= 0xF
        return StepResult(inst=inst, cycles=(getattr(inst, "cycles", None) or 12))

    # Ветвления
    if inst.branch_offset is not None and mnem != "SOB":
        c = _get_flag(cpu, 0)
        v = _get_flag(cpu, 1)
        z = _get_flag(cpu, 2)
        n = _get_flag(cpu, 3)
        cond = {
            "BR": True,
            "BNE": not z,
            "BEQ": z,
            "BPL": not n,
            "BMI": n,
            "BVC": not v,
            "BVS": v,
            "BHIS": not c,
            "BLO": c,
            "BGE": (n == v),
            "BLT": (n != v),
            "BGT": (not z) and (n == v),
            "BLE": z or (n != v),
            "BHI": (not c) and (not z),
            "BLOS": c or z,
        }.get(mnem, False)
        if cond:
            cpu.pc = (cpu.pc + inst.branch_offset * 2) & 0xFFFF
        return StepResult(inst=inst, cycles=(getattr(inst, "cycles", None) or 5))

    # Двухоперандные
    if mnem in ("MOV", "MOVB"):
        assert inst.src is not None and inst.dst is not None
        src_val, _ = _resolve_read(cpu, mem, inst.src, inst.byte_op, is_write_target=False)
        _, dst_addr = _resolve_read(cpu, mem, inst.dst, inst.byte_op, is_write_target=True)
        _write_dst(cpu, mem, inst.dst, dst_addr, src_val, inst.byte_op)
        _set_nz(cpu, src_val, inst.byte_op)
        _set_v(cpu, False)
        return StepResult(inst=inst, cycles=(getattr(inst, "cycles", None) or 5))

    if mnem == "ADD":
        assert inst.src is not None and inst.dst is not None
        s_val, _ = _resolve_read(cpu, mem, inst.src, False, is_write_target=False)
        d_val, dst_addr = _resolve_read(cpu, mem, inst.dst, False, is_write_target=True)
        total = s_val + d_val
        res = total & 0xFFFF
        _write_dst(cpu, mem, inst.dst, dst_addr, res, False)
        _set_nz(cpu, res, False)
        _set_c(cpu, total > 0xFFFF)
        _set_v(cpu, bool(((s_val ^ res) & (d_val ^ res)) & 0x8000))
        return StepResult(inst=inst, cycles=(getattr(inst, "cycles", None) or 5))

    if mnem == "SUB":
        assert inst.src is not None and inst.dst is not None
        s_val, _ = _resolve_read(cpu, mem, inst.src, False, is_write_target=False)
        d_val, dst_addr = _resolve_read(cpu, mem, inst.dst, False, is_write_target=True)
        diff = d_val - s_val
        res = diff & 0xFFFF
        _write_dst(cpu, mem, inst.dst, dst_addr, res, False)
        _set_nz(cpu, res, False)
        _set_c(cpu, diff < 0)
        _set_v(cpu, bool(((d_val ^ s_val) & (d_val ^ res)) & 0x8000))
        return StepResult(inst=inst, cycles=(getattr(inst, "cycles", None) or 5))

    if mnem in ("CMP", "CMPB"):
        assert inst.src is not None and inst.dst is not None
        s_val, _ = _resolve_read(cpu, mem, inst.src, inst.byte_op, is_write_target=False)
        d_val, _ = _resolve_read(cpu, mem, inst.dst, inst.byte_op, is_write_target=False)
        diff = d_val - s_val
        mask = 0xFF if inst.byte_op else 0xFFFF
        sign = 0x80 if inst.byte_op else 0x8000
        res = diff & mask
        _set_nz(cpu, res, inst.byte_op)
        _set_c(cpu, diff < 0)
        _set_v(cpu, bool(((d_val ^ s_val) & (d_val ^ res)) & sign))
        return StepResult(inst=inst, cycles=(getattr(inst, "cycles", None) or 5))

    # Однооперандные
    if mnem in ("CLR", "CLRB"):
        assert inst.dst is not None
        _, dst_addr = _resolve_read(cpu, mem, inst.dst, inst.byte_op, is_write_target=True)
        _write_dst(cpu, mem, inst.dst, dst_addr, 0, inst.byte_op)
        cpu.psw = (cpu.psw & ~0xF) | 0b0100  # Z=1
        return StepResult(inst=inst, cycles=(getattr(inst, "cycles", None) or 5))

    if mnem in ("INC", "INCB"):
        assert inst.dst is not None
        val, dst_addr = _resolve_read(cpu, mem, inst.dst, inst.byte_op, is_write_target=True)
        mask = 0xFF if inst.byte_op else 0xFFFF
        sign = 0x80 if inst.byte_op else 0x8000
        res = (val + 1) & mask
        _write_dst(cpu, mem, inst.dst, dst_addr, res, inst.byte_op)
        _set_nz(cpu, res, inst.byte_op)
        _set_v(cpu, val == (sign - 1))
        return StepResult(inst=inst, cycles=(getattr(inst, "cycles", None) or 5))

    if mnem in ("DEC", "DECB"):
        assert inst.dst is not None
        val, dst_addr = _resolve_read(cpu, mem, inst.dst, inst.byte_op, is_write_target=True)
        mask = 0xFF if inst.byte_op else 0xFFFF
        sign = 0x80 if inst.byte_op else 0x8000
        res = (val - 1) & mask
        _write_dst(cpu, mem, inst.dst, dst_addr, res, inst.byte_op)
        _set_nz(cpu, res, inst.byte_op)
        _set_v(cpu, val == sign)
        return StepResult(inst=inst, cycles=(getattr(inst, "cycles", None) or 5))

    if mnem in ("TST", "TSTB"):
        assert inst.dst is not None
        val, _ = _resolve_read(cpu, mem, inst.dst, inst.byte_op, is_write_target=False)
        _set_nz(cpu, val, inst.byte_op)
        cpu.psw &= ~0b0011  # V=0, C=0
        return StepResult(inst=inst, cycles=(getattr(inst, "cycles", None) or 5))

    # Спецкоманды 1806ВМ2 (базовый хук для трассировки/монитора)
    if mnem in ("ПУСК", "ШАГ", "ЧПТ", "ЧЧП", "ЧКСК", "ЧКСП", "ЗЧП", "ЗКСК", "ЗКСП"):
        sel.write(inst.opcode)
        return StepResult(inst=inst, cycles=(getattr(inst, "cycles", None) or 12))

    # Накопление тактов можно вынести в обёртку цикла или оставить в вызывающем коде
    raise NotImplementedError(f"Execution not implemented for {mnem} (0o{inst.opcode:o})")