from pathlib import Path
import json
import re
import sys

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from core.pipeline_1806 import assemble_v2

CASE_RE = re.compile(r"^(LZK-\d+)\.\s+(.+)$")

def parse_lzk_1000(md_path: Path) -> list[tuple[str, str, str]]:
    lines = md_path.read_text(encoding="utf-8", errors="replace").splitlines()
    cases: list[tuple[str, str, str]] = []
    cur_id: str | None = None
    cur_title = ""
    buf: list[str] = []

    def flush() -> None:
        nonlocal cur_id, cur_title, buf
        if cur_id is None:
            return
        while buf and not buf[-1].strip():
            buf.pop()
        if buf and re.match(r"^(Проверяет|БЛОК\s+[А-ЯA-Z]|[-=]{6,})\b", buf[-1].strip()):
            buf.pop()
        code = "\n".join(buf).strip()
        if code:
            cases.append((cur_id, cur_title, code + "\n"))
        cur_id = None
        cur_title = ""
        buf = []

    for raw in lines:
        s = raw.strip()
        m = CASE_RE.match(s)
        if m:
            flush()
            cur_id = m.group(1).upper()
            cur_title = m.group(2).strip()
            continue
        if cur_id is None:
            continue
        if s.startswith("Проверяет:") or re.match(r"^[-=]{6,}$", s):
            flush()
            continue
        if re.match(r"^БЛОК\s+[А-ЯA-Z]\b", s):
            flush()
            continue
        if not buf and not s:
            continue
        buf.append(raw.rstrip())

    flush()
    return cases

def main() -> int:
    cases_500_dir = ROOT / "out" / "_lzk_cases"
    md_1000 = ROOT / "test_1000.md"
    merged_dir = ROOT / "out" / "_lzk_cases_1500"
    merged_dir.mkdir(parents=True, exist_ok=True)

    items: list[tuple[str, str, str, str]] = []
    seen_ids: set[str] = set()

    for f in sorted(cases_500_dir.glob("*.asm")):
        tid = f.stem
        seen_ids.add(tid)
        items.append((tid, "base500", "", f.read_text(encoding="utf-8", errors="replace")))

    parsed_1k = parse_lzk_1000(md_1000) if md_1000.exists() else []
    for tid, title, src in parsed_1k:
        if tid in seen_ids:
            tid = f"{tid}_1K"
        seen_ids.add(tid)
        items.append((tid, "test_1000", title, src))

    results = {}
    fail_samples: list[tuple[str, str]] = []
    ok_base = ok_1k = fail_base = fail_1k = 0

    for tid, source_tag, title, src in items:
        (merged_dir / f"{tid}.asm").write_text(src, encoding="utf-8")
        try:
            ok, out_txt, _ = assemble_v2(src)
        except Exception as e:
            ok, out_txt = False, f"{type(e).__name__}: {e}"
        lines_out = [l.strip() for l in (out_txt or "").splitlines() if l.strip()]
        tail = lines_out[-1:]
        results[tid] = {
            "source": source_tag,
            "title": title,
            "ok": bool(ok),
            "tail": tail,
        }
        if source_tag == "base500":
            ok_base += int(bool(ok))
            fail_base += int(not ok)
        else:
            ok_1k += int(bool(ok))
            fail_1k += int(not ok)
            if not ok and len(fail_samples) < 20:
                fail_samples.append((tid, tail[0] if tail else ""))

    out_json = ROOT / "out" / "lzk_per_case_v6_1500.json"
    payload = {
        "total": len(items),
        "base500": {"total": ok_base + fail_base, "ok": ok_base, "fail": fail_base},
        "test_1000": {"total": ok_1k + fail_1k, "ok": ok_1k, "fail": fail_1k},
        "cases": results,
    }
    out_json.write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")

    print(
        f"TOTAL={len(items)} | base500={ok_base}/{ok_base+fail_base} "
        f"| test_1000={ok_1k}/{ok_1k+fail_1k} -> {out_json}"
    )
    if fail_samples:
        print("SAMPLE_1000_FAILS:")
        for tid, err in fail_samples:
            print(f"  {tid:10s}: {err}")
    return 0

if __name__ == "__main__":
    raise SystemExit(main())
