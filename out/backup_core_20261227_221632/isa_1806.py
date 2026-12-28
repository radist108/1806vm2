from dataclasses import dataclass
from typing import Dict, FrozenSet, Tuple

REG_MAP: Dict[str, int] = {
    "R0": 0, "R1": 1, "R2": 2, "R3": 3,
    "R4": 4, "R5": 5, "SP": 6, "R6": 6, "PC": 7, "R7": 7,
}

FLAG_C, FLAG_V, FLAG_Z, FLAG_N = 1, 2, 4, 8

SPECIAL_RU: FrozenSet[str] = frozenset({
    "ПУСК", "ШАГ", "ЧПТ", "ЧЧП", "ЧКСК", "ЧКСП", "ЗЧП", "ЗКСК", "ЗКСП",
})

BRANCH_MNEMONICS: FrozenSet[str] = frozenset({
    "BR", "BNE", "BEQ", "BPL", "BMI", "BVC", "BVS",
    "BCC", "BHIS", "BCS", "BLO", "BGE", "BLT", "BGT", "BLE", "BHI", "BLOS",
})

FLAG_MNEMONICS: FrozenSet[str] = frozenset({
    "CLN", "CLZ", "CLV", "CLC", "CCC",
    "SEN", "SEZ", "SEV", "SEC", "SCC",
})

BYTE_SUFFIX_EXEMPT: FrozenSet[str] = frozenset({"SUB", "SOB", "BNE", "BLOS", "SWAB"})

@dataclass(frozen=True)
class InstrSpec:
    mnemonic: str
    arity: int          # 0, 1, 2 (для SOB/JSR/расширенных проверяется отдельно)
    base_opcode: int    # базовый 16-битный код (0 для псевдо/спец)
    kind: str           # 'double', 'single', 'branch', 'reg_src', 'jsr', 'sob', 'flag', 'zero', 'special', 'ext'
    supports_byte: bool = False
    even_reg_pair: bool = False

INSTR_TABLE: Dict[str, InstrSpec] = {
    # 0-операндные / системные / флаги
    "NOP":   InstrSpec("NOP",   0, 0o000240, "zero"),
    "HALT":  InstrSpec("HALT",  0, 0o000000, "zero"),
    "WAIT":  InstrSpec("WAIT",  0, 0o000001, "zero"),
    "RTI":   InstrSpec("RTI",   0, 0o000002, "zero"),
    "BPT":   InstrSpec("BPT",   0, 0o000003, "zero"),
    "IOT":   InstrSpec("IOT",   0, 0o000004, "zero"),
    "RESET": InstrSpec("RESET", 0, 0o000005, "zero"),
    "RTT":   InstrSpec("RTT",   0, 0o000006, "zero"),
    "RTS":   InstrSpec("RTS",   1, 0o000200, "reg_src"),
    "MARK":  InstrSpec("MARK",  1, 0o006400, "zero"),
    # 2-операндные
    "MOV":   InstrSpec("MOV",   2, 0o010000, "double", supports_byte=True),
    "MOVB":  InstrSpec("MOVB",  2, 0o110000, "double", supports_byte=True),
    "CMP":   InstrSpec("CMP",   2, 0o020000, "double", supports_byte=True),
    "CMPB":  InstrSpec("CMPB",  2, 0o120000, "double", supports_byte=True),
    "BIT":   InstrSpec("BIT",   2, 0o030000, "double", supports_byte=True),
    "BITB":  InstrSpec("BITB",  2, 0o130000, "double", supports_byte=True),
    "BIC":   InstrSpec("BIC",   2, 0o040000, "double", supports_byte=True),
    "BICB":  InstrSpec("BICB",  2, 0o140000, "double", supports_byte=True),
    "BIS":   InstrSpec("BIS",   2, 0o050000, "double", supports_byte=True),
    "BISB":  InstrSpec("BISB",  2, 0o150000, "double", supports_byte=True),
    "ADD":   InstrSpec("ADD",   2, 0o060000, "double"),
    "SUB":   InstrSpec("SUB",   2, 0o160000, "double"),
    "XOR":   InstrSpec("XOR",   2, 0o074000, "reg_src"),
    # Расширенная арифметика 1806ВМ2
    "MUL":   InstrSpec("MUL",   2, 0o070000, "ext", even_reg_pair=True),
    "DIV":   InstrSpec("DIV",   2, 0o071000, "ext", even_reg_pair=True),
    "ASH":   InstrSpec("ASH",   2, 0o072000, "ext", even_reg_pair=True),
    "ASHC":  InstrSpec("ASHC",  2, 0o073000, "ext", even_reg_pair=True),
    # Вызовы и циклы
    "JMP":   InstrSpec("JMP",   1, 0o000100, "single"),
    "JSR":   InstrSpec("JSR",   2, 0o004000, "jsr"),
    "SOB":   InstrSpec("SOB",   2, 0o077000, "sob"),
    # Векторы
    "EMT":   InstrSpec("EMT",   1, 0o104000, "zero"),
    "TRAP":  InstrSpec("TRAP",  1, 0o104400, "zero"),
}

_SINGLE_OPS: Tuple[Tuple[str, int, bool], ...] = (
    ("CLR", 0o005000, True),  ("COM", 0o005100, True),
    ("INC", 0o005200, True),  ("DEC", 0o005300, True),
    ("NEG", 0o005400, True),  ("ADC", 0o005500, True),
    ("SBC", 0o005600, True),  ("TST", 0o005700, True),
    ("ROR", 0o006000, True),  ("ROL", 0o006100, True),
    ("ASR", 0o006200, True),  ("ASL", 0o006300, True),
    ("SXT", 0o006700, False), ("SWAB", 0o000300, False),
    ("MFPS", 0o106700, False), ("MTPS", 0o106400, False),
)
for _m, _op, _b in _SINGLE_OPS:
    INSTR_TABLE[_m] = InstrSpec(_m, 1, _op, "single", supports_byte=_b)
    if _b:
        INSTR_TABLE[_m + "B"] = InstrSpec(_m + "B", 1, _op | 0o100000, "single", supports_byte=True)

_BRANCH_OPS: Tuple[Tuple[str, int], ...] = (
    ("BR", 0o000400), ("BNE", 0o001000), ("BEQ", 0o001400),
    ("BGE", 0o002000), ("BLT", 0o002400), ("BGT", 0o003000), ("BLE", 0o003400),
    ("BPL", 0o100000), ("BMI", 0o100400), ("BHI", 0o101000), ("BLOS", 0o101400),
    ("BVC", 0o102000), ("BVS", 0o102400),
    ("BCC", 0o103000), ("BHIS", 0o103000),
    ("BCS", 0o103400), ("BLO", 0o103400),
)
for _m, _op in _BRANCH_OPS:
    INSTR_TABLE[_m] = InstrSpec(_m, 1, _op, "branch")

_FLAG_OPS: Tuple[Tuple[str, int], ...] = (
    ("CLC", 0o000241), ("CLV", 0o000242), ("CLZ", 0o000244), ("CLN", 0o000250), ("CCC", 0o000257),
    ("SEC", 0o000261), ("SEV", 0o000262), ("SEZ", 0o000264), ("SEN", 0o000270), ("SCC", 0o000277),
)
for _m, _op in _FLAG_OPS:
    INSTR_TABLE[_m] = InstrSpec(_m, 0, _op, "flag")

for _m in SPECIAL_RU:
    INSTR_TABLE[_m] = InstrSpec(_m, 0, 0, "special")
