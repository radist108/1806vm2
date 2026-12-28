from __future__ import annotations

from typing import Dict, List, Tuple


def _parse_addr(addr: object) -> int:
    if isinstance(addr, int):
        return addr
    s = str(addr).strip()
    return int(s, 8) if set(s) <= set("01234567") and len(s) >= 4 else int(s, 0)


def _parse_word(val: object) -> int:
    if isinstance(val, int):
        return val & 0xFFFF
    s = str(val).strip()
    return (int(s, 8) if set(s) <= set("01234567") and len(s) >= 4 else int(s, 0)) & 0xFFFF


def words_to_bytes_le(words: Dict[object, object], word_addressed: bool = True) -> List[Tuple[int, int]]:
    items: List[Tuple[int, int]] = []
    for k, v in words.items():
        addr = _parse_addr(k)
        byte_addr = (addr * 2) if word_addressed else addr
        w = _parse_word(v)
        items.append((byte_addr, w & 0xFF))
        items.append((byte_addr + 1, (w >> 8) & 0xFF))
    items.sort(key=lambda x: x[0])
    return items


def payload_to_ihex(payload: dict, word_addressed: bool = True, line_len: int = 16) -> str:
    words = payload.get("words") or {}
    byte_items = words_to_bytes_le(words, word_addressed=word_addressed)
    lines: List[str] = []
    ext_high = 0

    def _emit_rec(rec_type: int, addr16: int, data: List[int]) -> str:
        cnt = len(data)
        total = cnt + ((addr16 >> 8) & 0xFF) + (addr16 & 0xFF) + rec_type + sum(data)
        chk = (-total) & 0xFF
        hx = "".join(f"{b:02X}" for b in data)
        return f":{cnt:02X}{addr16 & 0xFFFF:04X}{rec_type:02X}{hx}{chk:02X}"

    i = 0
    n = len(byte_items)
    while i < n:
        start_addr = byte_items[i][0]
        high = (start_addr >> 16) & 0xFFFF
        if high != ext_high:
            ext_high = high
            lines.append(_emit_rec(0x04, 0x0000, [(high >> 8) & 0xFF, high & 0xFF]))
        chunk: List[int] = []
        base = start_addr & 0xFFFF
        expected = start_addr
        while i < n and len(chunk) < line_len:
            a, b = byte_items[i]
            if a != expected or ((a >> 16) & 0xFFFF) != ext_high:
                break
            chunk.append(b)
            expected += 1
            i += 1
        lines.append(_emit_rec(0x00, base, chunk))

    lines.append(_emit_rec(0x01, 0x0000, []))
    return "\n".join(lines) + "\n"
