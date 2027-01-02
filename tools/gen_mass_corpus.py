from pathlib import Path
import csv, hashlib, json, random, time
from collections import Counter

OUT_DIR = Path("build/mass_corpus_v2")
VALID_DIR = OUT_DIR / "valid"
NEG_DIR = OUT_DIR / "negative"
VALID_DIR.mkdir(parents=True, exist_ok=True)
NEG_DIR.mkdir(parents=True, exist_ok=True)

ADDR_MODES = [
    "R0", "R1", "R2", "R3", "R4", "R5",
    "(R1)", "(R1)+", "@(R1)+", "-(R2)", "@-(R2)",
    "4(R1)", "@4(R1)", "#100.", "#12", "@#BUF_DST", "BUF_DST+2",
]
EIS_OPS = ["MUL R2, R0", "DIV R2, R0", "ASH #2, R0", "ASHC #-1, R2", "XOR R1, (R2)"]
SP_INIT_OP = "MOV #4000, SP"
CORE_OPS = ["MOV #BUF_SRC, R1", "MOV #BUF_DST, R2", "INC R1", "TST R0", "NOP"]
SAFE_SRC_MODES = ["R0", "R1", "R2", "R3", "R4", "R5", "(R1)", "(R1)+", "#100.", "#12", "@#BUF_DST", "BUF_DST+2"]
SAFE_DST_MODES = ["R0", "R3", "R4", "(R2)+"]

def gen_valid(idx: int, rng: random.Random) -> tuple[str, str]:
    bucket = idx % 4
    target_lines = {0: rng.randint(2, 8), 1: rng.randint(12, 40), 2: rng.randint(60, 180), 3: rng.randint(200, 420)}[bucket]
    kind = rng.choice(["core", "eis", "macro", "bytes_even", "radix_ok", "mmio_irq"])

    lines = [
        "        .RADIX  8",
        "        .ASECT",
        "        .ORG    1000",
        "BUF_SRC: .WORD  1, 2, 3, 4, 5, 6, 7, 10",
        "BUF_DST: .BLKW  16",
        "BUF_BYTES: .BYTE 1, 2, 1, 2, 1, 2, 1, 2",
        "        .EVEN",
    ]
    if kind == "macro":
        lines += [
            ".MACRO  XOR_STEP A, B",
            "        XOR     A, B",
            ".ENDM",
            "START:  MOV     #5, R0",
            "        MOV     #BUF_SRC, R1",
            "        MOV     #BUF_DST, R2",
            "LOOP$:  XOR_STEP R1, (R2)+",
            "        SOB     R0, LOOP$",
        ]
    elif kind == "bytes_even":
        lines.append("START:  MOV     #BUF_SRC, R1")
        for _ in range(min(target_lines // 2, 16)):
            lines.append("        NOP")
        lines.append("        NOP")
    elif kind == "radix_ok":
        ok_lits = ["#100.", "#12", "^D100", "^O177", "^B1010", "@#177560", "BUF_DST+2"]
        lines.append("START:  MOV     #4000, SP")
        for _ in range(min(target_lines, 32)):
            lines.append(f"        MOV     {rng.choice(ok_lits)}, R0")
    elif kind == "mmio_irq":
        lines += [
            "START:  MOV     #4000, SP",
            "        MOV     #100, @#177560",
            "        MOV     #100, @#177564",
            "        EMT     12",
            "        WAIT",
        ]
    else:
        lines += [
            "START:  MOV     #4000, SP",
            "        MOV     #BUF_SRC, R1",
            "        MOV     #BUF_DST, R2",
        ]
        safe_eis = [op for op in EIS_OPS if "(R2)" not in op]
        pool = (safe_eis + CORE_OPS) if kind == "eis" else CORE_OPS
        for _ in range(target_lines):
            if rng.random() < 0.25:
                src = rng.choice(SAFE_SRC_MODES)
                dst = rng.choice(SAFE_DST_MODES)
                lines.append(f"        MOV     {src}, {dst}")
            else:
                lines.append(f"        {rng.choice(pool)}")

    pad = max(0, target_lines - len(lines))
    for k in range(pad):
        lines.append("        NOP" if k % 7 else "        TST     R4")

    lines += [
        "        HALT",
        "        .END    START",
    ]
    return kind, "\n".join(lines) + "\n"

def gen_negative(idx: int, rng: random.Random) -> tuple[str, str]:
    bad_snippets = [
        "        MOV     0O88, R0",
        "        MOV     ^O9, R0",
        "        .BYTE   'A",
        "        .UNKNOWN_DIR 1",
    ]
    lines = [
        "        .RADIX  8",
        "        .ASECT",
        "        .ORG    1000",
        "START:  NOP",
    ]
    for _ in range(rng.randint(1, 5)):
        lines.append(rng.choice(bad_snippets))
    lines += ["        HALT", "        .END    START"]
    return "neg", "\n".join(lines) + "\n"

def main(valid_count: int = 20000, neg_count: int = 2000, seed: int = 20261230):
    t0 = time.perf_counter()
    rng = random.Random(seed)
    kinds = Counter()
    for i in range(valid_count):
        kind, txt = gen_valid(i, rng)
        (VALID_DIR / f"v_{i:05d}_{kind}.mac").write_text(txt, encoding="utf-8", newline="\n")
        kinds[kind] += 1
    for i in range(neg_count):
        kind, txt = gen_negative(i, rng)
        (NEG_DIR / f"n_{i:05d}_{kind}.mac").write_text(txt, encoding="utf-8", newline="\n")
    (OUT_DIR / "manifest.json").write_text(json.dumps({
        "valid": valid_count, "negative": neg_count, "seed": seed, "kinds": dict(kinds)
    }, indent=2), encoding="utf-8")
    print(f"Generated {valid_count} valid + {neg_count} neg in {time.perf_counter() - t0:.2f}s")

if __name__ == "__main__":
    main()
