import json, sys
from pathlib import Path

sys.path.insert(0, str(Path.cwd()))
import core.pipeline_1806 as pipe

cases = json.loads(Path("corpus/cases.json").read_text(encoding="utf-8"))
diag = meta = sym_keys = 0
for c in cases:
    ok, msg, m = pipe.assemble_v2(c["source"])
    if not ok and "__L_" in (msg or ""):
        diag += 1
    if isinstance(m, dict):
        if "__L_" in json.dumps(m, default=str):
            meta += 1
        syms = m.get("symbols")
        if isinstance(syms, dict) and any("__L_" in str(k) for k in syms):
            sym_keys += 1

print(f"DIAG_LEAKS={diag} META_LEAKS={meta} SYM_KEY_LEAKS={sym_keys}")
