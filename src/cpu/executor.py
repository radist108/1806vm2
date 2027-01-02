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


def _push_word(cpu: CpuState, mem: MemoryBus, value: int) -> None:
    cpu.sp = (cpu.sp - 2) & 0xFFFF
    mem.write_word(cpu.sp, value & 0xFFFF)


def _pop_word(cpu: CpuState, mem: MemoryBus) -> int:
    val = mem.read_word(cpu.sp)
    cpu.sp = (cpu.sp + 2) & 0xFFFF
    return val


def _resolve_read(
    cpu: CpuState,
    mem: MemoryBus,
    op: Operand,
    byte_op: bool,
    is_write_target: bool = False,
) -> tuple[int, int | None]:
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
        if reg == 7 and op.ext_word is not None:
            addr = op.ext_word & 0xFFFF
            val = mem.read_byte(addr) if byte_op else mem.read_word(addr)
            return val, addr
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


def _effective_addr(cpu: CpuState, mem: MemoryBus, op: Operand) -> int:
    reg = op.reg
    mode = op.mode
    if mode == 1:
        return cpu.r[reg]
    if mode == 2:
        if reg == 7 and op.ext_word is not None:
            return op.ext_word & 0xFFFF
        addr = cpu.r[reg]
        cpu.r[reg] = (addr + 2) & 0xFFFF
        return addr
    if mode == 3:
        if reg == 7 and op.ext_word is not None:
            return op.ext_word & 0xFFFF
        ptr = cpu.r[reg]
        addr = mem.read_word(ptr)
        cpu.r[reg] = (ptr + 2) & 0xFFFF
        return addr
    if mode == 4:
        addr = (cpu.r[reg] - 2) & 0xFFFF
        cpu.r[reg] = addr
        return addr
    if mode == 5:
        ptr = (cpu.r[reg] - 2) & 0xFFFF
        cpu.r[reg] = ptr
        return mem.read_word(ptr)
    if mode == 6:
        return (cpu.r[reg] + (op.ext_word or 0)) & 0xFFFF
    if mode == 7:
        ptr = (cpu.r[reg] + (op.ext_word or 0)) & 0xFFFF
        return mem.read_word(ptr)
    raise ValueError(f"Unsupported addressing mode for EA: {mode}")


def _write_dst(
    cpu: CpuState,
    mem: MemoryBus,
    op: Operand,
    addr: int | None,
    value: int,
    byte_op: bool,
) -> None:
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


def _finish(cpu: CpuState, inst: DecodedInstruction, cycles: int, halted: bool = False) -> StepResult:
    cpu.cycles += cycles
    return StepResult(inst=inst, cycles=cycles, halted=halted)


def _trap_vector(cpu: CpuState, mem: MemoryBus, vector: int, cycles: int) -> StepResult:
    old_pc = cpu.pc
    old_psw = cpu.psw
    new_pc = mem.read_word(vector)
    new_psw = mem.read_word((vector + 2) & 0xFFFF)
    _push_word(cpu, mem, old_psw)
    _push_word(cpu, mem, old_pc)
    cpu.pc = new_pc
    cpu.psw = new_psw
    inst = DecodedInstruction(opcode=vector, mnemonic="VECTOR", size=0)
    cpu.cycles += cycles
    return StepResult(inst=inst, cycles=cycles, halted=False)


def _s16(val: int) -> int:
    val &= 0xFFFF
    return val - 0x10000 if val & 0x8000 else val


def _s32(val: int) -> int:
    val &= 0xFFFFFFFF
    return val - 0x100000000 if val & 0x80000000 else val


def _shift_count(val: int) -> int:
    # 6-битовое знаковое смещение (-32..+31) для ASH / ASHC
    v = val & 0x3F
    return v - 0x40 if v & 0x20 else v


def step(cpu: CpuState, mem: MemoryBus, sel: SelRegister) -> StepResult:
    if cpu.halted:
        inst = DecodedInstruction(opcode=0, mnemonic="HALT", size=0)
        return StepResult(inst=inst, cycles=0, halted=True)

    pc_start = cpu.pc
    inst = decode_at(mem, pc_start)
    cpu.pc = (pc_start + inst.size) & 0xFFFF
    mnem = inst.mnemonic
    base_cycles = getattr(inst, "cycles", None)

    if mnem == "NOP":
        return _finish(cpu, inst, base_cycles or 12)

    if mnem == "HALT":
        cpu.halted = True
        return _finish(cpu, inst, 0, halted=True)

    if mnem == "WAIT":
        return _finish(cpu, inst, 0, halted=False)

    if mnem == "RESET":
        sel.write(0)
        return _finish(cpu, inst, base_cycles or 526)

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
        return _finish(cpu, inst, base_cycles or 12)

    if mnem == "CCC":
        cpu.psw &= ~0xF
        return _finish(cpu, inst, base_cycles or 12)

    if mnem == "SCC":
        cpu.psw |= 0xF
        return _finish(cpu, inst, base_cycles or 12)

    if mnem == "SOB":
        assert inst.src is not None and inst.branch_offset is not None
        reg = inst.src.reg
        cpu.r[reg] = (cpu.r[reg] - 1) & 0xFFFF
        if cpu.r[reg] != 0:
            cpu.pc = (cpu.pc + inst.branch_offset * 2) & 0xFFFF
        return _finish(cpu, inst, base_cycles or 8)

    if inst.branch_offset is not None:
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
        return _finish(cpu, inst, base_cycles or 5)

    if mnem == "JMP":
        assert inst.dst is not None
        cpu.pc = _effective_addr(cpu, mem, inst.dst)
        return _finish(cpu, inst, base_cycles or 21)

    if mnem == "JSR":
        assert inst.src is not None and inst.dst is not None
        reg = inst.src.reg
        target = _effective_addr(cpu, mem, inst.dst)
        _push_word(cpu, mem, cpu.r[reg])
        cpu.r[reg] = cpu.pc
        cpu.pc = target
        return _finish(cpu, inst, base_cycles or 33)

    if mnem == "RTS":
        assert inst.dst is not None
        reg = inst.dst.reg
        cpu.pc = cpu.r[reg]
        cpu.r[reg] = _pop_word(cpu, mem)
        return _finish(cpu, inst, base_cycles or 26)

    if mnem in ("RTI", "RTT"):
        cpu.pc = _pop_word(cpu, mem)
        cpu.psw = _pop_word(cpu, mem)
        return _finish(cpu, inst, base_cycles or 43)

    if mnem == "EMT":
        res = _trap_vector(cpu, mem, 0o000030, base_cycles or 67)
        res.inst = inst
        return res

    if mnem == "TRAP":
        res = _trap_vector(cpu, mem, 0o000034, base_cycles or 67)
        res.inst = inst
        return res

    if mnem == "IOT":
        res = _trap_vector(cpu, mem, 0o000020, base_cycles or 67)
        res.inst = inst
        return res

    if mnem == "BPT":
        res = _trap_vector(cpu, mem, 0o000014, base_cycles or 67)
        res.inst = inst
        return res

    if mnem == "MFPS":
        assert inst.dst is not None
        byte_val = cpu.psw & 0xFF
        sign_ext = (byte_val - 0x100) & 0xFFFF if (byte_val & 0x80) else byte_val
        if inst.dst.mode == 0:
            cpu.r[inst.dst.reg] = sign_ext
        else:
            _, dst_addr = _resolve_read(cpu, mem, inst.dst, True, is_write_target=True)
            _write_dst(cpu, mem, inst.dst, dst_addr, byte_val, True)
        _set_nz(cpu, byte_val, True)
        _set_v(cpu, False)
        return _finish(cpu, inst, base_cycles or 5)

    if mnem == "MTPS":
        assert inst.dst is not None
        val, _ = _resolve_read(cpu, mem, inst.dst, True, is_write_target=False)
        cpu.psw = (cpu.psw & ~0xFF) | (val & 0xFF)
        return _finish(cpu, inst, base_cycles or 12)

    if mnem == "XOR":
        assert inst.src is not None and inst.dst is not None
        r_val = cpu.r[inst.src.reg]
        d_val, dst_addr = _resolve_read(cpu, mem, inst.dst, False, is_write_target=True)
        res = (r_val ^ d_val) & 0xFFFF
        _write_dst(cpu, mem, inst.dst, dst_addr, res, False)
        _set_nz(cpu, res, False)
        _set_v(cpu, False)
        return _finish(cpu, inst, base_cycles or 5)

    if mnem in ("MOV", "MOVB"):
        assert inst.src is not None and inst.dst is not None
        src_val, _ = _resolve_read(cpu, mem, inst.src, inst.byte_op, is_write_target=False)
        _, dst_addr = _resolve_read(cpu, mem, inst.dst, inst.byte_op, is_write_target=True)
        if inst.byte_op and inst.dst.mode == 0:
            val_to_write = (src_val - 0x100) & 0xFFFF if (src_val & 0x80) else (src_val & 0xFF)
            cpu.r[inst.dst.reg] = val_to_write
            _set_nz(cpu, val_to_write, False)
        else:
            _write_dst(cpu, mem, inst.dst, dst_addr, src_val, inst.byte_op)
            _set_nz(cpu, src_val, inst.byte_op)
        _set_v(cpu, False)
        return _finish(cpu, inst, base_cycles or 5)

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
        return _finish(cpu, inst, base_cycles or 5)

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
        return _finish(cpu, inst, base_cycles or 5)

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
        return _finish(cpu, inst, base_cycles or 5)

    if mnem in ("BIT", "BITB"):
        assert inst.src is not None and inst.dst is not None
        s_val, _ = _resolve_read(cpu, mem, inst.src, inst.byte_op, is_write_target=False)
        d_val, _ = _resolve_read(cpu, mem, inst.dst, inst.byte_op, is_write_target=False)
        _set_nz(cpu, s_val & d_val, inst.byte_op)
        _set_v(cpu, False)
        return _finish(cpu, inst, base_cycles or 5)

    if mnem in ("BIC", "BICB"):
        assert inst.src is not None and inst.dst is not None
        s_val, _ = _resolve_read(cpu, mem, inst.src, inst.byte_op, is_write_target=False)
        d_val, dst_addr = _resolve_read(cpu, mem, inst.dst, inst.byte_op, is_write_target=True)
        res = d_val & ~s_val
        _write_dst(cpu, mem, inst.dst, dst_addr, res, inst.byte_op)
        _set_nz(cpu, res, inst.byte_op)
        _set_v(cpu, False)
        return _finish(cpu, inst, base_cycles or 5)

    if mnem in ("BIS", "BISB"):
        assert inst.src is not None and inst.dst is not None
        s_val, _ = _resolve_read(cpu, mem, inst.src, inst.byte_op, is_write_target=False)
        d_val, dst_addr = _resolve_read(cpu, mem, inst.dst, inst.byte_op, is_write_target=True)
        res = d_val | s_val
        _write_dst(cpu, mem, inst.dst, dst_addr, res, inst.byte_op)
        _set_nz(cpu, res, inst.byte_op)
        _set_v(cpu, False)
        return _finish(cpu, inst, base_cycles or 5)

    if mnem in ("CLR", "CLRB"):
        assert inst.dst is not None
        _, dst_addr = _resolve_read(cpu, mem, inst.dst, inst.byte_op, is_write_target=True)
        _write_dst(cpu, mem, inst.dst, dst_addr, 0, inst.byte_op)
        cpu.psw = (cpu.psw & ~0xF) | 0b0100
        return _finish(cpu, inst, base_cycles or 5)

    if mnem in ("INC", "INCB"):
        assert inst.dst is not None
        val, dst_addr = _resolve_read(cpu, mem, inst.dst, inst.byte_op, is_write_target=True)
        mask = 0xFF if inst.byte_op else 0xFFFF
        sign = 0x80 if inst.byte_op else 0x8000
        res = (val + 1) & mask
        _write_dst(cpu, mem, inst.dst, dst_addr, res, inst.byte_op)
        _set_nz(cpu, res, inst.byte_op)
        _set_v(cpu, val == (sign - 1))
        return _finish(cpu, inst, base_cycles or 5)

    if mnem in ("DEC", "DECB"):
        assert inst.dst is not None
        val, dst_addr = _resolve_read(cpu, mem, inst.dst, inst.byte_op, is_write_target=True)
        mask = 0xFF if inst.byte_op else 0xFFFF
        sign = 0x80 if inst.byte_op else 0x8000
        res = (val - 1) & mask
        _write_dst(cpu, mem, inst.dst, dst_addr, res, inst.byte_op)
        _set_nz(cpu, res, inst.byte_op)
        _set_v(cpu, val == sign)
        return _finish(cpu, inst, base_cycles or 5)

    if mnem in ("TST", "TSTB"):
        assert inst.dst is not None
        val, _ = _resolve_read(cpu, mem, inst.dst, inst.byte_op, is_write_target=False)
        _set_nz(cpu, val, inst.byte_op)
        cpu.psw &= ~0b0011
        return _finish(cpu, inst, base_cycles or 5)

    if mnem in ("COM", "COMB"):
        assert inst.dst is not None
        val, dst_addr = _resolve_read(cpu, mem, inst.dst, inst.byte_op, is_write_target=True)
        mask = 0xFF if inst.byte_op else 0xFFFF
        res = (~val) & mask
        _write_dst(cpu, mem, inst.dst, dst_addr, res, inst.byte_op)
        _set_nz(cpu, res, inst.byte_op)
        _set_v(cpu, False)
        _set_c(cpu, True)
        return _finish(cpu, inst, base_cycles or 5)

    if mnem in ("NEG", "NEGB"):
        assert inst.dst is not None
        val, dst_addr = _resolve_read(cpu, mem, inst.dst, inst.byte_op, is_write_target=True)
        mask = 0xFF if inst.byte_op else 0xFFFF
        sign = 0x80 if inst.byte_op else 0x8000
        res = (-val) & mask
        _write_dst(cpu, mem, inst.dst, dst_addr, res, inst.byte_op)
        _set_nz(cpu, res, inst.byte_op)
        _set_v(cpu, res == sign)
        _set_c(cpu, res != 0)
        return _finish(cpu, inst, base_cycles or 5)

    if mnem == "SWAB":
        assert inst.dst is not None
        val, dst_addr = _resolve_read(cpu, mem, inst.dst, False, is_write_target=True)
        res = ((val & 0xFF) << 8) | ((val >> 8) & 0xFF)
        _write_dst(cpu, mem, inst.dst, dst_addr, res, False)
        _set_nz(cpu, res & 0xFF, True)
        _set_v(cpu, False)
        _set_c(cpu, False)
        return _finish(cpu, inst, base_cycles or 5)

    if mnem == "SXT":
        assert inst.dst is not None
        _, dst_addr = _resolve_read(cpu, mem, inst.dst, False, is_write_target=True)
        n = _get_flag(cpu, 3)
        res = 0xFFFF if n else 0x0000
        _write_dst(cpu, mem, inst.dst, dst_addr, res, False)
        cpu.psw = (cpu.psw & ~0b1010) | (0b1000 if n else 0)
        return _finish(cpu, inst, base_cycles or 5)

    if mnem in ("ПУСК", "ШАГ", "ЧПТ", "ЧЧП", "ЧКСК", "ЧКСП", "ЗЧП", "ЗКСК", "ЗКСП"):
        sel.write(inst.opcode)
        return _finish(cpu, inst, base_cycles or 12)

    if mnem == "MUL":
        assert inst.src is not None and inst.dst is not None
        r_reg = inst.src.reg
        r_val = _s16(cpu.r[r_reg])
        d_val, _ = _resolve_read(cpu, mem, inst.dst, False, is_write_target=False)
        prod = r_val * _s16(d_val)
        cpu.r[r_reg] = (prod >> 16) & 0xFFFF
        cpu.r[r_reg | 1] = prod & 0xFFFF
        _set_nz(cpu, prod >> 16, False)
        _set_v(cpu, False)
        _set_c(cpu, prod < -0x8000 or prod > 0x7FFF)
        return _finish(cpu, inst, base_cycles or 88)

    if mnem == "DIV":
        assert inst.src is not None and inst.dst is not None
        r_reg = inst.src.reg
        divisor, _ = _resolve_read(cpu, mem, inst.dst, False, is_write_target=False)
        div_s = _s16(divisor)
        dividend = (cpu.r[r_reg] << 16) | cpu.r[r_reg | 1]
        divd_s = _s32(dividend)
        if div_s == 0:
            cpu.psw = (cpu.psw & ~0xF) | 0b0101  # V=1, C=1
            return _finish(cpu, inst, base_cycles or 124)
        quot = int(divd_s / div_s)
        rem = divd_s - quot * div_s
        if quot < -0x8000 or quot > 0x7FFF:
            _set_v(cpu, True)
            _set_c(cpu, False)
            return _finish(cpu, inst, base_cycles or 124)
        cpu.r[r_reg] = quot & 0xFFFF
        cpu.r[r_reg | 1] = rem & 0xFFFF
        _set_nz(cpu, quot, False)
        _set_v(cpu, False)
        _set_c(cpu, False)
        return _finish(cpu, inst, base_cycles or 124)

    if mnem == "ASH":
        assert inst.src is not None and inst.dst is not None
        r_reg = inst.src.reg
        cnt_raw, _ = _resolve_read(cpu, mem, inst.dst, False, is_write_target=False)
        cnt = _shift_count(cnt_raw)
        n_cycles = 16 + 4 * abs(cnt)
        val = _s16(cpu.r[r_reg])
        carry = False
        if cnt > 0:
            shifted = val << cnt
            carry = bool((shifted >> 16) & 1)
            res = shifted & 0xFFFF
            ovf = ((shifted ^ val) & 0x8000) != 0
        elif cnt < 0:
            shift_r = -cnt
            if shift_r >= 16:
                carry = val < 0
                res = 0xFFFF if val < 0 else 0
            else:
                carry = bool((val >> (shift_r - 1)) & 1)
                res = (val >> shift_r) & 0xFFFF
            ovf = False
        else:
            res = val & 0xFFFF
            ovf = False
        cpu.r[r_reg] = res
        _set_nz(cpu, res, False)
        _set_v(cpu, ovf)
        _set_c(cpu, carry)
        return _finish(cpu, inst, base_cycles or n_cycles)

    if mnem == "ASHC":
        assert inst.src is not None and inst.dst is not None
        r_reg = inst.src.reg
        r_hi = r_reg & ~1
        r_lo = r_hi | 1
        cnt_raw, _ = _resolve_read(cpu, mem, inst.dst, False, is_write_target=False)
        cnt = _shift_count(cnt_raw)
        n_cycles = 24 + 4 * abs(cnt)
        val = _s32((cpu.r[r_hi] << 16) | cpu.r[r_lo])
        carry = False
        if cnt > 0:
            shifted = val << cnt
            carry = bool((shifted >> 32) & 1)
            res = shifted & 0xFFFFFFFF
            ovf = ((shifted ^ val) & 0x80000000) != 0
        elif cnt < 0:
            shift_r = -cnt
            if shift_r >= 32:
                carry = val < 0
                res = 0xFFFFFFFF if val < 0 else 0
            else:
                carry = bool((val >> (shift_r - 1)) & 1)
                res = (val >> shift_r) & 0xFFFFFFFF
            ovf = False
        else:
            res = val & 0xFFFFFFFF
            ovf = False
        cpu.r[r_hi] = (res >> 16) & 0xFFFF
        cpu.r[r_lo] = res & 0xFFFF
        n = 1 if (res & 0x80000000) else 0
        z = 1 if res == 0 else 0
        cpu.psw = (cpu.psw & ~0b1111) | (n << 3) | (z << 2) | (1 << 1 if ovf else 0) | (1 if carry else 0)
        return _finish(cpu, inst, base_cycles or n_cycles)

    if mnem in ("ASL", "ASLB"):
        assert inst.dst is not None
        val, dst_addr = _resolve_read(cpu, mem, inst.dst, inst.byte_op, is_write_target=True)
        mask = 0xFF if inst.byte_op else 0xFFFF
        sign = 0x80 if inst.byte_op else 0x8000
        carry = bool(val & sign)
        res = (val << 1) & mask
        _write_dst(cpu, mem, inst.dst, dst_addr, res, inst.byte_op)
        _set_nz(cpu, res, inst.byte_op)
        _set_c(cpu, carry)
        _set_v(cpu, carry != bool(res & sign))
        return _finish(cpu, inst, base_cycles or 5)

    if mnem in ("ASR", "ASRB"):
        assert inst.dst is not None
        val, dst_addr = _resolve_read(cpu, mem, inst.dst, inst.byte_op, is_write_target=True)
        mask = 0xFF if inst.byte_op else 0xFFFF
        sign = 0x80 if inst.byte_op else 0x8000
        carry = bool(val & 1)
        sval = (val - (mask + 1)) if (val & sign) else val
        res = (sval >> 1) & mask
        _write_dst(cpu, mem, inst.dst, dst_addr, res, inst.byte_op)
        _set_nz(cpu, res, inst.byte_op)
        _set_c(cpu, carry)
        _set_v(cpu, carry != bool(res & sign))
        return _finish(cpu, inst, base_cycles or 5)

    if mnem in ("ROL", "ROLB"):
        assert inst.dst is not None
        val, dst_addr = _resolve_read(cpu, mem, inst.dst, inst.byte_op, is_write_target=True)
        mask = 0xFF if inst.byte_op else 0xFFFF
        sign = 0x80 if inst.byte_op else 0x8000
        old_c = 1 if _get_flag(cpu, 0) else 0
        carry = bool(val & sign)
        res = ((val << 1) | old_c) & mask
        _write_dst(cpu, mem, inst.dst, dst_addr, res, inst.byte_op)
        _set_nz(cpu, res, inst.byte_op)
        _set_c(cpu, carry)
        _set_v(cpu, carry != bool(res & sign))
        return _finish(cpu, inst, base_cycles or 5)

    if mnem in ("ROR", "RORB"):
        assert inst.dst is not None
        val, dst_addr = _resolve_read(cpu, mem, inst.dst, inst.byte_op, is_write_target=True)
        mask = 0xFF if inst.byte_op else 0xFFFF
        sign = 0x80 if inst.byte_op else 0x8000
        old_c = sign if _get_flag(cpu, 0) else 0
        carry = bool(val & 1)
        res = ((val >> 1) | old_c) & mask
        _write_dst(cpu, mem, inst.dst, dst_addr, res, inst.byte_op)
        _set_nz(cpu, res, inst.byte_op)
        _set_c(cpu, carry)
        _set_v(cpu, carry != bool(res & sign))
        return _finish(cpu, inst, base_cycles or 5)

    if mnem in ("ADC", "ADCB"):
        assert inst.dst is not None
        val, dst_addr = _resolve_read(cpu, mem, inst.dst, inst.byte_op, is_write_target=True)
        mask = 0xFF if inst.byte_op else 0xFFFF
        sign = 0x80 if inst.byte_op else 0x8000
        carry_in = 1 if _get_flag(cpu, 0) else 0
        total = val + carry_in
        res = total & mask
        _write_dst(cpu, mem, inst.dst, dst_addr, res, inst.byte_op)
        _set_nz(cpu, res, inst.byte_op)
        _set_c(cpu, total > mask)
        _set_v(cpu, val == (sign - 1) and carry_in == 1)
        return _finish(cpu, inst, base_cycles or 5)

    if mnem in ("SBC", "SBCB"):
        assert inst.dst is not None
        val, dst_addr = _resolve_read(cpu, mem, inst.dst, inst.byte_op, is_write_target=True)
        mask = 0xFF if inst.byte_op else 0xFFFF
        sign = 0x80 if inst.byte_op else 0x8000
        borrow_in = 1 if _get_flag(cpu, 0) else 0
        res = (val - borrow_in) & mask
        _write_dst(cpu, mem, inst.dst, dst_addr, res, inst.byte_op)
        _set_nz(cpu, res, inst.byte_op)
        _set_c(cpu, val < borrow_in)
        _set_v(cpu, val == sign and borrow_in == 1)
        return _finish(cpu, inst, base_cycles or 5)

    if mnem == "MARK":
        nn = inst.imm8 if inst.imm8 is not None else (inst.opcode & 0o77)
        sp_addr = (cpu.pc + 2 * nn) & 0xFFFF
        cpu.r[6] = sp_addr
        cpu.pc = cpu.r[5] & 0xFFFF
        cpu.r[5] = mem.read_word(sp_addr)
        cpu.r[6] = (sp_addr + 2) & 0xFFFF
        return _finish(cpu, inst, base_cycles or 34)

    raise NotImplementedError(f"Execution not implemented for {mnem} (0o{inst.opcode:o})")