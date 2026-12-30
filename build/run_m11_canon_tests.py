from pathlib import Path
import sys

sys.path.insert(0, str(Path.cwd()))
import core.pipeline_1806 as pipe
ROOT = Path(__file__).resolve().parents[1]

CASES = [
    ("M11-DUP-1", True, "START:\n  1$: NOP\n  1$: HALT\n  .END START\n"),
    ("M11-DUP-LP", True, "START:\n  LP$: NOP\n  LP$: HALT\n  .END START\n"),
    ("M11-DUP-LZK297", True, "START:  BR 1$\n        NOP\n1$:     HALT\n        NOP\n1$:     HALT\n        .END START\n"),
    ("M11-SCOPE-RESET", False, "L1:     1$: NOP\n        BR 1$\nL2:     1$: HALT\n        BR 1$\n        .END L1\n"),
    ("M11-MACRO-LOCAL", False, ".MACRO M1\n1$: NOP\nBR 1$\n.ENDM\n.MACRO M2\n1$: NOP\nBR 1$\n.ENDM\nSTART: M1\nM2\nHALT\n.END START\n"),
    ("M11-OCT-8", True, "START:  .WORD 8\n        HALT\n        .END START\n"),
    ("M11-OCT-9", True, "START:  .WORD 9\n        HALT\n        .END START\n"),
    ("M11-BYTE-400", True, "START:  .BYTE 400\n        HALT\n        .END START\n"),
    ("M11-OPT-ARG", False, ".MACRO M A, B\n        .WORD \\A, \\B\n        .ENDM\nSTART:  M 1\n        HALT\n        .END START\n"),
    ("M11-LBL-SUFFIX", False, ".MACRO M A\n        L\\A:\n        .ENDM\nSTART:  M 1\n        BR L1\n        HALT\n        .END START\n"),
    ("M11-S010", True, ".MACRO ONE A\n  INC A\n.ENDM\nSTART: ONE R0,R1\n  HALT\n  .END START\n"),
    ("M11-S046", True, "START: XOR #1,R0\n  HALT\n  .END START\n"),
    ("M11-S072", True, ".MACRO DUP\n  NOP\n.ENDM\n.MACRO DUP\n  HALT\n.ENDM\nSTART: HALT\n  .END START\n"),
    ("M11-S096", True, "START: .ENDM\n  HALT\n  .END START\n"),
]

EXPECTED_SPEC_GAPS = {
    "tests/fixtures/spec_cases/ch_01_structure/local_blocks_lsb.mac",
    "tests/fixtures/spec_cases/ch_02_expressions/dot_and_bitwise.mac",
    "tests/fixtures/spec_cases/ch_02_expressions/radix_and_unary.mac",
    "tests/fixtures/spec_cases/ch_05_psects/csect_and_globals.mac",
    "tests/fixtures/spec_cases/ch_13_conditionals/nested_if_endc.mac",
}


def verify_spec_fixtures(root: Path) -> tuple[int, int]:
    base = root / "tests" / "fixtures" / "spec_cases"
    files = sorted(base.rglob("*.mac"))
    passed = 0
    xfail = 0
    unexpected_pass = 0
    failed = 0
    for mac in files:
        src = mac.read_text(encoding="utf-8")
        ok, msg, meta = pipe.assemble_v2(src)
        rel_posix = mac.relative_to(root).as_posix()
        is_xfail = rel_posix in EXPECTED_SPEC_GAPS
        if not ok:
            first = (msg or "").splitlines()[0] if msg else ""
            if is_xfail:
                xfail += 1
                print(f"[XFAIL] SPEC {rel_posix} ok=False msg={first}")
            else:
                failed += 1
                print(f"[FAIL] SPEC {rel_posix} ok=False msg={first}")
            continue
        if is_xfail:
            unexpected_pass += 1
            print(f"[XPASS] SPEC {rel_posix} now passes; remove from EXPECTED_SPEC_GAPS")
        if mac.name == "csect_and_globals.mac" and isinstance(meta, dict):
            globs = {g.get("symbol") for g in (meta.get("globals") or []) if isinstance(g, dict)}
            missing = {"ENTRY", "EXT_SYM", "SHARED_SYM"} - globs
            if missing:
                failed += 1
                print(f"[FAIL] SPEC {rel_posix} missing globals: {sorted(missing)}")
                continue
        passed += 1
    print(
        f"SPEC_FIXTURES_SUMMARY: {{'PASS': {passed}, 'XFAIL': {xfail}, "
        f"'XPASS': {unexpected_pass}, 'FAIL': {failed}, 'TOTAL': {len(files)}}}"
    )
    return passed, failed


def main() -> int:
    passed = 0
    failed = 0
    for tid, expect_err, src in CASES:
        ok, msg, _ = pipe.assemble_v2(src)
        is_ok = (not ok) if expect_err else ok
        if is_ok:
            passed += 1
        else:
            failed += 1
            first = (msg or "").splitlines()[0] if msg else ""
            print(f"[FAIL] {tid} expect_err={expect_err} ok={ok} msg={first}")
    print(f"M11_CANON_SUMMARY: {{'PASS': {passed}, 'FAIL': {failed}}}")
    spec_pass, spec_fail = verify_spec_fixtures(ROOT)
    failed += spec_fail
    return 1 if failed else 0

if __name__ == "__main__":
    raise SystemExit(main())
