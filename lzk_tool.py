from __future__ import annotations

import argparse
import hashlib
import json
from pathlib import Path
import re
import sys
import time

ROOT = Path(__file__).resolve().parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from core import pipeline_1806 as pipe
from macro11_1806 import Macro11Engine


def normalize_lzk_legacy_tracked(source: str, convert_all_word_literals: bool = False) -> tuple[str, list[dict]]:
    out: list[str] = []
    rewrites: list[dict] = []
    lines = source.replace("\r\n", "\n").splitlines()

    for line_no, raw in enumerate(lines, 1):
        code, sep, comment = raw.partition(";")
        up = code.upper()
        new_code = code

        if ".WORD" in up or ".BYTE" in up:
            def repl(m: re.Match[str]) -> str:
                tok = m.group(0)
                if convert_all_word_literals or any(ch in "89" for ch in tok):
                    fixed = tok + "."
                    rewrites.append({
                        "line_no": line_no,
                        "kind": "dot_radix_compat",
                        "from": tok,
                        "to": fixed,
                    })
                    return fixed
                return tok

            new_code = re.sub(r"(?<![A-Za-z0-9_.$^])\d+(?![A-Za-z0-9_.$\.])", repl, code)

        out.append(new_code + (sep + comment if sep else ""))

    return "\n".join(out), rewrites


def sha256_bytes(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def main() -> int:
    ap = argparse.ArgumentParser(description="1806VM2 LZK honest assembler report")
    ap.add_argument("input", type=Path)
    ap.add_argument("--profile", choices=("strict-1806", "lzk-legacy"), default="strict-1806")
    ap.add_argument("--all-word-dec", action="store_true")
    ap.add_argument("--allow-undef-if", action="store_true")
    ap.add_argument("--out-dir", type=Path, default=ROOT / "out")
    ap.add_argument("--json", type=Path)
    args = ap.parse_args()

    t0 = time.perf_counter()
    raw_bytes = args.input.read_bytes()
    src = raw_bytes.decode("utf-8-sig", errors="replace")

    strict_octal = args.profile == "strict-1806"
    engine = Macro11Engine(
        strict_octal=strict_octal,
        fail_on_undefined_if=not args.allow_undef_if,
    )

    rewrites: list[dict] = []

    def core_fn(expanded: str):
        nonlocal rewrites
        if strict_octal:
            return pipe.assemble_v2(expanded)
        payload, rewrites = normalize_lzk_legacy_tracked(expanded, args.all_word_dec)
        return pipe.assemble_v2(payload)

    res = engine.assemble(src, core_fn)
    engine_ok = bool(not res.errors)

    core_ok = False
    core_msg = ""
    core_meta = {}
    if isinstance(res.core_result, (tuple, list)) and res.core_result:
        core_ok = bool(res.core_result[0])
        core_msg = str(res.core_result[1]) if len(res.core_result) > 1 else ""
        if len(res.core_result) > 2 and isinstance(res.core_result[2], dict):
            core_meta = res.core_result[2]

    core_errors = [str(e) for e in core_meta.get("errors", [])] if isinstance(core_meta.get("errors"), list) else []
    if not core_errors and core_msg:
        core_errors = [
            line.strip()
            for line in core_msg.splitlines()
            if "[E]" in line or "error" in line.lower() or "invalid " in line.lower()
        ]
    ok = bool(engine_ok and core_ok and not core_errors)
    elapsed_ms = round((time.perf_counter() - t0) * 1000, 2)

    args.out_dir.mkdir(parents=True, exist_ok=True)
    stem = args.input.stem
    exp_path = args.out_dir / f"{stem}.expanded.mac"
    exp_path.write_text(res.expanded_source, encoding="utf-8")

    lst_path = args.out_dir / f"{stem}.lst"
    if isinstance(core_meta.get("listing"), list):
        lst_lines = [
            f"{row.get('addr', '')}: {row.get('word', '')} | L{row.get('line_no', '')} | {row.get('text', '')}"
            for row in core_meta["listing"]
        ]
        lst_path.write_text("\n".join(lst_lines) + ("\n" if lst_lines else ""), encoding="utf-8")

    merged_symbols = dict(res.symbols)
    if isinstance(core_meta.get("symbols"), dict):
        for k, v in core_meta["symbols"].items():
            merged_symbols.setdefault(str(k), v)

    words_map = core_meta.get("words")
    words_path = args.out_dir / f"{stem}.words.json"
    if isinstance(words_map, dict):
        words_path.write_text(json.dumps(words_map, ensure_ascii=False, indent=2), encoding="utf-8")

    report = {
        "ok": ok,
        "engine_ok": engine_ok,
        "core_ok": core_ok,
        "profile": args.profile,
        "input": str(args.input),
        "input_sha256": sha256_bytes(raw_bytes),
        "rewrites_count": len(rewrites),
        "rewrites": rewrites,
        "expanded_file": str(exp_path),
        "listing_file": str(lst_path) if lst_path.exists() else None,
        "words_file": str(words_path) if words_path.exists() else None,
        "entry": core_meta.get("entry"),
        "elapsed_ms": elapsed_ms,
        "engine_errors": res.errors,
        "core_status": core_msg,
        "core_errors": core_errors,
        "symbols": merged_symbols,
    }
    if args.json:
        args.json.parent.mkdir(parents=True, exist_ok=True)
        args.json.write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")

    print(
        f"STATUS={'OK' if ok else 'FAIL'} "
        f"ENGINE={'OK' if engine_ok else 'FAIL'} "
        f"CORE={'OK' if core_ok else 'FAIL'} "
        f"REWRITES={len(rewrites)} PROFILE={args.profile} MS={elapsed_ms}"
    )
    for r in rewrites:
        print(f"REWRITE L{r['line_no']} [{r['kind']}]: {r['from']} -> {r['to']}")
    for e in res.errors:
        print("MACRO_ERR:", e)
    for e in core_errors:
        print("CORE_ERR:", e)
    return 0 if ok else 2


if __name__ == "__main__":
    raise SystemExit(main())
