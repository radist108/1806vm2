import json
import os
import re
import sqlite3
import time
from typing import Dict, List, Optional, Tuple
from pydantic import BaseModel, Field

REG_MAP = {"R0": 0, "R1": 1, "R2": 2, "R3": 3, "R4": 4, "R5": 5, "SP": 6, "R6": 6, "PC": 7, "R7": 7}
FLAG_C, FLAG_V, FLAG_Z, FLAG_N = 1, 2, 4, 8
SPECIAL_RU = {"ПУСК", "ШАГ", "ЧПТ", "ЧЧП", "ЧКСК", "ЧКСП", "ЗЧП", "ЗКСК", "ЗКСП"}
CYCLES_TABLE: Dict[str, int] = {
    "CLR": 5, "CLRB": 5, "COM": 5, "COMB": 5, "INC": 5, "INCB": 5, "DEC": 5, "DECB": 5,
    "NEG": 5, "NEGB": 5, "TST": 5, "TSTB": 5, "ASR": 5, "ASRB": 5, "ASL": 5, "ASLB": 5,
    "ROR": 5, "RORB": 5, "ROL": 5, "ROLB": 5, "ADC": 5, "ADCB": 5, "SBC": 5, "SBCB": 5,
    "SXT": 5, "SWAB": 5, "MFPS": 5, "MTPS": 12, "MOV": 5, "MOVB": 5, "CMP": 5, "CMPB": 5,
    "ADD": 5, "SUB": 5, "BIT": 5, "BITB": 5, "BIC": 5, "BICB": 5, "BIS": 5, "BISB": 5, "XOR": 5,
    "BR": 5, "BNE": 5, "BEQ": 5, "BPL": 5, "BMI": 5, "BVC": 5, "BVS": 5, "BCC": 5, "BHIS": 5,
    "BCS": 5, "BLO": 5, "BGE": 5, "BLT": 5, "BGT": 5, "BLE": 5, "BHI": 5, "BLOS": 5,
    "JMP": 21, "JSR": 33, "RTS": 26, "MARK": 34, "SOB": 8, "EMT": 67, "TRAP": 67, "IOT": 67,
    "BPT": 67, "RTI": 43, "RTT": 43, "HALT": 0, "WAIT": 0, "RESET": 526,
    "CLN": 12, "CLZ": 12, "CLV": 12, "CLC": 12, "CCC": 12, "SEN": 12, "SEZ": 12, "SEV": 12, "SEC": 12, "SCC": 12, "NOP": 12,
    "MUL": 88, "DIV": 124, "ASH": 16, "ASHC": 24, **{k: 1 for k in SPECIAL_RU},
}
DEFAULT_CACHE_DB = r"C:\1806VM2\k1806vm2_images.sqlite3"
_IMAGES: Dict[str, dict] = {}

def _s16(val: int) -> int:
    val &= 0xFFFF
    return val - 0x10000 if val & 0x8000 else val

def _s8(val: int) -> int:
    val &= 0xFF
    return val - 0x100 if val & 0x80 else val

def _sext8_to_16(val: int) -> int:
    return _s8(val) & 0xFFFF

def _parse_num(token: str, symbols: Dict[str, int]) -> Optional[int]:
    t = token.strip()
    if t.startswith("@#"): t = t[2:].strip()
    elif t.startswith("#"): t = t[1:].strip()
    if t in symbols: return symbols[t]
    try:
        if t.lower().startswith("0x"): return int(t, 16)
        if t.lower().startswith("0o"): return int(t, 8)
        return int(t, 8)
    except ValueError:
        return None

def _update_nz(psw: int, val: int, is_byte: bool) -> int:
    psw &= ~(FLAG_N | FLAG_Z)
    if is_byte:
        v = val & 0xFF
        if v & 0x80: psw |= FLAG_N
        if v == 0: psw |= FLAG_Z
    else:
        v = val & 0xFFFF
        if v & 0x8000: psw |= FLAG_N
        if v == 0: psw |= FLAG_Z
    return psw

def _deserialize_image(raw: str) -> dict:
    data = json.loads(raw)
    program = {int(addr): (int(line_no), str(mnem), list(ops)) for addr, line_no, mnem, ops in data["program"]}
    init_mem = {int(k): int(v) for k, v in data.get("init_mem", {}).items()}
    return {"origin": int(data["origin"]), "symbols": {str(k): int(v) for k, v in data.get("symbols", {}).items()}, "program": program, "init_mem": init_mem}

def _connect_sqlite(db_path: str) -> sqlite3.Connection:
    os.makedirs(os.path.dirname(os.path.abspath(db_path)), exist_ok=True)
    conn = sqlite3.connect(db_path, timeout=15.0)
    conn.execute("PRAGMA journal_mode=WAL;")
    conn.execute("PRAGMA busy_timeout=5000;")
    return conn

def _load_image_sqlite(image_id: str, db_path: str, ttl_sec: int) -> Optional[dict]:
    if not os.path.exists(db_path): return None
    conn = _connect_sqlite(db_path)
    try:
        conn.execute("CREATE TABLE IF NOT EXISTS images (image_id TEXT PRIMARY KEY, payload TEXT NOT NULL, created_at REAL NOT NULL)")
        conn.execute("DELETE FROM images WHERE created_at < ?", (time.time() - ttl_sec,))
        row = conn.execute("SELECT payload FROM images WHERE image_id = ?", (image_id,)).fetchone()
        conn.commit()
    finally:
        conn.close()
    return _deserialize_image(row[0]) if row else None

class Tools:
    class Valves(BaseModel):
        default_io_out_oct: str = Field(default="50006", description="Адрес регистра вывода UART (octal)")
        strict_even_reg_pairs: bool = Field(default=True, description="Прерывать MUL/DIV/ASHC при нечётном регистре-приёмнике")
        warn_code_overwrite: bool = Field(default=True, description="Фиксировать предупреждение CODE_OVERWRITE при записи в адреса кода")
        cache_db_path: str = Field(default=DEFAULT_CACHE_DB, description="Путь к общей SQLite-базе образов 1806ВМ2")
        cache_ttl_sec: int = Field(default=86400, description="Время жизни образа в SQLite-кэше (сек)")
    def __init__(self): self.valves = self.Valves()
    async def list_images_1806(self) -> str:
        if not os.path.exists(self.valves.cache_db_path): return "IMAGES: empty"
        conn = _connect_sqlite(self.valves.cache_db_path)
        try:
            rows = conn.execute("SELECT image_id, created_at FROM images ORDER BY created_at DESC LIMIT 20").fetchall()
        finally:
            conn.close()
        if not rows: return "IMAGES: empty"
        return "IMAGES:\n" + "\n".join(f"  {r[0]} (ts={r[1]:.0f})" for r in rows)
    async def run_1806(self, image_id: str, max_steps: int = 10000, io_out_oct: Optional[str] = None, watch_start_oct: str = "1000", watch_words: int = 8) -> str:
        img = _IMAGES.get(image_id) or _load_image_sqlite(image_id, self.valves.cache_db_path, self.valves.cache_ttl_sec)
        if not img: return f"ERROR: image_id '{image_id}' not found. Run assemble_1806 first."
        _IMAGES[image_id] = img
        io_out_addr = int((io_out_oct or self.valves.default_io_out_oct).strip(), 8) & 0xFFFF
        watch_start = int(watch_start_oct.strip(), 8) & 0xFFFF
        symbols, program, mem = img["symbols"], img["program"], dict(img.get("init_mem", {}))
        code_addrs = set(program.keys())
        regs = [0] * 8; regs[6] = 0o000776; regs[7] = img["origin"]
        sp_init = sp_min = sp_max = regs[6]
        psw, io_bytes, trace, warnings = 0, [], [], []
        total_cycles, exit_reason, steps = 0, "TIMEOUT", 0
        def track_sp() -> None:
            nonlocal sp_min, sp_max
            sp = regs[6] & 0xFFFF
            if sp < sp_min: sp_min = sp
            if sp > sp_max: sp_max = sp
        def read_op(tok: str, is_byte: bool) -> Tuple[bool, int]:
            t, up = tok.strip(), tok.strip().upper()
            if up in REG_MAP:
                v = regs[REG_MAP[up]]
                return True, (v & 0xFF) if is_byte else (v & 0xFFFF)
            if t.startswith("#"):
                v = _parse_num(t, symbols)
                return (True, (v & 0xFF) if is_byte else (v & 0xFFFF)) if v is not None else (False, 0)
            for pat, mode in [(r"^@?\(([A-Za-z0-9]+)\)\+$", "post"), (r"^@?-\(([A-Za-z0-9]+)\)$", "pre"), (r"^@?\(([A-Za-z0-9]+)\)$", "ind")]:
                m = re.match(pat, t)
                if m and m.group(1).upper() in REG_MAP:
                    r = REG_MAP[m.group(1).upper()]
                    step_sz = 1 if (is_byte and r not in (6, 7)) else 2
                    if mode == "post":
                        addr = regs[r] & 0xFFFF; regs[r] = (addr + step_sz) & 0xFFFF
                        if r == 6: track_sp()
                    elif mode == "pre":
                        addr = (regs[r] - step_sz) & 0xFFFF; regs[r] = addr
                        if r == 6: track_sp()
                    else: addr = regs[r] & 0xFFFF
                    if t.startswith("@"): addr = mem.get(addr, 0) & 0xFFFF
                    word = mem.get(addr & ~1, 0)
                    return True, ((word & 0xFF) if (addr % 2 == 0) else ((word >> 8) & 0xFF)) if is_byte else word
            addr = _parse_num(t, symbols)
            if addr is not None:
                addr &= 0xFFFF; word = mem.get(addr & ~1, 0)
                return True, ((word & 0xFF) if (addr % 2 == 0) else ((word >> 8) & 0xFF)) if is_byte else word
            return False, 0
        def write_op(tok: str, val: int, is_byte: bool) -> Tuple[bool, str]:
            t, up = tok.strip(), tok.strip().upper()
            if up in REG_MAP:
                r = REG_MAP[up]
                regs[r] = _sext8_to_16(val) if is_byte else (val & 0xFFFF)
                if r == 6: track_sp()
                rname = "SP" if r == 6 else ("PC" if r == 7 else f"R{r}")
                return True, f" -> {rname}={regs[r]:06o}"
            addr: Optional[int] = None
            for pat, mode in [(r"^@?\(([A-Za-z0-9]+)\)\+$", "post"), (r"^@?-\(([A-Za-z0-9]+)\)$", "pre"), (r"^@?\(([A-Za-z0-9]+)\)$", "ind")]:
                m = re.match(pat, t)
                if m and m.group(1).upper() in REG_MAP:
                    r = REG_MAP[m.group(1).upper()]
                    step_sz = 1 if (is_byte and r not in (6, 7)) else 2
                    if mode == "post":
                        addr = regs[r] & 0xFFFF; regs[r] = (addr + step_sz) & 0xFFFF
                        if r == 6: track_sp()
                    elif mode == "pre":
                        addr = (regs[r] - step_sz) & 0xFFFF; regs[r] = addr
                        if r == 6: track_sp()
                    else: addr = regs[r] & 0xFFFF
                    if t.startswith("@"): addr = mem.get(addr, 0) & 0xFFFF
                    break
            if addr is None: addr = _parse_num(t, symbols)
            if addr is None: return False, ""
            addr &= 0xFFFF
            if is_byte:
                b, even = val & 0xFF, addr & ~1
                if self.valves.warn_code_overwrite and even in code_addrs: warnings.append(f"CODE_OVERWRITE_{even:06o}")
                cur = mem.get(even, 0)
                mem[even] = ((cur & 0xFF00) | b) if (addr % 2 == 0) else ((cur & 0x00FF) | (b << 8))
                note = f" -> [{addr:06o}].b={b:03o}"
                if addr == io_out_addr: io_bytes.append(b); note += " (UART)"
                return True, note
            if addr % 2 == 1: warnings.append(f"ODD_WORD_WRITE_{addr:06o}"); addr &= ~1
            if self.valves.warn_code_overwrite and addr in code_addrs: warnings.append(f"CODE_OVERWRITE_{addr:06o}")
            mem[addr] = val & 0xFFFF
            return True, f" -> [{addr:06o}]={mem[addr]:06o}"
        for step in range(1, max(1, min(max_steps, 500000)) + 1):
            steps = step; pc = regs[7] & 0xFFFF; inst = program.get(pc)
            if not inst: exit_reason = f"FETCH_MISS_{pc:06o}"; break
            _, mnem, ops = inst; tline = f"{pc:06o}: {mnem} {', '.join(ops)}"; regs[7] = (pc + 2) & 0xFFFF
            is_byte = mnem.endswith("B") and mnem not in {"SUB", "SOB", "BNE", "BLOS", "SWAB"}
            base_mnem = mnem[:-1] if (is_byte and mnem != "SOB") else mnem
            total_cycles += CYCLES_TABLE.get(mnem, 5)
            if mnem == "HALT": trace.append(tline); exit_reason = "HALT"; break
            if mnem == "WAIT": trace.append(tline); exit_reason = "WAIT"; break
            if mnem in {"NOP", "RESET"} or mnem in SPECIAL_RU: trace.append(tline); continue
            flag_ops = {"CLC": (0, FLAG_C), "CLV": (0, FLAG_V), "CLZ": (0, FLAG_Z), "CLN": (0, FLAG_N), "CCC": (0, 15), "SEC": (1, FLAG_C), "SEV": (1, FLAG_V), "SEZ": (1, FLAG_Z), "SEN": (1, FLAG_N), "SCC": (1, 15)}
            if mnem in flag_ops:
                mode, mask = flag_ops[mnem]; psw = (psw | mask) if mode else (psw & ~mask)
                trace.append(f"{tline} -> PSW={psw:06o}"); continue
            conds = {
                "BR": True, "BNE": not (psw & FLAG_Z), "BEQ": bool(psw & FLAG_Z), "BPL": not (psw & FLAG_N), "BMI": bool(psw & FLAG_N),
                "BVC": not (psw & FLAG_V), "BVS": bool(psw & FLAG_V), "BCC": not (psw & FLAG_C), "BHIS": not (psw & FLAG_C),
                "BCS": bool(psw & FLAG_C), "BLO": bool(psw & FLAG_C), "BGE": (bool(psw & FLAG_N) == bool(psw & FLAG_V)),
                "BLT": (bool(psw & FLAG_N) != bool(psw & FLAG_V)), "BGT": (not (psw & FLAG_Z)) and (bool(psw & FLAG_N) == bool(psw & FLAG_V)),
                "BLE": bool(psw & FLAG_Z) or (bool(psw & FLAG_N) != bool(psw & FLAG_V)), "BHI": (not (psw & FLAG_C)) and (not (psw & FLAG_Z)),
                "BLOS": bool(psw & FLAG_C) or bool(psw & FLAG_Z),
            }
            if mnem in conds:
                if conds[mnem]:
                    target = _parse_num(ops[0], symbols) if ops else None
                    if target is None: exit_reason = "BAD_TARGET"; break
                    regs[7] = target & 0xFFFF; trace.append(f"{tline} -> PC={regs[7]:06o}")
                else: trace.append(f"{tline} -> not taken")
                continue
            if mnem == "JMP" and len(ops) == 1:
                target = _parse_num(ops[0], symbols)
                if target is None: exit_reason = "BAD_TARGET"; break
                regs[7] = target & 0xFFFF; trace.append(f"{tline} -> PC={regs[7]:06o}"); continue
            if mnem == "SOB" and len(ops) == 2:
                r, target = REG_MAP.get(ops[0].upper()), _parse_num(ops[1], symbols)
                if r is None or target is None: exit_reason = "BAD_OPERAND"; break
                regs[r] = (regs[r] - 1) & 0xFFFF
                if regs[r] != 0: regs[7] = target & 0xFFFF
                trace.append(f"{tline} -> R{r}={regs[r]:06o} PC={regs[7]:06o}"); continue
            if mnem == "JSR" and len(ops) == 2:
                r, target = REG_MAP.get(ops[0].upper()), _parse_num(ops[1], symbols)
                if r is None or target is None: exit_reason = "BAD_OPERAND"; break
                regs[6] = (regs[6] - 2) & 0xFFFF; track_sp(); mem[regs[6]] = regs[r] & 0xFFFF
                regs[r] = regs[7] & 0xFFFF; regs[7] = target & 0xFFFF
                trace.append(f"{tline} -> SP={regs[6]:06o} R{r}={regs[r]:06o} PC={regs[7]:06o}"); continue
            if mnem == "RTS" and len(ops) == 1:
                r = REG_MAP.get(ops[0].upper())
                if r is None: exit_reason = "BAD_OPERAND"; break
                regs[7] = regs[r] & 0xFFFF; regs[r] = mem.get(regs[6], 0); regs[6] = (regs[6] + 2) & 0xFFFF; track_sp()
                trace.append(f"{tline} -> SP={regs[6]:06o} PC={regs[7]:06o}"); continue
            if len(ops) == 1 and base_mnem in {"CLR", "COM", "INC", "DEC", "NEG", "TST", "ASR", "ASL", "ROR", "ROL", "ADC", "SBC", "SXT", "SWAB"}:
                ok, v = read_op(ops[0], is_byte)
                if not ok: exit_reason = "BAD_OPERAND"; break
                c_in = 1 if (psw & FLAG_C) else 0
                if base_mnem == "CLR": res = 0
                elif base_mnem == "COM": res = (~v) & (0xFF if is_byte else 0xFFFF)
                elif base_mnem == "INC": res = (v + 1) & (0xFF if is_byte else 0xFFFF)
                elif base_mnem == "DEC": res = (v - 1) & (0xFF if is_byte else 0xFFFF)
                elif base_mnem == "NEG": res = (-v) & (0xFF if is_byte else 0xFFFF)
                elif base_mnem == "TST": res = v
                elif base_mnem == "ADC": res = (v + c_in) & (0xFF if is_byte else 0xFFFF)
                elif base_mnem == "SBC": res = (v - c_in) & (0xFF if is_byte else 0xFFFF)
                elif base_mnem == "SXT": res = 0xFFFF if (psw & FLAG_N) else 0x0000; is_byte = False
                elif base_mnem == "SWAB": res = ((v & 0xFF) << 8) | ((v >> 8) & 0xFF); is_byte = False
                elif base_mnem == "ASR": psw = (psw & ~FLAG_C) | (FLAG_C if (v & 1) else 0); res = (_s8(v) >> 1) & 0xFF if is_byte else (_s16(v) >> 1) & 0xFFFF
                elif base_mnem == "ASL": msb = 0x80 if is_byte else 0x8000; psw = (psw & ~FLAG_C) | (FLAG_C if (v & msb) else 0); res = (v << 1) & (0xFF if is_byte else 0xFFFF)
                elif base_mnem == "ROR": msb = 0x80 if is_byte else 0x8000; psw = (psw & ~FLAG_C) | (FLAG_C if (v & 1) else 0); res = (v >> 1) | (msb if c_in else 0)
                else: msb = 0x80 if is_byte else 0x8000; mask = 0xFF if is_byte else 0xFFFF; psw = (psw & ~FLAG_C) | (FLAG_C if (v & msb) else 0); res = ((v << 1) & mask) | c_in
                note = ""
                if base_mnem != "TST":
                    ok_w, note = write_op(ops[0], res, is_byte)
                    if not ok_w: exit_reason = "BAD_OPERAND"; break
                psw = _update_nz(psw, res, is_byte); trace.append(tline + note); continue
            if len(ops) != 2: exit_reason = "BAD_OPERAND"; break
            if base_mnem == "MOV":
                ok1, a = read_op(ops[0], is_byte)
                if not ok1: exit_reason = "BAD_OPERAND"; break
                ok_w, note = write_op(ops[1], a, is_byte)
                if not ok_w: exit_reason = "BAD_OPERAND"; break
                psw = _update_nz(psw, a, is_byte); trace.append(tline + note); continue
            ok1, a = read_op(ops[0], is_byte); ok2, b = read_op(ops[1], is_byte)
            if not (ok1 and ok2): exit_reason = "BAD_OPERAND"; break
            elif base_mnem == "CMP":
                mask, msb = (0xFF, 0x80) if is_byte else (0xFFFF, 0x8000)
                diff = a - b; res = diff & mask; v_flag = (((a ^ b) & (a ^ res)) & msb) != 0
                psw = (psw & ~(FLAG_C | FLAG_V)) | (FLAG_C if diff < 0 else 0) | (FLAG_V if v_flag else 0)
                psw = _update_nz(psw, res, is_byte); trace.append(tline)
            elif mnem == "ADD":
                s = a + b; res = s & 0xFFFF
                ok_w, note = write_op(ops[1], res, False)
                if not ok_w: exit_reason = "BAD_OPERAND"; break
                v_flag = (((~(a ^ b) & (a ^ res)) & 0x8000) != 0)
                psw = (psw & ~(FLAG_C | FLAG_V)) | (FLAG_C if s > 0xFFFF else 0) | (FLAG_V if v_flag else 0)
                psw = _update_nz(psw, res, False); trace.append(tline + note)
            elif mnem == "SUB":
                diff = b - a; res = diff & 0xFFFF
                ok_w, note = write_op(ops[1], res, False)
                if not ok_w: exit_reason = "BAD_OPERAND"; break
                v_flag = (((b ^ a) & (b ^ res)) & 0x8000) != 0
                psw = (psw & ~(FLAG_C | FLAG_V)) | (FLAG_C if diff < 0 else 0) | (FLAG_V if v_flag else 0)
                psw = _update_nz(psw, res, False); trace.append(tline + note)
            elif base_mnem == "BIT": psw = _update_nz(psw, a & b, is_byte); trace.append(tline)
            elif base_mnem == "BIC":
                mask = 0xFF if is_byte else 0xFFFF; res = b & (~a & mask)
                ok_w, note = write_op(ops[1], res, is_byte)
                if not ok_w: exit_reason = "BAD_OPERAND"; break
                psw = _update_nz(psw, res, is_byte); trace.append(tline + note)
            elif base_mnem == "BIS":
                mask = 0xFF if is_byte else 0xFFFF; res = (b | a) & mask
                ok_w, note = write_op(ops[1], res, is_byte)
                if not ok_w: exit_reason = "BAD_OPERAND"; break
                psw = _update_nz(psw, res, is_byte); trace.append(tline + note)
            else: exit_reason = f"ILLEGAL_OP_{mnem}"; break
        reg_names = ["R0", "R1", "R2", "R3", "R4", "R5", "SP", "PC"]
        reg_str = " ".join(f"{name}={regs[i]:06o}" for i, name in enumerate(reg_names))
        watch_mem = " ".join(f"{((watch_start + 2 * i) & 0xFFFF):06o}:{mem.get((watch_start + 2 * i) & 0xFFFF, 0):06o}" for i in range(max(0, watch_words)))
        io_text = "".join(chr(b) if 32 <= b < 127 else "." for b in io_bytes)
        io_oct_list = " ".join(f"{b:03o}" for b in io_bytes)
        tail = "\n  ".join(trace[-20:]) if trace else ""
        stack_used = "YES" if (sp_min < sp_init or sp_max > sp_init) else "NO"
        uart_written = "YES" if io_bytes else "NO"
        warn_list = sorted(set(warnings))
        warn_str = ", ".join(warn_list) if warn_list else "none"
        return (
            f"EXIT: {exit_reason} (steps={steps}, cycles={total_cycles})\n"
            f"SUMMARY: STACK_USED={stack_used} UART_WRITTEN={uart_written} WARNINGS={warn_str}\n"
            f"REGS: {reg_str} PSW={psw:06o} SP_MIN={sp_min:06o} SP_MAX={sp_max:06o}\n"
            f"IO_OUT: '{io_text}' (oct=[{io_oct_list}])\n"
            f"MEM: {watch_mem}\n"
            f"TRACE_TAIL:\n  {tail}"
        )
