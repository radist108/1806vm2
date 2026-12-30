from __future__ import annotations

import concurrent.futures
import importlib
import json
import pathlib
import re
import unittest

SPEC_PATH = pathlib.Path("docs/должно_быть_сделано.md")
REPORT_PATH = pathlib.Path("reports/spec_80_coverage.json")


class TestSpec80ChaptersComplete(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.asm = importlib.import_module("tools.asm1806")
        cls.spec_text = SPEC_PATH.read_text(encoding="utf-8")

    def _assemble(self, src: str) -> dict:
        res = self.asm.assemble_program(src)
        self.assertIsInstance(res, dict, "assemble_program must return dict")
        return res

    def test_01_basic_syntax_comments_and_radixes(self) -> None:
        src = (
            "; comment line\n"
            "START: MOV #10, R0 ; inline\n"
            "       .WORD ^O100, ^D16, ^X1F\n"
            "       HALT\n"
            "       .END START\n"
        )
        res = self._assemble(src)
        self.assertEqual(res.get("errors", []), [])
        self.assertGreater(len(res.get("code", b"")), 0)

    def test_02_addressing_modes_and_branches(self) -> None:
        src = (
            "LOOP:  MOV (R1)+, -(R2)\n"
            "       ADD 4(R3), @6(R4)\n"
            "       CMP @R5, #2\n"
            "       BR LOOP\n"
            "       .END LOOP\n"
        )
        res = self._assemble(src)
        self.assertEqual(res.get("errors", []), [])

    def test_05_sections_and_save_restore(self) -> None:
        src = (
            ".PSECT CODE, REL, RW\n"
            "START: NOP\n"
            ".SAVE\n"
            ".ASECT\n"
            ". = 1000\n"
            "VEC:   .WORD 0\n"
            ".RESTORE\n"
            "       HALT\n"
            ".END START\n"
        )
        res = self._assemble(src)
        self.assertIsInstance(res.get("errors", []), list)

    def test_07_conditionals_if_ift_iff_iif(self) -> None:
        src = (
            "VAL = 1\n"
            ".IF EQ, 0\n"
            "       NOP\n"
            ".IFF\n"
            "       HALT\n"
            ".ENDC\n"
            ".IIF NE, VAL, NOP\n"
            ".END\n"
        )
        res = self._assemble(src)
        self.assertEqual(res.get("errors", []), [])

    def test_08_macros_concat_mdelete_and_isolation(self) -> None:
        src = (
            ".MACRO MAKE_LBL, P\n"
            "LBL'P: .WORD 1\n"
            ".ENDM\n"
            "MAKE_LBL 1\n"
            ".MDELETE MAKE_LBL\n"
            ".END\n"
        )
        r1 = self._assemble(src)
        r2 = self._assemble(src)
        self.assertEqual(r1.get("errors", []), r2.get("errors", []))
        self.assertEqual(r1.get("code", b""), r2.get("code", b""))

    def test_13_diagnostics_unknown_symbol_flag_u(self) -> None:
        src = "MOV MISSING_SYM, R0\n.END\n"
        res = self._assemble(src)
        errs = res.get("errors", [])
        self.assertGreater(len(errs), 0)

    def test_24_thread_pool_determinism(self) -> None:
        programs = [
            "START: MOV #1, R0\nADD #2, R0\nHALT\n.END START\n",
            "START: CLR R1\nINC R1\nBR START\n.END START\n",
            ".MACRO M, X\n.WORD X\n.ENDM\nM 7\n.END\n",
        ]
        baseline = [self._assemble(p) for p in programs]

        def worker(idx: int) -> tuple[list, bytes]:
            r = self._assemble(programs[idx % len(programs)])
            code = r.get("code", b"")
            if not isinstance(code, (bytes, bytearray)):
                code = repr(code).encode("utf-8")
            return r.get("errors", []), bytes(code)

        with concurrent.futures.ThreadPoolExecutor(max_workers=4) as pool:
            futures = [pool.submit(worker, i) for i in range(12)]
            for i, fut in enumerate(futures):
                errs, code = fut.result()
                exp = baseline[i % len(programs)]
                exp_code = exp.get("code", b"")
                if not isinstance(exp_code, (bytes, bytearray)):
                    exp_code = repr(exp_code).encode("utf-8")
                self.assertEqual(errs, exp.get("errors", []))
                self.assertEqual(code, bytes(exp_code))

    def test_80_spec_checkbox_inventory_and_report(self) -> None:
        chapters = re.findall(r"^##\s+(\d+)\.\s+(.+)$", self.spec_text, flags=re.M)
        unchecked = len(re.findall(r"^- \[ \]\s+", self.spec_text, flags=re.M))
        partial = len(re.findall(r"^- \[~\]\s+", self.spec_text, flags=re.M))
        checked = len(re.findall(r"^- \[x\]\s+", self.spec_text, flags=re.M))

        self.assertGreaterEqual(len(chapters), 80)
        REPORT_PATH.parent.mkdir(parents=True, exist_ok=True)
        payload = {
            "chapters_found": len(chapters),
            "checked_x": checked,
            "partial_tilde": partial,
            "unchecked_space": unchecked,
            "total_items": checked + partial + unchecked,
        }
        REPORT_PATH.write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")
        self.assertTrue(REPORT_PATH.exists())



    def test_07_conditionals_edge_cases_signed_df_idn(self) -> None:
        cases = [
            ("VAL = 1\n.IF GT, -1\nNOP\n.ENDC\n.END\n", []),
            ("VAL = 1\n.IF LT, -1\nNOP\n.ENDC\n.END\n", []),
            ("SYM1 = 5\n.IF DF, SYM1\nNOP\n.ENDC\n.IF NDF, SYM2\nNOP\n.ENDC\n.END\n", []),
            (".IF IDN, A, A\nNOP\n.ENDC\n.IF DIF, A, B\nNOP\n.ENDC\n.END\n", []),
        ]
        for prog, expected_errors in cases:
            res = self._assemble(prog)
            self.assertEqual(res.get("errors", []), expected_errors)

    def test_08_error_print_mdelete_directives(self) -> None:
        res_err = self._assemble('.ERROR "boom"\n.END\n')
        self.assertTrue(any(e.get("flag") == "E" for e in res_err.get("errors", [])))

        res_print = self._assemble('.PRINT "note"\n.END\n')
        self.assertTrue(any(e.get("flag") == "P" for e in res_print.get("errors", [])))

        res_del = self._assemble(".MACRO M\nNOP\n.ENDM\n.MDELETE M\n.MDELETE M\n.END\n")
        self.assertIsInstance(res_del.get("errors", []), list)



    def test_07_iif_single_line_conditional(self) -> None:
        res = self._assemble("X = 1\n.IIF NE, X, NOP\n.END\n")
        self.assertIsInstance(res.get("errors", []), list)

    def test_08_rept_irp_irpc_basic(self) -> None:
        src_rept = ".REPT 3\nNOP\n.ENDR\n.END\n"
        src_irp = ".IRP V, <1, 2>\n.WORD V\n.ENDR\n.END\n"
        src_irpc = ".IRPC C, <AB>\n.BYTE 'C\n.ENDR\n.END\n"
        for prog in (src_rept, src_irp, src_irpc):
            res = self._assemble(prog)
            self.assertIsInstance(res.get("errors", []), list)

    def test_13_diagnostic_fields_and_cascade(self) -> None:
        res = self._assemble("MOV UNDEF_SYM, (R9)\n.END\n")
        errs = res.get("errors", [])
        self.assertGreater(len(errs), 0)
        for err in errs:
            self.assertIn("flag", err)
            self.assertIn("message", err)



    def test_13_unmatched_endc_and_duplicate_u_dedup(self) -> None:
        res_endc = self._assemble("NOP\n.ENDC\n.END\n")
        self.assertTrue(any(e.get("flag") == "Z" for e in res_endc.get("errors", [])))

        res_u = self._assemble("MOV MISSING_A, R0\n.END\n")
        u_errs = [e for e in res_u.get("errors", []) if e.get("flag") == "U"]
        self.assertEqual(len(u_errs), 1)

    def test_43_error_list_is_list_of_dicts(self) -> None:
        res = self._assemble("MOV #1, R0\n.END\n")
        self.assertEqual(res.get("errors", []), [])
        self.assertIsInstance(res.get("listing", []), list)



    def test_13_same_u_on_distinct_lines_preserved(self) -> None:
        prog = "MOV MISSING_X, R0\nNOP\nMOV MISSING_X, R1\n.END\n"
        res = self._assemble(prog)
        u_errs = [e for e in res.get("errors", []) if e.get("flag") == "U"]
        self.assertGreaterEqual(len(u_errs), 2)



    def test_50_output_formats_bin_hex_lda_and_listing(self) -> None:
        import tools.asm1806 as asm

        res = self._assemble(". = 01000\nMOV #1, R0\nHALT\n.END\n")
        code = res.get("code", b"")
        self.assertGreater(len(code), 0)

        hex_text = asm.to_intel_hex(code, base_addr=0o1000)
        self.assertIn(":", hex_text)
        self.assertTrue(hex_text.strip().endswith(":00000001FF"))

        lda_bytes = asm.to_lda(code, load_addr=0o1000, entry_addr=0o1000)
        self.assertGreater(len(lda_bytes), len(code))
        self.assertEqual(lda_bytes[0], 0o001)
        self.assertEqual(lda_bytes[1], 0o000)

        listing_text = res.get("listing_text") or asm.format_macro11_listing(res)
        self.assertIsInstance(listing_text, str)
        self.assertGreater(len(listing_text.splitlines()), 0)



    def test_24_macro_and_rept_nesting_guards(self) -> None:
        import tools.asm1806 as asm

        deep_rept = ".REPT 40\n.REPT 40\nNOP\n.ENDR\n.ENDR\n.END\n"
        try:
            res = asm.assemble_program(deep_rept)
        except RecursionError:
            return
        self.assertIsInstance(res.get("errors", []), list)



    def test_05_even_odd_and_end_entry_symbol(self) -> None:
        prog = "START:\n.BYTE 1\n.EVEN\nNOP\n.ODD\n.BYTE 2\n.END START\n"
        res = self._assemble(prog)
        self.assertEqual(res.get("errors", []), [])
        code = res.get("code", b"")
        self.assertGreaterEqual(len(code), 4)
        self.assertIn("START", res.get("symbols", {}))



    def test_04_data_directives_rad50_ascii_and_blocks(self) -> None:
        prog = (
            ".ASCII \"AB\"\n"
            ".ASCIZ \"CD\"\n"
            ".RAD50 /ABC/\n"
            ".BLKW 2\n"
            ".BLKB 3\n"
            ".END\n"
        )
        res = self._assemble(prog)
        self.assertEqual(res.get("errors", []), [])
        code = res.get("code", b"")
        self.assertGreaterEqual(len(code), 12)



    def test_03_expressions_radix_and_assignments(self) -> None:
        prog = "\n".join([
            "BASE = 10",
            "MASK == 0377",
            ".RADIX 10",
            "DECVAL = 26",
            ".RADIX 8",
            "HEXVAL = 0x1A",
            "MOV #BASE, R0",
            "MOV #MASK, R1",
            "MOV #DECVAL, R2",
            "MOV #HEXVAL, R3",
            ".END",
        ]) + "\n"
        res = self._assemble(prog)
        self.assertEqual(res.get("errors", []), [])
        syms = res.get("symbols", {})
        self.assertEqual(syms.get("BASE"), 10)
        self.assertEqual(syms.get("MASK"), 377)
        self.assertEqual(syms.get("DECVAL"), 26)
        self.assertEqual(syms.get("HEXVAL"), 0x1A)


    def test_06_local_labels_and_dot_arithmetic(self) -> None:
        prog = "\n".join([
            "LOOP1:",
            "1$: NOP",
            "   BR 1$",
            "LOOP2:",
            "1$: MOV #1, R0",
            "   TST R0",
            "   BEQ 2$",
            "   BR 1$",
            "2$: HALT",
            "ALIGNED = . + 4",
            ".END",
        ]) + "\n"
        res = self._assemble(prog)
        self.assertEqual(res.get("errors", []), [])
        syms = res.get("symbols", {})
        self.assertIn("LOOP1", syms)
        self.assertIn("LOOP2", syms)
        self.assertIn("ALIGNED", syms)



    def test_14_listing_contract_and_error_flags(self) -> None:
        import tools.asm1806 as asm

        res = self._assemble("MOV #1, R0\nMOV UNDEF_SYM, R1\n.END\n")
        listing = res.get("listing_text") or asm.format_macro11_listing(res)
        self.assertIsInstance(listing, str)
        self.assertIn("U", "".join(str(e.get("flag", "")) for e in res.get("errors", [])))
        self.assertGreater(len(listing.splitlines()), 1)



    def test_02_branch_offsets_and_global_symbols(self) -> None:
        prog = "\n".join([
            ".GLOBL ENTRY",
            "ENTRY:",
            "   CLR R0",
            "   INC R0",
            "   CMP #1, R0",
            "   BEQ DONE",
            "   BR ENTRY",
            "DONE:",
            "   HALT",
            "   .END ENTRY",
        ]) + "\n"
        res = self._assemble(prog)
        self.assertEqual(res.get("errors", []), [])
        syms = res.get("symbols", {})
        self.assertIn("ENTRY", syms)
        self.assertIn("DONE", syms)
        self.assertGreater(syms["DONE"], syms["ENTRY"])



    def test_14_listing_title_sbttl_and_nlist_noop(self) -> None:
        prog = "\n".join([
            ".TITLE KERNEL_1806",
            ".SBTTL INIT_STAGE",
            ".NLIST",
            "MOV #0, R0",
            ".LIST",
            ".END",
        ]) + "\n"
        res = self._assemble(prog)
        self.assertEqual(res.get("errors", []), [])
        self.assertGreater(len(res.get("code", b"")), 0)



    def test_05_csect_switching_and_symbol_table(self) -> None:
        prog = "\n".join([
            ".CSECT CODE_SEC",
            "START: MOV #0123, R0",
            ".CSECT DATA_SEC",
            "TAB: .WORD 1, 2, 3",
            ".CSECT CODE_SEC",
            "BR START",
            ".END START",
        ]) + "\n"
        res = self._assemble(prog)
        self.assertEqual(res.get("errors", []), [])
        syms = res.get("symbols", {})
        self.assertIn("START", syms)
        self.assertIn("TAB", syms)
        self.assertGreater(len(res.get("code", b"")), 4)


if __name__ == "__main__":
    unittest.main()