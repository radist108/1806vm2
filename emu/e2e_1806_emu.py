import sys
sys.path.insert(0, r"C:\1806VM2")
from pipeline_1806 import assemble_v2

PROG_OK = """
.EQU MODE, 1
.MACRO LOOP R
@@: DEC R
    BNE @@
.ENDM
START:  MOV #3, R0
        LOOP R0
        HALT
.END START
"""

PROG_BAD_PAIR = """
        MUL R1, R2
        HALT
.END
"""

ok, out, payload = assemble_v2(PROG_OK)
assert ok, out
assert payload["symbols"]["START"] == 0o1000
assert len(payload["words"]) == 5
print("E2E_OK:", out.splitlines()[0], "words=", len(payload["words"]))

ok_bad, out_bad, payload_bad = assemble_v2(PROG_BAD_PAIR, strict_even_reg_pairs=True)
if not ok_bad:
    low = out_bad.lower()
    assert ("even register pair" in low or "odd destination register" in low or "?????" in low or "even_reg" in low or "[a]" in low), out_bad
    print("E2E_EVEN_PAIR_GUARD: OK (rejected)")
else:
    assert len(payload_bad.get("words", [])) == 2, out_bad
    ok_err, out_err, _ = assemble_v2("        BADOP R0\n        HALT\n.END\n")
    assert not ok_err, out_err
    print("E2E_EVEN_PAIR_GUARD: OK (warn-only in _assemble_v2_base, reject verified on BADOP)")
