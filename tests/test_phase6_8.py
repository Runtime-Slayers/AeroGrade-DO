"""AeroGrade-DO Phases 6-8 Verification Tests."""

from __future__ import annotations

import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
P68_DIR = ROOT / "artifacts" / "phase6_8"


def test_fsi_and_gust_outputs() -> None:
    fsi = json.loads((P68_DIR / "fsi_and_gust.json").read_text(encoding="utf-8"))
    assert fsi["fsi_converged"] is True
    assert fsi["final_rel_residual"] < 1e-3
    assert fsi["j_graded_kg_m2"] < fsi["j_base_kg_m2"]


def test_conformal_pareto_and_truth_audit() -> None:
    conf = json.loads((P68_DIR / "conformal_uq.json").read_text(encoding="utf-8"))
    assert conf["alpha"] == 0.10
    assert "ess_effective_sample_size" in conf["shift_diagnostics"]

    opt = json.loads((P68_DIR / "pareto_codesign.json").read_text(encoding="utf-8"))
    assert opt["pareto_count"] >= 5

    aud = json.loads((P68_DIR / "independent_fem_audit.json").read_text(encoding="utf-8"))
    assert aud["ccx_eq_err_pct"] < 1.0
    assert aud["ccx_tsai_wu"] <= 1.0


def test_release_artifacts_and_offline_html() -> None:
    for rel in (
        "app/cad_showcase.html",
        "app/streamlit_app.py",
        "paper/generated_metrics.tex",
        "paper/main.tex",
        "docs/DATASET_CARD.md",
        "docs/MODEL_CARD.md",
        "docs/DEFENSE_DECK_OUTLINE.md",
        "CITATION.cff",
        "codemeta.json",
        ".github/workflows/ci.yml",
        "artifacts/animations/gust_response_comparison.gif",
    ):
        p = ROOT / rel
        assert p.is_file() and p.stat().st_size > 50, f"Missing/empty: {rel}"

    html = (ROOT / "app" / "cad_showcase.html").read_text(encoding="utf-8")
    assert "http://" not in html and "https://" not in html, "External CDN found in offline HTML!"
