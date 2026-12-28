from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

import macros.macro11_compat as c


def test_const_boundaries_and_labels() -> None:
    src = "\r\n".join([
        "FOO = 1",
        "FOO_BAR = 2",
        "FOO:",
        "    MOV #FOO, R0",
        "    MOV #FOO_BAR, R1",
        "    MOV @FOO, R2",
    ])
    out = c.preprocess_macro11(src)
    assert "FOO:" in out, f"label damaged: {out!r}"
    assert "#1, R0" in out, f"FOO not substituted: {out!r}"
    assert "#2, R1" in out, f"FOO_BAR mangled: {out!r}"
    assert "1_BAR" not in out, f"substring leak: {out!r}"


def test_string_literals_untouched() -> None:
    src = "\r\n".join([
        "MSG = 7",
        '    .ASCIZ "MSG and FOO"',
    ])
    out = c.preprocess_macro11(src)
    assert '"MSG and FOO"' in out, f"string literal mutated: {out!r}"


def test_alias_cycle_does_not_hang() -> None:
    src = "\r\n".join([
        "A = B",
        "B = A",
        "    MOV @A, R0",
    ])
    out = c.preprocess_macro11(src)
    assert "MOV" in out


if __name__ == "__main__":
    test_const_boundaries_and_labels()
    test_string_literals_untouched()
    test_alias_cycle_does_not_hang()
    print("CONST_EDGE_CASES: PASS")
