from pathlib import Path
import importlib.util, py_compile, sys, tempfile
import re

ROOT = Path(r"C:\1806VM2")
ASM_PATH = ROOT / "macro11_1806vm2.py"
SUITE_PATH = ROOT / "test_crc_suite.py"

spec = importlib.util.spec_from_file_location("m11", ASM_PATH)
m11 = importlib.util.module_from_spec(spec)
sys.modules["m11"] = m11
spec.loader.exec_module(m11)

BASE_HDR = """\
        .TITLE  CRC_SUITE
        .RADIX  8
POLY_CCITT = 1021
CRC_BITS   = 10
        .INCLUDE "crc_macros.inc"
        .INCLUDE "crc_macros.inc"
"""

def assemble(name: str, src: str):
    with tempfile.TemporaryDirectory() as td:
        f = Path(td) / f"{name}.asm"
        f.write_text(src, encoding="utf-8")
        asm = m11.Macro11Assembler(include_dirs=[ROOT])
        return asm.assemble_files([f])

def crc_step_word(acc: int, word: int, mode_order: int, poly: int = 0o1021, bits: int = 10) -> int:
    hi = (word >> 8) & 0xFF
    lo = word & 0xFF
    seq = (hi, lo) if mode_order == 0 else (lo, hi)
    for b in seq:
        acc = (acc ^ (b & 0xFF)) & 0xFFFF
        for _ in range(bits):
            carry = (acc & 0x8000) != 0
            acc = (acc << 1) & 0xFFFF
            if carry:
                acc ^= poly
    return acc

def main():
    # 1. Эталонные значения CRC для PKT_A = [0o1234, 0o5677]
    pkt = [0o1234, 0o5677]
    ref0 = 0o177777
    ref1 = 0o177777
    for w in pkt:
        ref0 = crc_step_word(ref0, w, 0)
        ref1 = crc_step_word(ref1, w, 1)
    assert ref0 == 0o023642, f"Unexpected MODE_ORDER=0 ref: {oct(ref0)}"
    assert ref1 == 0o150005, f"Unexpected MODE_ORDER=1 ref: {oct(ref1)}"

    # 2. Параметризованная проверка CRC_CHANNELS_TABLE (WIDTH + CRC_ALIGN_PAD)
    for width in (1, 2, 4):
        for pad in (0, 1):
            pad_def = "CRC_ALIGN_PAD = 1\n" if pad else ""
            res_tbl = assemble(
                f"ok_tbl_w{width}_p{pad}",
                BASE_HDR + f"""\
{pad_def}        .=1000
START:  HALT
        .EVEN
        .=2200
        CRC_CHANNELS_TABLE <A, B>, {width}
        .END    START
""",
            )
            assert res_tbl["ok"], f"table w={width} pad={pad} failed: {res_tbl.get('errors')}"
            syms = res_tbl["symbols"]
            expected_stride = (width + 1 + (1 if pad else 0)) * 2
            actual_stride = syms["B_CRC"] - syms["A_CRC"]
            assert actual_stride == expected_stride, (
                f"w={width} pad={pad}: expected stride {expected_stride}, got {actual_stride}"
            )

    # 3. Позитивный прогон с выравниванием и разделением кода/данных/таблиц
    res_ok = assemble("ok_ref", BASE_HDR + """\
CRC_ALIGN_PAD = 1
        .=1000
START:  MOV     #1776, SP
        MOV     #177777, R0
        CRC_STREAM_N A, 2, #PKT_A, R0, R1, R5, R2, POLY_CCITT, CRC_BITS, 0, 7, R4, 2
        MOV     #177777, R0
        CRC_STREAM_N B, 2, #PKT_A, R0, R1, R5, R2, POLY_CCITT, CRC_BITS, 1, 7, R4, 2
        HALT
        .EVEN
        .=2000
PKT_A:  .WORD   1234, 5677
        .EVEN
        .=2200
        CRC_CHANNELS_TABLE <A, B>, 2
        EMIT_CHAN_SET <AB>, CH_, 0
        EMIT_CHAN_SET <>, CH_, 1
        .END    START
""")
    assert res_ok["ok"], f"ok_ref failed: {res_ok.get('errors')}"
    syms = res_ok["symbols"]
    assert syms["B_CRC"] - syms["A_CRC"] == 8, f"Unexpected pad stride: {syms}"

    # 4. Изолированные негативные тесты коллизий (с таблицей каналов -> без шума [U])
    for name, reg_args in [
        ("neg_ov_mode1", "R0, R0, R5, R2, POLY_CCITT, CRC_BITS, 0, 7, R4, 1"),
        ("neg_ov_mode2", "R0, R1, R5, R2, POLY_CCITT, CRC_BITS, 0, 7, R2, 2"),
    ]:
        res = assemble(name, BASE_HDR + f"""\
        .=1000
START:  MOV     #1776, SP
        CRC_STREAM_N A, 1, #PKT_A, {reg_args}
        HALT
        .EVEN
        .=2000
PKT_A:  .WORD   1234
        .EVEN
        .=2200
        CRC_CHANNELS_TABLE <A>, 1
        .END    START
""")
        assert not res["ok"]
        errs = res.get("errors") or []
        overlap_errs = [e for e in errs if e.get("flag") == "E" and "Register overlap" in e.get("message", "")]
        undef_errs = [e for e in errs if e.get("flag") == "U"]
        assert len(overlap_errs) == 1, f"{name}: expected 1 overlap E, got {errs}"
        assert len(undef_errs) == 0, f"{name}: unexpected U errors: {undef_errs}"

    # 5. Отдельный тест на отсутствие таблицы каналов
    res_no_tbl = assemble("neg_no_tbl", BASE_HDR + """\
        .=1000
START:  CRC_STREAM_N A, 1, #PKT_A, R0, R1, R5, R2, POLY_CCITT, CRC_BITS, 0, 7, R4, 2
        HALT
        .EVEN
        .=2000
PKT_A:  .WORD   1234
        .END    START
""")
    assert not res_no_tbl["ok"]
    assert any(e.get("flag") == "U" for e in (res_no_tbl.get("errors") or []))

    # 6. Жизненный цикл .MDELETE
    res_mdel = assemble("neg_mdelete", BASE_HDR + """\
        .=1000
START:  EMIT_CHAN_SET <A>, CH_, 0
        .MDELETE EMIT_CHAN_SET
        EMIT_CHAN_SET <B>, CH_, 0
        HALT
        .END    START
""")
    assert not res_mdel["ok"]

    # 7. Структурная проверка сгенерированного кода и автопоиск эмулятора
    bmap = res_ok.get("bytes") or {}
    entry = syms.get("START", 0o1000)
    assert entry in bmap, f"Entry point {oct(entry)} missing from bytes map"
    code_addrs = [a for a in bmap if entry <= a < 0o2000]
    assert len(code_addrs) >= 16, f"Code section unexpectedly small: {len(code_addrs)} bytes"

    emu_main = ROOT / "emu" / "emu_1806.py"
    assert emu_main.exists(), f"Missing canonical emulator: {emu_main}"
    print(f"Using emulator: {emu_main.relative_to(ROOT)}")

    # 8. ?????? E2E-?????? ????? ??????? ???????? gate_20k + Tools.run_1806
    import asyncio
    if str(ROOT / "scripts") not in sys.path:
        sys.path.insert(0, str(ROOT / "scripts"))
    emu_mod = importlib.import_module("emu.emu_1806")
    asm_mod = importlib.import_module("macros.macroasm_1806")
    core_mod = importlib.import_module("asm1806_core")
    rc4_mod = importlib.import_module("run_corpus4")

    e2e_src = BASE_HDR + """\
CRC_ALIGN_PAD = 1
        .=1000
START:  MOV     #1776, SP
        MOV     #177777, R0
        CRC_STREAM_N A, 2, #PKT_A, R0, R1, R5, R2, POLY_CCITT, CRC_BITS, 0, 7, R4, 2
        MOV     #177777, R0
        CRC_STREAM_N B, 2, #PKT_A, R0, R1, R5, R2, POLY_CCITT, CRC_BITS, 1, 7, R4, 2
        HALT
        .EVEN
        .=2000
PKT_A:  .WORD   1234, 5677
        .EVEN
        .=2200
        CRC_CHANNELS_TABLE <A, B>, 2
        EMIT_CHAN_SET <AB>, CH_, 0
        EMIT_CHAN_SET <>, CH_, 1
        .END    START
"""
    core_res = core_mod.assemble_program(
        e2e_src,
        filename="crc_ref_e2e.asm",
        base_dir=ROOT,
        search_paths=[ROOT],
    )
    core_errs = getattr(core_res, "errors", None) or []
    assert not core_errs, f"assemble_program errors: {core_errs}"

    words = getattr(core_res, "words", None) or []
    assert words, "assemble_program produced no words"
    e2e_syms = dict(getattr(core_res, "symbols", {}) or {})
    origin = int(e2e_syms.get("START", 0o1000)) & 0xFFFF
    start_pos = e2e_src.find("START:")
    prog_src = e2e_src[start_pos:] if start_pos != -1 else e2e_src
    listing_lines = getattr(core_res, "listing", None) or []
    wmap = {int(a) & 0xFFFF: int(w) & 0xFFFF for a, w in words}
    parsed_prog = {}
    for idx, row in enumerate(listing_lines, 1):
        m = re.match(r"^\s*([0-7]{6}):\s*(.+?)\s*$", str(row))
        if not m:
            continue
        addr = int(m.group(1), 8)
        body = m.group(2).split(";", 1)[0].strip()
        if not body or addr not in wmap:
            continue
        if ":" in body:
            _, body = body.split(":", 1)
            body = body.strip()
        parts = body.split(None, 1)
        mnem = parts[0].upper()
        if mnem.startswith(".") or "=" in body:
            continue
        ops = [x.strip() for x in parts[1].split(",")] if len(parts) > 1 and parts[1].strip() else []
        parsed_prog[addr] = (idx, mnem, ops)
    prog = parsed_prog if parsed_prog else rc4_mod.build_program_aligned_to_words(prog_src, e2e_syms, words, origin)
    mem = {int(a) & 0xFFFF: int(w) & 0xFFFF for a, w in words}

    img_id = "crc_ref_e2e"
    img = {
        "origin": origin,
        "symbols": e2e_syms,
        "labels": {str(k).upper(): v for k, v in e2e_syms.items()},
        "program": prog,
        "init_mem": mem,
    }
    emu_mod._IMAGES[img_id] = img
    asm_mod._save_image_sqlite(img_id, img, emu_mod.DEFAULT_CACHE_DB)

    tools = emu_mod.Tools()
    watch_start = oct(e2e_syms.get("A_CRC", 0o2200))[2:]
    out = asyncio.run(
        tools.run_1806(img_id, max_steps=10000, io_out_oct="177566", watch_start_oct=watch_start, watch_words=8)
    )
    assert "ERROR:" not in out, f"run_1806 failed: {out}"
    assert "TIMEOUT" not in out, f"run_1806 timed out:\n{out}"
    print("E2E run_1806 OK for", img_id)
    print(out[:800])

    print("ALL CRC SUITE CHECKS PASSED (static + contracts + reference vectors).")

if __name__ == "__main__":
    main()
