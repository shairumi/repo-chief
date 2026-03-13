from __future__ import annotations

import shutil
import unittest
import uuid
from pathlib import Path

from scripts import CheckResult
from scripts.run_checks import detect_ecosystem
from scripts.scan_repo import classify_findings


def _temp_dir() -> Path:
    root = Path(__file__).resolve().parents[1] / ".tmp-tests"
    root.mkdir(exist_ok=True)
    target = root / f"classifier-{uuid.uuid4().hex}"
    target.mkdir()
    return target


class RepoClassifierTests(unittest.TestCase):
    def test_detect_ecosystem_prefers_python_files(self) -> None:
        path = _temp_dir()
        try:
            (path / "pyproject.toml").write_text("[project]\nname='demo'\n", encoding="utf-8")
            self.assertEqual(detect_ecosystem(path, None), "python")
        finally:
            shutil.rmtree(path, ignore_errors=True)

    def test_classify_failed_test_as_p1(self) -> None:
        path = _temp_dir()
        try:
            results = [CheckResult(name="python -m pytest", status="failed", summary="2 tests failed")]
            findings = classify_findings(results, [], path)
            self.assertEqual(findings[0].priority, "P1")
        finally:
            shutil.rmtree(path, ignore_errors=True)


if __name__ == "__main__":
    unittest.main()
