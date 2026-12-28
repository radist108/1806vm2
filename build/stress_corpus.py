from pathlib import Path
import argparse, json, random, sys, time

ROOT = Path.cwd()
sys.path.insert(0, str(ROOT))
import core.pipeline_1806 as pipe

CASES_PATH = ROOT / "corpus/cases.json"
FAIL_PATH = ROOT / "build/stress_failures.json"

def base_wave_cases():
    cases = []

    # 1. Valid MACRO-11 / 1806VM2 constructs
    valid_snippets = [
        ("MOV_REG", "START:  MOV R0, R1\n        HALT\n        .END START\n", 2),
        ("MOV_IMM", "START:  MOV #100, R0\n        HALT\n        .END START\n", 3),
        ("MOV_IND", "START:  MOV @#1000, (R1)+\n        HALT\n        .END START\n", 3),
        ("DEC_INC", "START:  INC R0\n        DEC -(SP)\n        HALT\n        .END START\n", 3),
        ("BRANCH_FWD", "START:  BR DONE\n        NOP\nDONE:   HALT\n        .END START\n", 3),
        ("BRANCH_BACK", "START:  CLR R0\n1$:     INC R0\n        CMP R0, #10\n        BLT 1$\n        HALT\n        .END START\n", 6),
        ("LOCAL_CHAIN", "START:  1$: 2$: NOP\n        BR 1$\n        BR 2$\n        .END START\n", 4),
        ("LOCAL_RESET", "START:  1$: NOP\nMID:    1$: NOP\n        BR 1$\n        .END START\n", 4),
        ("OCTAL_DOT", "        . = 2000\nSTART:  MOV #177777, R0\n        .END START\n", 3),
        ("BYTE_EVEN", "START:  .BYTE 1, 2, 3, 4\n        HALT\n        .END START\n", 3),
        ("BYTE_ODD", "START:  .BYTE 1, 2, 3\n        .EVEN\n        HALT\n        .END START\n", 3),
        ("WORD_LIST", "START:  .WORD 10, 20, 30\n        .END START\n", 3),
        ("ASCII_STR", "START:  .ASCII /HELLO/\n        .EVEN\n        HALT\n        .END START\n", 4),
        ("ASCIIZ_STR", "START:  .ASCIZ \"OK\"\n        .EVEN\n        HALT\n        .END START\n", 3),
        ("EQU_EXPR", "VAL = 5 + 3\nSTART:  MOV #VAL, R0\n        HALT\n        .END START\n", 3),
        ("JSR_RTS", "START:  JSR PC, SUB\n        HALT\nSUB:    RTS PC\n        .END START\n", 3),
        ("EIS_DIV", "START:  CLR R0\n        MOV #100, R1\n        DIV #4, R0\n        HALT\n        .END START\n", 5),
        ("EIS_ASH", "START:  MOV #1, R0\n        ASH #3, R0\n        HALT\n        .END START\n", 4),
        ("EIS_ASHC", "START:  MOV #1, R0\n        CLR R1\n        ASHC #2, R0\n        HALT\n        .END START\n", 5),
        ("COMMENT_COLON", "START:  MOV R0, R1 ; comment: still comment\n        HALT\n        .END START\n", 2),
        ("PSECT_BASIC", "        .PSECT CODE, RW, I\nSTART:  NOP\n        .END START\n", 2),
        ("BLKW_ZERO", "        . = 1000\nSTART:  HALT\nBUF:    .BLKW 4\n        .END START\n", 1),
        ("NEG_IMM", "START:  MOV #-1, R0\n        HALT\n        .END START\n", 3),
        ("XOR_REG", "START:  XOR R1, R2\n        HALT\n        .END START\n", 2),
    ]
    for i, (tag, src, mw) in enumerate(valid_snippets, 1):
        cases.append({
            "id": f"STR-V-{i:03d}-{tag}",
            "profile": "1806vm2_ext",
            "source": src,
            "expect_ok": True,
            "min_words": mw,
            "note": f"Valid construct: {tag}"
        })

    # 2. Negative / diagnostic cases
    invalid_snippets = [
        ("NO_END", "START:  NOP\n        HALT\n"),
        ("UNDEF_SYM", "START:  JMP MISSING_SYM\n        .END START\n"),
        ("BAD_OCTAL_8", "START:  MOV #888, R0\n        .END START\n"),
        ("BAD_OCTAL_9", "START:  MOV #9, R0\n        .END START\n"),
        ("ODD_MUL_DST", "START:  MUL R0, R1\n        .END START\n"),
        ("ODD_DIV_DST", "START:  DIV #2, R1\n        .END START\n"),
        ("UNCLOSED_QUOTE", "START:  .ASCII \"ABC\n        .END START\n"),
        ("DUP_LABEL", "START:  NOP\nSTART:  HALT\n        .END START\n"),
        ("BAD_REG", "START:  MOV R9, R0\n        .END START\n"),
        ("BAD_MNEMONIC", "START:  FOOBAR R0, R1\n        .END START\n"),
    ]
    for i, (tag, src) in enumerate(invalid_snippets, 1):
        cases.append({
            "id": f"STR-N-{i:03d}-{tag}",
            "profile": "1806vm2_ext",
            "source": src,
            "expect_ok": False,
            "min_words": 0,
            "note": f"Negative diagnostic: {tag}"
        })
    return cases

def fuzz_wave_cases(start_idx: int, count: int, seed: int):
    rng = random.Random(seed)
    regs = ["R0", "R1", "R2", "R3", "R4", "R5", "SP", "PC"]
    ops_1 = ["INC", "DEC", "CLR", "TST", "COM", "NEG", "SWAB", "ASR", "ASL", "ROR", "ROL"]
    ops_2 = ["MOV", "CMP", "ADD", "SUB", "BIC", "BIS", "BIT", "XOR"]
    modes = [
        lambda r: r,
        lambda r: f"({r})",
        lambda r: f"({r})+",
        lambda r: f"-({r})",
        lambda r: f"#{rng.randint(0, 777)}",
        lambda r: f"@{rng.randint(1000, 7777)}",
    ]
    out = []
    for k in range(count):
        lines = ["START:"]
        n_ins = rng.randint(1, 14)
        for j in range(n_ins):
            lbl = "1$: " if (j % 4 == 0 and rng.random() < 0.5) else ""
            if rng.random() < 0.45:
                op = rng.choice(ops_1)
                dst = rng.choice(modes)(rng.choice(regs))
                lines.append(f"        {lbl}{op} {dst}")
            else:
                op = rng.choice(ops_2)
                src = rng.choice(modes)(rng.choice(regs))
                dst = rng.choice(modes)(rng.choice(regs))
                lines.append(f"        {lbl}{op} {src}, {dst}")
            if rng.random() < 0.2:
                lines.append("        BR 1$")
        lines.append("        HALT")
        lines.append("        .END START")
        out.append({
            "id": f"FUZ-{start_idx + k:04d}",
            "profile": "1806vm2_ext",
            "source": "\n".join(lines) + "\n",
            "expect_ok": None,  # fuzz: observe crashes/exceptions/anomalies
            "min_words": 0,
            "fuzz": True,
            "note": f"Seeded fuzz #{seed}:{start_idx + k}"
        })
    return out

def run_cases(cases):
    failures = []
    stats = {"PASS": 0, "FAIL": 0, "EXC": 0, "FUZZ_OK": 0, "FUZZ_ERR": 0}
    for c in cases:
        tid = c["id"]
        src = c["source"]
        exp_ok = c.get("expect_ok", True)
        min_words = int(c.get("min_words", 0))
        try:
            ok, msg, meta = pipe.assemble_v2(src)
        except Exception as e:
            stats["EXC"] += 1
            failures.append({"id": tid, "kind": "EXCEPTION", "error": repr(e), "source": src})
            continue
        words = meta.get("words", {}) if isinstance(meta, dict) else {}
        w_cnt = len(words) if isinstance(words, dict) else 0
        if exp_ok is None:
            if ok:
                stats["FUZZ_OK"] += 1
            else:
                stats["FUZZ_ERR"] += 1
            continue
        cond = (bool(ok) == bool(exp_ok)) and (w_cnt >= min_words)
        if cond:
            stats["PASS"] += 1
        else:
            stats["FAIL"] += 1
            failures.append({
                "id": tid,
                "kind": "CONTRACT_MISMATCH",
                "ok": ok,
                "expect_ok": exp_ok,
                "words": w_cnt,
                "min_words": min_words,
                "msg": (msg or "").splitlines()[:5],
                "source": src,
            })
    return stats, failures


def oracle_wave(cases, pipe):
    mismatches = []
    for c in cases:
        if c.get("fuzz"):
            continue
        s1 = c["source"]
        ok1, msg1, m1 = pipe.assemble_v2(s1)
        # 1. Determinism check
        ok2, msg2, m2 = pipe.assemble_v2(s1)
        w1 = (m1 or {}).get("words", {})
        w2 = (m2 or {}).get("words", {})
        if (ok1, w1) != (ok2, w2):
            mismatches.append({"id": c["id"], "kind": "NON_DETERMINISTIC"})
        # 2. Comment/whitespace invariance on valid cases
        if ok1 and ".END" in s1:
            s_mut = s1.replace("\n", " ; mid-comment\n")
            ok3, _, m3 = pipe.assemble_v2(s_mut)
            w3 = (m3 or {}).get("words", {})
            if not ok3 or w1 != w3:
                mismatches.append({"id": c["id"], "kind": "COMMENT_MUTATION_DIFF", "ok3": ok3})
    return mismatches

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--waves", type=int, default=5)
    ap.add_argument("--fuzz-per-wave", type=int, default=100)
    ap.add_argument("--stop-on-fail", action="store_true")
    ap.add_argument("--seed", type=int, default=1806)
    args = ap.parse_args()

    existing = json.loads(CASES_PATH.read_text(encoding="utf-8")) if CASES_PATH.exists() else []
    by_id = {c["id"]: c for c in existing}
    for c in base_wave_cases():
        by_id.setdefault(c["id"], c)

    all_failures = []
    fuzz_cursor = sum(1 for k in by_id if k.startswith("FUZ-")) + 1

    for w in range(1, args.waves + 1):
        new_fuzz = fuzz_wave_cases(fuzz_cursor, args.fuzz_per_wave, args.seed + w)
        fuzz_cursor += len(new_fuzz)
        for c in new_fuzz:
            by_id[c["id"]] = c

        batch = [c for c in by_id.values() if not c.get("fuzz")] + new_fuzz
        stats, failures = run_cases(batch)
        print(f"WAVE {w}/{args.waves} (total_pool={len(by_id)}): {stats} failures={len(failures)}")
        for f in failures[:5]:
            print(f"  -> [{f['kind']}] {f['id']} ok={f.get('ok')} exp={f.get('expect_ok')} err={f.get('error', f.get('msg', [''])[0])}")
        all_failures.extend(failures)
        if args.stop_on_fail and failures:
            break

    CASES_PATH.write_text(json.dumps(list(by_id.values()), ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    FAIL_PATH.write_text(json.dumps(all_failures, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    oracle_errs = oracle_wave(list(by_id.values()), pipe)
    print(f"ORACLE_MISMATCHES: {len(oracle_errs)}")
    for e in oracle_errs[:10]:
        print("  ORACLE ->", e)
    print(f"SAVED corpus={CASES_PATH} ({len(by_id)} cases), failures={FAIL_PATH} ({len(all_failures)} items)")

if __name__ == "__main__":
    main()
