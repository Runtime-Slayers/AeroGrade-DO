"""AeroGrade-DO Phase 2 Physics Verification Tests."""

from __future__ import annotations

import importlib.util
import json
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[1]


def _load_p2():
    spec = importlib.util.spec_from_file_location("p2", ROOT / "pipeline" / "02_physics_and_doe.py")
    assert spec and spec.loader
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def test_tsai_wu_and_hashin_analytical() -> None:
    p2 = _load_p2()
    Xt, Xc, Yt, Yc, S12 = 972e6, 702e6, 40e6, 120e6, 50e6
    # Uniaxial tensile failure limit s1 = Xt => Tsai-Wu == 1.0 exactly
    assert abs(p2.tsai_wu_index(Xt, 0.0, 0.0, Xt, Xc, Yt, Yc, S12) - 1.0) < 1e-9
    # Uniaxial compressive failure limit s1 = -Xc => Tsai-Wu == 1.0 exactly
    assert abs(p2.tsai_wu_index(-Xc, 0.0, 0.0, Xt, Xc, Yt, Yc, S12) - 1.0) < 1e-9
    # Pure shear limit t12 = S12 => Tsai-Wu == 1.0 exactly
    assert abs(p2.tsai_wu_index(0.0, 0.0, S12, Xt, Xc, Yt, Yc, S12) - 1.0) < 1e-9
    # Zero stress => 0.0
    assert p2.tsai_wu_index(0.0, 0.0, 0.0, Xt, Xc, Yt, Yc, S12) == 0.0

    # Hashin fiber tension == 1.0 at s1 = Xt, t12 = 0
    h = p2.hashin_indices(Xt, 0.0, 0.0, Xt, Xc, Yt, Yc, S12)
    assert abs(h["fiber_tension"] - 1.0) < 1e-9
    assert h["fiber_compression"] == 0.0


def test_astm_e1049_rainflow_textbook_vector() -> None:
    p2 = _load_p2()
    # Classic ASTM E1049-85(2017) Sec 5.4.4 example load history
    hist = np.array([-2, 1, -3, 5, -1, 3, -4, 4, -2], dtype=np.float64)
    cycles = p2.rainflow_astm_e1049(hist)
    total_counts = sum(c[2] for c in cycles)
    max_range = max(c[0] for c in cycles)
    # Must contain full range 9.0 (-4 to +5) and conserve turning-point pairs
    assert abs(max_range - 9.0) < 1e-9
    assert total_counts >= 3.5
    # Verify DEL on constant-amplitude cycle S=10, n=60, N_eq=60 equals 10 exactly
    assert abs(p2.compute_del([(10.0, 0.0, 60.0)], 10.0, 60.0) - 10.0) < 1e-9


def test_phase2_artifacts_valid() -> None:
    p2_dir = ROOT / "artifacts" / "phase2"
    bem = json.loads((p2_dir / "bem_loads_l1_l5.json").read_text(encoding="utf-8"))
    fem = json.loads((p2_dir / "fem_baseline_results.json").read_text(encoding="utf-8"))
    sec = json.loads((p2_dir / "section_6x6.json").read_text(encoding="utf-8"))

    assert set(bem["load_cases"].keys()) == {"L1", "L2", "L3", "L4", "L5"}
    assert bem["load_cases"]["L4"]["role"] == "held_out_ood_falsification"
    assert fem["equilibrium_error_y_pct"] < 1.0
    assert len(fem["frequencies_Hz"]) == 6
    assert len(fem["buckling_load_factors"]) == 3
    assert abs(sec["integrated_blade_mass_kg"] - 17740.0) / 17740.0 < 0.05
