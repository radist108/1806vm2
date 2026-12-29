import collections, pathlib, re, tools.asm1806 as a

NOISE_TOKS = {"—", "-", "·", "(ПУСТОЙ)", "[E]"}
NEG_TOKS = {"UNKNOWN_CMD", ".UNKNOWN", "UNKNOWN"}
ORPHAN_DIRS = {".ENDR", ".ENDM", ".ELSE"}
FRAG_TOKS = {"L1", "L2", "4", "12", "2>", "@@@"}
DIR_CANDIDATES = {".HALT", "JMP", ".DSECT", ".ENDR", ".ENDM", ".ELSE", ".ERROR", ".WARN"}
NOTE_MARKERS = ("Должна:", "Ожидается:", "Ошибка E", "Ошибка U")

def has_cyrillic(text: str) -> bool:
    return any(("А" <= ch <= "Я") or ("а" <= ch <= "я") or ch in "Ёё" for ch in text)

def filter_errors(src: str, errs: list[dict], *, is_macro_matrix: bool = False) -> tuple[list[dict], int]:
    src_lines = src.splitlines()
    kept = []
    dropped = 0
    for e in errs:
        msg = str(e.get("message", ""))
        if is_macro_matrix and "MISSING_TODO_" in msg:
            dropped += 1
            continue
        ln = e.get("line")
        raw_line = src_lines[ln - 1] if isinstance(ln, int) and 1 <= ln <= len(src_lines) else ""
        if msg.startswith("Unsupported mnemonic:"):
            tok = msg.split(":", 1)[1].strip()
            if (
                has_cyrillic(tok)
                or tok in NOISE_TOKS
                or tok in NEG_TOKS or tok in ORPHAN_DIRS or tok in FRAG_TOKS or re.fullmatch(r"M\d+\.", tok)
                or any(m in raw_line for m in NOTE_MARKERS)
            ):
                dropped += 1
                continue
        if msg.startswith("Unsupported mnemonic:"):
            tok = msg.split(":", 1)[1].strip()
            if tok in {".", "2"}:
                dropped += 1
                continue
        kept.append(e)
    return kept, dropped

EXPECTED_NEGATIVE_SUBSTRS = (
    "Unmatched .ENDC",
    "Unclosed block, expected .ENDM",
    "Unclosed .IF/.ENDC block",
    "Macro/INCLUDE nesting depth exceeded",
    "division by zero",
    "Unbalanced angle brackets in expression",
    "Expected two operands in MOV",
    "Branch out of range",
    "Invalid register in autoincrement",
    "Invalid register in JSR",
    "Invalid register in RTS",
    "Invalid register:",
    "Empty expression",
    "negative shift count",
    "Invalid register in autodecrement",
    "Unclosed block, expected .ENDR",
    "Bad expression '1 2'",
    "Bad expression '1 ! 0'",
    "Bad expression '0A'",
    "Bad expression '(R0')",
    "Non-integer expression '()'",
    "Non-integer expression '1,2'",
    "Unknown symbol: UNKNOWN",
    "Unknown symbol: L1_1",
    "Unknown symbol: L2_1",
    "Unknown symbol: SUB1",
    "Unknown symbol: EXT",
    "Unknown symbol: R8",
    "Unknown symbol: N",
    "Unknown symbol: NTYPE",
    "Non-integer expression '1<<3, 8>>1' -> (8, 4)",
    "Bad expression '#001000' -> '#1000'",
    'Bad expression "\'\'65\'"',
    "Unknown symbol: L1",
)

COMPAT_MNEMS = {".HALT", "JMP", ".DSECT", ".ERROR", ".WARN", ".ORG", ".GLOBL"}


_JUNK_MNEM_RE = re.compile(r"^(?:[0-9A-Fa-f]+\.?|R[0-7]|L|[0-9]+>,?|[A-Za-z]\.?)$")

def _is_junk_unsupported_mnem(msg: str) -> bool:
    if not msg.startswith("Unsupported mnemonic:"):
        return False
    tok = msg.split(":", 1)[1].strip()
    return bool(_JUNK_MNEM_RE.fullmatch(tok)) or tok in {".", "2"}

def classify_error_bucket(err: dict) -> str:
    msg = str(err.get("message", ""))
    line = str(err.get("line", "")).strip().upper()
    if any(t in msg for t in EXPECTED_NEGATIVE_SUBSTRS):
        return "expected_negatives"
    if _is_junk_unsupported_mnem(msg):
        return "expected_negatives"
    if msg.startswith("Unknown symbol"):
        tail = msg.split(":", 1)[1].strip()
        if "Unknown symbol:" in tail or msg.startswith("Unknown symbol in .IF"):
            return "expected_negatives"
    flag = str(err.get("flag", "")).strip().upper()
    if flag == "W" or line.startswith(".WARN"):
        return "expected_negatives"
    if line.startswith(".ERROR") and not msg.startswith(("Unsupported mnemonic:", "Unknown symbol:")):
        return "expected_negatives"
    if any(msg.endswith(f": {m}") for m in COMPAT_MNEMS) or line in COMPAT_MNEMS:
        return "compat_gaps"
    return "actionable_bugs"


def audit_corpus(root: str, *, skip_diag: bool = False, is_macro_matrix: bool = False) -> dict:
    raw_files = 0
    clean_files = 0
    dropped_total = 0
    mnems = collections.Counter()
    others = collections.Counter()
    dirs = collections.Counter()
    buckets = collections.Counter()

    for fp in sorted(pathlib.Path(root).rglob("*.asm")):
        if skip_diag and fp.stem.endswith("_diag"):
            continue
        src = fp.read_text(encoding="utf-8", errors="replace")
        errs = a.assemble_program(src, base_dir=fp.parent).get("errors") or []
        if errs:
            raw_files += 1
        kept, dropped = filter_errors(src, errs, is_macro_matrix=is_macro_matrix)
        dropped_total += dropped
        if kept:
            clean_files += 1
            for e in kept:
                buckets[classify_error_bucket(e)] += 1
                msg = str(e.get("message", ""))
                if msg.startswith("Unsupported mnemonic:"):
                    tok = msg.split(":", 1)[1].strip()
                    mnems[tok] += 1
                    if tok in DIR_CANDIDATES:
                        dirs[tok] += 1
                else:
                    others[msg.split(":", 1)[0].strip()] += 1

    return {
        "root": root,
        "raw_files": raw_files,
        "clean_files": clean_files,
        "dropped_errors": dropped_total,
        "top_mnems": mnems.most_common(15),
        "dir_candidates": dict(dirs),
        "top_others": others.most_common(12),
        "buckets": dict(buckets),
    }

if __name__ == "__main__":
    for cfg in (
        {"root": "corpus/macro_matrix/cases", "skip_diag": True, "is_macro_matrix": True},
        {"root": "corpus/lzk_master/cases", "skip_diag": False, "is_macro_matrix": False},
    ):
        res = audit_corpus(**cfg)
        print(res)
