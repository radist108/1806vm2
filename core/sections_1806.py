from dataclasses import dataclass, field
from typing import Dict, List, Optional, Sequence


DEFAULT_SECTION_NAME = ".  .  ."
ABS_SECTION_NAME = ". ABS ."
CSECT_DEFAULT_NAME = ".CSECT"


def default_section_name(kind: str, explicit_name: Optional[str] = None) -> str:
    cleaned = (explicit_name or "").strip()
    if cleaned:
        return cleaned
    kind_u = (kind or "PSECT").upper()
    if kind_u == "ASECT":
        return ABS_SECTION_NAME
    if kind_u == "CSECT":
        return CSECT_DEFAULT_NAME
    return DEFAULT_SECTION_NAME


@dataclass
class SectionState:
    name: str
    kind: str = "PSECT"
    pc: int = 0
    attrs: Dict[str, object] = field(default_factory=dict)

    @property
    def is_relocatable(self) -> bool:
        return self.kind.upper() != "ASECT"


@dataclass
class SymbolRecord:
    name: str
    section: str
    line: int
    binding: str = "GLOBAL"  # GLOBAL | WEAK | LOCAL
    conflict: bool = False
    value: Optional[int] = None
    defined: bool = False
    double_colon: bool = False




CONFLICTING_PSECT_PAIRS: tuple[tuple[str, str], ...] = (
    ("RO", "RW"),
    ("REL", "ABS"),
    ("OVR", "CON"),
    ("GBL", "LCL"),
)
MAX_SECTION_STACK_DEPTH = 64


@dataclass(frozen=True)
class SectionDiagnostic:
    flag: str
    message: str


def parse_section_tokens(raw_parts: Sequence[str]) -> tuple[str, tuple[str, ...]]:
    tokens: List[str] = []
    for item in raw_parts:
        for chunk in str(item).split(","):
            tok = chunk.strip().upper()
            if tok:
                tokens.append(tok)
    if not tokens:
        return "", ()
    return tokens[0], tuple(tokens[1:])


def validate_psect_attributes(
    directive: str,
    attrs: Sequence[str],
    existing_attrs: Optional[Sequence[str]] = None,
) -> List[SectionDiagnostic]:
    norm = {str(a).strip().upper() for a in attrs if str(a).strip()}
    diags: List[SectionDiagnostic] = []
    for left, right in CONFLICTING_PSECT_PAIRS:
        if left in norm and right in norm:
            diags.append(
                SectionDiagnostic(
                    flag="E",
                    message=f"Conflicting {directive} attributes: {left} and {right}",
                )
            )
    if existing_attrs is not None:
        prev = {str(a).strip().upper() for a in existing_attrs if str(a).strip()}
        if norm and prev:
            for left, right in CONFLICTING_PSECT_PAIRS:
                if (left in norm and right in prev) or (right in norm and left in prev):
                    diags.append(
                        SectionDiagnostic(
                            flag="E",
                            message=f"Conflicting {directive} redeclaration attributes: {left} vs {right}",
                        )
                    )
    return diags


class SectionStack:
    def __init__(self, max_depth: int = MAX_SECTION_STACK_DEPTH) -> None:
        self.max_depth = max_depth
        self._stack: List[tuple[str, int]] = []

    def __len__(self) -> int:
        return len(self._stack)

    def push(self, section_name: str, pc: int, has_operand: bool = False) -> List[SectionDiagnostic]:
        diags: List[SectionDiagnostic] = []
        if has_operand:
            diags.append(SectionDiagnostic(flag="E", message="Unexpected operand for .SAVE"))
        if len(self._stack) >= self.max_depth:
            diags.append(
                SectionDiagnostic(
                    flag="Q",
                    message=f"Section stack overflow (.SAVE depth > {self.max_depth})",
                )
            )
            return diags
        self._stack.append((section_name, pc))
        return diags

    def pop(self, has_operand: bool = False) -> tuple[Optional[tuple[str, int]], List[SectionDiagnostic]]:
        diags: List[SectionDiagnostic] = []
        if has_operand:
            diags.append(SectionDiagnostic(flag="E", message="Unexpected operand for .RESTORE"))
        if not self._stack:
            diags.append(SectionDiagnostic(flag="E", message="Unmatched .RESTORE"))
            return None, diags
        return self._stack.pop(), diags


class AssemblyTracker:
    def __init__(self, initial_section: str = DEFAULT_SECTION_NAME) -> None:
        self.current_section: str = initial_section
        self.sections: Dict[str, SectionState] = {
            initial_section: SectionState(name=initial_section, kind="PSECT", pc=0)
        }
        self.symbols: Dict[str, SymbolRecord] = {}
        self.relocations: List[Dict[str, object]] = []
        self.line_offsets: Dict[tuple[str, int], int] = {}

    def enter_section(self, kind: str, raw_args: str = "", line: int = 0) -> SectionState:
        first_tok = raw_args.split(",", 1)[0].strip() if raw_args else ""
        name = default_section_name(kind, first_tok)
        kind_u = (kind or "PSECT").upper()
        sec = self.sections.get(name)
        if sec is None:
            sec = SectionState(
                name=name,
                kind=kind_u,
                pc=0,
                attrs={
                    "alloc": "OVR" if kind_u == "ASECT" else "CON",
                    "reloc": "ABS" if kind_u == "ASECT" else "REL",
                    "line": line,
                },
            )
            self.sections[name] = sec
        self.current_section = name
        return sec

    def declare_binding(self, symbol: str, binding: str, line: int) -> SymbolRecord:
        sym = symbol.strip()
        binding_u = binding.upper()
        rec = self.symbols.get(sym)
        if rec is None:
            rec = SymbolRecord(
                name=sym,
                section=self.current_section,
                line=line,
                binding=binding_u,
            )
            self.symbols[sym] = rec
        else:
            if rec.binding in {"GLOBAL", "WEAK"} and binding_u in {"GLOBAL", "WEAK"} and rec.binding != binding_u:
                rec.conflict = True
            if binding_u == "GLOBAL":
                rec.binding = "GLOBAL"
            elif rec.binding == "LOCAL":
                rec.binding = binding_u
        return rec

    def define_label(
        self,
        symbol: str,
        line: int,
        double_colon: bool = False,
        value: Optional[int] = None,
    ) -> SymbolRecord:
        sym = symbol.strip()
        rec = self.symbols.get(sym)
        if rec is None:
            rec = SymbolRecord(
                name=sym,
                section=self.current_section,
                line=line,
                binding="GLOBAL" if double_colon else "LOCAL",
                value=value,
                defined=True,
                double_colon=double_colon,
            )
            self.symbols[sym] = rec
        else:
            rec.defined = True
            if double_colon:
                rec.double_colon = True
                if rec.binding == "LOCAL":
                    rec.binding = "GLOBAL"
            if rec.section in {DEFAULT_SECTION_NAME, CSECT_DEFAULT_NAME}:
                rec.section = self.current_section
            if value is not None:
                rec.value = value
        return rec

    def record_line_pc(self, line: int, pc: int, section: Optional[str] = None) -> None:
        sec_name = section or self.current_section
        self.line_offsets[(sec_name, line)] = pc
        sec = self.sections.get(sec_name)
        if sec is not None:
            sec.pc = pc

    def add_reloc(self, symbol: str, line: int, offset: int = 0) -> None:
        self.relocations.append({
            "section": self.current_section,
            "line": line,
            "offset": offset,
            "symbol": symbol,
        })

    def globals_list(self) -> List[Dict[str, object]]:
        exported = [
            rec for rec in self.symbols.values()
            if rec.binding in {"GLOBAL", "WEAK"}
        ]
        exported.sort(key=lambda r: r.name)
        return [
            {
                "symbol": r.name,
                "section": r.section,
                "line": r.line,
                "binding": r.binding,
                "double_colon": r.double_colon,
            }
            for r in exported
        ]

    def sorted_relocations(self) -> List[Dict[str, object]]:
        return sorted(
            self.relocations,
            key=lambda r: (r["section"], r["line"], r["offset"], r["symbol"]),
        )
