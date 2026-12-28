from __future__ import annotations
import json, pathlib
from typing import Any

def _parse_int(val: Any) -> int:
    if isinstance(val, int): return val
    s = str(val).strip()
    if not s: return 0
    if s.lower().startswith(("0x", "0o")): return int(s, 0)
    return int(s, 8) if set(s) <= set("01234567") else int(s, 0)

def build_ml_st_records(payload: dict[str, Any]) -> dict[str, Any]:
    words = payload.get("words") or {}
    entry = _parse_int(payload.get("entry", 0))
    items = sorted(((_parse_int(k), _parse_int(v) & 0xFFFF) for k, v in words.items()), key=lambda x: x[0])
    unaligned = [a for a, _ in items if a & 1]
    ml = [f"{a:06o}:{w:06o}" for a, w in items] + [f"ENTRY:{entry:06o}"]
    st = [f"ST {a>>1:06o} {w:06o} ; byte_addr={a:06o}" for a, w in items] + [f"ENTRY_WORD_IDX {entry>>1:06o}"]
    return {
        "entry_byte": entry, "entry_word_idx": entry >> 1, "word_count": len(items),
        "unaligned_byte_addrs": unaligned, "sections": payload.get("sections") or [],
        "symbols": payload.get("symbols") or {}, "ml_text": "\n".join(ml) + "\n", "st_text": "\n".join(st) + "\n",
    }

def export_ml_st(payload: dict[str, Any], out_dir: str | pathlib.Path, stem: str = "image_1806") -> dict[str, str]:
    d = pathlib.Path(out_dir); d.mkdir(parents=True, exist_ok=True)
    rec = build_ml_st_records(payload)
    ml_p, st_p, m_p = d / f"{stem}.ml", d / f"{stem}.st", d / f"{stem}_ml_st.json"
    ml_p.write_text(rec["ml_text"], encoding="utf-8")
    st_p.write_text(rec["st_text"], encoding="utf-8")
    meta_keys = ("entry_byte","entry_word_idx","word_count","unaligned_byte_addrs","sections","symbols")
    meta_obj = {k: rec.get(k) for k in meta_keys}
    if "data_words" in payload:
        meta_obj["data_words"] = payload.get("data_words")
    m_p.write_text(json.dumps(meta_obj, indent=2, ensure_ascii=False), encoding="utf-8")
    return {"ml": str(ml_p), "st": str(st_p), "meta": str(m_p)}
