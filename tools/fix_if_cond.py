from pathlib import Path

p = Path(r"C:\1806VM2\sym_cond_1806.py")
src = p.read_text(encoding="utf-8")

old = """        if up.startswith(".IFEQ") or up.startswith(".IFNE") or up.startswith(".IF"):
            is_ne = up.startswith(".IFNE")
            parts = txt.split(None, 1)
            expr = parts[1] if len(parts) > 1 else "0"
            parent_act = _is_active()
            if parent_act:
                val, err = _eval_simple_expr(expr, syms.values, dot)
                if err:
                    syms.errors.append(f"line {it.line_no}: {err}")
                    cond = False
                else:
                    cond = (val != 0) if is_ne else (val == 0)
            else:
                cond = False
            cond_stack.append(CondFrame(parent_act and cond, parent_act and cond, parent_act, it.line_no))
            continue"""

new = """        if up.startswith((".IFEQ", ".IFNE", ".IF")):
            parts = txt.split(None, 1)
            kw = parts[0].upper()
            expr = parts[1] if len(parts) > 1 else "0"
            parent_act = _is_active()
            if parent_act:
                val, err = _eval_simple_expr(expr, syms.values, dot)
                if err:
                    syms.errors.append(f"line {it.line_no}: {err}")
                    cond = False
                elif kw == ".IFEQ":
                    cond = (val == 0)
                elif kw == ".IFNE":
                    cond = (val != 0)
                else:
                    cond = (val != 0)
            else:
                cond = False
            cond_stack.append(CondFrame(parent_act and cond, parent_act and cond, parent_act, it.line_no))
            continue"""

assert old in src, "old .IF block not found"
p.write_text(src.replace(old, new, 1), encoding="utf-8")
print("FIXED .IF BRANCH")
