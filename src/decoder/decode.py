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
                return f"0o{(pc_after_opcode + disp) & 0xFFFF:o}"
            return f"0o{disp:o}({rname})"
        if self.mode == 7:
            disp = self.ext_word or 0
            if self.reg == 7:
                return f"@0o{(pc_after_opcode + disp) & 0xFFFF:o}"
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
    cycles: int | None = None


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

    fixed = {
        0o000000: ("HALT", None),
        0o000001: ("WAIT", None),
        0o000002: ("RTI", 43),
        0o000003: ("BPT", 67),
        0o000004: ("IOT", 67),
        0o000005: ("RESET", 526),
        0o000006: ("RTT", 43),
        0o000021: ("ЧЧП", None),
        0o000031: ("ЗЧП", None),
        0o000240: ("NOP", 12),
        0o000241: ("CLC", 12),
        0o000242: ("CLV", 12),
        0o000244: ("CLZ", 12),
        0o000250: ("CLN", 12),
        0o000257: ("CCC", 12),
        0o000261: ("SEC", 12),
        0o000262: ("SEV", 12),
        0o000264: ("SEZ", 12),
        0o000270: ("SEN", 12),
        0o000277: ("SCC", 12),
    }
    if opcode in fixed:
        mnem, cyc = fixed[opcode]
        return DecodedInstruction(opcode=opcode, mnemonic=mnem, size=2, cycles=cyc)

    if 0o000010 <= opcode <= 0o000013:
        return DecodedInstruction(opcode=opcode, mnemonic="ПУСК", size=2)
    if 0o000014 <= opcode <= 0o000017:
        return DecodedInstruction(opcode=opcode, mnemonic="ШАГ", size=2)
    if opcode in (0o000020, 0o000030):
        return DecodedInstruction(opcode=opcode, mnemonic="ЧПТ", size=2)
    if opcode in (0o000022, 0o000023):
        return DecodedInstruction(opcode=opcode, mnemonic="ЧКСК", size=2)
    if 0o000024 <= opcode <= 0o000027:
        return DecodedInstruction(opcode=

$decoderCode = @'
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
                return f"0o{(pc_after_opcode + disp) & 0xFFFF:o}"
            return f"0o{disp:o}({rname})"
        if self.mode == 7:
            disp = self.ext_word or 0
            if self.reg == 7:
                return f"@0o{(pc_after_opcode + disp) & 0xFFFF:o}"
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
    cycles: int | None = None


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

    fixed = {
        0o000000: ("HALT", None),
        0o000001: ("WAIT", None),
        0o000002: ("RTI", 43),
        0o000003: ("BPT", 67),
        0o000004: ("IOT", 67),
        0o000005: ("RESET", 526),
        0o000006: ("RTT", 43),
        0o000021: ("ЧЧП", None),
        0o000031: ("ЗЧП", None),
        0o000240: ("NOP", 12),
        0o000241: ("CLC", 12),
        0o000242: ("CLV", 12),
        0o000244: ("CLZ", 12),
        0o000250: ("CLN", 12),
        0o000257: ("CCC", 12),
        0o000261: ("SEC", 12),
        0o000262: ("SEV", 12),
        0o000264: ("SEZ", 12),
        0o000270: ("SEN", 12),
        0o000277: ("SCC", 12),
    }
    if opcode in fixed:
        mnem, cyc = fixed[opcode]
        return DecodedInstruction(opcode=opcode, mnemonic=mnem, size=2, cycles=cyc)

    if 0o000010 <= opcode <= 0o000013:
        return DecodedInstruction(opcode=opcode, mnemonic="ПУСК", size=2)
    if 0o000014 <= opcode <= 0o000017:
        return DecodedInstruction(opcode=opcode, mnemonic="ШАГ", size=2)
    if opcode in (0o000020, 0o000030):
        return DecodedInstruction(opcode=opcode, mnemonic="ЧПТ", size=2)
    if opcode in (0o000022, 0o000023):
        return DecodedInstruction(opcode=opcode, mnemonic="ЧКСК", size=2)
    if 0o000024 <= opcode <= 0o000027:
        return DecodedInstruction(opcode=opcode, mnemonic="ЧКСП", size=2)
    if opcode in (0o000032, 0o000033):
        return DecodedInstruction(opcode=opcode, mnemonic="ЗКСК", size=2)
    if 0o000034 <= opcode <= 0o000037:
        return DecodedInstruction(opcode=opcode, mnemonic="ЗКСП", size=2)

    if (opcode & 0o177770) == 0o000200:
        return DecodedInstruction(
            opcode=opcode,
            mnemonic="RTS",
            size=2,
            dst=Operand(mode=0, reg=opcode & 7),
            cycles=26,
        )

    if (opcode & 0o177700) == 0o006400:
        return DecodedInstruction(opcode=opcode, mnemonic="MARK", size=2, imm8=opcode & 0o77, cycles=34)

    if (opcode & 0o177000) == 0o077000:
        return DecodedInstruction(
            opcode=opcode,
            mnemonic="SOB",
            size=2,
            src=Operand(mode=0, reg=(opcode >> 6) & 7),
            branch_offset=-(opcode & 0o77),
            cycles=8,
        )

    if (opcode & 0o177400) == 0o104000:
        return DecodedInstruction(opcode=opcode, mnemonic="EMT", size=2, imm8=opcode & 0xFF, cycles=67)
    if (opcode & 0o177400) == 0o104400:
        return DecodedInstruction(opcode=opcode, mnemonic="TRAP", size=2, imm8=opcode & 0xFF, cycles=67)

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
        return DecodedInstruction(
            opcode=opcode,
            mnemonic=branches[b_mask],
            size=2,
            branch_offset=_sign_extend_8(opcode & 0xFF),
            cycles=5,
        )

    if (opcode & 0o177000) == 0o004000:
        reg = (opcode >> 6) & 7
        dst = _decode_operand((opcode >> 3) & 7, opcode & 7, memory, cursor)
        return DecodedInstruction(
            opcode=opcode,
            mnemonic="JSR",
            size=(cursor[0] - pc) & 0xFFFF,
            src=Operand(mode=0, reg=reg),
            dst=dst,
            cycles=33,
        )

    eis = {
        0o070000: ("MUL", 88),
        0o071000: ("DIV", 124),
        0o072000: ("ASH", None),
        0o073000: ("ASHC", None),
        0o074000: ("XOR", 5),
    }
    e_mask = opcode & 0o177000
    if e_mask in eis:
        mnem, cyc = eis[e_mask]
        reg = (opcode >> 6) & 7
        dst = _decode_operand((opcode >> 3) & 7, opcode & 7, memory, cursor)
        return DecodedInstruction(
            opcode=opcode,
            mnemonic=mnem,
            size=(cursor[0] - pc) & 0xFFFF,
            src=Operand(mode=0, reg=reg),
            dst=dst,
            cycles=cyc,
        )

    single = {
        0o000100: ("JMP", False, 21),
        0o000300: ("SWAB", False, 5),
        0o005000: ("CLR", False, 5),
        0o005100: ("COM", False, 5),
        0o005200: ("INC", False, 5),
        0o005300: ("DEC", False, 5),
        0o005400: ("NEG", False, 5),
        0o005500: ("ADC", False, 5),
        0o005600: ("SBC", False, 5),
        0o005700: ("TST", False, 5),
        0o006000: ("ROR", False, 5),
        0o006100: ("ROL", False, 5),
        0o006200: ("ASR", False, 5),
        0o006300: ("ASL", False, 5),
        0o006700: ("SXT", False, 5),
        0o105000: ("CLRB", True, 5),
        0o105100: ("COMB", True, 5),
        0o105200: ("INCB", True, 5),
        0o105300: ("DECB", True, 5),
        0o105400: ("NEGB", True, 5),
        0o105500: ("ADCB", True, 5),
        0o105600: ("SBCB", True, 5),
        0o105700: ("TSTB", True, 5),
        0o106000: ("RORB", True, 5),
        0o106100: ("ROLB", True, 5),
        0o106200: ("ASRB", True, 5),
        0o106300: ("ASLB", True, 5),
        0o106400: ("MTPS", True, 12),
        0o106700: ("MFPS", True, 5),
    }
    s_mask = opcode & 0o177700
    if s_mask in single:
        mnem, is_byte, cyc = single[s_mask]
        dst = _decode_operand((opcode >> 3) & 7, opcode & 7, memory, cursor)
        return DecodedInstruction(
            opcode=opcode,
            mnemonic=mnem,
            size=(cursor[0] - pc) & 0xFFFF,
            byte_op=is_byte,
            dst=dst,
            cycles=cyc,
        )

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
            cycles=5,
        )

    return DecodedInstruction(opcode=opcode, mnemonic="UNKNOWN", size=2)