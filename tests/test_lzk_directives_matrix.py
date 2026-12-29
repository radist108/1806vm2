import importlib
import json
import pathlib
import unittest

DIRECTIVE_CASES = [
    {"id": "MDELETE", "category": "macros", "source": ".MACRO FOO\n.NOP\n.ENDM\n.MDELETE FOO\n.END\n"},
    {"id": "ERROR", "category": "macros", "source": '.ERROR "boom"\n.END\n'},
    {"id": "PRINT", "category": "macros", "source": '.PRINT "note"\n.END\n'},
    {"id": "RAD50", "category": "data", "source": '.RAD50 /ABC/\n.END\n'},
    {"id": "PACKED", "category": "data", "source": '.PACKED "AB"\n.END\n'},
    {"id": "ODD", "category": "data", "source": ".BYTE 1\n.ODD\n.WORD 2\n.END\n"},
    {"id": "ASECT", "category": "sections", "source": ".ASECT\n.=.+100\n.END\n"},
    {"id": "SAVE", "category": "sections", "source": ".SAVE\n.END\n"},
    {"id": "RESTORE", "category": "sections", "source": ".SAVE\n.RESTORE\n.END\n"},
    {"id": "WEAK", "category": "symbols", "source": ".WEAK EXT_SYM\n.END\n"},
    {"id": "IIF", "category": "conditionals", "source": ".IIF EQ, 0, .NOP\n.END\n"},
    {"id": "MACRO_CONCAT", "category": "macro_ops", "source": ".MACRO DEF P\nLBL'P: .NOP\n.ENDM\nDEF 1\n.END\n"},
    {"id": "MACRO_KWARGS", "category": "macro_ops", "source": ".MACRO DEF A=1\n.WORD A\n.ENDM\nDEF A=2\n.END\n"},
    {"id": "REM", "category": "misc", "source": ".REM *\nblock comment\n*\n.END\n"},
    {"id": "CROSS_NOCROSS", "category": "misc", "source": ".NOCROSS\n.CROSS\n.END\n"},
    {"id": "ENABL_DSABL", "category": "misc", "source": ".ENABL AMA\n.DSABL AMA\n.END\n"},
    {"id": "LIST_NLIST_EXT", "category": "listing", "source": ".NLIST BIN,ME\n.LIST BIN,ME\n.END\n"},
]


class TestLzkDirectivesMatrix(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.asm = importlib.import_module("tools.asm1806")

    def test_directives_matrix_and_save_baseline(self):
        results = []
        for case in DIRECTIVE_CASES:
            res = self.asm.assemble_program(case["source"])
            errors = res.get("errors", []) if isinstance(res, dict) else []
            code = res.get("code", b"") if isinstance(res, dict) else b""
            listing = res.get("listing_text", "") if isinstance(res, dict) else ""
            entry = {
                "id": case["id"],
                "category": case["category"],
                "ok": len(errors) == 0,
                "error_count": len(errors),
                "errors": errors[:5],
                "code_len": len(code) if hasattr(code, "__len__") else 0,
                "has_listing": bool(listing),
            }
            results.append(entry)

        out_path = pathlib.Path("reports/lzk_directives_cases.json")
        out_path.write_text(
            json.dumps({"cases": results}, ensure_ascii=False, indent=2),
            encoding="utf-8",
        )
        self.assertEqual(len(results), len(DIRECTIVE_CASES))
        self.assertTrue(out_path.exists())


if __name__ == "__main__":
    unittest.main()
