from dataclasses import dataclass


@dataclass(frozen=True)
class Operand:
    mode: int
    reg: int
    ext_word: int | None = None

    def format_asm(self, pc_after_opcode: int) -> str:
        rname = "PC" if self.reg == 7 else ("SP" if self.reg == 6 else f"R{self.reg}")
        if self.mode == 0:
            return rname
        if self.mode == 1:
            return f"({rname})"
        if self.mode == 2:
            if self.reg == 7 and self.ext_word is not None:
                return f"#0o{self.ext_word:o}"
            return f"({rname})+"
        if self.mode == 3:
            if self.reg == 7 and self.ext_word is not None:
                return f"@#0o{self.ext_word:o}"
            return f"@({rname})+"
        if self.mode == 4:
            return f"-({rname})"
        if self.mode == 5:
            return f"@-({rname})"
        if self.mode == 6:
            disp = self.ext_word or 0
            if self.reg == 7:
                target = (pc_after_opcode + disp) & 0xFFFF
                return f"0o{target:o}"
            return f"0o{disp:o}({rname})"
        if self.mode == 7:
            disp = self.ext_word or 0
            if self.reg == 7:
                target = (pc_after_opcode + disp) & 0xFFFF
                return f"@0o{target:o}"
            return f"@0o{disp:o}({rname})"
        return f"?{self.mode}{self.reg}"


@dataclass(frozen=True)
class DecodedInstruction:
    opcode: int
    mnemonic: str
    size: int
    byte_op: bool = False
    src: Operand | None = None
    dst: Operand | None = None
    branch_offset: int | None = None
    imm8: int | None = None


def _sign_extend_8(val: int) -> int:
    val &= 0xFF
    return val - 0x100 if val & 0x80 else val


def _decode_operand(mode: int, reg: int, memory, addr_ref: list[int]) -> Operand:
    ext = None
    if mode in (2, 3, 6, 7) and reg == 7:
        ext = memory.read_word(addr_ref[0])
        addr_ref[0] = (addr_ref[0] + 2) & 0xFFFF
    elif mode in (6, 7):
        ext = memory.read_word(addr_ref[0])
        addr_ref[0] = (addr_ref[0] + 2) & 0xFFFF
    return Operand(mode=mode, reg=reg, ext_word=ext)


def decode_at(memory, pc: int) -> DecodedInstruction:
    opcode = memory.read_word(pc)
    cursor = [(pc + 2) & 0xFFFF]

    # Нульоперандные / системные
    fixed = {
        0o000000: "HALT",
        0o000001: "WAIT",
        0o000002: "RTI",
        0o000003: "BPT",
        0o000004: "IOT",
        0o000005: "RESET",
        0o000006: "RTT",
    }
    if opcode in fixed:
        return DecodedInstruction(opcode=opcode, mnemonic=fixed[opcode], size=2)

    # EMT / TRAP
    if (opcode & 0o177400) == 0o104000:
        return DecodedInstruction(opcode=opcode, mnemonic="EMT", size=2, imm8=opcode & 0xFF)
    if (opcode & 0o177400) == 0o104400:
        return DecodedInstruction(opcode=opcode, mnemonic="TRAP", size=2, imm8=opcode & 0xFF)

    # Условные переходы (смещение в словах со знаком)
    branches = {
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
    b_mask = opcode & 0o177400
    if b_mask in branches:
        offset = _sign_extend_8(opcode & 0xFF)
        return DecodedInstruction(
            opcode=opcode,
            mnemonic=branches[b_mask],
            size=2,
            branch_offset=offset,
        )

    # JSR R, dst
    if (opcode & 0o177000) == 0o004000:
        reg = (opcode >> 6) & 7
        dst = _decode_operand((opcode >> 3) & 7, opcode & 7, memory, cursor)
        return DecodedInstruction(
            opcode=opcode,
            mnemonic="JSR",
            size=(cursor[0] - pc) & 0xFFFF,
            src=Operand(mode=0, reg=reg),
            dst=dst,
        )

    # Однооперандные
    single = {
        0o000100: ("JMP", False),
        0o000300: ("SWAB", False),
        0o005000: ("CLR", False),
        0o005100: ("COM", False),
        0o005200: ("INC", False),
        0o005300: ("DEC", False),
        0o005400: ("NEG", False),
        0o005500: ("ADC", False),
        0o005600: ("SBC", False),
        0o005700: ("TST", False),
        0o006000: ("ROR", False),
        0o006100: ("ROL", False),
        0o006200: ("ASR", False),
        0o006300: ("ASL", False),
        0o006700: ("SXT", False),
        0o105000: ("CLRB", True),
        0o105100: ("COMB", True),
        0o105200: ("INCB", True),
        0o105300: ("DECB", True),
        0o105400: ("NEGB", True),
        0o105500: ("ADCB", True),
        0o105600: ("SBCB", True),
        0o105700: ("TSTB", True),
        0o106000: ("RORB", True),
        0o106100: ("ROLB", True),
        0o106200: ("ASRB", True),
        0o106300: ("ASLB", True),
    }
    s_mask = opcode & 0o177700
    if s_mask in single:
        mnem, is_byte = single[s_mask]
        dst = _decode_operand((opcode >> 3) & 7, opcode & 7, memory, cursor)
        return DecodedInstruction(
            opcode=opcode,
            mnemonic=mnem,
            size=(cursor[0] - pc) & 0xFFFF,
            byte_op=is_byte,
            dst=dst,
        )

    # Двухоперандные
    double = {
        0o010000: ("MOV", False),
        0o020000: ("CMP", False),
        0o030000: ("BIT", False),
        0o040000: ("BIC", False),
        0o050000: ("BIS", False),
        0o060000: ("ADD", False),
        0o110000: ("MOVB", True),
        0o120000: ("CMPB", True),
        0o130000: ("BITB", True),
        0o140000: ("BICB", True),
        0o150000: ("BISB", True),
        0o160000: ("SUB", False),
    }
    d_mask = opcode & 0o170000
    if d_mask in double:
        mnem, is_byte = double[d_mask]
        src = _decode_operand((opcode >> 9) & 7, (opcode >> 6) & 7, memory, cursor)
        dst = _decode_operand((opcode >> 3) & 7, opcode & 7, memory, cursor)
        return DecodedInstruction(
            opcode=opcode,
            mnemonic=mnem,
            size=(cursor[0] - pc) & 0xFFFF,
            byte_op=is_byte,
            src=src,
            dst=dst,
        )

    return DecodedInstruction(opcode=opcode, mnemonic="UNKNOWN", size=2)