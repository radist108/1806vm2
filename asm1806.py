from __future__ import annotations

import argparse
from pathlib import Path
import re
import sys

ROOT = Path(__file__).resolve().parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from core import pipeline_1806 as pipe
from macro11_1806 import Macro11Engine


def _normalize_compat_numbers(source: str) -> str:
    """Переводит десятичные токены с цифрами 8/9 (или вне octal-строгости) в ^D<n> для ядра."""
    lines = []
    for raw in source.splitlines():
        code, sep, comment = raw.partition(";")
        upper = code.upper()
        if ".WORD" in upper or ".BYTE" in upper:
            def repl(m: re.Match[str]) -> str:
                tok = m.group(0)
                if any(ch in "89" for ch in tok):
                    return f"^D{tok}"
                return tok
            code = re.sub(r"(?<![A-Za-z0-9_.$^])\d+(?![A-Za-z0-9_.$])", repl, code)
        lines.append(code + (sep + comment if sep else ""))
    return "\n".join(lines)


def main() -> int:
    ap = argparse.ArgumentParser(description="1806VM2 MACRO-11 assembler CLI")
    ap.add_argument("input", type=Path, help="Path to .mac / .asm source file")
    ap.add_argument("-o", "--expanded-out", type=Path, help="Optional path to save expanded source")
    ap.add_argument("--no-strict-octal", action="store_true", help="Allow decimal digits 8/9 in unprefixed numbers")
    ap.add_argument("--allow-undef-if", action="store_true", help="Do not fail on undefined symbol in .IF")
    args = ap.parse_args()

    src = args.input.read_text(encoding="utf-8-sig", errors="replace")
    engine = Macro11Engine(
        strict_octal=not args.no_strict_octal,
        fail_on_undefined_if=not args.allow_undef_if,
    )

    def core_fn(expanded: str):
        payload = _normalize_compat_numbers(expanded) if args.no_strict_octal else expanded
        return pipe.assemble_v2(payload)

    res = engine.assemble(src, core_fn)

    if args.expanded_out:
        args.expanded_out.write_text(res.expanded_source, encoding="utf-8")

    print(f"OK={res.ok} ERRORS={len(res.errors)}")
    for err in res.errors:
        print("ERR:", err)
    if res.core_result is not None:
        print("CORE:", res.core_result[0], res.core_result[1] if len(res.core_result) > 1 else "")
        if isinstance(res.core_result, (tuple, list)) and len(res.core_result) > 2:
            meta = res.core_result[2]
            if isinstance(meta, dict) and meta.get("errors"):
                for e in meta["errors"]:
                    print("CORE_ERR:", e)
    return 0 if res.ok else 1


if __name__ == "__main__":
    raise SystemExit(main())
