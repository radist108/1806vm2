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

def _reg_from_tok(tok: str, symbols: dict) -> Optional[int]:
    up = tok.strip().upper()
    if up in REG_MAP:
        return REG_MAP[up]
    sym_ci = {str(k).upper(): v for k, v in (symbols or {}).items()}
    if up in sym_ci:
        val = int(sym_ci[up])
        if 0 <= val <= 7:
            return val
    return None

def _parse_indexed_op(op: str, symbols: dict):
    m = re.fullmatch(r"(@?)([+-]?[0-9A-Za-z_.$]+)\((R[0-7]|SP|PC)\)", op.strip(), re.IGNORECASE)
    if not m:
        return None
    indirect = bool(m.group(1))
    disp = _parse_num(m.group(2), symbols)
    reg = REG_MAP.get(m.group(3).upper())
    if disp is None or reg is None:
        return None
    return indirect, disp, reg

def _parse_num_base(token: str, symbols: Dict[str, int]) -> Optional[int]:
    t = token.strip()
    if t.startswith("@#"): t = t[2:].strip()
    elif t.startswith("#"): t = t[1:].strip()
    if t in symbols: return symbols[t]
    try:
        up_t = t.upper()
        if up_t.startswith("^B"): return int(up_t[2:], 2) & 0xFFFF
        if up_t.startswith("^O"): return int(up_t[2:], 8) & 0xFFFF
        if up_t.startswith("^D"): return int(up_t[2:], 10) & 0xFFFF
        if t.lower().startswith("0x"): return int(t, 16)
        if t.lower().startswith("0o"): return int(t, 8)
        return int(t, 8)
    except ValueError:
        return None


def _parse_num(token: str, symbols: Dict[str, int]) -> Optional[int]:
    # _parse_num_ext_patched
    if not token:
        return None
    s = token.strip()
    if s.startswith("@#"):
        s = s[2:].strip()
    elif s.startswith("#"):
        s = s[1:].strip()
    v = _parse_num_base(s, symbols)
    if v is not None:
        return v
    if re.fullmatch(r"[+-]?[0-9]+\.", s):
        return int(s[:-1], 10) & 0xFFFF
    sym_ci = {str(k).upper(): int(v) & 0xFFFF for k, v in (symbols or {}).items()}
    m_expr = re.fullmatch(r"([A-Za-z0-9_.$]+)\s*([+-])\s*([0-9]+\.?)", s)
    if m_expr:
        base_name, sign, num_s = m_expr.groups()
        base_val = sym_ci.get(base_name.upper())
        if base_val is not None:
            delta = int(num_s[:-1], 10) if num_s.endswith(".") else int(num_s, 8)
            return ((base_val + delta) if sign == "+" else (base_val - delta)) & 0xFFFF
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
    program = {int(addr): (int(line_no), str(mnem), [str(x) for x in ops]) for addr, line_no, mnem, ops in data["program"]}
    init_mem = {int(k): int(v) for k, v in data.get("init_mem", {}).items()}
    return {"origin": int(data["origin"]), "symbols": {str(k): int(v) for k, v in data.get("symbols", {}).items()}, "program": program, "init_mem": init_mem}

def _connect_sqlite(db_path: str) -> sqlite3.Connection:
    os.makedirs(os.path.dirname(os.path.abspath(db_path)), exist_ok=True)
    conn = sqlite3.connect(db_path, timeout=15.0)
    conn.execute("PRAGMA journal_mode=WAL;")
    conn.execute("PRAGMA busy_timeout=5000;")
    return conn

def purge_expired_images(db_path: str, ttl_sec: int) -> int:
    if not os.path.exists(db_path): return 0
    conn = _connect_sqlite(db_path)
    try:
        conn.execute("CREATE TABLE IF NOT EXISTS images (image_id TEXT PRIMARY KEY, payload TEXT NOT NULL, created_at REAL NOT NULL)")
        cur = conn.execute("DELETE FROM images WHERE created_at < ?", (time.time() - ttl_sec,))
        conn.commit()
        return cur.rowcount or 0
    finally:
        conn.close()

def _load_image_sqlite(image_id: str, db_path: str, ttl_sec: int) -> Optional[dict]:
    if not os.path.exists(db_path): return None
    conn = _connect_sqlite(db_path)
    try:
        conn.execute("CREATE TABLE IF NOT EXISTS images (image_id TEXT PRIMARY KEY, payload TEXT NOT NULL, created_at REAL NOT NULL)")
        row = conn.execute("SELECT payload FROM images WHERE image_id = ?", (image_id,)).fetchone()
    finally:
        conn.close()
    return _deserialize_image(row[0]) if row else None

class Tools:
    class Valves(BaseModel):
        default_io_out_oct: str = Field(default="50006", description="Адрес регистра вывода UART (octal)")
        strict_even_reg_pairs: bool = Field(default=True, description="Прерывать MUL/DIV/ASHC при нечётном регистре-приёмнике")
        warn_code_overwrite: bool = Field(default=True, description="Фиксировать предупреждение CODE_OVERWRITE при записи в адреса кода")
        mmio_window_oct: str = Field(default="160000-177777", description="???? MMIO (octal start-end, ????? ????? ?????????)")
        mmio_active_ports_oct: str = Field(default="", description="?????? ???????? ?????? MMIO ????? ??????? (octal)")
        mmio_not_ready_oct: str = Field(default="", description="?????? ????????? ?????? MMIO ????? ??????? (octal)")
        mem_limit_oct: str = Field(default="177777", description="??????? ??????? ????????? ???????????? ?????? (octal)")
        strict_mem_mmio: bool = Field(default=False, description="????????? ?????????? ??? INVALID_MEM_ACCESS ??? MMIO_NOT_READY")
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
        ext_addrs = {int(a) & 0xFFFF for a in img.get("ext_addrs", ())}
        data_addrs = {int(a) & 0xFFFF for a in img.get("data_addrs", ())}
        code_addrs = set(program.keys()) - ext_addrs - data_addrs
        if not code_addrs:
            code_addrs = set(program.keys())
        def _parse_oct_list(raw: str) -> set[int]:
            out = set()
            for part in (raw or "").split(","):
                s = part.strip()
                if not s:
                    continue
                out.add(int(s, 8) & 0xFFFF)
            return out

        mem_limit = int((self.valves.mem_limit_oct or "177777").strip(), 8) & 0xFFFF
        mmio_start = mmio_end = None
        win_raw = (self.valves.mmio_window_oct or "").strip()
        if win_raw and "-" in win_raw:
            a_s, b_s = win_raw.split("-", 1)
            mmio_start = int(a_s.strip(), 8) & 0xFFFF
            mmio_end = int(b_s.strip(), 8) & 0xFFFF

        active_mmio = {io_out_addr}
        active_mmio |= _parse_oct_list(self.valves.mmio_active_ports_oct)
        active_mmio |= {int(a) & 0xFFFF for a in img.get("mmio_ports", ())}

        not_ready_mmio = _parse_oct_list(self.valves.mmio_not_ready_oct)
        not_ready_mmio |= {int(a) & 0xFFFF for a in img.get("mmio_not_ready", ())}

        img_mem_limit = img.get("mem_limit")
        if img_mem_limit is not None:
            mem_limit = int(img_mem_limit) & 0xFFFF

        mem_mmio_abort = False

        def _in_mmio(addr: int) -> bool:
            a = addr & 0xFFFF
            if mmio_start is None or mmio_end is None:
                return a in active_mmio or a in not_ready_mmio
            if mmio_start <= mmio_end:
                return mmio_start <= a <= mmio_end
            return a >= mmio_start or a <= mmio_end

        def _check_mem_mmio(addr: int, is_write: bool) -> bool:
            nonlocal exit_reason, mem_mmio_abort
            a = addr & 0xFFFF
            if a > mem_limit:
                warnings.append(f"INVALID_MEM_ACCESS_{a:06o}")
                if self.valves.strict_mem_mmio:
                    exit_reason = f"INVALID_MEM_ACCESS_{a:06o}"
                    mem_mmio_abort = True
                    return False
                return True
            if _in_mmio(a):
                if a not in active_mmio:
                    warnings.append(f"MMIO_UNUSED_PORT_{a:06o}")
                if a in not_ready_mmio:
                    warnings.append(f"MMIO_NOT_READY_{a:06o}")
                    if self.valves.strict_mem_mmio:
                        exit_reason = f"MMIO_NOT_READY_{a:06o}"
                        mem_mmio_abort = True
                        return False
            return True

        regs = [0] * 8; regs[6] = 0o000776; regs[7] = img["origin"]
        sp_init = sp_min = sp_max = regs[6]
        stack_floor = regs[6] & 0xFFFF
        stack_underflows = 0
        psw, io_bytes, trace, warnings = 0, [], [], []
        total_cycles, exit_reason, steps = 0, "TIMEOUT", 0
        def track_sp() -> None:
            nonlocal sp_min, sp_max, stack_underflows
            sp = regs[6] & 0xFFFF
            if sp < sp_min: sp_min = sp
            if sp > sp_max: sp_max = sp
            if stack_floor > 0o2000 and sp < (stack_floor - 0o2000):
                stack_underflows += 1
        def read_op(tok: str, is_byte: bool) -> Tuple[bool, int]:
            t, up = tok.strip(), tok.strip().upper()
            r_sym = _reg_from_tok(t, symbols) if (not t.startswith(("#", "@", "(", "-", "+")) and re.fullmatch(r"[A-Za-z_.$][A-Za-z0-9_.$]*", t)) else None
            if up in REG_MAP or (r_sym is not None and up.startswith("_")):
                v = regs[REG_MAP[up] if up in REG_MAP else r_sym]
                return True, (v & 0xFF) if is_byte else (v & 0xFFFF)
            if t.startswith("#"):
                v = _parse_num(t, symbols)
                return (True, (v & 0xFF) if is_byte else (v & 0xFFFF)) if v is not None else (False, 0)
            idx_read = _parse_indexed_op(t, symbols)
            if idx_read is not None:
                indirect, disp, r = idx_read
                addr = (regs[r] + disp) & 0xFFFF
                if indirect:
                    addr = mem.get(addr & ~1, 0) & 0xFFFF
                word = mem.get(addr & ~1, 0)
                return True, ((word & 0xFF) if (addr % 2 == 0) else ((word >> 8) & 0xFF)) if is_byte else word
            for pat, mode in [(r"^@?\(([A-Za-z0-9_.$]+)\)\+$", "post"), (r"^@?-\(([A-Za-z0-9_.$]+)\)$", "pre"), (r"^@?\(([A-Za-z0-9_.$]+)\)$", "ind")]:
                m = re.match(pat, t)
                r = _reg_from_tok(m.group(1), symbols) if m else None
                if r is not None:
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
                addr &= 0xFFFF
                if not _check_mem_mmio(addr, is_write=False):
                    return False, 0
                word = mem.get(addr & ~1, 0)
                return True, ((word & 0xFF) if (addr % 2 == 0) else ((word >> 8) & 0xFF)) if is_byte else word
            return False, 0
        def write_op(tok: str, val: int, is_byte: bool) -> Tuple[bool, str]:
            t, up = tok.strip(), tok.strip().upper()
            r_sym = _reg_from_tok(t, symbols) if (not t.startswith(("#", "@", "(", "-", "+")) and re.fullmatch(r"[A-Za-z_.$][A-Za-z0-9_.$]*", t)) else None
            if up in REG_MAP or (r_sym is not None and up.startswith("_")):
                r = REG_MAP[up] if up in REG_MAP else r_sym
                regs[r] = _sext8_to_16(val) if is_byte else (val & 0xFFFF)
                if r == 6: track_sp()
                rname = "SP" if r == 6 else ("PC" if r == 7 else f"R{r}")
                return True, f" -> {rname}={regs[r]:06o}"
            addr: Optional[int] = None
            idx_write = _parse_indexed_op(t, symbols)
            if idx_write is not None:
                indirect, disp, r = idx_write
                addr = (regs[r] + disp) & 0xFFFF
                if indirect:
                    addr = mem.get(addr & ~1, 0) & 0xFFFF
            if addr is None:
             for pat, mode in [(r"^@?\(([A-Za-z0-9_.$]+)\)\+$", "post"), (r"^@?-\(([A-Za-z0-9_.$]+)\)$", "pre"), (r"^@?\(([A-Za-z0-9_.$]+)\)$", "ind")]:
                m = re.match(pat, t)
                r = _reg_from_tok(m.group(1), symbols) if m else None
                if r is not None:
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
            def _record_uart_word(w_addr: int, word_val: int) -> str:
                hits = []
                if io_out_addr == w_addr:
                    b_lo = word_val & 0xFF
                    io_bytes.append(b_lo)
                    hits.append(f"UART.lo={b_lo:03o}")
                if io_out_addr == ((w_addr + 1) & 0xFFFF):
                    b_hi = (word_val >> 8) & 0xFF
                    io_bytes.append(b_hi)
                    hits.append(f"UART.hi={b_hi:03o}")
                return f" ({', '.join(hits)})" if hits else ""

            if is_byte:
                if not _check_mem_mmio(addr, is_write=True):
                    return False, ""
                b, even = val & 0xFF, addr & ~1
                if self.valves.warn_code_overwrite and even in code_addrs and even not in data_addrs:
                    warnings.append(f"CODE_OVERWRITE_{even:06o}")
                cur = mem.get(even, 0)
                mem[even] = ((cur & 0xFF00) | b) if (addr % 2 == 0) else ((cur & 0x00FF) | (b << 8))
                note = f" -> [{addr:06o}].b={b:03o}"
                if addr == io_out_addr:
                    io_bytes.append(b)
                    note += " (UART)"
                return True, note
            if not _check_mem_mmio(addr, is_write=True):
                return False, ""
            if addr % 2 == 1:
                warnings.append(f"ODD_WORD_WRITE_{addr:06o}")
                addr &= ~1
            if self.valves.warn_code_overwrite and addr in code_addrs and addr not in data_addrs:
                warnings.append(f"CODE_OVERWRITE_{addr:06o}")
            w = val & 0xFFFF
            mem[addr] = w
            return True, f" -> [{addr:06o}]={w:06o}" + _record_uart_word(addr, w)
        for step in range(1, max(1, min(max_steps, 500000)) + 1):
            if mem_mmio_abort:
                break
            steps = step; pc = regs[7] & 0xFFFF; inst = program.get(pc)
            if not inst:
                if pc & 1:
                    aligned = pc & ~1
                    warnings.append(f"PC_ALIGN_{pc:06o}_TO_{aligned:06o}")
                    if self.valves.strict_pc_align:
                        exit_reason = f"PC_ALIGN_{pc:06o}"; break
                    pc = aligned
                    inst = program.get(pc)
                if not inst and pc in ext_addrs:
                    regs[7] = (pc + 2) & 0xFFFF
                    trace.append(f"{pc:06o}: .EXT {mem.get(pc, 0):06o}")
                    continue
                if not inst and pc not in ext_addrs and pc not in data_addrs:
                    nxt = next((a for a in sorted(code_addrs) if pc < a <= pc + 4), None)
                    if nxt is not None:
                        warnings.append(f"FETCH_GAP_{pc:06o}_TO_{nxt:06o}")
                        pc = nxt
                        inst = program.get(pc)
            if not inst: exit_reason = f"FETCH_MISS_{pc:06o}"; break
            _, mnem, ops = inst; tline = f"{pc:06o}: {mnem} {', '.join(ops)}"; regs[7] = (pc + 2) & 0xFFFF
            is_byte = mnem.endswith("B") and mnem not in {"SUB", "SOB", "BNE", "BLOS", "SWAB"}
            base_mnem = mnem[:-1] if (is_byte and mnem != "SOB") else mnem
            total_cycles += CYCLES_TABLE.get(mnem, 5)
            if mnem == "HALT": trace.append(tline); exit_reason = "HALT"; break
            if mnem == "WAIT": trace.append(tline); exit_reason = "WAIT"; break
            if mnem in {"EMT", "TRAP", "IOT", "BPT"}:
                vec = {"IOT": 0o020, "BPT": 0o014, "EMT": 0o030, "TRAP": 0o034}[mnem]
                regs[6] = (regs[6] - 2) & 0xFFFF; track_sp(); mem[regs[6] & ~1] = psw & 0xFFFF
                regs[6] = (regs[6] - 2) & 0xFFFF; track_sp(); mem[regs[6] & ~1] = regs[7] & 0xFFFF
                new_pc = mem.get(vec, 0) & 0xFFFF
                new_psw = mem.get((vec + 2) & 0xFFFF, psw) & 0xFFFF
                if new_pc:
                    regs[7] = new_pc; psw = new_psw
                    trace.append(f"{tline} -> vec={vec:03o} PC={regs[7]:06o} SP={regs[6]:06o}"); continue
                trace.append(f"{tline} -> vec={vec:03o} (no handler, continue)"); continue
            if mnem in {"RTI", "RTT"}:
                regs[7] = mem.get(regs[6] & ~1, regs[7]) & 0xFFFF
                regs[6] = (regs[6] + 2) & 0xFFFF; track_sp()
                psw = mem.get(regs[6] & ~1, psw) & 0xFFFF
                regs[6] = (regs[6] + 2) & 0xFFFF; track_sp()
                trace.append(f"{tline} -> PC={regs[7]:06o} PSW={psw:06o} SP={regs[6]:06o}"); continue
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
                r = _reg_from_tok(ops[0], symbols)
                sym_ci = {str(k).upper(): v for k, v in (symbols or {}).items()}
                target = _parse_num(ops[1], sym_ci)
                if target is None:
                    key = ops[1].strip().upper()
                    raw_img = locals().get("img") or locals().get("image") or {}
                    lbl_map = {str(k).upper(): v for k, v in (raw_img.get("labels") or {}).items()}
                    target = lbl_map.get(key)
                    if target is None and key.startswith("__MF_"):
                        for cand_k, cand_v in sym_ci.items():
                            if cand_k.endswith(key) or key.endswith(cand_k):
                                target = cand_v
                                break
                if r is None or target is None:
                    if not mem_mmio_abort:
                        exit_reason = "BAD_OPERAND"
                    break
                regs[r] = (regs[r] - 1) & 0xFFFF
                if regs[r] != 0: regs[7] = target & 0xFFFF
                trace.append(f"{tline} -> R{r}={regs[r]:06o} PC={regs[7]:06o}"); continue
            if mnem == "JSR" and len(ops) == 2:
                r, target = REG_MAP.get(ops[0].upper()), _parse_num(ops[1], symbols)
                if r is None or target is None:
                    if not mem_mmio_abort:
                        exit_reason = "BAD_OPERAND"
                    break
                regs[6] = (regs[6] - 2) & 0xFFFF; track_sp(); mem[regs[6]] = regs[r] & 0xFFFF
                regs[r] = regs[7] & 0xFFFF; regs[7] = target & 0xFFFF
                trace.append(f"{tline} -> SP={regs[6]:06o} R{r}={regs[r]:06o} PC={regs[7]:06o}"); continue
            if mnem == "RTS" and len(ops) == 1:
                r = REG_MAP.get(ops[0].upper())
                if r is None:
                    if not mem_mmio_abort:
                        exit_reason = "BAD_OPERAND"
                    break
                regs[7] = regs[r] & 0xFFFF; regs[r] = mem.get(regs[6], 0); regs[6] = (regs[6] + 2) & 0xFFFF; track_sp()
                trace.append(f"{tline} -> SP={regs[6]:06o} PC={regs[7]:06o}"); continue
            if len(ops) == 1 and base_mnem in {"CLR", "COM", "INC", "DEC", "NEG", "TST", "ASR", "ASL", "ROR", "ROL", "ADC", "SBC", "SXT", "SWAB"}:
                ok, v = read_op(ops[0], is_byte)
                if not ok:
                    if not mem_mmio_abort:
                        exit_reason = "BAD_OPERAND"
                    break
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
                    if not ok_w:
                        if not mem_mmio_abort:
                            exit_reason = "BAD_OPERAND"
                        break
                psw = _update_nz(psw, res, is_byte); trace.append(tline + note); continue
            if len(ops) != 2:
                if not mem_mmio_abort:
                    exit_reason = "BAD_OPERAND"
                break
            if base_mnem == "MOV":
                ok1, a = read_op(ops[0], is_byte)
                if not ok1:
                    if not mem_mmio_abort:
                        exit_reason = "BAD_OPERAND"
                    break
                ok_w, note = write_op(ops[1], a, is_byte)
                if not ok_w:
                    if not mem_mmio_abort:
                        exit_reason = "BAD_OPERAND"
                    break
                psw = _update_nz(psw, a, is_byte); trace.append(tline + note); continue
            ok1, a = read_op(ops[0], is_byte); ok2, b = read_op(ops[1], is_byte)
            if not (ok1 and ok2):
                if not mem_mmio_abort:
                    exit_reason = "BAD_OPERAND"
                break
            elif base_mnem == "CMP":
                mask, msb = (0xFF, 0x80) if is_byte else (0xFFFF, 0x8000)
                diff = a - b; res = diff & mask; v_flag = (((a ^ b) & (a ^ res)) & msb) != 0
                psw = (psw & ~(FLAG_C | FLAG_V)) | (FLAG_C if diff < 0 else 0) | (FLAG_V if v_flag else 0)
                psw = _update_nz(psw, res, is_byte); trace.append(tline)
            elif mnem == "ADD":
                s = a + b; res = s & 0xFFFF
                ok_w, note = write_op(ops[1], res, False)
                if not ok_w:
                    if not mem_mmio_abort:
                        exit_reason = "BAD_OPERAND"
                    break
                v_flag = (((~(a ^ b) & (a ^ res)) & 0x8000) != 0)
                psw = (psw & ~(FLAG_C | FLAG_V)) | (FLAG_C if s > 0xFFFF else 0) | (FLAG_V if v_flag else 0)
                psw = _update_nz(psw, res, False); trace.append(tline + note)
            elif mnem == "SUB":
                diff = b - a; res = diff & 0xFFFF
                ok_w, note = write_op(ops[1], res, False)
                if not ok_w:
                    if not mem_mmio_abort:
                        exit_reason = "BAD_OPERAND"
                    break
                v_flag = (((b ^ a) & (b ^ res)) & 0x8000) != 0
                psw = (psw & ~(FLAG_C | FLAG_V)) | (FLAG_C if diff < 0 else 0) | (FLAG_V if v_flag else 0)
                psw = _update_nz(psw, res, False); trace.append(tline + note)
            elif base_mnem == "BIT": psw = _update_nz(psw, a & b, is_byte); trace.append(tline)
            elif base_mnem == "BIC":
                mask = 0xFF if is_byte else 0xFFFF; res = b & (~a & mask)
                ok_w, note = write_op(ops[1], res, is_byte)
                if not ok_w:
                    if not mem_mmio_abort:
                        exit_reason = "BAD_OPERAND"
                    break
                psw = _update_nz(psw, res, is_byte); trace.append(tline + note)
            elif base_mnem == "XOR":
                mask = 0xFF if is_byte else 0xFFFF; res = (b ^ a) & mask
                ok_w, note = write_op(ops[1], res, is_byte)
                if not ok_w:
                    if not mem_mmio_abort:
                        exit_reason = "BAD_OPERAND"
                    break
                psw = _update_nz(psw, res, is_byte); trace.append(tline + note)
            elif base_mnem == "BIS":
                mask = 0xFF if is_byte else 0xFFFF; res = (b | a) & mask
                ok_w, note = write_op(ops[1], res, is_byte)
                if not ok_w:
                    if not mem_mmio_abort:
                        exit_reason = "BAD_OPERAND"
                    break
                psw = _update_nz(psw, res, is_byte); trace.append(tline + note)
            elif base_mnem == "MUL":
                ok1, src_v = read_op(ops[0], False)
                dst_tok = ops[1].strip().upper()
                if not ok1 or dst_tok not in REG_MAP:
                    if not mem_mmio_abort:
                        exit_reason = "BAD_OPERAND"
                        break
                r_dst = REG_MAP[dst_tok]
                if self.valves.strict_even_reg_pairs and (r_dst % 2 == 1):
                    warnings.append(f"ODD_REG_PAIR_MUL:{dst_tok}")
                    if not mem_mmio_abort:
                        exit_reason = "BAD_OPERAND"
                        break
                prod = _s16(src_v) * _s16(regs[r_dst])
                hi = (prod >> 16) & 0xFFFF
                lo = prod & 0xFFFF
                regs[r_dst] = hi
                regs[r_dst | 1] = lo
                psw &= ~(FLAG_N | FLAG_Z | FLAG_V | FLAG_C)
                if prod < 0:
                    psw |= FLAG_N
                if (prod & 0xFFFFFFFF) == 0:
                    psw |= FLAG_Z
                if not (-0x8000 <= prod <= 0x7FFF):
                    psw |= FLAG_C
                trace.append(f"{tline} -> R{r_dst}:R{r_dst|1}={hi:06o}:{lo:06o}"); continue
            elif base_mnem == "DIV":
                ok1, div_v = read_op(ops[0], False)
                dst_tok = ops[1].strip().upper()
                if not ok1 or dst_tok not in REG_MAP:
                    if not mem_mmio_abort:
                        exit_reason = "BAD_OPERAND"
                        break
                r_dst = REG_MAP[dst_tok]
                if self.valves.strict_even_reg_pairs and (r_dst % 2 == 1):
                    warnings.append(f"ODD_REG_PAIR_DIV:{dst_tok}")
                    if not mem_mmio_abort:
                        exit_reason = "BAD_OPERAND"
                        break
                divisor = _s16(div_v)
                dividend = (_s16(regs[r_dst]) << 16) | (regs[r_dst | 1] & 0xFFFF)
                if dividend >= 0x80000000:
                    dividend -= 0x100000000
                psw &= ~(FLAG_N | FLAG_Z | FLAG_V | FLAG_C)
                if divisor == 0:
                    psw |= (FLAG_V | FLAG_C)
                    trace.append(f"{tline} -> DIV_BY_ZERO"); continue
                q = int(dividend / divisor)
                rem = dividend - q * divisor
                if not (-0x8000 <= q <= 0x7FFF):
                    psw |= FLAG_V
                    trace.append(f"{tline} -> DIV_OVERFLOW"); continue
                regs[r_dst] = q & 0xFFFF
                regs[r_dst | 1] = rem & 0xFFFF
                if q < 0:
                    psw |= FLAG_N
                if (q & 0xFFFF) == 0:
                    psw |= FLAG_Z
                trace.append(f"{tline} -> Q={regs[r_dst]:06o} R={regs[r_dst|1]:06o}"); continue
            elif base_mnem == "ASH":
                ok1, cnt_v = read_op(ops[0], False)
                dst_tok = ops[1].strip().upper()
                if not ok1 or dst_tok not in REG_MAP:
                    if not mem_mmio_abort:
                        exit_reason = "BAD_OPERAND"
                        break
                r_dst = REG_MAP[dst_tok]
                cnt = _s8(cnt_v & 0x3F)
                val = _s16(regs[r_dst])
                psw &= ~(FLAG_N | FLAG_Z | FLAG_V | FLAG_C)
                if cnt > 0:
                    shift = min(cnt, 16)
                    carry_bit = (val >> (16 - shift)) & 1 if shift <= 16 else 0
                    shifted = val << shift
                    regs[r_dst] = shifted & 0xFFFF
                    if carry_bit:
                        psw |= FLAG_C
                    orig_sign = val < 0
                    for k in range(1, shift + 1):
                        if ((val << k) < 0) != orig_sign:
                            psw |= FLAG_V
                            break
                elif cnt < 0:
                    shift = min(-cnt, 16)
                    carry_bit = (val >> (shift - 1)) & 1 if shift <= 16 else 0
                    shifted = val >> shift
                    regs[r_dst] = shifted & 0xFFFF
                    if carry_bit:
                        psw |= FLAG_C
                else:
                    regs[r_dst] = val & 0xFFFF
                psw = _update_nz(psw, regs[r_dst], False)
                trace.append(f"{tline} -> R{r_dst}={regs[r_dst]:06o}"); continue
            elif base_mnem == "ASHC":
                ok1, cnt_v = read_op(ops[0], False)
                dst_tok = ops[1].strip().upper()
                if not ok1 or dst_tok not in REG_MAP:
                    if not mem_mmio_abort:
                        exit_reason = "BAD_OPERAND"
                        break
                r_dst = REG_MAP[dst_tok]
                if self.valves.strict_even_reg_pairs and (r_dst % 2 == 1):
                    warnings.append(f"ODD_REG_PAIR_ASHC:{dst_tok}")
                    if not mem_mmio_abort:
                        exit_reason = "BAD_OPERAND"
                        break
                cnt = _s8(cnt_v & 0x3F)
                val32 = ((regs[r_dst] & 0xFFFF) << 16) | (regs[r_dst | 1] & 0xFFFF)
                if val32 & 0x80000000:
                    val32 -= 0x100000000
                psw &= ~(FLAG_N | FLAG_Z | FLAG_V | FLAG_C)
                if cnt > 0:
                    shift = min(cnt, 32)
                    carry_bit = (val32 >> (32 - shift)) & 1
                    res32 = val32 << shift
                    if carry_bit:
                        psw |= FLAG_C
                    orig_sign = val32 < 0
                    for k in range(1, shift + 1):
                        if ((val32 << k) < 0) != orig_sign:
                            psw |= FLAG_V
                            break
                elif cnt < 0:
                    shift = min(-cnt, 32)
                    carry_bit = (val32 >> (shift - 1)) & 1
                    res32 = val32 >> shift
                    if carry_bit:
                        psw |= FLAG_C
                else:
                    res32 = val32
                u32 = res32 & 0xFFFFFFFF
                regs[r_dst] = (u32 >> 16) & 0xFFFF
                regs[r_dst | 1] = u32 & 0xFFFF
                if u32 & 0x80000000:
                    psw |= FLAG_N
                if u32 == 0:
                    psw |= FLAG_Z
                trace.append(f"{tline} -> R{r_dst}:R{r_dst|1}={regs[r_dst]:06o}:{regs[r_dst|1]:06o}"); continue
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
        if stack_underflows:
            warn_list.append(f"STACK_UNDERFLOW_x{stack_underflows}")
        limit = max(1, int(getattr(self.valves, "warn_sample_limit", 32)))
        if len(warn_list) > limit:
            extra = len(warn_list) - limit
            warn_list = warn_list[:limit] + [f"WARN_TRUNCATED_+{extra}"]
        warn_str = ", ".join(warn_list) if warn_list else "none"
        return (
            f"EXIT: {exit_reason} (steps={steps}, cycles={total_cycles})\n"
            f"SUMMARY: STACK_USED={stack_used} UART_WRITTEN={uart_written} WARNINGS={warn_str}\n"
            f"REGS: {reg_str} PSW={psw:06o} SP_MIN={sp_min:06o} SP_MAX={sp_max:06o}\n"
            f"IO_OUT: '{io_text}' (oct=[{io_oct_list}])\n"
            f"MEM: {watch_mem}\n"
            f"TRACE_TAIL:\n  {tail}"
        )
