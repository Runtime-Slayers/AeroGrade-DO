"""AeroGrade-DO Phase 1 Verification Tests (CAD, Conformal Mesh & ASME V&V 20 GCI)."""

from __future__ import annotations

import hashlib
import importlib.util
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
BASELINE_PDF = ROOT / "Wind Turbine Blade Project - Novelty Study Guide.pdf"
EXPECTED_PDF_SHA256 = "2db914813916831e198d431cf33fbbb881e7b1b03849ba4146fcf88515fb6a9e"

REQUIRED_GROUPS = (
    ["ROOT_FIXED", "AERO_SHELL", "WEB_LE", "WEB_TE", "TIP_NODE_SET"]
    + [f"SPAR_UP_Z{i}" for i in range(1, 6)]
    + [f"SPAR_LO_Z{i}" for i in range(1, 6)]
    + [f"FOAM_CORE_Z{i}" for i in range(1, 6)]
)


def _load_pipeline():
    spec = importlib.util.spec_from_file_location("p1", ROOT / "pipeline" / "01_cad_and_mesh.py")
    assert spec and spec.loader
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def _sha256(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def test_gci_analytical_exact_order_2() -> None:
    p1 = _load_pipeline()
    # Uniform refinement r = 2.0, exact phi(h) = 5.0 + 0.1 * h^2
    res = p1.compute_gci(4.0, 2.0, 1.0, 5.0 + 1.6, 5.0 + 0.4, 5.0 + 0.1)
    assert abs(res["p"] - 2.0) < 1e-4
    assert abs(res["phi_ext"] - 5.0) < 1e-4
    assert res["convergence_type"] == "monotonic"
    assert abs(res["asymptotic_ratio"] - (5.1 / 5.4)) < 1e-3

    # Non-uniform refinement r21 = 1.5, r32 = 1.4, exact phi(h) = 1.2 + 0.05 * h^2
    h1 = 1.0
    h2 = 1.5
    h3 = 1.5 * 1.4
    res2 = p1.compute_gci(h3, h2, h1, 1.2 + 0.05 * h3**2, 1.2 + 0.05 * h2**2, 1.2 + 0.05 * h1**2)
    assert abs(res2["p"] - 2.0) < 1e-3
    assert abs(res2["phi_ext"] - 1.2) < 1e-4


def test_baseline_pdf_unchanged() -> None:
    assert BASELINE_PDF.is_file()
    assert _sha256(BASELINE_PDF) == EXPECTED_PDF_SHA256


def test_cad_manifest_and_exports() -> None:
    manifest_p = ROOT / "artifacts" / "cad" / "cad_manifest.json"
    assert manifest_p.is_file()
    cm = json.loads(manifest_p.read_text(encoding="utf-8"))
    assert cm["all_valid"] is True
    assert cm["span_check_ok"] is True
    assert abs(cm["assemblies"][0]["span_z_m"] - 61.5) <= 0.05
    assert len(cm["assemblies"]) == 6
    for asm in cm["assemblies"]:
        assert asm["is_valid"] is True
        assert asm["volume_m3"] > 0.0
        for fmt in ("step", "brep", "stl", "glb"):
            fp = ROOT / asm["exports"][fmt]["path"]
            assert fp.is_file() and fp.stat().st_size > 0
            assert _sha256(fp) == asm["exports"][fmt]["sha256"]


def test_conformal_mesh_audit_and_groups() -> None:
    audit_p = ROOT / "artifacts" / "meshes" / "mesh_audit.json"
    assert audit_p.is_file()
    audit = json.loads(audit_p.read_text(encoding="utf-8"))
    assert audit["all_pass"] is True
    for lvl in ("coarse", "medium", "fine"):
        g = audit["grids"][lvl]
        assert g["connected_components"] == 1
        assert g["negative_jacobians"] == 0
        assert g["orphan_nodes"] == 0
        assert g["sicn"]["min"] > 0.0
        assert g["missing_physical_groups"] == []
        inp_txt = (ROOT / "artifacts" / "meshes" / f"blade_{lvl}.inp").read_text(encoding="utf-8")
        for grp in REQUIRED_GROUPS:
            assert (f"*ELSET, ELSET={grp}" in inp_txt) or (f"*NSET, NSET={grp}" in inp_txt)


def test_gci_equilibrium_when_solver_available() -> None:
    gci_p = ROOT / "artifacts" / "meshes" / "gci_results.json"
    assert gci_p.is_file()
    gci = json.loads(gci_p.read_text(encoding="utf-8"))
    if gci["status"] == "BLOCKED_SOLVER_UNAVAILABLE":
        # Honest blocker record — verify zero fabricated metrics
        assert gci["gci_tip_deflection"] is None
        assert gci["gci_freq1_flap"] is None
    else:
        assert gci["equilibrium_ok"] is True
        for lvl in ("coarse", "medium", "fine"):
            assert gci["grids"][lvl]["equilibrium_error_pct"] < 1.0
        assert gci["gci_tip_deflection"]["gci_fine_pct"] >= 0.0
