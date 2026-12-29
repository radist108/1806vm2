import hashlib, json, pathlib, sys, time
sys.path.insert(0, r"C:\1806VM2")
from core.pipeline_1806 import assemble_v2

SECTIONS = [
    ("S0", 5), ("S1", 5), ("S2", 20), ("S3", 10), ("S4", 20), ("S5", 10),
    ("S6", 10), ("S7", 10), ("S8", 12), ("S9", 20), ("S10", 10), ("S11", 12), ("S12", 15),
]

NEG_SPECS = {
    19:  ("2.9_arity",      ". = 1000\nMOV R0\nHALT\n.END\n"),
    22:  ("2.12_no_endc",   ". = 1000\n.IF 1\nINC R0\nHALT\n.END\n"),
    23:  ("2.13_empty",     ""),
    42:  ("4.2_oct_digit",  ". = 1000\nMOV #08, R0\nHALT\n.END\n"),
    44:  ("4.4_parens",     ". = 1000\nADD ((R0), R1\nHALT\n.END\n"),
    50:  ("4.10_overflow",  ". = 1000\nMOV #999999, R0\nHALT\n.END\n"),
    55:  ("4.15_div_zero",  ". = 1000\nMOV #1/0, R0\nHALT\n.END\n"),
    84:  ("6.4_after_end",  ". = 1000\nHALT\n.END\nMOV #1, R0\n"),
    88:  ("6.8_macro_rec",  ". = 1000\n.MACRO A\nB\n.ENDM\n.MACRO B\nA\n.ENDM\nA\nHALT\n.END\n"),
    111: ("9.1_str_open",   ". = 1000\n.ASCIZ \"UNCLOSED\nHALT\n.END\n"),
    113: ("9.3_paren_open", ". = 1000\nMOV (R0, R1\nHALT\n.END\n"),
    114: ("9.4_mut_rec",    ". = 1000\n.MACRO X\nY\n.ENDM\n.MACRO Y\nX\n.ENDM\nX\nHALT\n.END\n"),
    115: ("9.5_sym_cycle",  ". = 1000\nA = B+1\nB = A+1\nMOV #A, R0\nHALT\n.END\n"),
    126: ("9.16_undef_br",  ". = 1000\nBR UNDEF_LBL\nHALT\n.END\n"),
    127: ("9.17_imm_dst",   ". = 1000\nMOV #1, #2\nHALT\n.END\n"),
    128: ("9.18_xor_imm",   ". = 1000\nXOR #1, R0\nHALT\n.END\n"),
    129: ("9.19_oct_89",    ". = 1000\nMOV #89, R0\nHALT\n.END\n"),
}

def distinct_positive(idx: int, sec: str, sub: int) -> str:
    if sec == "S0":
        return (
            f"; S0.{sub} deterministic seed/ref check\n. = 1000\n"
            f"SEED_{sub} = {10 + sub}\nMOV #SEED_{sub}, R0\nADD #{sub}, R0\nHALT\n.END\n"
        )
    if sec == "S1":
        variants = {
            1: ". = 1000\nMOV #5+5, R0\nMOV R0, R1\nHALT\n.END\n",
            2: ". = 1000\n; comment invariant\nMOV #1, R0\nMOV #2, R1\nHALT\n.END\n",
            3: ". = 1000\nBUF: .BLKW 4\nMOV #1, R0\nHALT\n.END\n",
            4: ". = 1000\nMOV #1, R0\n. = 1020\nMOV #2, R1\n. = 1004\nADD R1, R0\nHALT\n.END\n",
            5: ". = 1000\nSTR: .ASCIZ \"AB\"\n.EVEN\nHALT\n.END\n",
        }
        return variants[sub]
    if sec == "S2":
        modes = [
            "MOV R0, R1", "MOV (R1), R0", "MOV (R1)+, R2", "MOV -(R2), R3",
            "MOV 2(R1), R4", "MOV @#1000, R5", "MOVB R0, (R1)", "CLRB R2",
            "TST R3", "CMP R0, R1", "BIT R0, R2", "BIC R1, R3",
            "BIS R2, R4", "ADD R4, R5", "SUB R5, R0", "ASL R0",
            "ASR R1", "CLC", "SEC", "MOV #12, R0",
        ]
        return f"; S2.{sub} property\n. = 1000\n{modes[sub - 1]}\nHALT\n.END\n"
    if sec == "S5":
        return (
            f"; S5.{sub} model check\n. = {2000 + sub * 20}\n"
            f".MACRO STEP{sub} V\nADD #V, R0\n.ENDM\n"
            f"CLR R0\nSTEP{sub} {sub}\n.BYTE {sub}, {sub+1}\n.EVEN\nHALT\n.END\n"
        )
    if sec == "S6":
        return (
            f"; S6.{sub} state transition\n. = 1000\n"
            f".IF {sub % 2}\nMOV #{sub}, R2\n.ELSE\nCLR R2\n.ENDC\n"
            f"1$: INC R2\nBR 1$\nHALT\n.END\n"
        )
    if sec == "S8":
        n_ops = 8 + sub * 4
        body = "\n".join(f"INC R0 ; s8_{sub}_{k}" for k in range(1, n_ops + 1))
        return f"; S8.{sub} scale ({n_ops} ops)\n. = 1000\nCLR R0\n{body}\nHALT\n.END\n"
    if sec == "S9":
        snippets = {
            1:  ". = 1000\n; S9.1 ascii check\nMOV #1, R0\nHALT\n.END\n",
            2:  ". = 1000\nMSG: .ASCIZ \"A;B\"\nHALT\n.END\n",
            3:  ". = 1000\nMOV #1, R0\nHALT\n.END\n",
            4:  ". = 1000\nMOV #2, R0\nHALT\n.END\n",
            5:  ". = 1000\nSYM_A = 1\nSYM_B = 2\nADD #SYM_A, R0\nHALT\n.END\n",
            6:  ". = 1000\n. = 1010\nMOV #3, R0\nHALT\n.END\n",
            7:  ". = 1000\nL1: MOV #1, R0\nL2: MOV #2, R1\nHALT\n.END\n",
            8:  ". = 1000\nTXT: .ASCIZ \"HELLO;WORLD\"\nHALT\n.END\n",
            10: ". = 1000\n.MACRO M_ANG X\nINC X\n.ENDM\nM_ANG R0\nHALT\n.END\n",
            16: ". = 1000\nTRAP 1\nHALT\n.END\n",
            17: ". = 1000\nMOVB R0, R1\nHALT\n.END\n",
            18: ". = 1000\nMOV #1, R0\nXOR R0, R1\nHALT\n.END\n",
            19: ". = 1000\nMOV #77, R0\nHALT\n.END\n",
            20: ". = 1000\n.MACRO R_STEP\nNOP\n.ENDM\nR_STEP\nHALT\n.END\n",
        }
        return snippets.get(sub, f"; S9.{sub}\n. = 1000\nCLR R0\nHALT\n.END\n")
    if sec == "S10":
        ops = ["MOV #1, R0", "ADD #2, R0", "SUB #1, R0", "CMP R0, R1", "BIC #1, R0", "BIS #2, R0", "CLR R2", "COM R3", "INC R4", "DEC R5"]
        return f"; S10.{sub} compat\n. = 1000\n{ops[sub - 1]}\nHALT\n.END\n"
    if sec == "S11":
        return f"; S11.{sub} listing/sym\n. = 1000\nSYM_{sub} = {sub}\nTBL_{sub}: .WORD SYM_{sub}\nHALT\n.END\n"
    if sec == "S12":
        return f"; S12.{sub} coverage\n. = 1000\nCOV_{sub}: MOV #{sub % 7 + 1}, R0\nHALT\n.END\n"
    return f"; {sec}.{sub} diff/mut\n. = 1000\nD_{idx}: MOV #{sub}, R0\nADD #1, R0\nHALT\n.END\n"

root = pathlib.Path(r"C:\1806VM2\tests\stand_159\stand_159")
(root / "positive").mkdir(parents=True, exist_ok=True)
(root / "negative").mkdir(parents=True, exist_ok=True)

entries = []
idx = 0
pos_ok = pos_tot = neg_rej = neg_tot = 0
pos_fail, neg_fail = [], []

for sec, cnt in SECTIONS:
    for sub in range(1, cnt + 1):
        idx += 1
        if idx in NEG_SPECS:
            tag, body = NEG_SPECS[idx]
            kind = "negative"
            rel = f"negative/M{idx:03d}_{sec}_{sub}_{tag}.asm"
            neg_tot += 1
        else:
            kind = "positive"
            rel = f"positive/M{idx:03d}_{sec}_{sub}.asm"
            body = distinct_positive(idx, sec, sub)
            pos_tot += 1

        p = root / rel
        p.write_text(body, encoding="utf-8", newline="\n")
        t0 = time.perf_counter()
        ok, out, _ = assemble_v2(body)
        dt_ms = round((time.perf_counter() - t0) * 1000, 3)
        tb = "Traceback" in (out or "")
        first = (out or "").splitlines()[0] if out else ""
        sha = hashlib.sha256(body.encode("utf-8")).hexdigest()[:12]

        if kind == "positive":
            if ok and not tb:
                pos_ok += 1
            else:
                pos_fail.append((p.name, first))
        else:
            if (not ok) and (not tb):
                neg_rej += 1
            else:
                neg_fail.append((p.name, ok, tb, first))

        entries.append({
            "index": idx, "section": sec, "sub": sub, "kind": kind, "file": rel,
            "sha256_12": sha, "ok": ok, "traceback": tb, "elapsed_ms": dt_ms, "message": first,
        })

rep = {
    "suite": "MACRO11_1806VM2_stand_159_distinct",
    "total_programs": len(entries),
    "positive_passed": pos_ok, "positive_total": pos_tot,
    "negative_rejected": neg_rej, "negative_total": neg_tot,
    "results": entries,
}
pathlib.Path(r"C:\1806VM2\tests\stand_159\stand_159_report.json").write_text(
    json.dumps(rep, indent=2, ensure_ascii=False), encoding="utf-8"
)
print(f"STAND_POS: {pos_ok}/{pos_tot}", pos_fail)
print(f"STAND_NEG_REJECTED_NO_TB: {neg_rej}/{neg_tot}", neg_fail)
