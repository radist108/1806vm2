from collections import Counter, defaultdict
from concurrent.futures import ProcessPoolExecutor, as_completed
from pathlib import Path
import csv
import json
import os
import re
import sys
import time
import traceback

ROOT = Path(r"C:\1806VM2")
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from tools import asm1806

REPORT_DIR = ROOT / "reports" / "corpus_audit"
REPORT_DIR.mkdir(parents=True, exist_ok=True)

EXTS = {".mac", ".asm", ".s", ".pal"}

def normalize_sig(exc_type: str, msg: str) -> str:
    msg = re.sub(r"line \d+", "line <N>", msg)
    msg = re.sub(r"0[xXoObB]?[0-9A-Fa-f]+", "<NUM>", msg)
    msg = re.sub(r"'[^']*'", "'<STR>'", msg)
    return f"{exc_type}: {msg[:160]}"

def check_one(path_str: str) -> dict:
    p = Path(path_str)
    t0 = time.perf_counter()
    rel = str(p.relative_to(ROOT))
    try:
        src = p.read_text(encoding="utf-8", errors="replace")
        res = asm1806.assemble_program(src, base_dir=p.parent)
        errs = res.get("errors") or []
        code = res.get("code") or b""
        dt = (time.perf_counter() - t0) * 1000.0

        if errs:
            flags = ",".join(sorted({str(e.get("flag", "?")) for e in errs}))
            first_msg = str(errs[0].get("message", ""))
            return {
                "file": rel,
                "status": "ASM_ERR",
                "flags": flags,
                "sig": normalize_sig(f"FLAG_{flags}", first_msg),
                "code_len": len(code),
                "ms": round(dt, 1),
            }
        if not code or len(code) % 2 != 0:
            return {
                "file": rel,
                "status": "BAD_CODE",
                "flags": "",
                "sig": f"LEN_{len(code)}",
                "code_len": len(code),
                "ms": round(dt, 1),
            }
        return {
            "file": rel,
            "status": "OK",
            "flags": "",
            "sig": "",
            "code_len": len(code),
            "ms": round(dt, 1),
        }
    except Exception as exc:
        dt = (time.perf_counter() - t0) * 1000.0
        tb_last = traceback.format_exc().splitlines()[-1] if traceback.format_exc() else str(exc)
        return {
            "file": rel,
            "status": "EXC",
            "flags": "",
            "sig": normalize_sig(type(exc).__name__, str(exc) or tb_last),
            "code_len": 0,
            "ms": round(dt, 1),
        }

def main():
    files = sorted(
        str(p) for p in ROOT.rglob("*")
        if p.is_file() and p.suffix.lower() in EXTS
        and "reports" not in p.parts and ".git" not in p.parts
    )
    print(f"Found {len(files)} source files")

    workers = min(8, os.cpu_count() or 4)
    rows = []
    status_cnt = Counter()
    sig_examples = defaultdict(list)

    with ProcessPoolExecutor(max_workers=workers) as ex:
        futs = [ex.submit(check_one, f) for f in files]
        done = 0
        for fut in as_completed(futs):
            r = fut.result()
            rows.append(r)
            status_cnt[r["status"]] += 1
            if r["status"] != "OK":
                key = (r["status"], r["sig"])
                if len(sig_examples[key]) < 5:
                    sig_examples[key].append(r["file"])
            done += 1
            if done % 250 == 0 or done == len(files):
                print(f"Progress: {done}/{len(files)} | {dict(status_cnt)}")

    csv_path = REPORT_DIR / "results.csv"
    with csv_path.open("w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=["file", "status", "flags", "sig", "code_len", "ms"])
        w.writeheader()
        w.writerows(rows)

    top_sigs = Counter((r["status"], r["sig"]) for r in rows if r["status"] != "OK").most_common(30)
    summary = {
        "total": len(rows),
        "counts": dict(status_cnt),
        "top_failures": [
            {"status": st, "sig": sig, "count": cnt, "examples": sig_examples[(st, sig)]}
            for (st, sig), cnt in top_sigs
        ],
    }
    (REPORT_DIR / "summary.json").write_text(json.dumps(summary, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"Saved: {csv_path} and summary.json")
    for item in summary["top_failures"][:15]:
        print(f"[{item['count']:4d}] {item['status']} {item['sig']}  e.g. {item['examples'][:2]}")

if __name__ == "__main__":
    main()
