import hashlib
import importlib
import json
import pathlib
import unittest

FIXTURE_PATH = pathlib.Path("tests/fixtures/lzk_directives_50x17_distinct.json")
REPORT_PATH = pathlib.Path("reports/lzk_directives_distinct_report.json")

class TestLzkDirectivesDistinctMatrix(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.asm = importlib.import_module("tools.asm1806")
        cls.data = json.loads(FIXTURE_PATH.read_text(encoding="utf-8"))

    def test_850_distinct_cases_and_determinism(self):
        cases = self.data["cases"]
        self.assertEqual(len(cases), 850)

        by_item = {}
        for c in cases:
            by_item.setdefault(c["item_id"], []).append(c["source"])
        for item_id, srcs in by_item.items():
            self.assertEqual(len(srcs), 50, f"{item_id} != 50")
            self.assertEqual(len(set(srcs)), 50, f"{item_id} has duplicate sources")

        results = []
        for c in cases:
            r1 = self.asm.assemble_program(c["source"])
            r2 = self.asm.assemble_program(c["source"])
            e1 = r1.get("errors", []) if isinstance(r1, dict) else []
            e2 = r2.get("errors", []) if isinstance(r2, dict) else []
            code1 = r1.get("code", b"") if isinstance(r1, dict) else b""
            code2 = r2.get("code", b"") if isinstance(r2, dict) else b""
            lst1 = r1.get("listing_text", "") if isinstance(r1, dict) else ""
            lst2 = r2.get("listing_text", "") if isinstance(r2, dict) else ""

            c1 = code1 if isinstance(code1, (bytes, bytearray)) else repr(code1).encode("utf-8")
            c2 = code2 if isinstance(code2, (bytes, bytearray)) else repr(code2).encode("utf-8")
            deterministic = (e1 == e2) and (c1 == c2) and (lst1 == lst2)
            self.assertTrue(deterministic, f"Non-deterministic: {c['case_id']}")

            flags = {str(err.get("flag", "")).upper() for err in e1 if isinstance(err, dict)}
            if c["expected_status"] == "error":
                case_ok = len(e1) > 0
            elif c["expected_status"] == "ok_or_diag":
                case_ok = True
            elif c["item_id"] == "PRINT" and c["kind"] == "positive":
                case_ok = "P" in flags
            elif c["item_id"] == "ERROR" and c["kind"] == "positive":
                case_ok = "E" in flags
            else:
                case_ok = len(e1) == 0

            results.append({
                "case_id": c["case_id"],
                "item_id": c["item_id"],
                "kind": c["kind"],
                "expected_status": c["expected_status"],
                "ok": case_ok,
                "error_count": len(e1),
                "code_len": len(c1),
                "code_sha256": hashlib.sha256(c1).hexdigest()[:16],
                "listing_sha256": hashlib.sha256(lst1.encode("utf-8")).hexdigest()[:16],
                "first_error": e1[0] if e1 else None,
            })

        REPORT_PATH.write_text(
            json.dumps({"total": len(results), "results": results}, ensure_ascii=False, indent=2),
            encoding="utf-8",
        )
        self.assertTrue(REPORT_PATH.exists())

if __name__ == "__main__":
    unittest.main()
