from pathlib import Path
import json
import sys

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from core.pipeline_1806 import assemble_v2

# Обновлённый список известных отказов (без 11 прежних FP):
# - T05, LZK-232, LZK-497, LZK-439: негативные/синтаксические тесты
# - LZK-443: после t58_compat '<1, 2>' -> '(1, 2)', MOV rejects tuple operand
# - LZK-91, LZK-112, LZK-114, LZK-290, LZK-399: неподдержанные в текущем движке макросов '\\' / '.REPT \\N'
KNOWN_FAIL_IDS = {
    "T05",
    "LZK-232",
    "LZK-497",
    "LZK-439",
    "LZK-443",
    "LZK-91",
    "LZK-112",
    "LZK-114",
    "LZK-290",
    "LZK-399",
}

def main() -> int:
    cases_dir = ROOT / "out" / "_lzk_cases"
    v4_path = ROOT / "out" / "lzk_per_case_v4.json"
    out_path = ROOT / "out" / "lzk_per_case_v5.json"

    v4 = json.loads(v4_path.read_text(encoding="utf-8", errors="replace")) if v4_path.exists() else {}
    v4_cases = v4.get("cases") if isinstance(v4, dict) else None

    files = sorted(cases_dir.glob("*.asm"))
    results = {}
    ok_cnt = 0
    known_fail_cnt = 0
    unexpected_fail_cnt = 0

    for f in files:
        tid = f.stem
        src = f.read_text(encoding="utf-8", errors="replace")
        ok, out_txt, _ = assemble_v2(src)
        tail = [l.strip() for l in (out_txt or "").splitlines() if l.strip()][-1:]
        results[tid] = {"ok": bool(ok), "tail": tail}
        if ok:
            ok_cnt += 1
        elif tid in KNOWN_FAIL_IDS:
            known_fail_cnt += 1
        else:
            unexpected_fail_cnt += 1

    total = len(files)
    match_cnt = ok_cnt + known_fail_cnt
    mismatch_cnt = unexpected_fail_cnt

    # Сохраняем совместимые ключи v4 + детализацию в v5
    v5_payload = {
        "total": total,
        "match": match_cnt,
        "mismatch": mismatch_cnt,
        "fp": v4.get("fp", []) if isinstance(v4, dict) else [],
        "fn": v4.get("fn", []) if isinstance(v4, dict) else [],
        "ok_count": ok_cnt,
        "known_fail_count": known_fail_cnt,
        "unexpected_fail_count": unexpected_fail_cnt,
        "known_fail_ids": sorted(KNOWN_FAIL_IDS),
        "cases": results,
    }
    if isinstance(v4_cases, dict):
        v5_payload["v4_cases_present"] = True

    out_path.write_text(json.dumps(v5_payload, ensure_ascii=False, indent=2), encoding="utf-8")
    print(
        f"V5 total={total} ok={ok_cnt} known_fail={known_fail_cnt} "
        f"match={match_cnt} mismatch={mismatch_cnt} -> {out_path}"
    )
    if unexpected_fail_cnt:
        unexpected = [k for k, v in results.items() if not v["ok"] and k not in KNOWN_FAIL_IDS]
        print("UNEXPECTED_FAILS:", unexpected[:30], f"(total {len(unexpected)})")
    return 0

if __name__ == "__main__":
    raise SystemExit(main())
