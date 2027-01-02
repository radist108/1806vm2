import asyncio
import re
from pathlib import Path
import asm1806_core
from macros.macro_engine_1806 import expand_fixed_point
from emu import emu_1806

DATA_DIRS = {".WORD", ".BYTE", ".BLKW", ".BLKB", ".RAD50", ".ASCIZ", ".ASCII"}
CTRL_DIRS = {".TITLE", ".RADIX", ".ASECT", ".CSECT", ".PSECT", ".ORG", ".EVEN", ".ODD", ".END"}

def parse_expanded_statements(expanded_text: str):
    stmts = []
    for idx, raw in enumerate(expanded_text.splitlines(), 1):
        line = raw.split(";", 1)[0].strip()
        if not line:
            continue
        label = None
        if ":" in line:
            lhs, rhs = line.split(":", 1)
            if re.fullmatch(r"[A-Za-z0-9_.$]+", lhs.strip()):
                label = lhs.strip()
                line = rhs.strip()
                if not line:
                    stmts.append((idx, label, None, []))
                    continue
        parts = line.split(None, 1)
        mnem = parts[0].upper()
        ops = (
            [x.strip() for x in re.split(r",(?![^()]*\))", parts[1])]
            if len(parts) > 1 and parts[1].strip()
            else []
        )
        stmts.append((idx, label, mnem, ops))
    return stmts

def build_program_aligned_to_words(expanded_text: str, symbols: dict, words, origin: int):
    word_map = {int(a) & 0xFFFF: int(w) & 0xFFFF for a, w in words}
    sym_up = {str(k).upper(): int(v) & 0xFFFF for k, v in (symbols or {}).items()}
    stmts = parse_expanded_statements(expanded_text)

    # Собираем инструкции (с метками для привязки к адресам)
    ins_list = []
    in_data = False
    for idx, label, mnem, ops in stmts:
        lbl_up = label.upper() if label else None
        if mnem is None:
            continue
        if mnem in CTRL_DIRS:
            continue
        if mnem in DATA_DIRS:
            in_data = True
            continue
        if in_data and lbl_up not in sym_up:
            continue
        if lbl_up in sym_up and mnem not in DATA_DIRS:
            in_data = False
        ins_list.append((idx, lbl_up, mnem, ops))

    # Идём по отсортированным адресам слов начиная с origin и сопоставляем старты инструкций
    code_addrs = sorted(a for a in word_map if a >= origin)
    program = {}
    addr_to_ins = {}
    for lbl_up, addr in sym_up.items():
        if addr in word_map:
            addr_to_ins.setdefault(addr, lbl_up)

    ins_iter = iter(ins_list)
    cur_ins = next(ins_iter, None)
    skip_ext = 0

    for addr in code_addrs:
        if skip_ext > 0:
            # Слово-расширение: в run_1806 всё равно будет fetch по pc+2, поэтому кладём безопасный пропуск
            program[addr] = (cur_ins[0] if cur_ins else 0, "NOP", [])
            skip_ext -= 1
            continue
        if cur_ins is None:
            break
        idx, lbl_up, mnem, ops = cur_ins
        program[addr] = (idx, mnem, ops)
        ext = 0
        for op in ops:
            if op.startswith("#") or op.startswith("@#") or re.match(r"^-?[0-9A-Za-z_.$+]+\([A-Za-z0-9]+\)$", op):
                ext += 1
        skip_ext = ext
        cur_ins = next(ins_iter, None)

    return program

async def main():
    tools = emu_1806.Tools()
    for name, rel in [
        ("mmio_irq", "tests/fixtures_mmio_irq_corpus.mac"),
        ("macro", "tests/fixtures_macro_corpus.mac"),
        ("xor_eis", "tests/fixtures_xor_eis_corpus.mac"),
    ]:
        root = Path(__file__).resolve().parent.parent
        p = root / rel
        if not p.exists():
            print(f"SKIP {name}: missing fixture {p}")
            continue
        raw_txt = p.read_text(encoding="utf-8", errors="replace")
        items, errs = expand_fixed_point(raw_txt)
        exp_txt = "\n".join(getattr(it, "text", str(it)) for it in items) if items else raw_txt
        res = asm1806_core.assemble_program(raw_txt, filename=str(p))
        init_mem = {int(a) & 0xFFFF: int(w) & 0xFFFF for a, w in res.words}
        syms = dict(getattr(res, "symbols", {}) or {})
        origin = syms.get("START", 0o1000) & 0xFFFF
        program = build_program_aligned_to_words(exp_txt, syms, res.words, origin)
        for stmt_idx, lbl, _mnem, _ops in parse_expanded_statements(exp_txt):
            if lbl and lbl.upper().startswith("__MF_"):
                cand_addrs = [a for a, (i, m, _) in program.items() if i >= stmt_idx and m != "NOP"]
                if cand_addrs:
                    syms.setdefault(lbl.upper(), min(cand_addrs))

        image_id = f"corpus4_aligned_{name}"
        emu_1806._IMAGES[image_id] = {
            "origin": origin,
            "symbols": syms,
            "labels": {str(k).upper(): v for k, v in syms.items()},
            "program": program,
            "init_mem": init_mem,
        }
        out = await tools.run_1806(
            image_id,
            max_steps=200,
            io_out_oct="177566",
            watch_start_oct=f"{origin:o}",
            watch_words=8,
        )
        print(f"=== {name} (macro_errs={len(errs)}, prog_addrs={len(program)}) ===")
        for ln in out.splitlines():
            if ln.startswith(("EXIT:", "SUMMARY:", "REGS:", "IO_OUT:", "TRACE_TAIL:")) or ln.startswith("  "):
                print(ln)

if __name__ == "__main__":
    asyncio.run(main())
