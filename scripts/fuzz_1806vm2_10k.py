from __future__ import annotations

import argparse
import json
import os
import random
import re
from collections import defaultdict
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

import asm1806_core

ROOT = Path(__file__).resolve().parents[1]
CMD_DOC = ROOT / "docs" / "Команды 1806ВМ2.md"
TODO_DOC = ROOT / "docs" / "должно_быть_сделано.md"
SEEDS_JSON = ROOT / "reports" / "qwen_seeds.json"
OUT_JSON = ROOT / "reports" / "fuzz_1806vm2_failures.json"
OUT_MD = ROOT / "reports" / "fuzz_1806vm2_failures.md"

FALLBACK_MNEMONICS = [
    "MOV", "MOVB", "ADD", "SUB", "CMP", "CMPB", "BIT", "BITB",
    "BIC", "BICB", "BIS", "BISB", "CLR", "CLRB", "INC", "INCB",
    "DEC", "DECB", "TST", "TSTB", "COM", "COMB", "NEG", "NEGB",
    "SWAB", "SXT", "MUL", "DIV", "ASH", "ASHC", "ASL", "ASLB",
    "ASR", "ASRB", "ROL", "ROLB", "ROR", "RORB", "XOR",
    "BR", "BNE", "BEQ", "BPL", "BMI", "BVC", "BVS", "BHIS", "BLO",
    "BGE", "BLT", "BGT", "BLE", "BHI", "BLOS", "JMP", "JSR", "RTS",
    "EMT", "TRAP", "IOT", "BPT", "RTI", "RTT", "MFPS", "MTPS",
    "NOP", "WAIT", "RESET", "CLC", "SEC", "CCC", "SCC",
]

OPERANDS = [
    "R0", "R1", "R2", "R3", "R4", "R5", "SP",
    "(R0)", "(R1)", "(R2)+", "-(R3)", "@(R4)+", "@-(R5)",
    "#0", "#7", "#77", "#127", "#340", "#1000",
    "100(R1)", "@100(R2)", "SYM", "@#177566",
]


def extract_mnemonics(doc_path: Path) -> list[str]:
    if not doc_path.exists():
        return FALLBACK_MNEMONICS
    text = doc_path.read_text(encoding="utf-8", errors="replace")
    found = set(re.findall(r"\b[A-Z]{2,6}B?\b", text))
    allowed = found & set(FALLBACK_MNEMONICS)
    return sorted(allowed) if allowed else FALLBACK_MNEMONICS


def load_seeds() -> list[str]:
    if not SEEDS_JSON.exists():
        return []
    try:
        data = json.loads(SEEDS_JSON.read_text(encoding="utf-8"))
        if isinstance(data, list):
            return [s for s in data if isinstance(s, str) and s.strip()]
    except Exception:  # noqa: BLE001
        return []
    return []


def build_program(rng: random.Random, mnemonics: list[str], seeds: list[str], idx: int) -> str:
    if seeds and idx % 20 == 0:
        base = rng.choice(seeds).strip()
        if ".END" not in base:
            base = base + "\n.END"
        return base + "\n"

    lines = [".ORG 1000"]
    if idx % 17 == 0:
        lines.append(".WORD ^R8 12")
    lines.append("SYM: .WORD 0")

    body_len = rng.randint(2, 8)
    for _ in range(body_len):
        m = rng.choice(mnemonics)
        a = rng.choice(OPERANDS)
        b = rng.choice(OPERANDS)
        if m in {"NOP", "WAIT", "RESET", "CLC", "SEC", "CCC", "SCC", "RTI", "RTT", "RTS"}:
            lines.append(m)
        elif m in {"EMT", "TRAP"}:
            lines.append(f"{m} {rng.randint(0, 7)}")
        elif m in {"BR", "BNE", "BEQ", "BPL", "BMI", "BVC", "BVS", "BHIS", "BLO", "BGE", "BLT", "BGT", "BLE", "BHI", "BLOS"}:
            lines.append(f"{m} DONE")
        elif m in {"JMP", "CLR", "CLRB", "INC", "INCB", "DEC", "DECB", "TST", "TSTB", "COM", "COMB", "NEG", "NEGB", "SWAB", "SXT", "ASL", "ASLB", "ASR", "ASRB", "ROL", "ROLB", "ROR", "RORB", "MFPS", "MTPS"}:
            lines.append(f"{m} {a}")
        elif m in {"MUL", "DIV", "ASH", "ASHC"}:
            reg = rng.choice(["R0", "R2", "R4"])
            lines.append(f"{m} {a}, {reg}")
        elif m == "XOR":
            reg = rng.choice(["R0", "R1", "R2", "R3", "R4", "R5"])
            lines.append(f"XOR {reg}, {b}")
        else:
            lines.append(f"{m} {a}, {b}")

    lines.extend(["DONE: HALT", ".END"])

    return "\n".join(lines) + "\n"



def _format_diag(err: object) -> str:
    if isinstance(err, str):
        return err
    parts: list[str] = []
    for attr in ("code", "flag", "line", "message", "msg"):
        val = getattr(err, attr, None)
        if val is not None and val != "":
            parts.append(f"{attr}={val}")
    return " ".join(parts) if parts else str(err)


def _worker_chunk(args: tuple[int, int, int, list[str], list[str]]) -> tuple[int, int, dict[str, dict]]:
    start, end, seed, mnemonics, seeds = args
    rng = random.Random(seed ^ (start * 2654435761))
    local_clusters: dict[str, dict] = {}
    ok_c = 0
    fail_c = 0
    warn_c = 0
    exp_reject_c = 0

    for i in range(start, end):
        src = build_program(rng, mnemonics, seeds, i)
        try:
            res = asm1806_core.assemble_program(src, filename=f"fuzz_{i:06d}.mac")
            errs = [_format_diag(e) for e in res.errors]
        except Exception as exc:  # noqa: BLE001
            errs = [f"{type(exc).__name__}: {exc}"]

        if not errs:
            ok_c += 1
            continue

        diag_objs = getattr(res, "errors", None) if "res" in locals() else None
        flags = [getattr(e, "flag", "") for e in diag_objs] if diag_objs else []
        has_xor_imm_src = any(
            re.match(r"^\s*XOR\b[^;]*,\s*#", line, flags=re.IGNORECASE)
            for line in src.splitlines()
        )
        is_expected_reject = (
            has_xor_imm_src
            and bool(flags)
            and all(f in ("E", "W") for f in flags)
            and "E" in flags
        )
        is_warning_only = bool(flags) and all(f == "W" for f in flags)

        if is_expected_reject:
            exp_reject_c += 1
            continue
        if is_warning_only:
            warn_c += 1
            continue

        fail_c += 1
        sig = " | ".join(sorted({re.sub(r"\b\d+\b", "<N>", str(e)) for e in errs}))[:240]
        entry = local_clusters.get(sig)
        if entry is None:
            local_clusters[sig] = {"count": 1, "sample_src": src, "errors": errs[:5]}
        else:
            entry["count"] += 1

    return ok_c, fail_c, warn_c, exp_reject_c, local_clusters


def main(count: int = 10000, seed: int = 20261230, workers: int | None = None) -> None:
    mnemonics = extract_mnemonics(CMD_DOC)
    seeds = load_seeds()
    todo_exists = TODO_DOC.exists()

    clusters: dict[str, dict] = defaultdict(lambda: {"count": 0, "sample_src": "", "errors": []})
    ok_count = 0
    fail_count = 0
    warn_count = 0
    expected_rejects = 0

    n_workers = workers or min(os.cpu_count() or 1, 16)
    chunk_size = max(500, (count + n_workers * 4 - 1) // (n_workers * 4))
    chunks = [(s, min(s + chunk_size, count), seed, mnemonics, seeds) for s in range(0, count, chunk_size)]

    with ProcessPoolExecutor(max_workers=n_workers) as pool:
        for ok_c, fail_c, warn_c, exp_reject_c, local_clusters in pool.map(_worker_chunk, chunks):
            ok_count += ok_c
            fail_count += fail_c
            warn_count += warn_c
            expected_rejects += exp_reject_c
            for sig, item in local_clusters.items():
                entry = clusters[sig]
                entry["count"] += item["count"]
                if not entry["sample_src"]:
                    entry["sample_src"] = item["sample_src"]
                    entry["errors"] = item["errors"]

    ranked = sorted(
        [{"signature": k, **v} for k, v in clusters.items()],
        key=lambda x: x["count"],
        reverse=True,
    )

    payload = {
        "total": count,
        "ok": ok_count,
        "failed": fail_count,
        "warnings": warn_count,
        "expected_rejects": expected_rejects,
        "todo_doc_present": todo_exists,
        "seeds_loaded": len(seeds),
        "mnemonics_pool_size": len(mnemonics),
        "top_clusters": ranked[:50],
    }
    OUT_JSON.write_text(json.dumps(payload, ensure_ascii=False, indent=2, default=str), encoding="utf-8")

    md_lines = [
        f"# 1806VM2 Macro-11 Fuzz Report ({count} programs)",
        "",
        f"- Total: **{count}** | OK: **{ok_count}** | Failed: **{fail_count}**",
        f"- `docs/должно_быть_сделано.md` present: `{todo_exists}` | Seeds loaded: `{len(seeds)}`",
        "",
        "## Top Failure Clusters",
        "",
    ]
    for item in ranked[:30]:
        md_lines.append(f"### [{item['count']}] {item['signature']}")
        md_lines.append("```asm")
        md_lines.append(item["sample_src"].strip())
        md_lines.append("```")
        md_lines.append("")

    OUT_MD.write_text("\n".join(md_lines), encoding="utf-8")
    print(f"Done: ok={ok_count}, failed={fail_count}, warnings={warn_count}, expected_rejects={expected_rejects}, clusters={len(ranked)}")
    print(f"Report: {OUT_MD}")


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--count", type=int, default=10000)
    parser.add_argument("--workers", type=int, default=None)
    parser.add_argument("--seed", type=int, default=20261230)
    args = parser.parse_args()
    main(count=args.count, seed=args.seed, workers=args.workers)
