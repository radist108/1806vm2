import json
import os
import re
import sqlite3
import time
import uuid
from typing import Dict, List, Optional, Tuple
from expr_1806 import eval_expr_1806
from pydantic import BaseModel, Field

REG_MAP = {"R0": 0, "R1": 1, "R2": 2, "R3": 3, "R4": 4, "R5": 5, "SP": 6, "R6": 6, "PC": 7, "R7": 7}
SPECIAL_RU = {"ПУСК", "ШАГ", "ЧПТ", "ЧЧП", "ЧКСК", "ЧКСП", "ЗЧП", "ЗКСК", "ЗКСП"}
SUPPORTED_MNEMONICS = {
    "CLR", "CLRB", "COM", "COMB", "INC", "INCB", "DEC", "DECB", "NEG", "NEGB",
    "TST", "TSTB", "ASR", "ASRB", "ASL", "ASLB", "ROR", "RORB", "ROL", "ROLB",
    "ADC", "ADCB", "SBC", "SBCB", "SXT", "SWAB", "MFPS", "MTPS",
    "MOV", "MOVB", "CMP", "CMPB", "ADD", "SUB", "BIT", "BITB", "BIC", "BICB",
    "BIS", "BISB", "XOR",
    "BR", "BNE", "BEQ", "BPL", "BMI", "BVC", "BVS", "BCC", "BHIS", "BCS", "BLO",
    "BGE", "BLT", "BGT", "BLE", "BHI", "BLOS",
    "JMP", "JSR", "RTS", "MARK", "SOB", "EMT", "TRAP", "IOT", "BPT", "RTI", "RTT",
    "HALT", "WAIT", "RESET",
    "CLN", "CLZ", "CLV", "CLC", "CCC", "SEN", "SEZ", "SEV", "SEC", "SCC", "NOP",
    "MUL", "DIV", "ASH", "ASHC",
} | SPECIAL_RU
NO_OP_MNEMS = {"HALT", "WAIT", "RESET", "NOP", "RTI", "RTT", "IOT", "BPT", "CLN", "CLZ", "CLV", "CLC", "CCC", "SEN", "SEZ", "SEV", "SEC", "SCC"} | SPECIAL_RU
ONE_OP_MNEMS = {
    "CLR", "CLRB", "COM", "COMB", "INC", "INCB", "DEC", "DECB", "NEG", "NEGB",
    "TST", "TSTB", "ASR", "ASRB", "ASL", "ASLB", "ROR", "RORB", "ROL", "ROLB",
    "ADC", "ADCB", "SBC", "SBCB", "SXT", "SWAB", "MFPS", "MTPS",
    "JMP", "RTS", "MARK",
    "BR", "BNE", "BEQ", "BPL", "BMI", "BVC", "BVS", "BCC", "BHIS", "BCS", "BLO",
    "BGE", "BLT", "BGT", "BLE", "BHI", "BLOS", "EMT", "TRAP",
}
TWO_OP_MNEMS = {"MOV", "MOVB", "CMP", "CMPB", "ADD", "SUB", "BIT", "BITB", "BIC", "BICB", "BIS", "BISB", "XOR", "JSR", "SOB", "MUL", "DIV", "ASH", "ASHC"}
DEFAULT_CACHE_DB = r"C:\1806VM2\k1806vm2_images.sqlite3"
_IMAGES: Dict[str, dict] = {}

def _parse_asm_strings(rest: str, null_term: bool = False):
    out, i, n = [], 0, len(rest)
    esc = {'n': 10, 'r': 13, 't': 9, '0': 0, '\\': 92, '"': 34}
    while i < n:
        while i < n and rest[i] in ' ,\t': i += 1
        if i >= n: break
        if rest[i] != '"': return None
        i += 1
        while i < n and rest[i] != '"':
            if rest[i] == '\\' and i + 1 < n:
                out.append(esc.get(rest[i + 1], ord(rest[i + 1]) & 0xFF)); i += 2
            else:
                out.append(ord(rest[i]) & 0xFF); i += 1
        if i >= n or rest[i] != '"': return None
        i += 1
        if null_term: out.append(0)
    return out

def _split_macro_args(raw: str) -> List[str]:
    args: List[str] = []
    buf: List[str] = []
    depth = 0
    for ch in raw:
        if ch in "([":
            depth += 1
            buf.append(ch)
        elif ch in ")]":
            depth = max(0, depth - 1)
            buf.append(ch)
        elif ch == "," and depth == 0:
            args.append("".join(buf).strip())
            buf = []
        else:
            buf.append(ch)
    tail = "".join(buf).strip()
    if tail or args:
        args.append(tail)
    return args

def _eval_expr(expr: str, symbols: Dict[str, int], dot: int = 0) -> Optional[int]:
    s = expr.strip()
    if not s: return None
    if s.startswith('@#'): s = s[2:].strip()
    elif s.startswith('#'): s = s[1:].strip()
    return eval_expr_1806(s, symbols, dot=dot)

def _serialize_image(img: dict) -> str:
    payload = {
        "origin": img["origin"],
        "symbols": img["symbols"],
        "init_mem": {str(k): v for k, v in img.get("init_mem", {}).items()},
        "program": [[addr, line_no, mnem, ops] for addr, (line_no, mnem, ops) in img["program"].items()],
    }
    return json.dumps(payload, ensure_ascii=False)

def _connect_sqlite(db_path: str) -> sqlite3.Connection:
    os.makedirs(os.path.dirname(os.path.abspath(db_path)), exist_ok=True)
    conn = sqlite3.connect(db_path, timeout=15.0)
    conn.execute("PRAGMA journal_mode=WAL;")
    conn.execute("PRAGMA busy_timeout=5000;")
    return conn

def _save_image_sqlite(image_id: str, img: dict, db_path: str) -> None:
    conn = _connect_sqlite(db_path)
    try:
        conn.execute("CREATE TABLE IF NOT EXISTS images (image_id TEXT PRIMARY KEY, payload TEXT NOT NULL, created_at REAL NOT NULL)")
        conn.execute("INSERT OR REPLACE INTO images (image_id, payload, created_at) VALUES (?, ?, ?)", (image_id, _serialize_image(img), time.time()))
        conn.commit()
    finally:
        conn.close()

def _substitute_macro_line(line: str, bindings: Dict[str, str], suffix: str) -> str:
    code_part, comment_part = line, ""
    for sep in (";", "//"):
        if sep in line:
            idx = line.index(sep)
            code_part, comment_part = line[:idx], line[idx:]
            break
    code_sub = re.sub(r"@@([A-Za-zА-Яа-я_][A-Za-zА-Яа-я0-9_]*)", lambda m: f"{m.group(1)}{suffix}", code_part)
    for pname, pval in sorted(bindings.items(), key=lambda x: -len(x[0])):
        if pname:
            code_sub = re.sub(rf"(?<![A-Za-zА-Яа-я0-9_]){re.escape(pname)}(?![A-Za-zА-Яа-я0-9_])", lambda _m, v=pval: v, code_sub)
    return code_sub + comment_part

def _uniquify_macro_at_at(lines_with_no, uid: int):
    import re
    out = []
    for idx_i, (ln, raw) in enumerate(lines_with_no):
        if "@@" in raw:
            tag = f"M_{uid}_{ln}_{idx_i}"
            raw = re.sub(r"@@([A-Za-zА-Яа-я_][A-Za-zА-Яа-я0-9_]*)", rf"\1__{tag}", raw)
            raw = re.sub(r"@@(?![A-Za-zА-Яа-я_])", tag, raw)
        out.append((ln, raw))
    return out

class Tools:
    class Valves(BaseModel):
        default_origin_oct: str = Field(default="1000", description="Базовый адрес загрузки (octal)")
        max_macro_depth: int = Field(default=16, description="Максимальная глубина вложенных вызовов макросов")
        strict_address_bounds: bool = Field(default=True, description="Запрещать выход за 0o177777 и пересечение занятых слов")
        cache_db_path: str = Field(default=DEFAULT_CACHE_DB, description="Путь к общей SQLite-базе образов 1806ВМ2")
    def __init__(self): self.valves = self.Valves()

    def _expand_macros(self, source: str) -> Tuple[List[Tuple[int, str]], List[str]]:
        raw_lines = source.splitlines()
        macros: Dict[str, Tuple[List[Tuple[str, Optional[str]]], List[Tuple[int, str]]]] = {}
        errors: List[str] = []
        collected: List[Tuple[int, str]] = []
        i = 0
        while i < len(raw_lines):
            line_no = i + 1
            stripped = raw_lines[i].split(";", 1)[0].split("//", 1)[0].strip()
            if stripped.upper().startswith(".MACRO"):
                header = stripped[6:].strip()
                parts = re.split(r"[\s,]+", header, maxsplit=1)
                mname = parts[0].upper() if parts and parts[0] else ""
                if not re.match(r"^[A-Za-zА-Яа-я_][A-Za-zА-Яа-я0-9_]*$", mname):
                    errors.append(f"line {line_no}: invalid macro name '{mname}'")
                    mname = ""
                params: List[Tuple[str, Optional[str]]] = []
                if len(parts) > 1 and parts[1].strip():
                    for p in _split_macro_args(parts[1]):
                        if "=" in p:
                            pname, pdef = p.split("=", 1)
                            params.append((pname.strip(), pdef.strip()))
                        else:
                            params.append((p.strip(), None))
                body: List[Tuple[int, str]] = []
                i += 1
                closed = False
                while i < len(raw_lines):
                    b_no, b_line = i + 1, raw_lines[i]
                    if b_line.split(";", 1)[0].split("//", 1)[0].strip().upper() == ".ENDM":
                        closed = True
                        break
                    body.append((b_no, b_line))
                    i += 1
                if not closed:
                    errors.append(f"line {line_no}: unclosed .MACRO '{mname}'")
                    break
                if mname: macros[mname] = (params, body)
                i += 1
                continue
            collected.append((line_no, raw_lines[i]))
            i += 1
        expanded: List[Tuple[int, str]] = []
        uid_counter = [0]
        def expand_block(lines: List[Tuple[int, str]], depth: int, call_stack: List[str]) -> None:
            if depth > self.valves.max_macro_depth:
                errors.append(f"macro recursion limit ({self.valves.max_macro_depth}) exceeded: {' -> '.join(call_stack)}")
                return
            for src_line_no, raw in lines:
                code = raw.split(";", 1)[0].split("//", 1)[0].strip()
                if not code: continue
                label_prefix, rest = "", code
                if ":" in code:
                    maybe_lbl, after = code.split(":", 1)
                    if re.match(r"^[A-Za-zА-Яа-я_][A-Za-zА-Яа-я0-9_]*$", maybe_lbl.strip()):
                        label_prefix = f"{maybe_lbl.strip()}: "
                        rest = after.strip()
                if not rest:
                    expanded.append((src_line_no, label_prefix.rstrip()))
                    continue
                parts = rest.split(None, 1)
                head = parts[0].upper()
                if head in macros:
                    params, body = macros[head]
                    call_args = _split_macro_args(parts[1]) if len(parts) > 1 else []
                    if len(call_args) > len(params):
                        errors.append(f"line {src_line_no}: macro {head} expects at most {len(params)} args, got {len(call_args)}")
                    bindings: Dict[str, str] = {}
                    for idx, (pname, pdef) in enumerate(params):
                        if idx < len(call_args) and call_args[idx] != "": bindings[pname] = call_args[idx]
                        elif pdef is not None: bindings[pname] = pdef
                        else:
                            errors.append(f"line {src_line_no}: macro {head} missing required arg '{pname}'")
                            bindings[pname] = ""
                    uid_counter[0] += 1
                    suffix = f"_M{uid_counter[0]}"
                    inst_body = [(src_line_no if depth == 0 else b_no, _substitute_macro_line(b_raw, bindings, suffix)) for b_no, b_raw in body]
                    if label_prefix: expanded.append((src_line_no, label_prefix.rstrip()))
                    expand_block(inst_body, depth + 1, call_stack + [head])
                else:
                    expanded.append((src_line_no, raw))
        cond_syms = {}
        for _ln, _raw in collected:
            _c = _strip_comment(_raw)
            if _c.upper().startswith('.EQU '):
                _p = _c.split(None, 2)
                if len(_p) >= 3:
                    _v = eval_expr_1806(_p[2], cond_syms, dot=0)
                    if _v is not None: cond_syms[_p[1].strip()] = _v & 0xFFFF
        rept_expanded = _expand_rept_blocks(collected, cond_syms, errors)
        if_filtered = _filter_if_blocks(rept_expanded, cond_syms, errors)
        expand_block(if_filtered, 0, [])
        expanded = _uniquify_macro_at_at(expanded, 1)
        return expanded, errors

    async def expand_macros_1806(self, source: str) -> str:
        expanded, errors = self._expand_macros(source)
        if errors: return "MACRO_EXPAND: FAIL\n" + "\n".join(errors)
        return "MACRO_EXPAND: OK\n" + "\n".join(f"{ln:04d}: {txt}" for ln, txt in expanded)

    async def assemble_1806(self, source: str, origin_oct: Optional[str] = None) -> str:
        # --- v2 pipeline hook (with fallback) ---
        try:
            import re as _re_v2
            from pipeline_1806 import assemble_v2
            try:
                _ok_v2, _out_v2, _payload_v2 = assemble_v2(source, origin_oct=origin_oct)
            except TypeError:
                _ok_v2, _out_v2, _payload_v2 = assemble_v2(source)
            if _ok_v2 and isinstance(_payload_v2, dict):
                _raw_words = _payload_v2.get('words') or []
                _raw_syms = _payload_v2.get('symbols') or []
                _entry = int(_payload_v2.get('entry', 0o1000)) & 0xFFFF
                _init_mem = {int(a) & 0xFFFF: int(w) & 0xFFFF for a, w in _raw_words}
                _syms = {str(k): int(v) & 0xFFFF for k, v in _raw_syms}
                _listing = _payload_v2.get('listing') or []
                _list_by_addr = {int(x.get('addr', -1)): x for x in _listing if isinstance(x, dict)}
                _program = {
                    addr: (_list_by_addr.get(addr, {}).get('line_no', 0), addr, 'WORD', [word])
                    for addr, word in sorted(_init_mem.items())
                }
                _m = _re_v2.search(r'image_id=([0-9a-fA-F]+)', _out_v2 or '')
                _img_id = _m.group(1) if _m else None
                if _img_id:
                    _img = {'origin': _entry, 'entry': _entry, 'symbols': _syms, 'program': _program, 'init_mem': _init_mem}
                    _IMAGES[_img_id] = _img
                    _db = getattr(getattr(self, 'valves', None), 'cache_db_path', None)
                    if _db:
                        try:
                            _save_image_sqlite(_img_id, _img, _db)
                        except Exception:
                            pass
                if hasattr(self, '_last_image'):
                    self._last_image = {'entry': _entry, 'words': _init_mem, 'symbols': _syms}
                return _out_v2
        except Exception:
            pass
        origin_str = (origin_oct or self.valves.default_origin_oct).strip()
        try: origin = int(origin_str, 8)
        except ValueError: return f"ASSEMBLE: FAIL\nНеверный origin_oct: '{origin_str}'"
        if self.valves.strict_address_bounds and not (0 <= origin <= 0xFFFF):
            return f"ASSEMBLE: FAIL\norigin out of 16-bit range: '{origin_str}'"
        origin &= 0xFFFF
        expanded, macro_errors = self._expand_macros(source)
        if macro_errors: return "ASSEMBLE: FAIL\n" + "\n".join(macro_errors)
        symbols: Dict[str, int] = {}
        errors: List[str] = []
        init_mem: Dict[int, int] = {}
        occupied_words: Dict[int, int] = {}
        def write_init_byte(a: int, b: int, line_no: int) -> None:
            if self.valves.strict_address_bounds and not (0 <= a <= 0xFFFF):
                errors.append(f"line {line_no}: address 0o{a:o} out of range"); return
            a &= 0xFFFF; even = a & ~1; cur = init_mem.get(even, 0)
            init_mem[even] = ((cur & 0xFF00) | (b & 0xFF)) if (a % 2 == 0) else ((cur & 0x00FF) | ((b & 0xFF) << 8))
        scan_addr = origin
        for line_no, raw in expanded:
            code = raw.split(";", 1)[0].split("//", 1)[0].strip()
            if not code: continue
            if code.upper().startswith(".ORG"):
                parts = code.split(None, 1)
                if len(parts) != 2: errors.append(f"line {line_no}: .ORG requires address"); continue
                val = _eval_expr(parts[1], symbols)
                if val is None: errors.append(f"line {line_no}: bad .ORG '{parts[1]}'")
                elif self.valves.strict_address_bounds and not (0 <= val <= 0xFFFF): errors.append(f"line {line_no}: .ORG out of range '{parts[1]}'")
                else: scan_addr = val & 0xFFFF
                continue
            while ":" in code:
                lbl, rest = code.split(":", 1); lbl = lbl.strip()
                if not re.match(r"^[A-Za-zА-Яа-я_][A-Za-zА-Яа-я0-9_]*$", lbl): errors.append(f"line {line_no}: invalid label '{lbl}'"); break
                if lbl in symbols: errors.append(f"line {line_no}: duplicate label '{lbl}'")
                symbols[lbl] = scan_addr & 0xFFFF; code = rest.strip()
            if not code: continue
            up = code.upper()
            if up.startswith(".EQU "):
                parts = code.split(None, 2)
                if len(parts) < 3: errors.append(f"line {line_no}: .EQU requires name and expr"); continue
                val = _eval_expr(parts[2], symbols, scan_addr & 0xFFFF)
                if val is None: errors.append(f"line {line_no}: bad .EQU '{parts[2]}'"); continue
                symbols[parts[1].strip()] = val & 0xFFFF; continue
            if "=" in code and not code.lstrip().startswith((".", ";", "//")) and ":" not in code.split("=", 1)[0]:
                sname, rexpr = [x.strip() for x in code.split("=", 1)]
                val = _eval_expr(rexpr, symbols, scan_addr & 0xFFFF)
                if val is None: errors.append(f"line {line_no}: bad assignment '{code}'"); continue
                symbols[sname] = val & 0xFFFF; continue
            if up == ".EVEN" or up.startswith(".EVEN "):
                if scan_addr % 2 == 1: scan_addr += 1
                continue
            if up.startswith(".BLKW"):
                rest = code.split(None, 1)[1] if len(code.split(None, 1)) > 1 else ""
                cnt = _eval_expr(rest, symbols, scan_addr & 0xFFFF)
                if cnt is None: errors.append(f"line {line_no}: bad .BLKW '{rest}'"); continue
                if scan_addr % 2 == 1: scan_addr += 1
                scan_addr += 2 * cnt; continue
            if up.startswith(".BLKB"):
                rest = code.split(None, 1)[1] if len(code.split(None, 1)) > 1 else ""
                cnt = _eval_expr(rest, symbols, scan_addr & 0xFFFF)
                if cnt is None: errors.append(f"line {line_no}: bad .BLKB '{rest}'"); continue
                scan_addr += cnt
                if scan_addr % 2 == 1: scan_addr += 1
                continue
            if up.startswith(".ASCIZ") or up.startswith(".ASCII"):
                is_z = up.startswith(".ASCIZ")
                rest = code.split(None, 1)[1] if len(code.split(None, 1)) > 1 else ""
                bs = _parse_asm_strings(rest, null_term=is_z)
                if bs is None: errors.append(f"line {line_no}: bad string directive '{code}'"); continue
                scan_addr += len(bs)
                if scan_addr % 2 == 1: scan_addr += 1
                continue
            if up.startswith(".WORD"):
                rest = code.split(None, 1)[1] if len(code.split(None, 1)) > 1 else ""
                scan_addr += 2 * max(1, len([p.strip() for p in rest.split(",") if p.strip()]))
            elif up.startswith(".BYTE"):
                rest = code.split(None, 1)[1] if len(code.split(None, 1)) > 1 else ""
                scan_addr += max(1, len([p.strip() for p in rest.split(",") if p.strip()]))
                if scan_addr % 2 == 1: scan_addr += 1
            else: scan_addr += 2
            if self.valves.strict_address_bounds and scan_addr > 0x10000:
                errors.append(f"line {line_no}: address overflow past 0o177777"); break
        if errors: return "ASSEMBLE: FAIL\n" + "\n".join(errors)
        addr = origin
        parsed: List[Tuple[int, int, str, List[str]]] = []
        for line_no, raw in expanded:
            code = raw.split(";", 1)[0].split("//", 1)[0].strip()
            if not code: continue
            if code.upper().startswith(".ORG"):
                val = _eval_expr(code.split(None, 1)[1], symbols)
                if val is not None: addr = val & 0xFFFF
                continue
            while ":" in code: _, code = code.split(":", 1); code = code.strip()
            if not code: continue
            up = code.upper()
            if up.startswith(".WORD"):
                rest = code.split(None, 1)[1] if len(code.split(None, 1)) > 1 else ""
                for tok in [p.strip() for p in rest.split(",") if p.strip()]:
                    val = _eval_expr(tok, symbols)
                    if val is None: errors.append(f"line {line_no}: bad .WORD '{tok}'")
                    else:
                        w_addr = addr & 0xFFFF
                        if self.valves.strict_address_bounds and w_addr in occupied_words:
                            errors.append(f"line {line_no}: overlap at 0o{w_addr:06o} (prev line {occupied_words[w_addr]})")
                        occupied_words[w_addr] = line_no; init_mem[w_addr] = val & 0xFFFF; addr += 2
                continue
            if up.startswith(".EQU ") or ("=" in code and not code.lstrip().startswith((".", ";", "//")) and ":" not in code.split("=", 1)[0]):
                continue
            if up == ".EVEN" or up.startswith(".EVEN "):
                if addr % 2 == 1: write_init_byte(addr, 0, line_no); addr += 1
                continue
            if up.startswith(".BLKW"):
                rest = code.split(None, 1)[1] if len(code.split(None, 1)) > 1 else ""
                cnt = _eval_expr(rest, symbols, addr & 0xFFFF)
                if cnt is None: errors.append(f"line {line_no}: bad .BLKW '{rest}'"); continue
                if addr % 2 == 1: addr += 1
                for _ in range(cnt):
                    w_addr = addr & 0xFFFF
                    occupied_words[w_addr] = line_no; init_mem[w_addr] = 0; addr += 2
                continue
            if up.startswith(".BLKB"):
                rest = code.split(None, 1)[1] if len(code.split(None, 1)) > 1 else ""
                cnt = _eval_expr(rest, symbols, addr & 0xFFFF)
                if cnt is None: errors.append(f"line {line_no}: bad .BLKB '{rest}'"); continue
                for _ in range(cnt): write_init_byte(addr, 0, line_no); addr += 1
                if addr % 2 == 1: addr += 1
                continue
            if up.startswith(".ASCIZ") or up.startswith(".ASCII"):
                is_z = up.startswith(".ASCIZ")
                rest = code.split(None, 1)[1] if len(code.split(None, 1)) > 1 else ""
                bs = _parse_asm_strings(rest, null_term=is_z)
                if bs is None: errors.append(f"line {line_no}: bad string directive '{code}'"); continue
                for b in bs: write_init_byte(addr, b, line_no); addr += 1
                if addr % 2 == 1: addr += 1
                continue
            if up.startswith(".BYTE"):
                rest = code.split(None, 1)[1] if len(code.split(None, 1)) > 1 else ""
                for tok in [p.strip() for p in rest.split(",") if p.strip()]:
                    val = _eval_expr(tok, symbols)
                    if val is None: errors.append(f"line {line_no}: bad .BYTE '{tok}'")
                    else: write_init_byte(addr, val, line_no); addr += 1
                if addr % 2 == 1: addr += 1
                continue
            parts = code.split(None, 1)
            mnem = parts[0] if parts[0] in SPECIAL_RU else parts[0].upper()
            if mnem not in SUPPORTED_MNEMONICS: errors.append(f"line {line_no}: unsupported mnemonic '{mnem}'"); continue
            rest = parts[1].strip() if len(parts) > 1 else ""
            ops = _split_macro_args(rest) if rest else []
            if mnem in NO_OP_MNEMS and len(ops) != 0: errors.append(f"line {line_no}: {mnem} expects 0 operands, got {len(ops)}")
            elif mnem in ONE_OP_MNEMS and len(ops) not in ((0, 1) if mnem in {"EMT", "TRAP"} else (1,)): errors.append(f"line {line_no}: {mnem} expects 1 operand, got {len(ops)}")
            elif mnem in TWO_OP_MNEMS and len(ops) != 2: errors.append(f"line {line_no}: {mnem} expects 2 operands, got {len(ops)}")
            w_addr = addr & 0xFFFF
            if self.valves.strict_address_bounds and w_addr in occupied_words:
                errors.append(f"line {line_no}: overlap at 0o{w_addr:06o} (prev line {occupied_words[w_addr]})")
            occupied_words[w_addr] = line_no; parsed.append((line_no, w_addr, mnem, ops)); addr += 2
        if errors: return "ASSEMBLE: FAIL\n" + "\n".join(errors)
        program = {p_addr: (line_no, mnem, ops) for line_no, p_addr, mnem, ops in parsed}
        image_id = str(uuid.uuid4())[:8]
        img = {"origin": origin, "symbols": symbols, "program": program, "init_mem": init_mem}
        _IMAGES[image_id] = img
        _save_image_sqlite(image_id, img, self.valves.cache_db_path)
        sym_str = ", ".join(f"{k}={v:06o}" for k, v in symbols.items()) or "none"
        return f"ASSEMBLE: OK\nimage_id={image_id} entry={origin:06o} words={len(program)} data_words={len(init_mem)}\nsymbols: {sym_str}"
def _strip_comment(line: str) -> str:
    return line.split(';', 1)[0].split('//', 1)[0].strip()

def _expand_rept_blocks(items, symbols, errors):
    out = []
    i = 0
    n = len(items)
    while i < n:
        ln, raw = items[i]
        code = _strip_comment(raw)
        up = code.upper()
        if up.startswith('.REPT ') or up == '.REPT':
            expr = code[5:].strip()
            cnt = eval_expr_1806(expr, symbols, dot=0) if expr else None
            if cnt is None:
                errors.append(f'line {ln}: bad .REPT count \'{expr}\'')
                cnt = 0
            depth = 1
            i += 1
            body = []
            while i < n and depth > 0:
                bln, braw = items[i]
                bup = _strip_comment(braw).upper()
                if bup.startswith('.REPT ') or bup == '.REPT': depth += 1
                elif bup == '.ENDR':
                    depth -= 1
                    if depth == 0: i += 1; break
                body.append((bln, braw))
                i += 1
            if depth != 0:
                errors.append(f'line {ln}: unclosed .REPT')
                break
            expanded_body = _expand_rept_blocks(body, symbols, errors)
            for r_idx in range(max(0, cnt)):
                for eln, eraw in expanded_body:
                    out.append((eln, eraw.replace('@@', f'__R{ln}_{r_idx}_')))
            continue
        out.append((ln, raw))
        i += 1
    return out

def _eval_if_cond(expr: str, symbols, errors, ln: int) -> bool:
    s = expr.strip()
    if not s:
        errors.append(f'line {ln}: .IF requires expression')
        return False
    up = s.upper()
    if up.startswith('DEF '):
        name = s[4:].strip()
        return (name in symbols) or (name.upper() in symbols)
    if up.startswith('NDEF '):
        name = s[5:].strip()
        return not ((name in symbols) or (name.upper() in symbols))
    val = eval_expr_1806(s, symbols, dot=0)
    if val is None:
        errors.append(f'line {ln}: bad .IF expr \'{s}\'')
        return False
    return val != 0

def _filter_if_blocks(items, symbols, errors):
    out = []
    stack = []  # (active_now, seen_else, parent_active)
    for ln, raw in items:
        code = _strip_comment(raw)
        up = code.upper()
        if up.startswith('.IF ') or up == '.IF':
            parent_ok = stack[-1][0] if stack else True
            cond = _eval_if_cond(code[3:], symbols, errors, ln) if parent_ok else False
            stack.append([parent_ok and cond, False, parent_ok])
            continue
        if up == '.ELSE':
            if not stack:
                errors.append(f'line {ln}: unexpected .ELSE')
                continue
            st = stack[-1]
            if st[1]:
                errors.append(f'line {ln}: duplicate .ELSE')
                continue
            st[1] = True
            st[0] = st[2] and (not st[0])
            continue
        if up == '.ENDC':
            if not stack:
                errors.append(f'line {ln}: unexpected .ENDC')
                continue
            stack.pop()
            continue
        if stack and not stack[-1][0]:
            continue
        out.append((ln, raw))
    if stack:
        errors.append('unclosed .IF block (missing .ENDC)')
    return out

    def _expand_macros(self, source: str) -> Tuple[List[Tuple[int, str]], List[str]]:
        raw_lines = source.splitlines()
        macros: Dict[str, Tuple[List[Tuple[str, Optional[str]]], List[Tuple[int, str]]]] = {}
        errors: List[str] = []
        collected: List[Tuple[int, str]] = []
        i = 0
        while i < len(raw_lines):
            line_no = i + 1
            stripped = raw_lines[i].split(";", 1)[0].split("//", 1)[0].strip()
            if stripped.upper().startswith(".MACRO"):
                header = stripped[6:].strip()
                parts = re.split(r"[\s,]+", header, maxsplit=1)
                mname = parts[0].upper() if parts and parts[0] else ""
                if not re.match(r"^[A-Za-zА-Яа-я_][A-Za-zА-Яа-я0-9_]*$", mname):
                    errors.append(f"line {line_no}: invalid macro name '{mname}'")
                    mname = ""
                params: List[Tuple[str, Optional[str]]] = []
                if len(parts) > 1 and parts[1].strip():
                    for p in _split_macro_args(parts[1]):
                        if "=" in p:
                            pname, pdef = p.split("=", 1)
                            params.append((pname.strip(), pdef.strip()))
                        else:
                            params.append((p.strip(), None))
                body: List[Tuple[int, str]] = []
                i += 1
                closed = False
                while i < len(raw_lines):
                    b_no, b_line = i + 1, raw_lines[i]
                    if b_line.split(";", 1)[0].split("//", 1)[0].strip().upper() == ".ENDM":
                        closed = True
                        break
                    body.append((b_no, b_line))
                    i += 1
                if not closed:
                    errors.append(f"line {line_no}: unclosed .MACRO '{mname}'")
                    break
                if mname: macros[mname] = (params, body)
                i += 1
                continue
            collected.append((line_no, raw_lines[i]))
            i += 1
        expanded: List[Tuple[int, str]] = []
        uid_counter = [0]
        def expand_block(lines: List[Tuple[int, str]], depth: int, call_stack: List[str]) -> None:
            if depth > self.valves.max_macro_depth:
                errors.append(f"macro recursion limit ({self.valves.max_macro_depth}) exceeded: {' -> '.join(call_stack)}")
                return
            for src_line_no, raw in lines:
                code = raw.split(";", 1)[0].split("//", 1)[0].strip()
                if not code: continue
                label_prefix, rest = "", code
                if ":" in code:
                    maybe_lbl, after = code.split(":", 1)
                    if re.match(r"^[A-Za-zА-Яа-я_][A-Za-zА-Яа-я0-9_]*$", maybe_lbl.strip()):
                        label_prefix = f"{maybe_lbl.strip()}: "
                        rest = after.strip()
                if not rest:
                    expanded.append((src_line_no, label_prefix.rstrip()))
                    continue
                parts = rest.split(None, 1)
                head = parts[0].upper()
                if head in macros:
                    params, body = macros[head]
                    call_args = _split_macro_args(parts[1]) if len(parts) > 1 else []
                    if len(call_args) > len(params):
                        errors.append(f"line {src_line_no}: macro {head} expects at most {len(params)} args, got {len(call_args)}")
                    bindings: Dict[str, str] = {}
                    for idx, (pname, pdef) in enumerate(params):
                        if idx < len(call_args) and call_args[idx] != "": bindings[pname] = call_args[idx]
                        elif pdef is not None: bindings[pname] = pdef
                        else:
                            errors.append(f"line {src_line_no}: macro {head} missing required arg '{pname}'")
                            bindings[pname] = ""
                    uid_counter[0] += 1
                    suffix = f"_M{uid_counter[0]}"
                    inst_body = [(src_line_no if depth == 0 else b_no, _substitute_macro_line(b_raw, bindings, suffix)) for b_no, b_raw in body]
                    if label_prefix: expanded.append((src_line_no, label_prefix.rstrip()))
                    expand_block(inst_body, depth + 1, call_stack + [head])
                else:
                    expanded.append((src_line_no, raw))
        cond_syms = {}
        for _ln, _raw in collected:
            _c = _strip_comment(_raw)
            if _c.upper().startswith('.EQU '):
                _p = _c.split(None, 2)
                if len(_p) >= 3:
                    _v = eval_expr_1806(_p[2], cond_syms, dot=0)
                    if _v is not None: cond_syms[_p[1].strip()] = _v & 0xFFFF
        rept_expanded = _expand_rept_blocks(collected, cond_syms, errors)
        if_filtered = _filter_if_blocks(rept_expanded, cond_syms, errors)
        expand_block(if_filtered, 0, [])
        return expanded, errors
    async def expand_macros_1806(self, source: str) -> str:
        expanded, errors = self._expand_macros(source)
        if errors: return "MACRO_EXPAND: FAIL\n" + "\n".join(errors)
        return "MACRO_EXPAND: OK\n" + "\n".join(f"{ln:04d}: {txt}" for ln, txt in expanded)
    async def assemble_1806(self, source: str, origin_oct: Optional[str] = None) -> str:
        # --- v2 pipeline hook (with fallback) ---
        try:
            import re as _re_v2
            from pipeline_1806 import assemble_v2
            try:
                _ok_v2, _out_v2, _payload_v2 = assemble_v2(source, origin_oct=origin_oct)
            except TypeError:
                _ok_v2, _out_v2, _payload_v2 = assemble_v2(source)
            if _ok_v2 and isinstance(_payload_v2, dict):
                _raw_words = _payload_v2.get('words') or []
                _raw_syms = _payload_v2.get('symbols') or []
                _entry = int(_payload_v2.get('entry', 0o1000)) & 0xFFFF
                _init_mem = {int(a) & 0xFFFF: int(w) & 0xFFFF for a, w in _raw_words}
                _syms = {str(k): int(v) & 0xFFFF for k, v in _raw_syms}
                _listing = _payload_v2.get('listing') or []
                _list_by_addr = {int(x.get('addr', -1)): x for x in _listing if isinstance(x, dict)}
                _program = {
                    addr: (_list_by_addr.get(addr, {}).get('line_no', 0), addr, 'WORD', [word])
                    for addr, word in sorted(_init_mem.items())
                }
                _m = _re_v2.search(r'image_id=([0-9a-fA-F]+)', _out_v2 or '')
                _img_id = _m.group(1) if _m else None
                if _img_id:
                    _img = {'origin': _entry, 'entry': _entry, 'symbols': _syms, 'program': _program, 'init_mem': _init_mem}
                    _IMAGES[_img_id] = _img
                    _db = getattr(getattr(self, 'valves', None), 'cache_db_path', None)
                    if _db:
                        try:
                            _save_image_sqlite(_img_id, _img, _db)
                        except Exception:
                            pass
                if hasattr(self, '_last_image'):
                    self._last_image = {'entry': _entry, 'words': _init_mem, 'symbols': _syms}
                return _out_v2
        except Exception:
            pass
        origin_str = (origin_oct or self.valves.default_origin_oct).strip()
        try: origin = int(origin_str, 8)
        except ValueError: return f"ASSEMBLE: FAIL\nНеверный origin_oct: '{origin_str}'"
        if self.valves.strict_address_bounds and not (0 <= origin <= 0xFFFF):
            return f"ASSEMBLE: FAIL\norigin out of 16-bit range: '{origin_str}'"
        origin &= 0xFFFF
        expanded, macro_errors = self._expand_macros(source)
        if macro_errors: return "ASSEMBLE: FAIL\n" + "\n".join(macro_errors)
        symbols: Dict[str, int] = {}
        errors: List[str] = []
        init_mem: Dict[int, int] = {}
        occupied_words: Dict[int, int] = {}
        def write_init_byte(a: int, b: int, line_no: int) -> None:
            if self.valves.strict_address_bounds and not (0 <= a <= 0xFFFF):
                errors.append(f"line {line_no}: address 0o{a:o} out of range"); return
            a &= 0xFFFF; even = a & ~1; cur = init_mem.get(even, 0)
            init_mem[even] = ((cur & 0xFF00) | (b & 0xFF)) if (a % 2 == 0) else ((cur & 0x00FF) | ((b & 0xFF) << 8))
        scan_addr = origin
        for line_no, raw in expanded:
            code = raw.split(";", 1)[0].split("//", 1)[0].strip()
            if not code: continue
            if code.upper().startswith(".ORG"):
                parts = code.split(None, 1)
                if len(parts) != 2: errors.append(f"line {line_no}: .ORG requires address"); continue
                val = _eval_expr(parts[1], symbols)
                if val is None: errors.append(f"line {line_no}: bad .ORG '{parts[1]}'")
                elif self.valves.strict_address_bounds and not (0 <= val <= 0xFFFF): errors.append(f"line {line_no}: .ORG out of range '{parts[1]}'")
                else: scan_addr = val & 0xFFFF
                continue
            while ":" in code:
                lbl, rest = code.split(":", 1); lbl = lbl.strip()
                if not re.match(r"^[A-Za-zА-Яа-я_][A-Za-zА-Яа-я0-9_]*$", lbl): errors.append(f"line {line_no}: invalid label '{lbl}'"); break
                if lbl in symbols: errors.append(f"line {line_no}: duplicate label '{lbl}'")
                symbols[lbl] = scan_addr & 0xFFFF; code = rest.strip()
            if not code: continue
            up = code.upper()
            if up.startswith(".EQU "):
                parts = code.split(None, 2)
                if len(parts) < 3: errors.append(f"line {line_no}: .EQU requires name and expr"); continue
                val = _eval_expr(parts[2], symbols, scan_addr & 0xFFFF)
                if val is None: errors.append(f"line {line_no}: bad .EQU '{parts[2]}'"); continue
                symbols[parts[1].strip()] = val & 0xFFFF; continue
            if "=" in code and not code.lstrip().startswith((".", ";", "//")) and ":" not in code.split("=", 1)[0]:
                sname, rexpr = [x.strip() for x in code.split("=", 1)]
                val = _eval_expr(rexpr, symbols, scan_addr & 0xFFFF)
                if val is None: errors.append(f"line {line_no}: bad assignment '{code}'"); continue
                symbols[sname] = val & 0xFFFF; continue
            if up == ".EVEN" or up.startswith(".EVEN "):
                if scan_addr % 2 == 1: scan_addr += 1
                continue
            if up.startswith(".BLKW"):
                rest = code.split(None, 1)[1] if len(code.split(None, 1)) > 1 else ""
                cnt = _eval_expr(rest, symbols, scan_addr & 0xFFFF)
                if cnt is None: errors.append(f"line {line_no}: bad .BLKW '{rest}'"); continue
                if scan_addr % 2 == 1: scan_addr += 1
                scan_addr += 2 * cnt; continue
            if up.startswith(".BLKB"):
                rest = code.split(None, 1)[1] if len(code.split(None, 1)) > 1 else ""
                cnt = _eval_expr(rest, symbols, scan_addr & 0xFFFF)
                if cnt is None: errors.append(f"line {line_no}: bad .BLKB '{rest}'"); continue
                scan_addr += cnt
                if scan_addr % 2 == 1: scan_addr += 1
                continue
            if up.startswith(".ASCIZ") or up.startswith(".ASCII"):
                is_z = up.startswith(".ASCIZ")
                rest = code.split(None, 1)[1] if len(code.split(None, 1)) > 1 else ""
                bs = _parse_asm_strings(rest, null_term=is_z)
                if bs is None: errors.append(f"line {line_no}: bad string directive '{code}'"); continue
                scan_addr += len(bs)
                if scan_addr % 2 == 1: scan_addr += 1
                continue
            if up.startswith(".WORD"):
                rest = code.split(None, 1)[1] if len(code.split(None, 1)) > 1 else ""
                scan_addr += 2 * max(1, len([p.strip() for p in rest.split(",") if p.strip()]))
            elif up.startswith(".BYTE"):
                rest = code.split(None, 1)[1] if len(code.split(None, 1)) > 1 else ""
                scan_addr += max(1, len([p.strip() for p in rest.split(",") if p.strip()]))
                if scan_addr % 2 == 1: scan_addr += 1
            else: scan_addr += 2
            if self.valves.strict_address_bounds and scan_addr > 0x10000:
                errors.append(f"line {line_no}: address overflow past 0o177777"); break
        if errors: return "ASSEMBLE: FAIL\n" + "\n".join(errors)
        addr = origin
        parsed: List[Tuple[int, int, str, List[str]]] = []
        for line_no, raw in expanded:
            code = raw.split(";", 1)[0].split("//", 1)[0].strip()
            if not code: continue
            if code.upper().startswith(".ORG"):
                val = _eval_expr(code.split(None, 1)[1], symbols)
                if val is not None: addr = val & 0xFFFF
                continue
            while ":" in code: _, code = code.split(":", 1); code = code.strip()
            if not code: continue
            up = code.upper()
            if up.startswith(".WORD"):
                rest = code.split(None, 1)[1] if len(code.split(None, 1)) > 1 else ""
                for tok in [p.strip() for p in rest.split(",") if p.strip()]:
                    val = _eval_expr(tok, symbols)
                    if val is None: errors.append(f"line {line_no}: bad .WORD '{tok}'")
                    else:
                        w_addr = addr & 0xFFFF
                        if self.valves.strict_address_bounds and w_addr in occupied_words:
                            errors.append(f"line {line_no}: overlap at 0o{w_addr:06o} (prev line {occupied_words[w_addr]})")
                        occupied_words[w_addr] = line_no; init_mem[w_addr] = val & 0xFFFF; addr += 2
                continue
            if up.startswith(".EQU ") or ("=" in code and not code.lstrip().startswith((".", ";", "//")) and ":" not in code.split("=", 1)[0]):
                continue
            if up == ".EVEN" or up.startswith(".EVEN "):
                if addr % 2 == 1: write_init_byte(addr, 0, line_no); addr += 1
                continue
            if up.startswith(".BLKW"):
                rest = code.split(None, 1)[1] if len(code.split(None, 1)) > 1 else ""
                cnt = _eval_expr(rest, symbols, addr & 0xFFFF)
                if cnt is None: errors.append(f"line {line_no}: bad .BLKW '{rest}'"); continue
                if addr % 2 == 1: addr += 1
                for _ in range(cnt):
                    w_addr = addr & 0xFFFF
                    occupied_words[w_addr] = line_no; init_mem[w_addr] = 0; addr += 2
                continue
            if up.startswith(".BLKB"):
                rest = code.split(None, 1)[1] if len(code.split(None, 1)) > 1 else ""
                cnt = _eval_expr(rest, symbols, addr & 0xFFFF)
                if cnt is None: errors.append(f"line {line_no}: bad .BLKB '{rest}'"); continue
                for _ in range(cnt): write_init_byte(addr, 0, line_no); addr += 1
                if addr % 2 == 1: addr += 1
                continue
            if up.startswith(".ASCIZ") or up.startswith(".ASCII"):
                is_z = up.startswith(".ASCIZ")
                rest = code.split(None, 1)[1] if len(code.split(None, 1)) > 1 else ""
                bs = _parse_asm_strings(rest, null_term=is_z)
                if bs is None: errors.append(f"line {line_no}: bad string directive '{code}'"); continue
                for b in bs: write_init_byte(addr, b, line_no); addr += 1
                if addr % 2 == 1: addr += 1
                continue
            if up.startswith(".BYTE"):
                rest = code.split(None, 1)[1] if len(code.split(None, 1)) > 1 else ""
                for tok in [p.strip() for p in rest.split(",") if p.strip()]:
                    val = _eval_expr(tok, symbols)
                    if val is None: errors.append(f"line {line_no}: bad .BYTE '{tok}'")
                    else: write_init_byte(addr, val, line_no); addr += 1
                if addr % 2 == 1: addr += 1
                continue
            parts = code.split(None, 1)
            mnem = parts[0] if parts[0] in SPECIAL_RU else parts[0].upper()
            if mnem not in SUPPORTED_MNEMONICS: errors.append(f"line {line_no}: unsupported mnemonic '{mnem}'"); continue
            rest = parts[1].strip() if len(parts) > 1 else ""
            ops = _split_macro_args(rest) if rest else []
            if mnem in NO_OP_MNEMS and len(ops) != 0: errors.append(f"line {line_no}: {mnem} expects 0 operands, got {len(ops)}")
            elif mnem in ONE_OP_MNEMS and len(ops) not in ((0, 1) if mnem in {"EMT", "TRAP"} else (1,)): errors.append(f"line {line_no}: {mnem} expects 1 operand, got {len(ops)}")
            elif mnem in TWO_OP_MNEMS and len(ops) != 2: errors.append(f"line {line_no}: {mnem} expects 2 operands, got {len(ops)}")
            w_addr = addr & 0xFFFF
            if self.valves.strict_address_bounds and w_addr in occupied_words:
                errors.append(f"line {line_no}: overlap at 0o{w_addr:06o} (prev line {occupied_words[w_addr]})")
            occupied_words[w_addr] = line_no; parsed.append((line_no, w_addr, mnem, ops)); addr += 2
        if errors: return "ASSEMBLE: FAIL\n" + "\n".join(errors)
        program = {p_addr: (line_no, mnem, ops) for line_no, p_addr, mnem, ops in parsed}
        image_id = str(uuid.uuid4())[:8]
        img = {"origin": origin, "symbols": symbols, "program": program, "init_mem": init_mem}
        _IMAGES[image_id] = img
        _save_image_sqlite(image_id, img, self.valves.cache_db_path)
        sym_str = ", ".join(f"{k}={v:06o}" for k, v in symbols.items()) or "none"
        return f"ASSEMBLE: OK\nimage_id={image_id} entry={origin:06o} words={len(program)} data_words={len(init_mem)}\nsymbols: {sym_str}"
