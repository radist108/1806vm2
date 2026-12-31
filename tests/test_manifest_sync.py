from pathlib import Path
import unittest

ROOT = Path(__file__).resolve().parents[1]
MANIFEST_PATH = ROOT / "docs" / "PROJECT_MANIFEST.md"
WATCHED_DIRS = ("core", "tests")


def _parse_manifest_rows(text: str) -> list[tuple[str, str]]:
    rows: list[tuple[str, str]] = []
    for line in text.splitlines():
        line = line.strip()
        if not line.startswith("|"):
            continue
        cells = [c.strip().strip("`") for c in line.strip("|").split("|")]
        if len(cells) < 3:
            continue
        path_cell, _, status_cell = cells[0], cells[1], cells[2]
        if path_cell in {"Путь", "---"} or set(path_cell) <= {"-", ":"}:
            continue
        rows.append((path_cell, status_cell))
    return rows


class TestManifestSync(unittest.TestCase):
    def test_manifest_exists_and_required_files_present(self):
        self.assertTrue(MANIFEST_PATH.exists(), "docs/PROJECT_MANIFEST.md is missing")
        rows = _parse_manifest_rows(MANIFEST_PATH.read_text(encoding="utf-8"))
        self.assertGreater(len(rows), 0, "Manifest contains no file entries")

        missing_required = []
        for rel_path, status in rows:
            full_path = ROOT / rel_path
            if status == "required" and not full_path.exists():
                missing_required.append(rel_path)
        self.assertEqual(missing_required, [], f"Missing required files: {missing_required}")

    def test_no_unlisted_python_files_in_watched_dirs(self):
        rows = _parse_manifest_rows(MANIFEST_PATH.read_text(encoding="utf-8"))
        listed = {Path(rel.replace("/", "\\")).as_posix() for rel, _ in rows}

        unlisted = []
        for d in WATCHED_DIRS:
            base_dir = ROOT / d
            if not base_dir.exists():
                continue
            for p in base_dir.rglob("*.py"):
                if "__pycache__" in p.parts:
                    continue
                rel = p.relative_to(ROOT).as_posix()
                if rel not in listed:
                    unlisted.append(rel)
        self.assertEqual(unlisted, [], f"Unlisted Python files in manifest: {unlisted}")


if __name__ == "__main__":
    unittest.main()