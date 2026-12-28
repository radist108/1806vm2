from __future__ import annotations

import inspect
import sys
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Callable, Dict, List, Optional, Tuple

ROOT = Path(r"C:\1806VM2")
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from core import pipeline_1806 as pipe  # noqa: E402

LEAK_TOKENS = ("__MF_", "__L_")


@dataclass
class ListingCase:
    case_id: str
    mode_name: str
    options: Dict[str, Any]
    expect_ok: bool
    source: str
    check: Optional[Callable[[bool, str, Dict[str, Any], List[Dict[str, Any]]], Optional[str]]] = None


def _call_assemble_with_options(source: str, options: Dict[str, Any]) -> Tuple[bool, str, Dict[str, Any]]:
    fn = getattr(pipe, "assemble_v2", None)
    if fn is None:
        raise RuntimeError("core.pipeline_1806.assemble_v2 not found")

    sig = inspect.signature(fn)
    params = sig.parameters
    kwargs: Dict[str, Any] = {}

    alias_map = {
        "listing": ("listing", "emit_listing", "gen_listing", "lst"),
        "expand_macros": ("expand_macros", "macro_expansion", "lst_me"),
        "show_symbols": ("show_symbols", "symtab", "symbols"),
        "show_binary": ("show_binary", "binary_listing", "meb"),
    }
    for opt_key, aliases in alias_map.items():
        if opt_key not in options:
            continue
        for name in aliases:
            if name in params:
                kwargs[name] = options[opt_key]
                break

    if "options" in params and options:
        kwargs["options"] = dict(options)

    res = fn(source, **kwargs) if kwargs else fn(source)
    if isinstance(res, tuple) and len(res) == 3:
        ok, msg, meta = res
        return bool(ok), str(msg), meta if isinstance(meta, dict) else {}
    raise RuntimeError(f"unexpected assemble_v2 return shape: {type(res).__name__}")


def _listing_rows(meta: Dict[str, Any]) -> List[Dict[str, Any]]:
    raw = meta.get("listing")
    if isinstance(raw, list):
        return [r for r in raw if isinstance(r, dict)]
    return []


def _has_leak(msg: str, meta: Dict[str, Any]) -> bool:
    blob = f"{msg}\n{meta!r}".upper()
    return any(tok in blob for tok in LEAK_TOKENS)


def _chk_ok_rows(ok: bool, msg: str, meta: Dict[str, Any], rows: List[Dict[str, Any]]) -> Optional[str]:
    if not ok:
        return f"expected OK, got FAIL: {msg!r}"
    if _has_leak(msg, meta):
        return "internal marker leak (__MF_ / __L_)"
    if not rows:
        return "empty meta['listing']"
    texts = " ".join(str(r.get("text", "")) for r in rows).upper()
    if "HALT" not in texts:
        return f"missing HALT in listing rows: {texts!r}"
    return None


def _chk_macro_rows(ok: bool, msg: str, meta: Dict[str, Any], rows: List[Dict[str, Any]]) -> Optional[str]:
    err = _chk_ok_rows(ok, msg, meta, rows)
    if err:
        return err
    exp_rows = [r for r in rows if r.get("_is_expansion") or r.get("origin") not in (None, "root")]
    if exp_rows:
        return None
    texts = " ".join(str(r.get("text", "")).upper() for r in rows)
    if "MOV #3,R0" in texts and "DEC R0" in texts and "BNE" in texts:
        return None
    return "expected macro expansion entries in listing"


def _chk_no_exp_rows(ok: bool, msg: str, meta: Dict[str, Any], rows: List[Dict[str, Any]]) -> Optional[str]:
    err = _chk_ok_rows(ok, msg, meta, rows)
    if err:
        return err
    texts = " ".join(str(r.get("text", "")) for r in rows).upper()
    if "HALT" not in texts:
        return "missing HALT in listing"
    if any(r.get("_show_bex") is False for r in rows):
        return "unexpected _show_bex=False in listing"
    return None


def _chk_symbols_and_words(ok: bool, msg: str, meta: Dict[str, Any], rows: List[Dict[str, Any]]) -> Optional[str]:
    err = _chk_ok_rows(ok, msg, meta, rows)
    if err:
        return err
    syms = meta.get("symbols") or {}
    words = meta.get("words") or {}
    if "START" not in syms or "TBL" not in syms:
        return f"missing symbols START/TBL: {syms!r}"
    if not words:
        return "empty meta['words']"
    return None


def _chk_data_and_even(ok: bool, msg: str, meta: Dict[str, Any], rows: List[Dict[str, Any]]) -> Optional[str]:
    err = _chk_ok_rows(ok, msg, meta, rows)
    if err:
        return err
    data_words = meta.get("data_words")
    words = meta.get("words") or {}
    if not words and not data_words:
        return "no words/data_words emitted"
    addrs: List[int] = []
    for r in rows:
        raw_addr = r.get("addr", 0)
        if isinstance(raw_addr, int):
            addrs.append(raw_addr)
        else:
            s = str(raw_addr).strip()
            try:
                addrs.append(int(s, 8))
            except ValueError:
                try:
                    addrs.append(int(s, 10))
                except ValueError:
                    return f"unparseable addr in listing: {raw_addr!r}"
    if any(a < 0 for a in addrs):
        return f"negative addr in listing: {addrs!r}"
    return None


def _chk_multi_org_jmp(ok: bool, msg: str, meta: Dict[str, Any], rows: List[Dict[str, Any]]) -> Optional[str]:
    err = _chk_ok_rows(ok, msg, meta, rows)
    if err:
        return err
    syms = meta.get("symbols") or {}
    if syms.get("START") != 1000 or syms.get("HI") != 1400:
        return f"unexpected ORG symbols: {syms!r}"
    return None


def _chk_fail_clean(ok: bool, msg: str, meta: Dict[str, Any], rows: List[Dict[str, Any]]) -> Optional[str]:
    if ok:
        return f"expected FAIL, got OK: {msg!r}"
    if _has_leak(msg, meta):
        return "internal marker leak in fail output"
    return None


def _build_cases() -> List[ListingCase]:
    macro_prog = (
        "ORG 1000\n"
        ".MACRO STEP R, K\n"
        "MOV #\\K,\\R\n"
        "1$: DEC \\R\n"
        "BNE 1$\n"
        ".ENDM\n"
        "START: STEP R0, 3\n"
        "HALT\n"
        ".END START\n"
    )
    data_prog = (
        "ORG 1000\n"
        "START: MOV #TBL,R0\n"
        "MOV (R0)+,R1\n"
        "HALT\n"
        "TBL: .WORD 10, 20\n"
        "BYTES: .BYTE 1, 2\n"
        ".EVEN\n"
        "PAD: .BLKW 2\n"
        ".END START\n"
    )
    rept_prog = (
        "ORG 1000\n"
        "START: CLR R0\n"
        ".REPT 3\n"
        "INC R0\n"
        ".ENDR\n"
        "HALT\n"
        ".END START\n"
    )
    multi_org_jmp = (
        "ORG 1000\n"
        "START: JMP HI\n"
        "ORG 1400\n"
        "HI: MOV #5,R1\n"
        "HALT\n"
        ".END START\n"
    )
    branch_oob_prog = (
        "ORG 1000\n"
        "START: BR HI\n"
        "ORG 1400\n"
        "HI: HALT\n"
        ".END START\n"
    )
    err_prog = (
        "ORG 1000\n"
        "START: .REPT 2\n"
        "NOP\n"
        "HALT\n"
        ".END START\n"
    )

    return [
        ListingCase("LST-01", "default_rows", {}, True, macro_prog, _chk_ok_rows),
        ListingCase("LST-02", "expand_macros=True (ME)", {"listing": True, "expand_macros": True}, True, macro_prog, _chk_macro_rows),
        ListingCase("LST-03", "expand_macros=False (NOMD)", {"listing": True, "expand_macros": False}, True, macro_prog, _chk_no_exp_rows),
        ListingCase("LST-04", "show_symbols=True (CREF)", {"listing": True, "show_symbols": True}, True, data_prog, _chk_symbols_and_words),
        ListingCase("LST-05", "show_binary=True (MEB)", {"listing": True, "show_binary": True}, True, data_prog, _chk_data_and_even),
        ListingCase("LST-06", "rept_listing", {"listing": True, "expand_macros": True}, True, rept_prog, _chk_ok_rows),
        ListingCase("LST-07", "multi_org_jmp", {"listing": True, "show_symbols": True}, True, multi_org_jmp, _chk_multi_org_jmp),
        ListingCase("LST-08", "neg_unterminated_rept", {"listing": True}, False, err_prog, _chk_fail_clean),
        ListingCase("LST-09", "neg_branch_out_of_range", {"listing": True}, False, branch_oob_prog, _chk_fail_clean),
    ]


def main() -> int:
    cases = _build_cases()
    passed = 0
    failed = 0

    for tc in cases:
        try:
            ok, msg, meta = _call_assemble_with_options(tc.source, tc.options)
            rows = _listing_rows(meta)
            err = tc.check(ok, msg, meta, rows) if tc.check else None

            ok2, msg2, meta2 = _call_assemble_with_options(tc.source, tc.options)
            if (ok2, _listing_rows(meta2), msg2) != (ok, rows, msg):
                err = (err + "; " if err else "") + "non-deterministic listing across runs"

            if err:
                failed += 1
                print(f"FAIL {tc.case_id} [{tc.mode_name}]: {err}")
            else:
                passed += 1
                print(f"PASS {tc.case_id} [{tc.mode_name}] rows={len(rows)}")
        except Exception as exc:  # noqa: BLE001
            failed += 1
            print(f"EXC  {tc.case_id} [{tc.mode_name}] {type(exc).__name__}: {exc}")

    print(f"LISTING_SUITE pass={passed}/{len(cases)} fail={failed}")




    c_pass, c_fail = run_all_listing_option_combinations()
    return 1 if (failed + c_fail) else 0
def run_all_listing_option_combinations() -> Tuple[int, int]:
    """?????????? ??? 2^K ??????? ?????????? ListingOptions + ????????? ??????."""
    import dataclasses
    import itertools
    import re
    from core.listing_1806 import ListingOptions, format_listing_text

    prog = (
        "ORG 1000\n"
        ".MACRO STEP R, K\n"
        "MOV #\K,\R\n"
        "1$: DEC \R\n"
        "BNE 1$\n"
        ".ENDM\n"
        "START: STEP R0, 3\n"
        "HALT\n"
        ".END START\n"
    )
    ok, msg, meta = pipe.assemble_v2(prog)
    if not ok:
        raise RuntimeError(f"base assemble_v2 failed for combo matrix: {msg}")

    base = ListingOptions()
    bool_fields = [
        f.name for f in dataclasses.fields(ListingOptions)
        if isinstance(getattr(base, f.name), bool)
    ]

    total = 0
    failed = 0
    cache: Dict[Tuple[bool, ...], str] = {}

    for bits in itertools.product((False, True), repeat=len(bool_fields)):
        total += 1
        kw = dict(zip(bool_fields, bits))
        opts = ListingOptions(**kw)
        text = format_listing_text(meta, options=opts)
        text_repeat = format_listing_text(meta, options=opts)
        cache[bits] = text

        errs: List[str] = []
        if not isinstance(text, str) or not text.strip():
            errs.append("empty listing text")
        if text != text_repeat:
            errs.append("non-deterministic listing output")
        if "__MF_" in text or "__L_" in text:
            errs.append("internal marker leak")

        for line in text.splitlines():
            if "1806VM2" in line and "PAGE" in line:
                continue
            if re.search(r"[89]", line[:36]):
                errs.append(f"non-octal digit in prefix: {line!r}")
                break

        if errs:
            failed += 1
            if failed <= 10:
                print(f"FAIL COMBO {kw}: " + "; ".join(errs))

    layout_cases = [
        {"page_width": 80, "page_length": 66, "title": "1806VM2", "subttl": "BOOT", "style": "macro11"},
        {"page_width": 132, "page_length": 60, "title": "1806VM2", "subttl": "", "style": "macro5"},
        {"page_width": 72, "page_length": 40, "title": "", "subttl": "SEC", "style": "macro11"},
    ]
    for kw in layout_cases:
        total += 1
        try:
            opts = ListingOptions(**kw)
            text = format_listing_text(meta, options=opts)
            if not text.strip() or "__MF_" in text or "__L_" in text:
                failed += 1
                print(f"FAIL LAYOUT {kw}")
        except Exception as exc:  # noqa: BLE001
            failed += 1
            print(f"EXC  LAYOUT {kw}: {type(exc).__name__}: {exc}")

    if bool_fields:
        all_off = cache.get((False,) * len(bool_fields))
        all_on = cache.get((True,) * len(bool_fields))
        if all_off is not None and all_on is not None and all_off == all_on:
            failed += 1
            print("FAIL COMBO CONTRAST: all_off == all_on")


        # ??????? ???????? ?????? ????? ??? page_width (??? ??????? 104)
        for pw in (72, 80, 120, 132):
            for st in ("macro11", "macro5"):
                h_opts = ListingOptions(page_width=pw, style=st, title="VM2SYS", subttl="IO")
                h_text = format_listing_text(meta, options=h_opts)
                first_line = h_text.splitlines()[0] if h_text.splitlines() else ""
                if len(first_line) > pw:
                    failed += 1
                    print(f"FAIL HEADER WIDTH pw={pw} style={st} len={len(first_line)}: {first_line!r}")

    print(f"LISTING_COMBOS total={total} passed={total - failed} failed={failed}")
    return total - failed, failed


if __name__ == "__main__":
    raise SystemExit(main())
