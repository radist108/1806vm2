from __future__ import annotations

from typing import List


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


def payload_to_octal_dump(payload: dict) -> str:
    entry = int(payload.get("entry", 0))
    words = payload.get("words") or {}
    rows: List[str] = [f"; ENTRY {entry:06o}"]
    parsed = sorted((_parse_addr(k), _parse_word(v)) for k, v in words.items())
    for addr, word in parsed:
        rows.append(f"{addr:06o}: {word:06o}")
    return "\n".join(rows) + "\n"
