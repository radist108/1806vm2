from __future__ import annotations

import io
import sys
import time
import unittest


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


def main() -> int:
    loader = unittest.TestLoader()
    suite = loader.discover("tests", pattern="test_*.py")
    tests = iter_tests(suite)
    total = len(tests)

    ok = fail = err = skip = 0
    t_all = time.perf_counter()

    for idx, test in enumerate(tests, 1):
        full_id = test.id()
        print(f"[{idx}/{total}] {full_id} ...", flush=True)

        t0 = time.perf_counter()
        buf = io.StringIO()
        res = unittest.TextTestRunner(stream=buf, verbosity=0).run(test)
        dt = time.perf_counter() - t0

        if res.errors:
            status = "ERROR"
            err += 1
        elif res.failures:
            status = "FAIL"
            fail += 1
        elif res.skipped:
            status = "SKIP"
            skip += 1
        else:
            status = "OK"
            ok += 1

        print(f"[{idx}/{total}] {full_id} -> {status} ({pct(idx, total)}, {dt:.2f}s)", flush=True)
        if status in ("FAIL", "ERROR"):
            for _, tb in res.failures + res.errors:
                print(tb, flush=True)

    total_dt = time.perf_counter() - t_all
    print(
        f"\nSUMMARY: {ok} OK, {fail} FAIL, {err} ERROR, {skip} SKIP "
        f"(total={total}, 100.0%, elapsed={total_dt:.2f}s)",
        flush=True,
    )
    return 1 if (fail or err) else 0


if __name__ == "__main__":
    sys.exit(main())