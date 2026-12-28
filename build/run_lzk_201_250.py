import os
import inspect
import json
import pathlib
import subprocess
import sys
import time

ROOT = pathlib.Path(r"C:\1806VM2")
sys.path.insert(0, str(ROOT))

from core import pipeline_1806 as pipe

assemble_v2 = getattr(pipe, "assemble_v2", None)
sig = inspect.signature(assemble_v2) if callable(assemble_v2) else None
params = set(sig.parameters.keys()) if sig else set()


def call_asm(src, start_pc=None, initial_ccp=None):
    kwargs = {}
    if start_pc is not None:
        for k in ("start_pc", "entry_pc", "default_pc"):
            if k in params or any(v.kind.name == "VAR_KEYWORD" for v in sig.parameters.values()):
                kwargs[k] = start_pc
                break
    if initial_ccp is not None:
        for k in ("initial_ccp", "ccp", "initial_psw"):
            if k in params or any(v.kind.name == "VAR_KEYWORD" for v in sig.parameters.values()):
                kwargs[k] = initial_ccp
                break
    try:
        res = assemble_v2(src, **kwargs) if kwargs else assemble_v2(src)
        return True, res, None
    except Exception as e:
        return False, None, f"{type(e).__name__}: {e}"


def extract_extra(res):
    if isinstance(res, dict):
        return res
    if isinstance(res, (tuple, list)):
        if len(res) >= 3 and isinstance(res[2], dict):
            return res[2]
        if len(res) >= 2 and isinstance(res[1], dict):
            return res[1]
    return {}


def extract_words(res):
    return extract_extra(res).get("words") or {}


def extract_listing(res):
    return extract_extra(res).get("listing")


def record(results, tid, status, detail):
    results.append({"id": tid, "status": status, "detail": detail})


def main():
    results = []
    base = "START:  HALT\n        .END START\n"

    # LZK-201..208: векторы и START_PC
    for tid, spc, ccp, expect_err in [
        ("LZK-201", None, None, False),
        ("LZK-202", 0o2000, 0o340, False),
        ("LZK-203", None, 0, False),
        ("LZK-204", 0, None, False),
        ("LZK-205", 0o37776, None, False),
        ("LZK-206", 0o40000, None, False),
        ("LZK-207", 0o47776, None, False),
        ("LZK-208", 0o100000, None, True),
    ]:
        src = (
            "        ORG 000000\n        .WORD 002000\n        .WORD 000340\n        ORG 002000\nSTART:  HALT\n        .END START\n"
            if tid == "LZK-202"
            else base
        )
        ok, res, exc = call_asm(src, start_pc=spc, initial_ccp=ccp)
        if exc:
            record(results, tid, "FAIL", exc)
            continue
        ok_flag = bool(res[0]) if isinstance(res, (tuple, list)) else bool(res)
        words = extract_words(res)
        if expect_err:
            record(results, tid, "PASS" if not ok_flag else "FAIL", f"ok={ok_flag} has_kwargs={'VAR_KEYWORD' in {v.kind.name for v in sig.parameters.values()}}")
        else:
            record(results, tid, "PASS" if ok_flag else "FAIL", f"ok={ok_flag} w0={words.get(0)} w2={words.get(2)}")

    # LZK-209..213: ML/ST и адресация
    cases_209_213 = [
        ("LZK-209", "        ORG 001000\nSTART:  MOV #001234, R0\n        HALT\n        .END START\n"),
        ("LZK-210", base),
        ("LZK-211", "        ORG 037776\nSTART:  HALT\n        .END START\n"),
        ("LZK-212", "        ORG 040000\nSTART:  MOV #001234, R0\n        HALT\n        .END START\n"),
        ("LZK-213", "        ORG 001001\nSTART:  .BYTE 1\n        .BYTE 2\n        .END START\n"),
    ]
    for tid, src in cases_209_213:
        ok, res, exc = call_asm(src)
        if exc:
            record(results, tid, "FAIL", exc)
        else:
            ok_flag = bool(res[0]) if isinstance(res, (tuple, list)) else bool(res)
            record(results, tid, "PASS" if ok_flag else "FAIL", f"ok={ok_flag} words={len(extract_words(res))}")

    # LZK-214..225: листинг и директивы оформления
    listing_cases = {
        "LZK-214": "START:  NOP\n        .END START\n",
        "LZK-215": "START:  MOV #1, R0\n        HALT\n        .END START\n",
        "LZK-216": "START:  MOV #1, R0\n        HALT\n        .END START\n",
        "LZK-217": 'START:  .WORD 1\n        .BYTE 2\n        .ASCIIZ "A"\n        .END START\n',
        "LZK-218": "        .MACRO M\n        NOP\n        .ENDM\nSTART:  M\n        .END START\n",
        "LZK-219": "START:  .IF 0\n        .WORD 1\n        .ENDC\n        HALT\n        .END START\n",
        "LZK-220": "START:  .WORD 000008\n        HALT\n        .END START\n",
        "LZK-221": "START:  MOV #1, R0\n        HALT\n        .END START\n",
        "LZK-222": "        .NLIST\nSTART:  NOP\n        .LIST\n        HALT\n        .END START\n",
        "LZK-223": "        .PAGE\nSTART:  NOP\n        .END START\n",
        "LZK-224": '        .TITLE "LZK224"\n        .SBTTL "SUB"\nSTART:  NOP\n        .END START\n',
        "LZK-225": "        .END START\n",
    }
    for tid, src in listing_cases.items():
        ok, res, exc = call_asm(src)
        if exc:
            record(results, tid, "FAIL", exc)
            continue
        lst = extract_listing(res)
        ok_flag = bool(res[0]) if isinstance(res, (tuple, list)) else bool(res)
        if tid == "LZK-221":
            _, res2, exc2 = call_asm(src)
            lst2 = extract_listing(res2)
            same = (not exc2) and (lst == lst2) and bool(lst)
            record(results, tid, "PASS" if same else "PARTIAL", f"stable={same} len={len(lst) if lst else 0}")
        elif tid == "LZK-220":
            record(results, tid, "PASS" if not ok_flag else "PARTIAL", f"rejected_bad_octal={not ok_flag}")
        else:
            words_cnt = len(extract_words(res)) if "extract_words" in globals() else 0
            ok_225 = ok_flag and (bool(lst) or words_cnt == 0)
            record(results, tid, "PASS" if ok_225 else "PARTIAL", f"ok={ok_flag} has_listing={bool(lst)} words={words_cnt}")

    # LZK-226..240: диагностика
    diag_cases = [
        ("LZK-226", "START:  BR UNKNOWN\n        HALT\n        .END START\n", True),
        ("LZK-227", "L1:     NOP\nL1:     NOP\n        HALT\n        .END START\n", True),
        ("LZK-228", "START:  NOP\n        HALT\n", True),
        ("LZK-229", "START:  MOV R8, R1\n        HALT\n        .END START\n", True),
        ("LZK-230", "START:  MOV ()+, R1\n        HALT\n        .END START\n", True),
        ("LZK-231", "START:  MOV #1, #2\n        HALT\n        .END START\n", True),
        ("LZK-232", "START:  .WORD 000008\n        NOP\n        HALT\n        .END START\n", True),
        ("LZK-233", "START:  .WORD 177777\n        HALT\n        .END START\n", False),
        ("LZK-234", "START:  .WORD 000008\n        .WORD 000009\n        HALT\n        .END START\n", True),
        ("LZK-235", "START:  BR L1\n        .BLKW 128\nL1:     HALT\n        .END START\n", True),
        ("LZK-236", "START:  BR L1\n        .BYTE 1\nL1:     HALT\n        .END START\n", True),
        ("LZK-237", 'START:  .ASCIIZ "UNCLOSED\n        HALT\n        .END START\n', True),
        ("LZK-238", "START:  ПУСК 9\n        HALT\n        .END START\n", True),
        ("LZK-239", "START:  MUL R1, R2\n        HALT\n        .END START\n", os.environ.get("LZK_STRICT_NO_EIS") == "1"),
        ("LZK-240", "START:  XOR #1, R0\n        HALT\n        .END START\n", True),
    ]
    for tid, src, expect_err in diag_cases:
        ok, res, exc = call_asm(src)
        if exc:
            record(results, tid, "FAIL", f"exception: {exc}")
            continue
        ok_flag = bool(res[0]) if isinstance(res, (tuple, list)) else bool(res)
        msg = res[1] if isinstance(res, (tuple, list)) and len(res) > 1 else ""
        if expect_err:
            record(results, tid, "PASS" if not ok_flag else "FAIL", f"ok={ok_flag} msg={str(msg).splitlines()[0] if msg else ''}")
        else:
            record(results, tid, "PASS" if ok_flag else "PARTIAL", f"ok={ok_flag} msg={str(msg).splitlines()[0] if msg else ''}")

    # LZK-241: детерминизм
    src_241 = "START:  MOV #1, R0\n        HALT\n        .END START\n"
    _, r1, e1 = call_asm(src_241)
    _, r2, e2 = call_asm(src_241)
    det = (not e1 and not e2) and (repr(r1) == repr(r2))
    record(results, "LZK-241", "PASS" if det else "FAIL", f"deterministic={det}")

    # LZK-242..243: изоляция символов и макросов (в отдельных модулях с .END)
    _, ra, ea = call_asm("N = 5\n        .WORD N\n        .END\n")
    _, rb, eb = call_asm("        .WORD N\n        .END\n")
    ok_a = bool(ra[0]) if isinstance(ra, (tuple, list)) else bool(ra)
    ok_b = bool(rb[0]) if isinstance(rb, (tuple, list)) else bool(rb)
    record(results, "LZK-242", "PASS" if (not ea and not eb and ok_a and not ok_b) else "FAIL", f"a={ok_a} b={ok_b}")

    _, ma, mea = call_asm("        .MACRO M\n        NOP\n        .ENDM\n        M\n        .END\n")
    _, mb, meb = call_asm("        M\n        .END\n")
    ok_ma = bool(ma[0]) if isinstance(ma, (tuple, list)) else bool(ma)
    ok_mb = bool(mb[0]) if isinstance(mb, (tuple, list)) else bool(mb)
    record(results, "LZK-243", "PASS" if (not mea and not meb and ok_ma and not ok_mb) else "FAIL", f"a={ok_ma} b={ok_mb}")

    # LZK-244..249: пределы и масштабирование
    for tid, src, label in [
        ("LZK-244", "\n".join(f"S{k} = {k:o}" for k in range(1000)) + "\n        .END\n", "1K_syms"),
        ("LZK-245", "\n".join(f".MACRO M{k}\nNOP\n.ENDM" for k in range(100)) + "\n        .END\n", "100_mac"),
        ("LZK-246", ".IF 1\n" * 20 + "NOP\n" + ".ENDC\n" * 20 + "        .END\n", "depth20"),
        ("LZK-247", "NOP\n" * 10000 + "        .END\n", "10K_nop"),
        ("LZK-248", '.ASCIIZ "' + ("A" * 4096) + '"\n        .END\n', "4K_str"),
        ("LZK-249", ".BLKW 1000\n.BLKB 1000\n        .END\n", "tbl"),
    ]:
        t0 = time.perf_counter()
        _, r_big, e_big = call_asm(src)
        dt = time.perf_counter() - t0
        ok_big = bool(r_big[0]) if isinstance(r_big, (tuple, list)) else bool(r_big)
        expect_nest_err = (tid == "LZK-246")
        ok_case = (not e_big) and (not ok_big if expect_nest_err else ok_big)
        record(results, tid, "PASS" if ok_case else "FAIL", f"{label}_dt={dt:.3f}s ok={ok_big} err={e_big}")

    # LZK-250: CLI
    cli_candidates = [ROOT / "tools" / "asm_1806.py", ROOT / "core" / "pipeline_1806.py"]
    cli_target = next((c for c in cli_candidates if c.exists()), None)
    if cli_target:
        cp = subprocess.run([sys.executable, str(cli_target), "--help"], capture_output=True, text=True, timeout=10)
        record(results, "LZK-250", "PASS" if cp.returncode in (0, 1, 2) else "FAIL", f"rc={cp.returncode} target={cli_target.name}")
    else:
        record(results, "LZK-250", "PARTIAL", "no standalone CLI script found")

    out_path = ROOT / "build" / "lzk_201_250_report.json"
    summary = {k: sum(1 for r in results if r["status"] == k) for k in ("PASS", "PARTIAL", "FAIL")}
    out_path.write_text(json.dumps({"total": len(results), "summary": summary, "results": results}, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    print("LZK_SUMMARY:", summary)
    for r in results:
        if r["status"] != "PASS":
            print(f"  [{r['status']}] {r['id']}: {r['detail']}")


if __name__ == "__main__":
    main()
