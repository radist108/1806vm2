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
