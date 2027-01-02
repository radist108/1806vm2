from __future__ import annotations

from dataclasses import dataclass
from typing import Iterable

NON_CODE_KINDS = frozenset({
    "DATA", "RAD50", "BSS", "DSECT", "RODATA", "BYTE", "WORD", "STRING", "ASCIZ",
})
RESERVE_KINDS = frozenset({"BSS", "DSECT", "GAP"})

FIXED_OPCODES_1806VM2: dict[int, str] = {
    0o000000: "HALT",
    0o000001: "WAIT",
    0o000002: "RTI",
    0o000003: "BPT",
    0o000004: "IOT",
    0o000005: "RESET",
    0o000006: "RTT",
    0o000240: "NOP",
    0o000241: "CLC",
    0o000242: "CLV",
    0o000244: "CLZ",
    0o000250: "CLN",
    0o000257: "CCC",
    0o000261: "SEC",
    0o000262: "SEV",
    0o000264: "SEZ",
    0o000270: "SEN",
    0o000277: "SCC",
}

BRANCH_OPCODES_1806VM2: dict[int, str] = {
    0o000400: "BR",
    0o001000: "BNE",
    0o001400: "BEQ",
    0o002000: "BGE",
    0o002400: "BLT",
    0o003000: "BGT",
    0o003400: "BLE",
    0o100000: "BPL",
    0o100400: "BMI",
    0o101000: "BHI",
    0o101400: "BLOS",
    0o102000: "BVC",
    0o102400: "BVS",
    0o103000: "BHIS",
    0o103400: "BLO",
}

SINGLE_OPCODES_1806VM2: dict[int, str] = {
    0o000300: "SWAB",
    0o005000: "CLR",
    0o005100: "COM",
    0o005200: "INC",
    0o005300: "DEC",
    0o005400: "NEG",
    0o005500: "ADC",
    0o005600: "SBC",
    0o005700: "TST",
    0o006000: "ROR",
    0o006100: "ROL",
    0o006200: "ASR",
    0o006300: "ASL",
    0o006700: "SXT",
    0o105000: "CLRB",
    0o105100: "COMB",
    0o105200: "INCB",
    0o105300: "DECB",
    0o105400: "NEGB",
    0o105500: "ADCB",
    0o105600: "SBCB",
    0o105700: "TSTB",
    0o106000: "RORB",
    0o106100: "ROLB",
    0o106200: "ASRB",
    0o106300: "ASLB",
    0o106400: "MTPS",
    0o106700: "MFPS",
}

DOUBLE_OPCODES_1806VM2: dict[int, str] = {
    0o010000: "MOV",
    0o020000: "CMP",
    0o030000: "BIT",
    0o040000: "BIC",
    0o050000: "BIS",
    0o060000: "ADD",
    0o110000: "MOVB",
    0o120000: "CMPB",
    0o130000: "BITB",
    0o140000: "BICB",
    0o150000: "BISB",
    0o160000: "SUB",
}

REG_SRC_OPCODES_1806VM2: dict[int, str] = {
    0o070000: "MUL",
    0o071000: "DIV",
    0o072000: "ASH",
    0o073000: "ASHC",
}

REG_DST_OPCODES_1806VM2: dict[int, str] = {
    0o004000: "JSR",
    0o074000: "XOR",
}


@dataclass(frozen=True)
class DisasmItem:
    addr: int
    kind: str
    text: str
    ext_words: tuple[int, ...] = ()


def _reg_name(reg: int) -> str:
    return "SP" if reg == 6 else ("PC" if reg == 7 else f"R{reg}")


def _decode_special_69_77(word: int) -> str | None:
    if 0o000010 <= word <= 0o000013:
        return "\u041f\u0423\u0421\u041a"
    if 0o000014 <= word <= 0o000017:
        return "\u0428\u0410\u0413"
    if word in (0o000020, 0o000030):
        return "\u0427\u041f\u0422"
    if word == 0o000021:
        return "\u0427\u0427\u041f"
    if word in (0o000022, 0o000023):
        return "\u0427\u041a\u0421\u041a"
    if 0o000024 <= word <= 0o000027:
        return "\u0427\u041a\u0421\u041f"
    if word == 0o000031:
        return "\u0417\u0427\u041f"
    if word in (0o000032, 0o000033):
        return "\u0417\u041a\u0421\u041a"
    if 0o000034 <= word <= 0o000037:
        return "\u0417\u041a\u0421\u041f"
    return None


def _decode_operand(
    mode_field: int,
    pc_after_opcode: int,
    ext_words: list[int],
    words: list[int],
    base_next_idx: int,
) -> tuple[str, int]:
    mode = (mode_field >> 3) & 0o7
    reg = mode_field & 0o7
    rname = _reg_name(reg)
    consumed = 0

    def take_ext() -> int:
        nonlocal consumed
        pos = base_next_idx + consumed
        if pos < len(words):
            val = words[pos]
            ext_words.append(val)
            consumed += 1
            return val
        return 0

    if mode == 0:
        return rname, 0
    if mode == 1:
        return f"({rname})", 0
    if mode == 2:
        if reg == 7:
            val = take_ext()
            return f"#0o{val:06o}", consumed
        return f"({rname})+", 0
    if mode == 3:
        if reg == 7:
            val = take_ext()
            return f"@#0o{val:06o}", consumed
        return f"@({rname})+", 0
    if mode == 4:
        return f"-({rname})", 0
    if mode == 5:
        return f"@-({rname})", 0
    if mode == 6:
        disp = take_ext()
        sdisp = disp - 0x10000 if (disp & 0x8000) else disp
        if reg == 7:
            target = (pc_after_opcode + 2 + sdisp) & 0xFFFF
            return f"0o{target:06o}", consumed
        return f"0o{disp:06o}({rname})", consumed
    disp = take_ext()
    sdisp = disp - 0x10000 if (disp & 0x8000) else disp
    if reg == 7:
        target = (pc_after_opcode + 2 + sdisp) & 0xFFFF
        return f"@0o{target:06o}", consumed
    return f"@0o{disp:06o}({rname})", consumed


def decode_instruction_at(words: list[int], idx: int, base_addr: int = 0) -> tuple[str, list[int], int]:
    word = words[idx]
    addr = base_addr + idx * 2
    ext: list[int] = []

    special = _decode_special_69_77(word)
    if special is not None:
        return f"{special} ; 0o{word:06o}", ext, 1
    if word in FIXED_OPCODES_1806VM2:
        return FIXED_OPCODES_1806VM2[word], ext, 1
    if (word & ~0o77) == 0o000200:
        return f"RTS {_reg_name(word & 0o7)}", ext, 1
    if (word & ~0o77) == 0o006400:
        return f"MARK 0o{word & 0o77:02o}", ext, 1

    branch_base = word & ~0o377
    if branch_base in BRANCH_OPCODES_1806VM2:
        disp = word & 0o377
        sdisp = disp - 0x100 if (disp & 0x80) else disp
        target = (addr + 2 + sdisp * 2) & 0xFFFF
        return f"{BRANCH_OPCODES_1806VM2[branch_base]} 0o{target:06o}", ext, 1

    if (word & ~0o377) == 0o104000:
        return f"EMT 0o{word & 0o377:03o}", ext, 1
    if (word & ~0o377) == 0o104400:
        return f"TRAP 0o{word & 0o377:03o}", ext, 1

    if (word & ~0o777) == 0o077000:
        reg = (word >> 6) & 0o7
        off6 = word & 0o77
        target = (addr + 2 - off6 * 2) & 0xFFFF
        return f"SOB {_reg_name(reg)}, 0o{target:06o}", ext, 1

    reg_dst_base = word & ~0o777
    if reg_dst_base in REG_DST_OPCODES_1806VM2:
        reg = (word >> 6) & 0o7
        op_dst, c = _decode_operand(word & 0o77, addr + 2, ext, words, idx + 1)
        return f"{REG_DST_OPCODES_1806VM2[reg_dst_base]} {_reg_name(reg)}, {op_dst}", ext, 1 + c

    reg_src_base = word & ~0o777
    if reg_src_base in REG_SRC_OPCODES_1806VM2:
        reg = (word >> 6) & 0o7
        op_src, c = _decode_operand(word & 0o77, addr + 2, ext, words, idx + 1)
        return f"{REG_SRC_OPCODES_1806VM2[reg_src_base]} {op_src}, {_reg_name(reg)}", ext, 1 + c

    if (word & ~0o77) == 0o000100:
        op_dst, c = _decode_operand(word & 0o77, addr + 2, ext, words, idx + 1)
        return f"JMP {op_dst}", ext, 1 + c

    single_base = word & ~0o77
    if single_base in SINGLE_OPCODES_1806VM2:
        op_dst, c = _decode_operand(word & 0o77, addr + 2, ext, words, idx + 1)
        return f"{SINGLE_OPCODES_1806VM2[single_base]} {op_dst}", ext, 1 + c

    double_base = word & ~0o7777
    if double_base in DOUBLE_OPCODES_1806VM2:
        src_field = (word >> 6) & 0o77
        dst_field = word & 0o77
        op_src, c1 = _decode_operand(src_field, addr + 2, ext, words, idx + 1)
        op_dst, c2 = _decode_operand(dst_field, addr + 2 + c1 * 2, ext, words, idx + 1 + c1)
        return f"{DOUBLE_OPCODES_1806VM2[double_base]} {op_src}, {op_dst}", ext, 1 + c1 + c2

    return f".WORD 0o{word:06o}", ext, 1


def _lookup_kind(offset: int, spans: list[tuple[int, int, str]]) -> str:
    matched = [k for st, en, k in spans if st <= offset < en]
    if not matched:
        return "GAP"
    for k in matched:
        if k in NON_CODE_KINDS:
            return k
    return matched[-1]


def disassemble_with_spans(
    code: bytes,
    section_spans: Iterable[tuple[int, int, str]] | None = None,
    base_addr: int = 0,
) -> list[DisasmItem]:
    spans = sorted(
        ((int(s), int(e), (k or "CODE").upper()) for s, e, k in (section_spans or []) if int(e) > int(s)),
        key=lambda x: (x[0], x[1]),
    )
    n = len(code)
    words = [code[i] | (code[i + 1] << 8) for i in range(0, n - (n % 2), 2)]
    out: list[DisasmItem] = []

    off = 0
    while off < n:
        kind = _lookup_kind(off, spans)
        addr = base_addr + off

        if kind in RESERVE_KINDS:
            step = 2 if off + 1 < n else 1
            out.append(DisasmItem(addr, kind, f".BLKW 0 ; {kind.lower()}"))
            off += step
            continue

        if kind in NON_CODE_KINDS:
            if off + 1 >= n:
                out.append(DisasmItem(addr, kind, f".BYTE 0o{code[off]:03o}"))
                break
            w = code[off] | (code[off + 1] << 8)
            out.append(DisasmItem(addr, kind, f".WORD 0o{w:06o}"))
            off += 2
            continue

        if off + 1 >= n:
            out.append(DisasmItem(addr, "DATA", f".BYTE 0o{code[off]:03o} ; odd tail"))
            break

        idx = off // 2
        text, ext, consumed_words = decode_instruction_at(words, idx, base_addr=base_addr)
        out.append(DisasmItem(addr, "CODE", text, tuple(ext)))
        off += consumed_words * 2

    return out
