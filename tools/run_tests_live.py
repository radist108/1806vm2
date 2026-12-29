from __future__ import annotations

import io
import sys
import time
import unittest
from collections import OrderedDict


def iter_tests(suite: unittest.TestSuite) -> list[unittest.TestCase]:
    out: list[unittest.TestCase] = []
    for item in suite:
        if isinstance(item, unittest.TestSuite):
            out.extend(iter_tests(item))
        else:
            out.append(item)
    return out


def pct(done_count: int, total: int) -> str:
    if total <= 0:
        return "100.0%"
    return f"{(done_count * 100.0) / total:.1f}%"


def group_by_class(tests: list[unittest.TestCase]) -> list[tuple[type, list[unittest.TestCase]]]:
    groups: OrderedDict[type, list[unittest.TestCase]] = OrderedDict()
    for test in tests:
        groups.setdefault(type(test), []).append(test)
    return list(groups.items())


def main() -> int:
    loader = unittest.TestLoader()
    suite = loader.discover("tests", pattern="test_*.py")
    tests = iter_tests(suite)
    total = len(tests)
    groups = group_by_class(tests)

    ok = fail = err = skip = 0
    done = 0
    t_all = time.perf_counter()

    for cls, cls_tests in groups:
        cls_suite = unittest.TestSuite(cls_tests)
        t0 = time.perf_counter()
        buf = io.StringIO()
        res = unittest.TextTestRunner(stream=buf, verbosity=0).run(cls_suite)
        dt = time.perf_counter() - t0

        failed_ids = {t.id(): tb for t, tb in res.failures}
        error_ids = {t.id(): tb for t, tb in res.errors}
        skipped_ids = {t.id(): reason for t, reason in res.skipped}

        per_test_dt = dt / max(len(cls_tests), 1)
        for test in cls_tests:
            done += 1
            full_id = test.id()
            if full_id in error_ids:
                status = "ERROR"
                err += 1
            elif full_id in failed_ids:
                status = "FAIL"
                fail += 1
            elif full_id in skipped_ids:
                status = "SKIP"
                skip += 1
            else:
                status = "OK"
                ok += 1

            print(
                f"[{done}/{total}] {full_id} -> {status} ({pct(done, total)}, {per_test_dt:.2f}s)",
                flush=True,
            )
            if full_id in failed_ids:
                print(failed_ids[full_id], flush=True)
            if full_id in error_ids:
                print(error_ids[full_id], flush=True)

    total_dt = time.perf_counter() - t_all
    print(
        f"\nSUMMARY: {ok} OK, {fail} FAIL, {err} ERROR, {skip} SKIP "
        f"(total={total}, 100.0%, elapsed={total_dt:.2f}s)",
        flush=True,
    )
    return 1 if (fail or err) else 0


if __name__ == "__main__":
    sys.exit(main())
