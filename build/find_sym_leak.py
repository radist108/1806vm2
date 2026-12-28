import json, sys
from pathlib import Path

sys.path.insert(0, str(Path.cwd()))
import core.pipeline_1806 as pipe

cases = json.loads(Path("corpus/cases.json").read_text(encoding="utf-8"))
hits = 0
for c in cases:
    ok, msg, m = pipe.assemble_v2(c["source"])
    if not isinstance(m, dict):
        continue
    syms = m.get("symbols")
    bad = [k for k in (syms or {}) if "__L_" in str(k)] if isinstance(syms, dict) else []
    if bad:
        hits += 1
        print("CASE:", c.get("id"), "BAD_SYMS:", bad[:5])
        if hits >= 5:
            break
print("HITS_SHOWN:", hits)
