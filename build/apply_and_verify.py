import hashlib, json, py_compile, re, sys
from pathlib import Path

ROOT = Path.cwd()
sys.path.insert(0, str(ROOT))

p = ROOT / "core" / "pipeline_1806.py"
src = p.read_text(encoding="utf-8", errors="replace")

new_fn = '''def _sanitize_meta_diag(meta):
    import hashlib
    def _clean(obj):
        if isinstance(obj, str):
            return _barrier_sanitize_text(obj) if "__L_" in obj else obj
        if isinstance(obj, list):
            return [_clean(x) for x in obj]
        if isinstance(obj, tuple):
            return tuple(_clean(x) for x in obj)
        if isinstance(obj, dict):
            out = {}
            for k, v in obj.items():
                raw_k = str(k)
                if "__L_" in raw_k:
                    clean_k = _barrier_sanitize_text(raw_k)
                    if "__L_" in clean_k:
                        clean_k = re.sub(r"__L_[0-9A-Za-z_]+", "1$", clean_k)
                    nk = clean_k
                    if nk in out:
                        h = hashlib.blake2b(raw_k.encode("utf-8", errors="replace"), digest_size=3).hexdigest()
                        nk = f"{clean_k}#{h}"
                else:
                    nk = k
                nv = _clean(v)
                out[nk] = nv
            return out
        return obj
    return _clean(meta) if isinstance(meta, dict) else meta'''

pattern = re.compile(r"^def _sanitize_meta_diag\(meta\):.*?(?=^def |\Z)", re.M | re.S)
if not pattern.search(src):
    raise SystemExit("ERROR: _sanitize_meta_diag not found")

src = pattern.sub(new_fn + "\n\n", src, count=1)
p.write_text(src, encoding="utf-8")
py_compile.compile(str(p), doraise=True)
print("DEDUP_SANITIZER_OK")

import core.pipeline_1806 as pipe

cases = json.loads((ROOT / "corpus" / "cases.json").read_text(encoding="utf-8"))
diag = meta = sym_keys = 0
bad_cases = []
for c in cases:
    ok, msg, m = pipe.assemble_v2(c["source"])
    if not ok and "__L_" in (msg or ""):
        diag += 1
    if isinstance(m, dict):
        if "__L_" in json.dumps(m, default=str):
            meta += 1
        syms = m.get("symbols")
        bad = [k for k in (syms or {}) if "__L_" in str(k)] if isinstance(syms, dict) else []
        if bad:
            sym_keys += 1
            if len(bad_cases) < 5:
                bad_cases.append((c.get("id"), bad[:5]))

print(f"DIAG_LEAKS={diag} META_LEAKS={meta} SYM_KEY_LEAKS={sym_keys} BAD_CASES={bad_cases}")

PROGRAMS = [
    ("NEW-001-MEMCPY", "ORG 1000\nSRC = 2000\nDST = 3000\nSTART: MOV #SRC, R1\nMOV #DST, R2\nMOV #4, R3\n1$: MOV (R1)+, (R2)+\nDEC R3\nBNE 1$\nHALT\n.END START\n"),
    ("NEW-002-MACRO-REPT", "ORG 1000\n.MACRO CLR_R REG\nCLR REG\n.ENDM\nSTART: CLR_R R0\n.REPT 3\nINC R0\n.ENDR\nHALT\n.END START\n"),
    ("NEW-003-RADIX-TABLES", "ORG 1000\n.RADIX 10\nCNT = 12\n.RADIX 8\nSTART: MOV #CNT, R0\nMOV #MSG, R1\nHALT\nMSG: .ASCIZ \"OK\"\n.EVEN\n.END START\n"),
    ("NEW-004-FAR-BR-NEG", "ORG 1000\nSTART: BR FAR\n.BLKW 200\nFAR: HALT\n.END START\n"),
    ("NEW-005-SUB-LOCAL", "ORG 1000\nSTART: MOV #4, R0\nJSR PC, LOOP_DEC\nHALT\nLOOP_DEC:\n1$: DEC R0\nBNE 1$\nRTS PC\n.END START\n"),
    ("NEW-006-DUAL-LOCAL-BLOCKS", "ORG 1000\nSTART: TST R0\nBEQ 1$\nINC R0\n1$: MOV R0, R1\nDEC R1\nBGT 1$\nHALT\n.END START\n"),
    ("NEW-007-MACRO-LOCAL-COLLISION", "ORG 1000\n.MACRO STEP_DEC REG\n1$: DEC REG\nBNE 1$\n.ENDM\nSTART: MOV #2, R0\nSTEP_DEC R0\nMOV #2, R1\nSTEP_DEC R1\nHALT\n.END START\n"),
]
for pid, prog in PROGRAMS:
    ok, msg, m = pipe.assemble_v2(prog)
    syms = (m or {}).get("symbols") if isinstance(m, dict) else {}
    bad = [k for k in (syms or {}) if "__L_" in str(k)] if isinstance(syms, dict) else []
    words = len((m or {}).get("words", [])) if isinstance(m, dict) else 0
    first_line = (msg or "").splitlines()[0] if msg else ""
    print(f"[{pid}] ok={ok} words={words} bad_syms={bad} info={first_line}")
