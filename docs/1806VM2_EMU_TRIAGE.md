# 1806VM2 - Emulator Backlog Triage

Date: 2026-12-31
Sources: build/mass_corpus_v2/triage/emu_backlog.json, emu/emu_1806.py, build/mass_corpus_v2/valid/

## Key Findings
1. `bytes_even` (`FETCH_MISS_001004`, 120 cases): execution stops at step 3 with `STACK_USED=NO`. Dictionary `program` lookup at `pc` + unconditional `PC = (pc + 2)` indicates a layout/image-loading mismatch around `.ORG 1000` rather than an instruction-semantics bug.
2. `mmio_irq` (`WAIT`, 120 cases): cases reach `WAIT` at step 10 with `UART_WRITTEN=NO`; verify whether fixtures omit IRQ stimulus or handlers skip UART output.
3. `radix_ok` (`BAD_OPERAND`, 98+ in top-5): `v_00012_radix_ok.mac` contains `^B1010`, `^O177`, `^D100`, `#100.`. `read_op` only routes `#`-prefixed operands through `_parse_num`, while `_parse_num_base` falls back to octal `int(t, 8)`.
4. `eis` (`ILLEGAL_OP_DIV/ASH/ASHC`): handlers exist in current `emu/emu_1806.py` (lines 388-479), so backlog entries likely reflect a pre-rewrite snapshot or upstream normalization/arity mismatch. Check `DIV` 32-bit signed dividend construction (lines 419-422).
5. `core` (`ODD_WORD_WRITE_001715`): `write_op` logs the warning and masks `addr &= ~1` (line 239).

## Next Verification Actions
- Run one-case trace for `v_00012_radix_ok.mac` and `v_00005_bytes_even.mac` capturing exact `tok`, `symbols`, and `program` keys.
- Re-generate `emu_backlog.json` against the current `emu/emu_1806.py` rewrite before patching operand parsing.
## Update: Cache TTL & Baseline Verification
- Root cause of ERROR: image_id '...' not found: _load_image_sqlite executed DELETE FROM images WHERE created_at < ? on every read, purging images whose timestamps were older than cache_ttl_sec (86400s).
- Action: remove implicit DELETE from _load_image_sqlite and expose TTL cleanup via purge_expired_images.
- Baseline: data\k1806vm2_images.sqlite3 (19 images, verified HALT on 620d1ff1, ca9be07, 123fa302) remains untouched as the smoke-test reference DB.

## Update: Mass Corpus v2 Smoke (2026-12-31)
- `v_00005_bytes_even.mac` (`021ec782`): `EXIT: HALT` (`steps=15`, `cycles=154`, `R1=001750`, `PSW=000004`, `PC_ALIGN_002042_TO_002044`).
- `v_00012_radix_ok.mac` (`8703781c`): `EXIT: HALT` (`steps=6`, `cycles=25`, `SP=004000`, `R0=000144`, 5x `PC_ALIGN_*` across 4-byte `MOV` strides).
- Note: `PC_ALIGN` fallback in `emu/emu_1806.py` bridges `(pc, pc + 4]` gaps in `listing`-derived `program` maps and needs regression verification against bad jumps before final sign-off.
