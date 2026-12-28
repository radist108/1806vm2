from pathlib import Path
import json, sys, time

ROOT = Path.cwd()
sys.path.insert(0, str(ROOT))
import core.pipeline_1806 as pipe

cases_path = ROOT / "corpus/cases.json"
cases = json.loads(cases_path.read_text(encoding="utf-8"))

passed = failed = 0
t0 = time.perf_counter()

for c in cases:
    tid = c["id"]
    src = c["source"]
    exp_ok = c.get("expect_ok", True)
    min_words = int(c.get("min_words", 0))
    exp_diag = c.get("expect_diag")

    ok, msg, meta = pipe.assemble_v2(src)
    words = meta.get("words", {}) if isinstance(meta, dict) else {}
    w_cnt = len(words) if isinstance(words, dict) else 0

    cond = True if exp_ok is None else ((bool(ok) == bool(exp_ok)) and (w_cnt >= min_words))
    if exp_diag:
        cond = cond and (exp_diag in (msg or ""))

    if cond:
        passed += 1
        print(f"[PASS] {tid} words={w_cnt}")
    else:
        failed += 1
        first_line = (msg or "").splitlines()[0] if msg else ""
        print(f"[FAIL] {tid} ok={ok} (exp={exp_ok}) words={w_cnt} msg={first_line}")

dt = round(time.perf_counter() - t0, 3)
print(f"CORPUS_SUMMARY: {{'PASS': {passed}, 'FAIL': {failed}}} ({dt}s)")
sys.exit(1 if failed else 0)
