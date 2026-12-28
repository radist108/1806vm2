import re
from typing import Dict, Optional, Tuple

REG_MAP = {
    "R0": 0, "R1": 1, "R2": 2, "R3": 3,
    "R4": 4, "R5": 5, "SP": 6, "R6": 6,
    "PC": 7, "R7": 7,
}

_ADDR_PATTERNS = (
    (re.compile(r"^@?\(([A-Za-z0-9]+)\)\+$"), "post"),
    (re.compile(r"^@?-\(([A-Za-z0-9]+)\)$"), "pre"),
    (re.compile(r"^@?\(([A-Za-z0-9]+)\)$"), "ind"),
)

def parse_num(token: str, symbols: Dict[str, int]) -> Optional[int]:
    t = token.strip()
    if t.startswith("@#"):
        t = t[2:].strip()
    elif t.startswith("#"):
        t = t[1:].strip()
    if t in symbols:
        return symbols[t]
    try:
        low = t.lower()
        if low.startswith("0x"):
            return int(t, 16)
        if low.startswith("0o"):
            return int(t, 8)
        if low.startswith("0b"):
            return int(t, 2)
        return int(t, 8)
    except ValueError:
        return None

def resolve_operand(
    token: str,
    regs: list,
    mem: Dict[int, int],
    symbols: Dict[str, int],
    is_byte: bool,
    on_sp_change=None,
) -> Tuple[str, Optional[int], Optional[int]]:
    t = token.strip()
    up = t.upper()
    if up in REG_MAP:
        return "reg", REG_MAP[up], None
    if t.startswith("#"):
        val = parse_num(t, symbols)
        return ("imm", None, val & 0xFFFF) if val is not None else ("bad", None, None)

    for pat, mode in _ADDR_PATTERNS:
        m = pat.match(t)
        if m and m.group(1).upper() in REG_MAP:
            r = REG_MAP[m.group(1).upper()]
            step = 1 if (is_byte and r not in (6, 7)) else 2
            if mode == "post":
                addr = regs[r] & 0xFFFF
                regs[r] = (addr + step) & 0xFFFF
                if r == 6 and on_sp_change:
                    on_sp_change()
            elif mode == "pre":
                addr = (regs[r] - step) & 0xFFFF
                regs[r] = addr
                if r == 6 and on_sp_change:
                    on_sp_change()
            else:
                addr = regs[r] & 0xFFFF
            if t.startswith("@"):
                addr = mem.get(addr & ~1, 0) & 0xFFFF
            return "mem", r, addr & 0xFFFF

    addr = parse_num(t, symbols)
    if addr is not None:
        return "mem", None, addr & 0xFFFF
    return "bad", None, None
