from __future__ import annotations

MACRO11_FLAGS = set("ABDEIMNOPQRTUZ")

from dataclasses import dataclass, field
import pathlib
import re
import shlex
import subprocess
from typing import Sequence


@dataclass
class ListingOptions:
    bex: bool = True
    src: bool = True
    sym: bool = True
    cnd: bool = True
    me: bool = True
    meb: bool = False
    md: bool = False
    seq: bool = False
    toc: bool = False
    ttm: bool = False
    page_width: int = 132
    page_length: int = 58
    title: str = "1806VM2 MACRO-11"
    subttl: str = ""
    style: str = "dec"   # "dec" | "compact"
    reloc_symbols: set[str] = field(default_factory=set)
    reloc_addrs: set[int] = field(default_factory=set)
    reloc_markers: dict[int, str] = field(default_factory=dict)


_DIR_RE = re.compile(r"^(?:[A-Z0-9.$_]+::?\s*)?\.(N?LIST)(?:\s+(.*))?$", re.IGNORECASE)
_TTL_RE = re.compile(r"^\.TITLE\s+(.*)$", re.IGNORECASE)
_SBTTL_RE = re.compile(r"^\.SBTTL\s+(.*)$", re.IGNORECASE)


def parse_listing_directive(line: str) -> tuple[str | None, set[str]]:
    code = line.split(";", 1)[0].strip()
    if not code:
        return None, set()
    m = _DIR_RE.match(code)
    if not m:
        return None, set()
    kind = m.group(1).upper()
    raw_args = (m.group(2) or "").upper()
    flags = {tok.strip() for tok in re.split(r"[,\s]+", raw_args) if tok.strip()}
    return kind, flags


def _row_text(row: dict) -> str:
    return str(row.get("source") or row.get("text") or "")


def filter_listing_rows(rows: list[dict], options: ListingOptions | None = None) -> list[dict]:
    opts = options or ListingOptions()
    stack: list[ListingOptions] = [
        ListingOptions(
            bex=opts.bex,
            src=opts.src,
            sym=opts.sym,
            cnd=opts.cnd,
            me=opts.me,
            meb=opts.meb,
            md=opts.md,
            seq=opts.seq,
            toc=opts.toc,
            ttm=opts.ttm,
            reloc_symbols=set(opts.reloc_symbols or ()),
            reloc_addrs=set(opts.reloc_addrs or ()),
            reloc_markers=dict(opts.reloc_markers) if isinstance(opts.reloc_markers, dict) else {},
        )
    ]
    in_macro_def = 0
    cond_depth = 0
    out: list[dict] = []

    for row in rows:
        if not isinstance(row, dict):
            continue
        txt = _row_text(row)
        upper = txt.split(";", 1)[0].strip().upper()

        if upper.startswith(".MACRO"):
            in_macro_def += 1
        elif upper.startswith(".ENDM"):
            if in_macro_def > 0:
                in_macro_def -= 1
                if not stack[-1].md:
                    continue

        if upper.startswith((".IF", ".IFNDF", ".IFDEF")):
            cond_depth += 1
        elif upper.startswith(".ENDC") and cond_depth > 0:
            cond_depth -= 1

        kind, flags = parse_listing_directive(txt)
        if kind == "NLIST":
            cur = ListingOptions(
                **{k: getattr(stack[-1], k) for k in ("bex", "src", "sym", "cnd", "me", "meb", "md", "seq", "toc", "ttm")},
                reloc_symbols=set(stack[-1].reloc_symbols or ()),
                reloc_addrs=set(stack[-1].reloc_addrs or ()),
                reloc_markers=dict(stack[-1].reloc_markers) if isinstance(stack[-1].reloc_markers, dict) else {},
            )
            if not flags:
                flags = {"BEX", "SRC", "ME", "MEB", "CND"}
            for fl in flags:
                if fl == "BEX":
                    cur.bex = False
                elif fl == "SRC":
                    cur.src = False
                elif fl == "SYM":
                    cur.sym = False
                elif fl == "CND":
                    cur.cnd = False
                elif fl == "ME":
                    cur.me = False
                elif fl == "MEB":
                    cur.meb = False
                elif fl == "MD":
                    cur.md = False
                elif fl == "SEQ":
                    cur.seq = False
                elif fl == "TOC":
                    cur.toc = False
                elif fl == "TTM":
                    cur.ttm = False
            stack.append(cur)
            continue

        if kind == "LIST":
            if not flags:
                if len(stack) > 1:
                    stack.pop()
                else:
                    stack[-1].bex = stack[-1].src = stack[-1].cnd = stack[-1].me = True
            else:
                cur = stack[-1]
                for fl in flags:
                    if fl == "BEX":
                        cur.bex = True
                    elif fl == "SRC":
                        cur.src = True
                    elif fl == "SYM":
                        cur.sym = True
                    elif fl == "CND":
                        cur.cnd = True
                    elif fl == "ME":
                        cur.me = True
                    elif fl == "MEB":
                        cur.meb = True
                    elif fl == "MD":
                        cur.md = True
                    elif fl == "SEQ":
                        cur.seq = True
                    elif fl == "TOC":
                        cur.toc = True
                    elif fl == "TTM":
                        cur.ttm = True
            continue

        cur = stack[-1]
        if in_macro_def > 0 and not cur.md:
            continue
        if cond_depth > 0 and not cur.cnd:
            continue

        is_expansion = bool(row.get("macro_expansion") or row.get("is_expansion"))
        if is_expansion and not cur.me:
            continue

        item = dict(row)
        item["_show_bex"] = bool(cur.bex and (not is_expansion or cur.meb))
        item["_show_src"] = bool(cur.src)
        item["_show_seq"] = bool(cur.seq)
        item["_is_expansion"] = is_expansion
        out.append(item)

    return out


def _extract_words(item: dict) -> list[int]:
    words = item.get("words")
    if isinstance(words, (list, tuple)):
        return [int(w) & 0o177777 for w in words if isinstance(w, int)]
    w = item.get("word")
    return [int(w) & 0o177777] if isinstance(w, int) else []


def _reloc_char(addr: int | None, idx: int, opts: ListingOptions) -> str:
    markers = getattr(opts, "reloc_markers", None)
    if isinstance(markers, dict) and idx in markers:
        return str(markers[idx])
    reloc_addrs = getattr(opts, "reloc_addrs", None)
    if isinstance(addr, int) and isinstance(reloc_addrs, (set, frozenset, list, tuple, dict)) and addr in reloc_addrs:
        return "'"
    return " "


def _decode_row_addr(addr, prev_addr: int | None) -> int | None:
    if isinstance(addr, bool) or addr is None:
        return None
    if isinstance(addr, int):
        cand = addr & 0o177777
    elif isinstance(addr, str):
        raw = addr.strip()
        if not raw:
            return None
        try:
            cand = (int(raw, 8) if raw.startswith("0") else int(raw, 0)) & 0o177777
        except ValueError:
            return None
    else:
        return None

    if prev_addr is not None and cand > prev_addr + 0o100:
        cand = (prev_addr + 2) & 0o177777
    if prev_addr is not None and cand < prev_addr and (prev_addr - cand) <= 0o1000:
        cand = (prev_addr + 2) & 0o177777
    return cand


def _meta_addr_to_oct(val) -> int | None:
    if isinstance(val, bool) or val is None:
        return None
    if isinstance(val, int):
        return val & 0o177777
    if isinstance(val, str):
        raw = val.strip()
        if not raw:
            return None
        try:
            return (int(raw, 8) if raw.startswith("0") else int(raw, 0)) & 0o177777
        except ValueError:
            return None
    return None


def public_symbols(symbols: dict | None) -> dict:
    if not isinstance(symbols, dict):
        return {}
    return {k: v for k, v in symbols.items() if isinstance(k, str) and "$#" not in k}


def _format_symbol_table(symbols: dict, opts: ListingOptions) -> list[str]:
    symbols = public_symbols(symbols)
    entries: list[str] = []
    for name in sorted(symbols):
        val = symbols[name]
        val_norm = _meta_addr_to_oct(val); val_s = f"{val_norm:06o}" if val_norm is not None else str(val)
        flag = "'" if name in opts.reloc_symbols else " "
        entries.append(f"{name:<7} = {val_s}{flag}")

    cols = 3 if opts.page_width >= 110 else 2
    col_w = 22
    lines: list[str] = ["", "SYMBOL TABLE", ""]
    for i in range(0, len(entries), cols):
        chunk = entries[i : i + cols]
        lines.append("".join(f"{cell:<{col_w}}" for cell in chunk).rstrip())
    return lines



def _format_macro5_listing(meta: dict, options: ListingOptions) -> str:
    import datetime as _dt

    rows = filter_listing_rows(meta.get("listing", []), options)
    entry_raw = meta.get("entry")
    entry = int(entry_raw) & 0o177777 if isinstance(entry_raw, int) else 0

    now = _dt.datetime.now()
    default_stamp = now.strftime("%d-%b-%y %H:%M:%S").upper()
    stamp = options.subttl if options.subttl else default_stamp
    title = options.title or str(meta.get("title") or "1806VM2")

    lines: list[str] = [
        f"{title:<28}MACRO-11 1806VM2  {stamp:<20}PAGE 1",
        "",
    ]

    emitted_words = 0
    emitted_bytes = 0
    reloc_syms = set(options.reloc_symbols)
    meta_reloc = meta.get("reloc_symbols")
    if isinstance(meta_reloc, (set, list, tuple)):
        reloc_syms.update(str(s) for s in meta_reloc)

    prev_row_addr: int | None = None
    prev_addr: int | None = None
    prev_row_addr: int | None = None
    for idx, item in enumerate(rows, 1):
        src_txt = _row_text(item)
        upper = src_txt.split(";", 1)[0].strip().upper()
        addr = item.get("addr")
        raw_words = item.get("words")
        words = [int(w) for w in raw_words if isinstance(w, int)] if isinstance(raw_words, (list, tuple)) else []
        show_src = bool(item.get("_show_src", True))
        show_bex = bool(item.get("_show_bex", True))
        src_col = src_txt if show_src else ""

        if upper.startswith((".TITLE", ".SBTTL", ".MCALL", ".MACRO", ".ENDM", ".PSECT")):
            lines.append(f"{idx:>4}                                    {src_col}".rstrip())
            continue

        if upper.startswith(".END"):
            has_entry = isinstance(entry_raw, int)
            if has_entry:
                eflag = "'" if bool(item.get("reloc_entry")) else ""
                lines.append(f"{idx:>4}       {entry:06o}{eflag}                  {src_col}".rstrip())
            else:
                lines.append(f"{idx:>4}                                    {src_col}".rstrip())
            continue

        if not isinstance(addr, int) or not words or not show_bex:
            addr_norm = _decode_row_addr(addr, prev_addr) if isinstance(addr, int) else None
            if addr_norm is not None:
                prev_addr = addr_norm
            addr_s = f"{addr_norm:06o}" if addr_norm is not None else ""
            lines.append(f"{idx:>4} {addr_s:<7}                              {src_col}".rstrip())
            continue

        is_byte = bool(item.get("is_byte")) or any(tok in upper for tok in (".ASCIZ", ".ASCII", ".BYTE"))
        addr_reloc = bool(item.get("reloc")) or (addr in options.reloc_addrs)
        rflag = "'" if addr_reloc else " "

        if is_byte:
            vals = [w & 0o377 for w in words]
            emitted_bytes += len(vals)
            for off in range(0, len(vals), 3):
                chunk = vals[off : off + 3]
                cur_addr = (int(addr) + off) & 0o177777
                ln_s = f"{idx:>4}" if off == 0 else "    "
                cols = " ".join(f"{v:03o}" for v in chunk)
                tail = src_col if off == 0 else ""
                lines.append(f"{ln_s} {cur_addr:06o}{rflag}  {cols:<17} {tail}".rstrip())
        else:
            vals = [w & 0o177777 for w in words]
            emitted_words += len(vals)
            for off in range(0, len(vals), 3):
                chunk = vals[off : off + 3]
                cur_addr = (int(addr) + off * 2) & 0o177777
                ln_s = f"{idx:>4}" if off == 0 else "    "
                cols = " ".join(f"{v:06o}" for v in chunk)
                tail = src_col if off == 0 else ""
                lines.append(f"{ln_s} {cur_addr:06o}{rflag}  {cols:<20} {tail}".rstrip())

    symbols = meta.get("symbols")
    if options.sym and isinstance(symbols, dict) and symbols:
        lines.extend(["", "SYMBOL TABLE", ""])
        items = sorted(symbols.items())
        for i in range(0, len(items), 3):
            parts = []
            for name, val in items[i : i + 3]:
                val_norm = _meta_addr_to_oct(val); val_s = f"{val_norm:06o}" if val_norm is not None else str(val)
                flag = "'" if name in reloc_syms else " "
                parts.append(f"{name:<8}  {val_s}{flag}")
            lines.append("  ".join(parts).rstrip())

    psects = meta.get("psects")
    if isinstance(psects, dict) and psects:
        lines.extend(["", "PROGRAM SECTIONS", ""])
        pad = max(8, *(len(str(k)) for k in psects))
        for name, info in sorted(psects.items()):
            if isinstance(info, dict):
                size = int(info.get("size", 0)) & 0o177777
                attrs = str(info.get("attrs") or "")
            else:
                size = int(info) & 0o177777 if isinstance(info, int) else 0
                attrs = ""
            tail = f"   {attrs}" if attrs else ""
            lines.append(f"{str(name):<{pad}}  {size:06o}{tail}")

    errs_raw = meta.get("errors")
    if isinstance(errs_raw, (list, tuple)):
        errs = len(errs_raw)
    else:
        errs = int(errs_raw or 0)

    words_meta = meta.get("words")
    if isinstance(words_meta, dict):
        words_total = len(words_meta)
    elif isinstance(words_meta, int):
        words_total = words_meta
    else:
        words_total = emitted_words

    lines.extend([
        "",
        f"ERRORS DETECTED:  {errs}",
        f"TRANSFER ADDRESS: {entry:06o}" if isinstance(entry_raw, int) else "TRANSFER ADDRESS: NONE",
        f"EMITTED WORDS:    {words_total:06o}",
        f"EMITTED BYTES:    {emitted_bytes:06o}",
    ])
    _rendered: set[int] = set()
    _flagged: set[int] = set()
    _cur = 0
    for _ln in lines:
        _ms = re.match(r"^(\d{5})\s{2}", _ln)
        if _ms:
            _cur = int(_ms.group(1))
            _rendered.add(_cur)
        _mr = re.match(r"^(?:\d{5}\s{2})?(?:[0-7]{6}|\s{6})[A-Z' ]([A-Z ])(?=\s|$)", _ln)
        if _mr and _cur and _mr.group(1).strip() in MACRO11_FLAGS:
            _flagged.add(_cur)
    _unmapped = _format_unmapped_diagnostics(meta, _rendered, _flagged)
    if _unmapped and "UNMAPPED DIAGNOSTICS:" not in lines:
        if not any(_ln.startswith("ERRORS DETECTED:") for _ln in lines):
            lines.append("")
            lines.append(f"ERRORS DETECTED:  {len(meta.get('errors') or [])}")
        lines.extend(_unmapped)
    return "\n".join(lines) + "\n"



def _compose_dec_header(
    title: str,
    subttl: str,
    banner: str,
    stamp: str,
    page_no: int,
    width: int,
    style: str = "macro11",
) -> str:
    w = max(40, int(width))
    page_str = f"PAGE {int(page_no)}"
    t = (title or "").strip()
    s = (subttl or "").strip()
    b = (banner or "").strip()
    ts = (stamp or "").strip()

    if w <= 80 and " " in ts:
        ts = ts.split()[0]
    if style == "macro5" and w <= 80:
        b = ""

    # ?? ????????? ??????, ???? ?? ??? ????? ? title/subttl
    if b and (b.lower() in t.lower() or b.lower() in s.lower()):
        b = ""

    right_part = f"{ts}  {page_str}".strip() if ts else page_str
    if len(right_part) + 4 >= w:
        right_part = page_str

    left = "  ".join(x for x in (t, s) if x)
    mid = b if (w >= 100 and b) else ""

    # ??????????? ????? ??? right_part ???? ??? ??????? mid
    min_gap = 2
    if mid and len(left) + min_gap + len(mid) + min_gap + len(right_part) > w:
        mid = ""

    max_left = max(1, w - len(right_part) - (len(mid) + min_gap * 2 if mid else min_gap))
    if len(left) > max_left:
        left = left[:max_left].rstrip()

    if mid:
        target_mid = max(len(left) + min_gap, (w - len(right_part) - len(mid)) // 2)
        gap1 = target_mid - len(left)
        core = f"{left}{' ' * gap1}{mid}"
        gap2 = max(min_gap, w - len(right_part) - len(core))
        line = f"{core}{' ' * gap2}{right_part}"
        if len(line) > w:
            # ???????? mid ?????, ????? right_part ?????????????? ??????? ? w
            core = f"{left}{'  ' if left else ''}{mid}"
            gap2 = max(min_gap, w - len(right_part) - len(core))
            line = f"{core}{' ' * gap2}{right_part}"
    else:
        gap = max(min_gap, w - len(right_part) - len(left))
        line = f"{left}{' ' * gap}{right_part}"

    if len(line) > w:
        trim_left = max(1, w - len(page_str) - min_gap)
        line = f"{left[:trim_left].rstrip()}{' ' * min_gap}{page_str}"

    if len(line) > w:
        line = line[:w - len(page_str) - 1].rstrip() + " " + page_str
    return line[:w]



import re as _re_lst_flags

_MACRO_FLAG_PRIO = {
    "P": 14, "A": 13, "B": 12, "R": 11, "U": 10, "M": 9, "T": 8,
    "O": 7, "D": 6, "I": 5, "N": 4, "E": 3, "Q": 2, "Z": 1,
}

def _extract_listing_err_flags(meta: dict) -> dict[int, str]:
    if not isinstance(meta, dict):
        return {}
    raw_lists = []
    for key in ("errors", "all_errors", "diagnostics"):
        val = meta.get(key)
        if isinstance(val, (list, tuple, set)):
            raw_lists.extend(val)
    by_line: dict[int, str] = {}
    for entry in raw_lists:
        if isinstance(entry, dict):
            ln = entry.get("line_no") or entry.get("line")
            code = str(entry.get("code") or entry.get("flag") or "").strip().upper()
            text = str(entry.get("message") or entry.get("msg") or "")
        else:
            text = str(entry or "")
            m_ln = re.search(r"\bline\s+(\d+)\b", text, re.I)
            ln = int(m_ln.group(1)) if m_ln else None
            m_cd = re.search(r"\[([A-Z])\]", text)
            code = m_cd.group(1).upper() if m_cd else ""
        if not ln:
            continue
        try:
            ln_i = int(ln)
        except (TypeError, ValueError):
            continue
        if code not in MACRO11_FLAGS:
            inferred = _infer_diag_flag(text)
            code = inferred if inferred in MACRO11_FLAGS else "Q"
        prev = by_line.get(ln_i)
        if not prev or _MACRO_FLAG_PRIO.get(code, 0) > _MACRO_FLAG_PRIO.get(prev, 0):
            by_line[ln_i] = code
    return by_line



def _infer_diag_flag(msg: str) -> str:
    s = re.sub(r"\s*\(<string>,\s*line\s+\d+\)", "", str(msg or ""))
    m = re.search(r"\[([ABDEIMNOPQRTUZ])\]", s, re.I)
    if m:
        return m.group(1).upper()
    low = s.lower()
    if "unknown mnemonic" in low:
        return "D" if re.search(r"['\"]\s*\.[a-z0-9_]+", low) else "O"
    if "undefined" in low or "unresolved" in low:
        return "U"
    if "duplicate" in low or "multiple definition" in low:
        return "M"
    if "phase" in low:
        return "P"
    if "odd branch target" in low or "offset out of range" in low or "alignment" in low:
        return "A"
    if "branch" in low and "range" in low:
        return "A"
    if "register" in low and ("invalid" in low or "bad" in low):
        return "R"
    if "byte value out of range" in low or "truncat" in low:
        return "T"
    if "immediate destination" in low or "illegal" in low:
        return "I"
    if "expression error" in low or "non-integer expression" in low or "empty expression" in low:
        return "Q"
    if (
        "recursion depth" in low
        or "count out of range" in low
        or "without matching" in low
        or "unexpected ." in low
        or "bad " in low
        or "not allowed" in low
        or "syntax" in low
        or "octal" in low
    ):
        return "E"
    return ""

def _format_unmapped_diagnostics(
    meta: dict,
    rendered_lines: set[int] | None = None,
    flagged_lines: set[int] | None = None,
) -> list[str]:
    if not isinstance(meta, dict):
        return []
    errs = meta.get("errors") or []
    if not errs:
        return []
    unmapped = []
    for e in errs:
        s = str(e).strip()
        if not s:
            continue
        m = re.search(r"\bline\s+(\d+)\b", s, re.I)
        if not m:
            unmapped.append(s)
            continue
        ln = int(m.group(1))
        if rendered_lines is not None and ln not in rendered_lines:
            unmapped.append(s)
        elif flagged_lines is not None and ln not in flagged_lines:
            unmapped.append(s)
    if not unmapped:
        return []
    out = ["UNMAPPED DIAGNOSTICS:"]
    out.extend(f"  {item}" for item in unmapped)
    return out

def format_listing_text(
    meta: dict,
    header: str | None = None,
    options: ListingOptions | None = None,
) -> str:
    opts = options or ListingOptions()
    if getattr(opts, "style", "dec") == "macro5":
        return _format_macro5_listing(meta, opts)
    raw_rows = meta.get("listing", [])
    _err_flags_by_line = _extract_listing_err_flags(meta) if '_extract_listing_err_flags' in globals() else {}
    title = opts.title
    subttl = opts.subttl

    for r in raw_rows:
        if isinstance(r, dict):
            t = _row_text(r).strip()
            m_t = _TTL_RE.match(t)
            if m_t and opts.title == "1806VM2 MACRO-11":
                title = m_t.group(1).strip()
            m_s = _SBTTL_RE.match(t)
            if m_s and not subttl:
                subttl = m_s.group(1).strip()

    rows = filter_listing_rows(raw_rows, opts)
    entry = int(meta.get("entry", 0)) & 0o177777
    words_meta = meta.get("words", 0)
    data_meta = meta.get("data_words", 0)
    words_cnt = len(words_meta) if isinstance(words_meta, dict) else words_meta
    data_cnt = len(data_meta) if isinstance(data_meta, dict) else data_meta

    lines: list[str] = []
    page = 1

    def emit_header(pg: int) -> None:
        hdr_title = title if not header or header == title else f"{title} - {header}"
        hdr_stamp = locals().get("stamp", "") or ""
        hdr_banner = "MACRO-11 1806VM2" if getattr(opts, "style", "") == "macro5" else "MACRO-11"
        hdr_line = _compose_dec_header(
            hdr_title,
            subttl or "",
            hdr_banner,
            hdr_stamp,
            pg,
            int(getattr(opts, "page_width", 80) or 80),
            str(getattr(opts, "style", "macro11") or "macro11"),
        )
        lines.append(hdr_line)
        if pg == 1 and opts.style != "dec":
            lines.append(f"ENTRY: {entry:06o}   WORDS: {words_cnt}   DATA: {data_cnt}")
        lines.append("")

    emit_header(page)
    body_lines = 0

    prev_row_addr: int | None = None
    for idx, item in enumerate(rows, 1):
        addr = item.get("addr")
        addr_norm = _decode_row_addr(addr, prev_row_addr) if isinstance(addr, int) else None
        if addr_norm is not None:
            prev_row_addr = addr_norm
        addr_s = f"{addr_norm:06o}" if addr_norm is not None else "      "
        _ln_cur = item.get('line_no')
        try:
            _ln_i = int(_ln_cur) if _ln_cur is not None else -1
        except (TypeError, ValueError):
            _ln_i = -1
        err_flag = _err_flags_by_line.get(_ln_i, ' ')
        loc_flag = _reloc_char(addr if isinstance(addr, int) else None, 0, opts)
        words = _extract_words(item) if item.get("_show_bex", True) else []
        src = _row_text(item) if item.get("_show_src", True) else ""
        seq_prefix = f"{int(item.get('line_no') or idx):05d}  " if (opts.seq and item.get("_show_seq", True)) else ""

        w0 = f"{words[0]:06o}{_reloc_char(addr if isinstance(addr, int) else None, 0, opts)}" if words else "       "
        w1 = f"{words[1]:06o}" if len(words) > 1 else "      "
        w2 = f"{words[2]:06o}" if len(words) > 2 else "      "

        row_line = f"{seq_prefix}{addr_s}{loc_flag}{err_flag} {w0} {w1} {w2}   {src}".rstrip()
        if opts.page_length > 0 and body_lines >= opts.page_length:
            page += 1
            lines.append("\f")
            emit_header(page)
            body_lines = 0
        lines.append(row_line)
        body_lines += 1

        # ???????????? ??????? ?????? ???? (??? ??????? ??????/??????)
        if len(words) > 3:
            for off in range(3, len(words), 3):
                chunk = words[off : off + 3]
                c_addr = ((addr_norm if addr_norm is not None else 0) + off * 2) & 0o177777 if isinstance(addr, int) else None
                c_addr_s = f"{c_addr:06o} " if c_addr is not None else "       "
                c_words = " ".join(f"{w:06o}" for w in chunk)
                cont_line = f"{'       ' if opts.seq else ''}{c_addr_s} {c_words}".rstrip()
                if opts.page_length > 0 and body_lines >= opts.page_length:
                    page += 1
                    lines.append("\f")
                    emit_header(page)
                    body_lines = 0
                lines.append(cont_line)
                body_lines += 1

    symbols = meta.get("symbols")
    if opts.sym and isinstance(symbols, dict) and symbols:
        lines.extend(_format_symbol_table(symbols, opts))

    _raw_errs = meta.get("errors")
    if isinstance(_raw_errs, (list, tuple, set)):
        err_cnt = len(_raw_errs)
    elif isinstance(_raw_errs, (int, float)):
        err_cnt = int(_raw_errs)
    else:
        _alt = meta.get("all_errors") or meta.get("diagnostics") or []
        err_cnt = len(_alt) if isinstance(_alt, (list, tuple, set)) else int(_alt or 0)

    _rendered_line_nos: set[int] = set()
    _flagged_line_nos: set[int] = set()
    _cur_ln = 0
    for _ln in lines:
        _ms = re.match(r"^(\d{5})\s{2}", _ln)
        if _ms:
            _cur_ln = int(_ms.group(1))
            _rendered_line_nos.add(_cur_ln)
        _mr = re.match(r"^(?:\d{5}\s{2})?(?:[0-7]{6}|\s{6})[A-Z' ]([A-Z ])(?=\s|$)", _ln)
        if _mr and _cur_ln and _mr.group(1).strip() in MACRO11_FLAGS:
            _flagged_line_nos.add(_cur_ln)
    _unmapped_lines = _format_unmapped_diagnostics(meta, _rendered_line_nos, _flagged_line_nos)

    if opts.style == "dec":
        lines.append("")
        lines.append(f"ERRORS DETECTED:  {err_cnt}")
        lines.extend(_unmapped_lines)
        psects_dec = meta.get("psects")
        if isinstance(psects_dec, dict) and psects_dec:
            lines.extend(["", "PROGRAM SECTIONS", ""])
            pad = max(8, *(len(str(k)) for k in psects_dec))
            for name, info in sorted(psects_dec.items()):
                if isinstance(info, dict):
                    sz = int(info.get("size", 0)) & 0o177777
                    at = str(info.get("attrs") or "")
                else:
                    sz = int(info) & 0o177777 if isinstance(info, int) else 0
                    at = ""
                tail = f"   {at}" if at else ""
                lines.append(f"{str(name):<{pad}}  {sz:06o}{tail}")
        lines.append("")
        lines.append(f"ABS.   {entry:06o}")
        lines.append(f"WORDS  {words_cnt:06o}")
    elif err_cnt or _unmapped_lines:
        lines.append("")
        lines.append(f"ERRORS DETECTED:  {err_cnt}")
        lines.extend(_unmapped_lines)
    return "\n".join(lines) + "\n"


import threading as _threading
_LISTING_LOCKS_GUARD = _threading.Lock()
_LISTING_FILE_LOCKS: dict[str, _threading.Lock] = {}

def _lock_for_path(path_str: str) -> _threading.Lock:
    key = str(pathlib.Path(path_str).resolve()).lower() if 'pathlib' in globals() else path_str.lower()
    with _LISTING_LOCKS_GUARD:
        lk = _LISTING_FILE_LOCKS.get(key)
        if lk is None:
            lk = _threading.Lock()
            _LISTING_FILE_LOCKS[key] = lk
        return lk

def write_and_run_listing(
    meta: dict,
    listing_path: str | pathlib.Path,
    command: Sequence[str] | str | None = None,
    cwd: str | pathlib.Path | None = None,
    timeout: int = 30,
    options: ListingOptions | None = None,
) -> dict:
    dst_path = pathlib.Path(listing_path)
    dst_path.parent.mkdir(parents=True, exist_ok=True)
    text = format_listing_text(meta, options=options)
    with _lock_for_path(str(dst_path)):
        dst_path.parent.mkdir(parents=True, exist_ok=True)
        _tmp = dst_path.parent / f".{dst_path.name}.1460.2916.tmp"
        _tmp.write_text(text, encoding="utf-8")
        for _attempt in range(12):
            try:
                __import__('os').replace(str(_tmp), str(dst_path))
                break
            except PermissionError:
                if _attempt == 11:
                    dst_path.write_text(text, encoding="utf-8")
                    try:
                        _tmp.unlink(missing_ok=True)
                    except Exception:
                        pass
                else:
                    __import__('time').sleep(0.015 * (_attempt + 1))
    result = {
        "listing_path": str(dst_path),
        "bytes": dst_path.stat().st_size,
        "cmd_rc": None,
        "cmd_out": "",
    }
    if not command:
        return result

    ctx = {"listing": str(dst_path), "entry": str(meta.get("entry", 0))}
    if isinstance(command, str):
        rendered = command.format(**ctx)
        argv = shlex.split(rendered, posix=False)
    else:
        argv = [part.format(**ctx) for part in command]

    proc = subprocess.run(
        argv,
        cwd=str(cwd) if cwd else None,
        capture_output=True,
        text=True,
        timeout=timeout,
        shell=False,
    )
    result["cmd_rc"] = proc.returncode
    result["cmd_out"] = (proc.stdout or "") + (proc.stderr or "")
    if proc.returncode != 0:
        raise RuntimeError(f"listing command failed ({proc.returncode}): {result['cmd_out'].strip()}")
    return result
