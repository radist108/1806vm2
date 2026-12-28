from pathlib import Path
import json, re, subprocess, sys, time

ROOT = Path.cwd()
RUNNERS = [
    ("m11_canon", "build/run_m11_canon_tests.py"),
    ("lzk_201_250", "build/run_lzk_201_250.py"),
    ("lzk_251_300", "build/run_lzk_251_300.py"),
    ("corpus", "build/run_corpus.py"),
]

report_path = ROOT / "build/corpus_report.json"
prev = json.loads(report_path.read_text(encoding="utf-8")) if report_path.exists() else None
prev_map = {s["name"]: s for s in (prev.get("suites", []) if prev else [])}

report = {"ts": time.strftime("%Y-%m-%d %H:%M:%S"), "suites": []}
exit_code = 0

def parse_summary(text: str):
    m = re.search(r"(?:M11_CANON_SUMMARY|LZK_SUMMARY|LZK_251_300_SUMMARY|CORPUS_SUMMARY):\s*(\{.*?\})", text)
    if not m:
        return None
    try:
        return json.loads(m.group(1).replace("'", '"'))
    except Exception:
        return None

for name, rel in RUNNERS:
    script = ROOT / rel
    if not script.exists():
        report["suites"].append({"name": name, "missing": rel})
        continue
    t0 = time.perf_counter()
    cp = subprocess.run([sys.executable, "-B", "-u", str(script)], cwd=ROOT, capture_output=True, text=True)
    dt = round(time.perf_counter() - t0, 3)
    out = (cp.stdout or "") + (cp.stderr or "")
    summary = parse_summary(out)
    print(f"=== {name} (rc={cp.returncode}, {dt}s) ===")
    print(out.strip())

    old_s = prev_map.get(name)
    if old_s and old_s.get("summary") and summary:
        if old_s["summary"] != summary:
            print(f"[DIFF] {name}: {old_s['summary']} -> {summary}")

    report["suites"].append({
        "name": name,
        "rc": cp.returncode,
        "sec": dt,
        "summary": summary,
        "tail": out.splitlines()[-25:],
    })
    if cp.returncode != 0:
        exit_code = 1

report_path.write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")
print(f"\nSAVED: {report_path}")
sys.exit(exit_code)
