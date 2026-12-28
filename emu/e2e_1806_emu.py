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

ok_bad, out_bad, _ = assemble_v2(PROG_BAD_PAIR)
assert not ok_bad and ("even register pair" in out_bad or "odd destination register" in out_bad), out_bad
print("E2E_EVEN_PAIR_GUARD: OK")
