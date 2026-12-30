import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from core.listing_1806 import ListingOptions, _format_macro5_listing, format_listing_text
from core.pipeline_1806 import _collect_globals_and_relocs, _parse_psect_attrs
from core.sym_cond_1806 import FrameItem, filter_conditionals_and_collect_equ


def test_psect_attrs():
    assert _parse_psect_attrs("ASECT", "") == "ABS OVR LCL RW PIC"
    assert _parse_psect_attrs("PSECT", " CODE,RO,CON,GBL,NOPIC") == "REL CON GBL RO NOPIC"


def test_globals_and_relocs_filter_regs():
    src = """
    .GLOBL EXT_FN, SHARED_VAR
    .PSECT CODE,REL,CON,LCL,RW
    MOV R0, R1
    MOV SP, PC
    JSR PC, EXT_FN
    .WORD SHARED_VAR
    """
    globs, relocs = _collect_globals_and_relocs(src, {"CODE"})
    assert [g["symbol"] for g in globs] == ["EXT_FN", "SHARED_VAR"]
    syms = {r["symbol"] for r in relocs}
    assert "EXT_FN" in syms and "SHARED_VAR" in syms
    assert not (syms & {"R0", "R1", "SP", "PC"})


def test_listing_dec_and_macro5_psects():
    meta = {
        "listing": [],
        "psects": {
            "CODE": {"size": 0o40, "attrs": "REL CON LCL RW PIC"},
            ". ABS .": {"size": 0, "attrs": "ABS OVR LCL RW PIC"},
        },
        "errors": [],
        "words": {},
    }
    opts = ListingOptions()
    txt = format_listing_text(meta, None, opts)
    assert "PROGRAM SECTIONS" in txt
    assert "REL CON LCL RW PIC" in txt
    m5 = _format_macro5_listing(meta, ListingOptions(style="macro5"))
    assert ". ABS ." in m5 and "CODE" in m5


def test_conditionals_ift_iff_iftf():
    src = """
    FLAG = 1
    .IF NE FLAG
        .WORD 1
    .IFT
        .WORD 2
    .IFF
        .WORD 3
    .IFTF
        .WORD 4
    .ENDC
    .END
    """
    items = [
        FrameItem(line_no=idx, text=line, frame_id=0, origin="src")
        for idx, line in enumerate(src.splitlines(), start=1)
    ]
    kept, syms = filter_conditionals_and_collect_equ(items, {})
    assert not syms.errors
    joined = "\n".join(it.text for it in kept)
    for tok in (".WORD 1", ".WORD 2", ".WORD 4"):
        assert tok in joined
    assert ".WORD 3" not in joined


if __name__ == "__main__":
    for name, fn in list(globals().items()):
        if name.startswith("test_") and callable(fn):
            fn()
    print("ALL_PARITY_TESTS_OK")


def test_relocs_exclude_mnemonics_and_directives():
    src = """
    .GLOBL EXT_ENTRY
    .PSECT CODE,REL,CON,LCL,RW
    MOV EXT_ENTRY, R0
    .WORD BR
    """
    _, relocs = _collect_globals_and_relocs(src, {"CODE"})
    syms = {r["symbol"] for r in relocs}
    assert "EXT_ENTRY" in syms
    assert "BR" not in syms
    assert "R0" not in syms


def test_macro_preprocessor_concat_and_autolabel():
    from macros.macro_engine_1806 import MacroPreprocessor
    mp = MacroPreprocessor()
    src = """
    .MACRO DEFPAIR P, Q
    LAB\?: .WORD P
    SYM'Q: .WORD 0
    .ENDM
    DEFPAIR #1, X
    .END
    """
    out, errs = mp.expand(src)
    assert not errs
    assert "LAB" in out and "SYMX:" in out


def test_spec_cases_fixtures_present_and_non_empty():
    base = Path(__file__).resolve().parents[1] / 'tests' / 'fixtures' / 'spec_cases'
    mac_files = sorted(base.rglob('*.mac'))
    assert len(mac_files) >= 8, f'Expected at least 8 spec fixtures, got {len(mac_files)}'
    for mac in mac_files:
        src = mac.read_text(encoding='utf-8').strip()
        assert src, f'Empty fixture: {mac}'
        assert '.END' in src, f'Missing .END in fixture: {mac}'
