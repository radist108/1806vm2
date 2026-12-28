import re
from typing import Dict, Optional

_TOKEN_RE = re.compile(
    r"\s*(?:(0[xX][0-9a-fA-F]+|0[oO][0-7]+|0[bB][01]+|[0-9]+\.?)"
    r"|([A-Za-z_.$][A-Za-z0-9_.$]*)"
    r"|(<<|>>|&&|\|\||==|!=|<=|>=|[()+\-*/%&|^~<>!])|(.))"
)

class _ExprParser:
    def __init__(self, text: str, symbols: Dict[str, int], dot: int = 0):
        self.tokens = []
        pos = 0
        while pos < len(text):
            m = _TOKEN_RE.match(text, pos)
            if not m:
                raise ValueError("bad expr")
            pos = m.end()
            num, ident, op, bad = m.groups()
            if bad is not None:
                raise ValueError(f"bad char {bad!r}")
            if num is not None:
                self.tokens.append(("NUM", num))
            elif ident is not None:
                self.tokens.append(("ID", ident))
            elif op is not None:
                self.tokens.append(("OP", op))
        self.pos = 0
        self.symbols = symbols
        self.dot = dot

    def peek(self):
        return self.tokens[self.pos] if self.pos < len(self.tokens) else None

    def eat(self):
        tok = self.tokens[self.pos]
        self.pos += 1
        return tok

    def parse(self) -> int:
        val = self.parse_or()
        if self.peek() is not None:
            raise ValueError("trailing tokens")
        return val

    def parse_or(self) -> int:
        v = self.parse_xor()
        while (t := self.peek()) and t == ("OP", "|"):
            self.eat()
            v |= self.parse_xor()
        return v

    def parse_xor(self) -> int:
        v = self.parse_and()
        while (t := self.peek()) and t == ("OP", "^"):
            self.eat()
            v ^= self.parse_and()
        return v

    def parse_and(self) -> int:
        v = self.parse_shift()
        while (t := self.peek()) and t == ("OP", "&"):
            self.eat()
            v &= self.parse_shift()
        return v

    def parse_shift(self) -> int:
        v = self.parse_add()
        while (t := self.peek()) and t[0] == "OP" and t[1] in ("<<", ">>"):
            op = self.eat()[1]
            r = self.parse_add()
            v = (v << r) if op == "<<" else (v >> r)
        return v

    def parse_add(self) -> int:
        v = self.parse_mul()
        while (t := self.peek()) and t[0] == "OP" and t[1] in ("+", "-"):
            op = self.eat()[1]
            r = self.parse_mul()
            v = (v + r) if op == "+" else (v - r)
        return v

    def parse_mul(self) -> int:
        v = self.parse_unary()
        while (t := self.peek()) and t[0] == "OP" and t[1] in ("*", "/"):
            op = self.eat()[1]
            r = self.parse_unary()
            if op == "/":
                if r == 0:
                    raise ZeroDivisionError()
                v = int(v / r)
            else:
                v *= r
        return v

    def parse_unary(self) -> int:
        t = self.peek()
        if t and t[0] == "OP" and t[1] in ("+", "-", "~"):
            op = self.eat()[1]
            v = self.parse_unary()
            if op == "+": return v
            if op == "-": return -v
            return ~v
        return self.parse_primary()

    def parse_primary(self) -> int:
        t = self.peek()
        if not t:
            raise ValueError("unexpected end")
        kind, val = t
        if kind == "OP" and val == "(":
            self.eat()
            v = self.parse_or()
            end = self.peek()
            if not end or end != ("OP", ")"):
                raise ValueError("missing )")
            self.eat()
            return v
        if kind == "NUM":
            self.eat()
            low = val.lower()
            if low.startswith("0x"): return int(val, 16)
            if low.startswith("0o"): return int(val, 8)
            if low.startswith("0b"): return int(val, 2)
            if low.endswith("."): return int(val[:-1], 10)
            return int(val, 8)
        if kind == "ID":
            self.eat()
            if val == ".":
                return self.dot
            if val in self.symbols:
                return self.symbols[val]
            up = val.upper()
            if up in self.symbols:
                return self.symbols[up]
            raise KeyError(val)
        raise ValueError(f"bad token {t}")

def eval_expr_1806(expr: str, symbols: Dict[str, int], dot: int = 0) -> Optional[int]:
    s = expr.strip()
    if not s:
        return None
    try:
        return _ExprParser(s, symbols, dot).parse() & 0xFFFF
    except Exception:
        return None
