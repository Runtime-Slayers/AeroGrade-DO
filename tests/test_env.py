"""Environment, scaffold, and reference-checksum verification tests for Phase 0."""

from __future__ import annotations

import hashlib
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
BASELINE_PDF = ROOT / "Wind Turbine Blade Project - Novelty Study Guide.pdf"
EXPECTED_PDF_SHA256 = "2db914813916831e198d431cf33fbbb881e7b1b03849ba4146fcf88515fb6a9e"


def _sha256(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def test_repo_scaffold_exists() -> None:
    required_dirs = [
        "configs",
        "data",
        "cad",
        "mesh",
        "src/aero",
        "src/fem",
        "src/surrogates",
        "src/uq",
        "src/opt",
        "src/section",
        "src/fatigue",
        "src/lca",
        "src/vv",
        "src/utils",
        "kaggle_jobs",
        "app/vendor",
        "tests",
        "scripts",
        "artifacts/logs",
        "paper",
        "docs",
    ]
    for rel in required_dirs:
        assert (ROOT / rel).is_dir(), f"Missing directory: {rel}"

    required_files = [
        "pyproject.toml",
        "PROJECT_STATE.json",
        "STATUS.json",
        "THIRD_PARTY_NOTICES.md",
        "README.md",
    ]
    for rel in required_files:
        assert (ROOT / rel).is_file(), f"Missing file: {rel}"


def test_baseline_pdf_intact() -> None:
    assert BASELINE_PDF.is_file(), "Baseline study guide PDF missing"
    assert _sha256(BASELINE_PDF) == EXPECTED_PDF_SHA256


def test_env_manifest_schema_and_solvers() -> None:
    manifest_path = ROOT / "artifacts" / "env_manifest.json"
    assert manifest_path.is_file()
    em = json.loads(manifest_path.read_text(encoding="utf-8"))

    required_keys = (
        "host",
        "python_environments",
        "python_packages",
        "cli_solvers",
        "platform_recommendations",
    )
    for key in required_keys:
        assert key in em, f"env_manifest missing key: {key}"

    for solver in ("ccx", "openfast", "SONATA", "ROSCO"):
        assert solver in em["cli_solvers"], f"Missing solver probe: {solver}"

    recs = em["platform_recommendations"]
    assert "macos_arm64_native" in recs
    assert "linux_x86_64_docker_or_kaggle" in recs


def test_reference_checksums_all_valid() -> None:
    sums_path = ROOT / "data" / "SHA256SUMS.txt"
    assert sums_path.is_file()
    lines = [ln.strip() for ln in sums_path.read_text(encoding="utf-8").splitlines() if ln.strip()]
    assert len(lines) == 46, f"Expected 46 checksummed entries, found {len(lines)}"
    for line in lines:
        expected_hash, rel_path = line.split(None, 1)
        rel_path = rel_path.lstrip("* ")
        target = ROOT / rel_path
        assert target.is_file(), f"Missing checksummed file: {rel_path}"
        assert _sha256(target) == expected_hash, f"Checksum mismatch for {rel_path}"


def test_dataset_discovery_audit_valid() -> None:
    audit_path = ROOT / "data" / "dataset_discovery_audit.json"
    assert audit_path.is_file()
    audit = json.loads(audit_path.read_text(encoding="utf-8"))
    assert audit["overall_verdict"] == "none suitable — pure physics solvers used"
    assert len(audit["queries"]) == 3
    assert audit["probe_bounds"]["downloaded_large_blobs"] is False


def test_state_files_stop_at_current_phase() -> None:
    ps = json.loads((ROOT / "PROJECT_STATE.json").read_text(encoding="utf-8"))
    st = json.loads((ROOT / "STATUS.json").read_text(encoding="utf-8"))
    assert ps["execution_constraints"]["github_push_allowed"] is True
    assert ps["phases"]["phase_1"]["status"] == "PASS"
    assert ps["phases"]["phase_2"]["status"] == "PASS"
    assert ps["phases"]["phase_3"]["status"] == "PASS"
    assert ps["phases"]["phase_4"]["status"] == "PASS"
    assert ps["phases"]["phase_5"]["status"] == "PASS"
    assert st["checkpoints"]["github_pushed"] is True
