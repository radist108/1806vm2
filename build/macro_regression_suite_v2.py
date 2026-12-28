from pathlib import Path
import re, sys

ROOT = Path(r"C:\1806VM2")
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from core import pipeline_1806 as pipe
from macros import macro11_compat as compat

NL = chr(10)
CASES = [
    ("MAC-001", True, NL.join(["ORG 1000", ".MACRO STEP_DEC REG", "1$: DEC \REG", "BNE 1$", ".ENDM", "START: MOV #2,R0", "STEP_DEC R0", "MOV #3,R1", "STEP_DEC R1", "HALT", ".END START", ""]), ["DEC R0", "DEC R1"]),
    ("MAC-002", True, NL.join(["ORG 1000", ".MACRO LOAD_IMM DST, VAL", "MOV #\VAL,\DST", ".ENDM", "START: LOAD_IMM R0, 42", "HALT", ".END START", ""]), ["MOV #42,R0"]),
    ("MAC-003", True, NL.join(["ORG 1000", ".MACRO INNER R", "1$: DEC \R", "BNE 1$", ".ENDM", ".MACRO OUTER A, B", "INNER \A", "INNER \B", ".ENDM", "START: MOV #2,R0", "MOV #2,R1", "OUTER R0, R1", "HALT", ".END START", ""]), ["DEC R0", "DEC R1"]),
    ("MAC-005", False, NL.join(["ORG 1000", ".MACRO BROKEN R", "1$: DEC \R", "START: HALT", ".END START", ""]), []),
    ("MAC-006", False, NL.join(["ORG 1000", "START: HALT", ".ENDM", ".END START", ""]), []),
    ("MAC-011", True, NL.join(["ORG 1000", ".MACRO SHIFT_EXPR DST, EXPR", "MOV \EXPR,\DST", ".ENDM", "START: SHIFT_EXPR R0, <1+2>", "HALT", ".END START", ""]), ["MOV <1+2>,R0"]),
    ("MAC-013", True, NL.join(["ORG 1000", ".macro step_dec reg", "1$: dec \reg", "bne 1$", ".endm", "START: mov #2,r0", "step_dec r0", "step_dec r0", "HALT", ".END START", ""]), []),
    ("MAC-015", True, NL.join(["ORG 1000", ".MACRO COPY3 A, B, C", "MOV \A, \B", "MOV \B, \C", ".ENDM", "START: COPY3 R0, R1, R2", "HALT", ".END START", ""]), ["MOV R0, R1", "MOV R1, R2"]),
]

def _check_nested_macro_and_fuzz(pipe):
    nested_err = "ORG 1000\n.MACRO A\n.MACRO B\nNOP\n.ENDM\nSTART: HALT\n.END START\n"
    ok, rep, _ = pipe.assemble_v2(nested_err)
    assert not ok and "ASSEMBLE: FAIL" in rep, f"NESTED_MACRO_ERR failed: ok={ok}, rep={rep!r}"
    print("PASS ASM_V2 NESTED_MACRO_ERR ok=False")

    import random
    rng = random.Random(1806)
    tokens = [".MACRO M", ".REPT 2", "NOP", ".ENDM", ".ENDR"]
    for _ in range(50):
        body = "\n".join(rng.choice(tokens) for _ in range(rng.randint(1, 8)))
        prog = f"ORG 1000\n{body}\nSTART: HALT\n.END START\n"
        _, pre_errs = pipe._lzk_expand_macros_and_equ(prog)
        has_block_err = bool(pre_errs) and any(
            k in str(e).lower()
            for e in pre_errs
            for k in ("unterminated", "unexpected .endm", "unexpected .endr")
        )
        ok_v2, rep_v2, _ = pipe.assemble_v2(prog)
        if has_block_err:
            assert not ok_v2 and "ASSEMBLE: FAIL" in rep_v2, f"Leaked error on: {prog!r} -> {rep_v2!r}"
    print("PASS FUZZ BLOCK BALANCE INVARIANT (50 cases)")
    return 0


def _run_extended_cases_and_fuzz(pipe) -> int:
    nl = "\n"
    fail = 0
    pass_cnt = 0

    positive_cases = [
        ("MAC-020-ZERO-REPT", nl.join(["ORG 1000", ".REPT 0", "MOV #1,R0", ".ENDR", "START: HALT", ".END START", ""])),
        ("MAC-021-REPT-WITH-LABEL", nl.join(["ORG 1000", ".REPT 2 ; repeat block", "INC R0", ".ENDR", "START: HALT", ".END START", ""])),
        ("MAC-022-CASE-INSENSITIVE", nl.join(["ORG 1000", ".macro STEP x", "INC x", ".endm", "START: STEP R1", "HALT", ".END START", ""])),
        ("MAC-023-EMPTY-MACRO", nl.join(["ORG 1000", ".MACRO NOOP", ".ENDM", "NOOP", "START: HALT", ".END START", ""])),
        ("MAC-024-TWO-MACROS-SEQ", nl.join(["ORG 1000", ".MACRO A", "NOP", ".ENDM", ".MACRO B", "CLC", ".ENDM", "A", "B", "START: HALT", ".END START", ""])),
    ]

    for name, prog in positive_cases:
        out, errs = pipe._lzk_expand_macros_and_equ(prog)
        leak = bool(__import__("re").search(r"(?im)^\s*\.(MACRO|ENDM|REPT|ENDR)\b", out))
        ok_v2, rep_v2, meta_v2 = pipe.assemble_v2(prog)
        ok_v2_b, rep_v2_b, meta_v2_b = pipe.assemble_v2(prog)
        if (not errs) and (not leak) and ok_v2 and (rep_v2 == rep_v2_b) and (meta_v2 == meta_v2_b):
            pass_cnt += 1
            print(f"PASS EXT {name} ok=True det=True")
        else:
            fail += 1
            print(f"FAIL EXT {name} errs={errs} leak={leak} ok={ok_v2} rep={rep_v2!r}")

    negative_cases = [
        ("MAC-025-UNCLOSED-REPT-IN-MACRO", nl.join(["ORG 1000", ".MACRO BAD", ".REPT 2", "INC R0", ".ENDM", "START: HALT", ".END START", ""])),
        ("MAC-026-EXTRA-ENDR-IN-MACRO", nl.join(["ORG 1000", ".MACRO BAD", "INC R0", ".ENDR", ".ENDM", "START: HALT", ".END START", ""])),
        ("MAC-027-EXTRA-ENDM-AFTER-REPT", nl.join(["ORG 1000", ".REPT 2", "INC R0", ".ENDR", ".ENDM", "START: HALT", ".END START", ""])),
        ("MAC-028-NESTED-UNCLOSED-REPT", nl.join(["ORG 1000", ".REPT 2", ".REPT 3", "NOP", ".ENDR", "START: HALT", ".END START", ""])),
        ("MAC-029-MACRO-BEFORE-END", nl.join(["ORG 1000", ".MACRO OPEN", "NOP", "START: HALT", ".END START", ""])),
    ]

    for name, prog in negative_cases:
        _, errs = pipe._lzk_expand_macros_and_equ(prog)
        ok_v2, rep_v2, _ = pipe.assemble_v2(prog)
        if errs and (not ok_v2) and ("ASSEMBLE: FAIL" in rep_v2):
            pass_cnt += 1
            print(f"PASS EXT-NEG {name} ok=False errs={len(errs)}")
        else:
            fail += 1
            print(f"FAIL EXT-NEG {name} ok={ok_v2} errs={errs} rep={rep_v2!r}")

    import random
    rng = random.Random(20261227)
    tokens = [
        ".MACRO M1", ".MACRO M2", ".REPT 2", ".REPT 0",
        "NOP", "INC R0", "; comment", "", ".ENDM", ".ENDR",
    ]
    fuzz_ok = True
    for _ in range(200):
        body = nl.join(rng.choice(tokens) for _ in range(rng.randint(1, 10)))
        prog = f"ORG 1000{nl}{body}{nl}START: HALT{nl}.END START{nl}"
        _, pre_errs = pipe._lzk_expand_macros_and_equ(prog)
        has_block_err = bool(pre_errs) and any(
            k in str(e).lower()
            for e in pre_errs
            for k in ("unterminated", "unexpected .endm", "unexpected .endr")
        )
        ok_v2, rep_v2, _ = pipe.assemble_v2(prog)
        if has_block_err and (ok_v2 or "ASSEMBLE: FAIL" not in rep_v2):
            fuzz_ok = False
            print(f"FAIL FUZZ-200 LEAK: {prog!r} -> ok={ok_v2} rep={rep_v2!r}")
            break

    if fuzz_ok:
        pass_cnt += 1
        print("PASS FUZZ-200 BLOCK BALANCE INVARIANT")
    else:
        fail += 1

    print(f"EXTENDED_CASES pass={pass_cnt} fail={fail}")
    return fail


def main() -> int:
    ok_cnt = fail_cnt = 0
    for name, exp, s, req in CASES:
        out, errs = pipe._lzk_expand_macros_and_equ(s)
        leak = bool(re.search(r"(?im)^\s*\.(MACRO|ENDM)\b", out))
        missing = [x for x in req if x not in out]
        act = (not errs) and (not leak) and (not missing)
        if act == exp:
            ok_cnt += 1
            print(f"PASS {name} errs={len(errs)} leak={leak}")
        else:
            fail_cnt += 1
            print(f"FAIL {name} exp={exp} act={act} errs={errs} leak={leak} missing={missing}")
    for name, s in [("REPT-UNCLOSED", NL.join(["ORG 1000", ".REPT 2", "MOV #1,R0", ""])), ("REPT-EXTRA-ENDR", NL.join(["ORG 1000", "HALT", ".ENDR", ""]))]:
        _, errs = pipe._lzk_expand_macros_and_equ(s)
        if errs:
            ok_cnt += 1; print(f"PASS {name} errs={errs}")
        else:
            fail_cnt += 1; print(f"FAIL {name}")
    try:
        compat.preprocess_macro11(NL.join(["ORG 1000", ".REPT 2", "MOV #1,R0", ""]))
        fail_cnt += 1; print("FAIL COMPAT-UNCLOSED-REPT")
    except ValueError:
        ok_cnt += 1; print("PASS COMPAT-UNCLOSED-REPT")
    for name, exp, s, _ in (CASES[0], CASES[3], CASES[4]):
        ok, rep, _ = pipe.assemble_v2(s)
        if bool(ok) == exp:
            ok_cnt += 1; print(f"PASS ASM_V2 {name} ok={ok}")
        else:
            fail_cnt += 1; print(f"FAIL ASM_V2 {name} exp={exp} act={ok}")
    extra_fail = _check_nested_macro_and_fuzz(pipe)
    fail_cnt += extra_fail
    ext_fail = _run_extended_cases_and_fuzz(pipe)
    fail_cnt += ext_fail
    print(f"MACRO_SUITE_V2 pass={ok_cnt} fail={fail_cnt}")
    return 1 if fail_cnt else 0

if __name__ == "__main__":
    raise SystemExit(main())

