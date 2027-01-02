import asyncio
import re
import sys
import time
from collections import Counter
from pathlib import Path
import asm1806_core
from emu import emu_1806
from macros.macro_engine_1806 import expand_fixed_point
from scripts import run_corpus4 as rc4

WARN_RE = re.compile(r"\b(ODD_WORD_WRITE|CODE_OVERWRITE)(?:_[0-7]+)?\b")

def norm_sig_clean(text: str) -> str:
    lines = [ln.strip() for ln in text.splitlines() if ln.strip().startswith(("EXIT:", "SUMMARY:", "ERR:", "ERROR:"))]
    sig = " | ".join(lines) if lines else text.strip()[:120]
    sig = re.sub(r"\s*\(steps=\d+,\s*cycles=\d+\)", "", sig)
    m = re.search(r"WARNINGS=([^\s|]+(?:\s+[A-Z0-9_,]+)*)", sig)
    if m:
        raw_w = m.group(1).strip()
        if raw_w == "none":
            norm_w = "none"
        else:
            tags = sorted({f"{k}_<OCT>" for k in WARN_RE.findall(raw_w)})
            norm_w = ",".join(tags) if tags else "other"
        sig = sig[:m.start()] + f"WARNINGS={norm_w}" + sig[m.end():]
    sig = re.sub(r"\b[0-9A-Fa-f]{4,6}\b", "<ADDR>", sig)
    return sig

async def main() -> int:
    root = Path(__file__).resolve().parent.parent
    corpus_dir = root / "build/mass_corpus_v2"
    valid_files = sorted((corpus_dir / "valid").glob("*.mac"))
    neg_files = sorted((corpus_dir / "negative").glob("*.mac"))
    if not valid_files or not neg_files:
        print("ERR: empty corpus")
        return 2

    err_by_kind = Counter()
    unexpanded = 0
    assembled = []

    for fp in valid_files:
        kind = fp.stem.split("_", 2)[-1]
        raw = fp.read_text(encoding="utf-8", errors="replace")
        items, m_errs = expand_fixed_point(raw)
        txt = "\n".join(getattr(it, "text", str(it)) for it in items) if items else raw
        if "XOR_STEP" in txt or m_errs:
            unexpanded += 1
        res = asm1806_core.assemble_program(txt, filename=str(fp))
        errs = getattr(res, "errors", None) or []
        if errs:
            err_by_kind[kind] += 1
            continue
        words = getattr(res, "words", None) or []
        if not words:
            err_by_kind[f"{kind}:EMPTY"] += 1
            continue
        assembled.append((fp, txt, res))

    neg_stats = Counter()
    for fp in neg_files:
        raw = fp.read_text(encoding="utf-8", errors="replace")
        items, m_errs = expand_fixed_point(raw)
        if m_errs:
            neg_stats["MACRO_ERR"] += 1
            continue
        txt = "\n".join(getattr(it, "text", str(it)) for it in items) if items else raw
        res = asm1806_core.assemble_program(txt, filename=str(fp))
        if getattr(res, "errors", None):
            neg_stats["ASM_ERR"] += 1
        elif not (getattr(res, "words", None) or []):
            neg_stats["ASM_EMPTY"] += 1
        else:
            neg_stats["UNEXPECTED_OK"] += 1

    print(f"ASM GATE: valid_ok={len(assembled)}/{len(valid_files)} | err_by_kind={dict(err_by_kind)} | unexpanded={unexpanded}")
    print(f"NEG GATE: {dict(neg_stats)}")

    tools = emu_1806.Tools()
    sigs = Counter()
    samples = {}
    t0 = time.perf_counter()

    for idx, (fp, txt, res) in enumerate(assembled):
        words = res.words
        syms = dict(getattr(res, "symbols", {}) or {})
        origin = int(syms.get("START", 0o1000)) & 0xFFFF
        prog = rc4.build_program_aligned_to_words(txt, syms, words, origin)
        mem = {int(a) & 0xFFFF: int(w) & 0xFFFF for a, w in words}
        img_id = f"gate_{idx}"
        emu_1806._IMAGES[img_id] = {
            "origin": origin, "symbols": syms,
            "labels": {str(k).upper(): v for k, v in syms.items()},
            "program": prog, "init_mem": mem,
        }
        try:
            out = await tools.run_1806(
                img_id, max_steps=2000, io_out_oct="177566",
                watch_start_oct=f"{origin:o}", watch_words=8,
            )
            sig = norm_sig_clean(str(out))
            sigs[sig] += 1
            if sig not in samples:
                samples[sig] = (fp.name, str(out).splitlines()[:4])
        except Exception as ex:
            sig = f"EXC:{type(ex).__name__}:{str(ex)[:80]}"
            sigs[sig] += 1
        finally:
            emu_1806._IMAGES.pop(img_id, None)

    print(f"EMU DONE in {time.perf_counter()-t0:.2f}s | unique_sigs={len(sigs)}")
    for s, c in sigs.most_common():
        print(f"  [{c:5d}] {s}")
    for s, (fname, lines) in samples.items():
        if "CODE_OVERWRITE" in s or "FETCH_MISS" in s or "TIMEOUT" in s or s.startswith("EXC:"):
            print(f"SAMPLE [{s}] <- {fname}: {lines}")

    failed = (
        len(assembled) != len(valid_files)
        or bool(err_by_kind)
        or unexpanded != 0
        or neg_stats.get("UNEXPECTED_OK", 0) != 0
        or any(k.startswith(("EXC:", "TIMEOUT", "FETCH_MISS")) for k in sigs)
    )
    return 1 if failed else 0

if __name__ == "__main__":
    sys.exit(asyncio.run(main()))
