from __future__ import annotations

import sys

sys.path.insert(0, r"C:\1806VM2")
from core import pipeline_1806 as pipe  # noqa: E402

GOLDEN_PROG = "ORG 1000\nSTART: MOV #1, R0\nHALT\n.END START\n"


def main() -> int:
    ok1, rep1, meta1 = pipe.assemble_v2(GOLDEN_PROG)
    ok2, rep2, meta2 = pipe.assemble_v2(GOLDEN_PROG)
    assert ok1 and ok2, f"Golden assemble failed: {rep1!r} / {rep2!r}"
    assert rep1 == rep2, f"Non-deterministic report:\n{rep1}\nvs\n{rep2}"
    assert meta1 == meta2, "Non-deterministic metadata"
    assert "START=" in rep1, f"Missing START symbol in report:\n{rep1}"
    print("GOLDEN_SUITE: PASS")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
