from pathlib import Path
target = Path("build/macro_regression_suite.py")
target.write_text("""import json, sys, traceback
from pathlib import Path

ROOT = Path(r"C:\1806VM2")
sys.path.insert(0, str(ROOT))
import core.pipeline_1806 as pipe

CASES = [
    ("MAC-001-LOCAL-REPEAT", True, "ORG 1000\n.MACRO STEP_DEC REG\n1$: DEC REG\nBNE 1$\n.ENDM\nSTART: MOV #2,R0\nSTEP_DEC R0\nMOV #3,R1\nSTEP_DEC R1\nHALT\n.END START\n"),
    ("MAC-002-PARAMS-ADDR", True, "ORG 1000\n.MACRO STORE_VAL DST,VAL\nMOV #VAL,DST\n.ENDM\nSTART: STORE_VAL R0,42\nSTORE_VAL R1,7\nHALT\n.END START\n"),
    ("MAC-003-NESTED-LOCAL", True, "ORG 1000\n.MACRO INNER R\n1$: DEC R\nBNE 1$\n.ENDM\n.MACRO OUTER A,B\nINNER A\nINNER B\n.ENDM\nSTART: MOV #2,R0\nMOV #2,R1\nOUTER R0,R1\nHALT\n.END START\n"),
    ("MAC-004-THREE-CALLS-CHAIN", True, "ORG 1000\n.MACRO LP R\n1$: DEC R\nBNE 1$\n.ENDM\nSTART: MOV #1,R0\nLP R0\nMOV #2,R0\nLP R0\nMOV #3,R0\nLP R0\nHALT\n.END START\n"),
    ("MAC-005-UNCLOSED-MACRO", False, "ORG 1000\n.MACRO BROKEN R\n1$: DEC R\nSTART: HALT\n.END START\n"),
    ("MAC-006-EXTRA-ENDM", False, "ORG 1000\nSTART: HALT\n.ENDM\n.END START\n"),
]

def has_leak(obj):
    if isinstance(obj, str): return "__L_" in obj
    if isinstance(obj, dict): return any(has_leak(k) or has_leak(v) for k, v in obj.items())
    if isinstance(obj, (list, tuple)): return any(has_leak(x) for x in obj)
    return False

res, fail = [], 0
for cid, exp_ok, src in CASES:
    try:
        ok, msg, meta = pipe.assemble_v2(src)
        leak = has_leak(msg) or has_leak(meta)
        passed = (bool(ok) == exp_ok) and (not leak)
        if not passed: fail += 1
        res.append({"id": cid, "ok": bool(ok), "exp_ok": exp_ok, "leak": leak, "passed": passed})
    except Exception:
        fail += 1
        res.append({"id": cid, "ok": False, "exp_ok": exp_ok, "leak": False, "passed": False, "err": traceback.format_exc(limit=2)})

out = {"total": len(CASES), "passed": len(CASES) - fail, "failed": fail, "results": res}
(ROOT / "build/macro_regression_report.json").write_text(json.dumps(out, ensure_ascii=False, indent=2), encoding="utf-8")
print(f"MACRO_SUITE total={out["total"]} passed={out["passed"]} failed={out["failed"]}")
for r in res:
    print(f"  {"PASS" if r["passed"] else "FAIL"} {r["id"]} ok={r["ok"]} leak={r["leak"]}")
sys.exit(1 if fail else 0)
""", encoding="utf-8")
