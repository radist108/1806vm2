import random
import re
from dataclasses import dataclass
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))
try:
    from tools import asm1806
except ImportError:
    _spec = importlib.util.spec_from_file_location('asm1806', ROOT / 'tools' / 'asm1806.py')
    if _spec and _spec.loader:
        asm1806 = importlib.util.module_from_spec(_spec)
        _spec.loader.exec_module(asm1806)
    else:
        asm1806 = None


@dataclass
class CheckReport:
    name: str
    seed: int
    ok_asm: bool
    errors: list[str]
    auth_issues: list[str]
    listing: str


def format_listing(title: str, source_lines: list[str], base_addr: int = 0o001000) -> str:
    out = [
        f"; LISTING  {title}",
        "LINE#  ADDR    CODE      SOURCE",
    ]
    pc = base_addr
    for idx, raw in enumerate(source_lines, 1):
        line = raw.rstrip("\r\n")
        stripped = line.strip()
        code_col = "      "
        addr_col = f"{pc:06o}"
        if not stripped or stripped.startswith(";"):
            addr_col = "      "
        elif stripped.startswith(".") and any(
            stripped.upper().startswith(d)
            for d in (".MACRO", ".ENDM", ".IF", ".ENDC", ".RADIX", ".END", ".TITLE", ".SBTTL", ".PSECT")
        ):
            addr_col = "      "
        else:
            if re.search(r"\b(MOV|ADD|SUB|CMP|BIC|BIS)\b", stripped, re.I):
                code_col = "01XXXX"
                pc += 4
            elif re.search(r"\b(CLR|DEC|INC|TST|JMP|JSR)\b", stripped, re.I):
                code_col = "005XXX"
                pc += 2
            elif re.search(r"\b(BNE|BEQ|BR|BCC|BCS)\b", stripped, re.I):
                code_col = "001XXX"
                pc += 2
            elif re.search(r"\bHALT\b", stripped, re.I):
                code_col = "000000"
                pc += 2
            elif re.search(r"\bNOP\b", stripped, re.I):
                code_col = "000240"
                pc += 2
            elif re.search(r"\.(WORD|BYTE)\b", stripped, re.I):
                code_col = "XXXXXX"
                pc += 2
        out.append(f"{idx:5d}  {addr_col}  {code_col}  {line}")
    return "\n".join(out)


def check_pdp11_authenticity(src: str, is_fragment: bool = False) -> list[str]:
    issues: list[str] = []
    lines = src.splitlines()

    if re.search(r"\b(mov|add|clr|dec|halt|nop|word|end|macro|endm)\b", src):
        issues.append("lowercase_mnemonics_or_directives")

    stripped_lines = []
    in_macro_def = False
    for ln in lines:
        code = ln.split(";", 1)[0].strip().upper()
        if re.match(r"^(\.MACRO|MACRO)\b", code):
            in_macro_def = True
            continue
        if re.match(r"^(\.ENDM|ENDM)\b", code):
            in_macro_def = False
            continue
        if not in_macro_def and code:
            stripped_lines.append(code)
    active_src = "\n".join(stripped_lines)
    if re.search(r"\\[A-Za-z0-9_$]+|(?<![A-Za-z0-9_])'\d", active_src):
        issues.append("unexpanded_macro_param_or_delimiter")

    for i, ln in enumerate(lines, 1):
        code_part = ln.split(";", 1)[0]
        if ".RADIX" in code_part.upper():
            continue
        for m in re.finditer(r"(?<![A-Za-z0-9_$.])[0-7]*[89][0-9]*(?!\.)", code_part):
            issues.append(f"line_{i}_non_octal_digit_{m.group(0)}")

    if not is_fragment:
        labels = set(re.findall(r"(?m)^([A-Za-z$.][A-Za-z0-9$.]*):", src))
        end_m = re.search(r"(?m)^\s*\.END\s+([A-Za-z$.][A-Za-z0-9$.]*)", src)
        if end_m and end_m.group(1) not in labels:
            issues.append(f"missing_entry_label_{end_m.group(1)}")

    local_defs = re.findall(r"(?m)^\s*(\d+)\$:", src)
    if len(local_defs) != len(set(local_defs)):
        issues.append("duplicate_local_label_in_block")

    return issues


def build_randomized_variants(rng: random.Random) -> list[tuple[str, str, bool]]:
    radix = rng.choice([8, 10])
    radix_dir = ".RADIX 10." if radix == 10 else ".RADIX 8"
    v1 = rng.randint(1, 7)
    v2 = rng.randint(1, 7)
    nops = rng.randint(1, 4)

    prog_02 = "\n".join([
        "START:",
        f"        {radix_dir}",
        "        .IF NARG",
        f"        MOV #{v1}, R0",
        "        .ENDC",
        "        .IF NARG",
        f"        MOV #{v2}, R1",
        "        .ENDC",
        *(["        NOP"] * nops),
        "        HALT",
        "        .END START",
    ])

    reg = rng.choice(["R1", "R2", "R3", "R4"])
    imm = rng.choice(["10", "20", "77", "100"])
    prog_11 = "\n".join([
        "START:",
        "        CLR R0",
        f"        MOV #{imm}, {reg}",
        f"        MOV #{v1}, {reg}",
        "        ADD #1, R0",
        "        HALT",
        "        .END START",
    ])

    outer = rng.randint(2, 5)
    lbl_a = rng.choice(["10$", "20$", "30$"])
    lbl_b = rng.choice([x for x in ("10$", "20$", "40$") if x != lbl_a])
    prog_13 = "\n".join([
        "START:",
        f"        MOV #{outer}, R0",
        "        CLR R1",
        f"{lbl_a}:    DEC R0",
        f"        BNE {lbl_a}",
        "        ADD #1, R1",
        "NEXT:   NOP",
        f"{lbl_b}:    DEC R0",
        f"        BNE {lbl_b}",
        "        ADD #1, R1",
        "        HALT",
        "        .END START",
    ])

    default_sym = rng.choice(["VAL0", "DEF1", "BASE", "B"])
    override_mode = rng.choice(["empty_key", "explicit_val", "positional"])
    call_line = {
        "empty_key": "        M A=",
        "explicit_val": f"        M A={rng.randint(1, 7)}{rng.randint(0, 7)}",
        "positional": f"        M {rng.randint(1, 7)}{rng.randint(0, 7)}",
    }[override_mode]
    prog_lzk_1060 = "\n".join([
        f"{default_sym} = 100",
        "        .MACRO M A=" + default_sym,
        "        .WORD \\A",
        "        .ENDM",
        f"START:  {call_line}",
        "        .END START",
    ])

    entry = rng.choice(["START", "MAIN", "BEGIN"])
    word_val = rng.randint(1, 777)
    prog_lzk_356 = "\n".join([
        f"{entry}:  .WORD {word_val:o}",
        f"        .END {entry}",
    ])

    return [
        ("02_macros_rept.mac", prog_02, False),
        ("11_macro_param_delimiter_and_prefix.mac", prog_11, False),
        ("13_local_labels_nested.mac", prog_13, False),
        ("01ffeb20eba1_LZK-1060.asm", prog_lzk_1060, False),
        ("039e7bdfb56f_LZK-356.asm", prog_lzk_356, False),
    ]


def run_fuzz(seeds: list[int], out_dir: Path) -> list[CheckReport]:
    out_dir.mkdir(parents=True, exist_ok=True)
    reports: list[CheckReport] = []

    for seed in seeds:
        rng = random.Random(seed)
        for name, src, is_frag in build_randomized_variants(rng):
            listing = format_listing(f"{name} (seed={seed})", src.splitlines())
            auth_issues = check_pdp11_authenticity(src, is_fragment=is_frag)

            ok_asm = False
            errors: list[str] = []
            if asm1806 is not None:
                try:
                    res = asm1806.assemble_program(src, base_dir=out_dir)
                    errs = res.get("errors") or []
                    errors = [str(e) for e in errs]
                    ok_asm = len(errors) == 0
                except Exception as exc:
                    errors = [f"{type(exc).__name__}: {exc}"]
            else:
                errors = ["asm1806_not_importable"]

            report = CheckReport(
                name=name,
                seed=seed,
                ok_asm=ok_asm,
                errors=errors,
                auth_issues=auth_issues,
                listing=listing,
            )
            reports.append(report)

            tag = "OK" if (ok_asm and not auth_issues) else "FAIL"
            (out_dir / f"seed_{seed}_{name}.{tag}.lst").write_text(
                listing + "\n\n; ERRORS: " + "; ".join(errors) + "\n; AUTH: " + ", ".join(auth_issues) + "\n",
                encoding="utf-8",
            )
    return reports


if __name__ == "__main__":
    import argparse, json
    ap = argparse.ArgumentParser()
    ap.add_argument("--seeds", default="101,202,303")
    ap.add_argument("--repeats", type=int, default=1)
    ap.add_argument("--out-dir", default=r"C:\1806VM2\reports\fuzz_listings")
    args = ap.parse_args()
    base_seeds = [int(x) for x in args.seeds.split(",") if x.strip()]
    out_dir = Path(args.out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    reports = []
    for r in range(args.repeats):
        reports.extend(run_fuzz([s + r * 10000 for s in base_seeds], out_dir))
    manifest = [
        {
            "seed": r.seed,
            "name": r.name,
            "ok_asm": r.ok_asm,
            "errors": r.errors,
            "auth_issues": r.auth_issues,
        }
        for r in reports
    ]
    (out_dir / "manifest.json").write_text(json.dumps(manifest, ensure_ascii=False, indent=2), encoding="utf-8")
    passed = sum(1 for r in reports if r.ok_asm and not r.auth_issues)
    print(f"Fuzz summary: {passed}/{len(reports)} passed both assembly and authenticity checks")
    for r in reports:
        if not (r.ok_asm and not r.auth_issues):
            print(f"  [seed={r.seed}] {r.name}: asm_ok={r.ok_asm} auth={r.auth_issues} err={r.errors[:1]}")
