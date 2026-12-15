"""Smoke and repository hygiene tests for v0.1 foundations."""

from __future__ import annotations

import shutil
import subprocess
from pathlib import Path

import pytest

import pmma_digital_twin

REPO_ROOT = Path(__file__).resolve().parents[1]


def _is_forbidden_tracked_path(rel_path: str) -> bool:
    """Return True if a tracked Git path violates repository hygiene rules."""
    normalized = rel_path.replace("\\", "/")
    path_obj = Path(normalized)
    name = path_obj.name
    parts = set(path_obj.parts)

    if name in {"instrucciones.md", "notas_aprendizaje.md", "base_termo_pmma_limpia.csv"}:
        return True
    if name == ".env" or (name.startswith(".env.") and name != ".env.example"):
        return True
    if name.startswith("datos_termo_pmma_"):
        return True
    if path_obj.suffix.lower() in {".pkl", ".pickle", ".joblib", ".xlsx"}:
        return True
    if "entregables_pdf" in parts or normalized.startswith("data/local/"):
        return True
    return False


def test_package_imports_from_src_layout() -> None:
    """Verify the package resolves from the src/ layout and exposes version metadata."""
    assert pmma_digital_twin.__version__ == "0.1.0"
    assert pmma_digital_twin.PACKAGE_NAME == "pmma-digital-twin"
    assert pmma_digital_twin.__file__ is not None

    expected_init = (REPO_ROOT / "src" / "pmma_digital_twin" / "__init__.py").resolve()
    assert Path(pmma_digital_twin.__file__).resolve() == expected_init


def test_required_governance_and_legal_files_exist() -> None:
    """Verify core legal, governance, and packaging files are present at repository root."""
    required_files = [
        "LICENSE",
        "NOTICE",
        "CHANGELOG.md",
        "docs/DECISIONS.md",
        ".gitignore",
        "pyproject.toml",
        "README.md",
    ]
    missing = [rel_path for rel_path in required_files if not (REPO_ROOT / rel_path).is_file()]
    assert not missing, f"Missing required repository files: {missing}"


def test_no_forbidden_files_tracked_in_git() -> None:
    """Ensure private notes, secrets, unsafe ML formats, and Aspen tables are not tracked."""
    git_bin = shutil.which("git")
    if git_bin is None or not (REPO_ROOT / ".git").exists():
        pytest.skip("Git repository metadata not available in test environment.")

    result = subprocess.run(
        [git_bin, "-C", str(REPO_ROOT), "ls-files"],
        check=True,
        capture_output=True,
        text=True,
    )
    tracked_files = [line.strip() for line in result.stdout.splitlines() if line.strip()]
    forbidden = [path for path in tracked_files if _is_forbidden_tracked_path(path)]
    assert not forbidden, f"Forbidden files tracked in Git: {forbidden}"
