"""AeroGrade-DO Phase 3 DOE, Disjointness & Offline Kaggle Smoke-Test Verification."""

from __future__ import annotations

import json
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[1]
P3_DIR = ROOT / "artifacts" / "phase3"
BUNDLE_DIR = ROOT / "kaggle_jobs" / "data_bundle"


def test_doe_dfm_and_strict_l4_disjointness() -> None:
    doe = json.loads((P3_DIR / "doe_designs.json").read_text(encoding="utf-8"))
    assert doe["all_dfm_ok"] is True
    assert doe["count"] >= 20

    card = json.loads((P3_DIR / "dataset_card.json").read_text(encoding="utf-8"))
    assert card["strict_l4_disjoint"] is True
    assert card["nan_or_inf_count"] == 0

    tr = np.load(BUNDLE_DIR / "train_cal_l1_l3.npz", allow_pickle=False)
    l4 = np.load(BUNDLE_DIR / "holdout_l4.npz", allow_pickle=False)
    assert set(tr["load_case"].tolist()) == {"L1", "L2", "L3"}
    assert set(l4["load_case"].tolist()) == {"L4"}
    assert np.all(np.isfinite(tr["tip_uy"])) and np.all(np.isfinite(l4["tip_uy"]))
    assert np.all(np.isfinite(tr["u_snap"])) and np.all(np.isfinite(l4["u_snap"]))


def test_kaggle_offline_pack_and_smoke_invariants() -> None:
    km = json.loads((ROOT / "kaggle_jobs" / "kernel-metadata.json").read_text(encoding="utf-8"))
    assert km["enable_gpu"] is True
    assert km["enable_internet"] is False
    assert (ROOT / "kaggle_jobs" / km["code_file"]).is_file()

    smoke_p = ROOT / "artifacts" / "kaggle_smoke" / "results_summary.json"
    assert smoke_p.is_file()
    sm = json.loads(smoke_p.read_text(encoding="utf-8"))
    assert sm["dual_operator_zero_load_max_err"] < 1e-12
    assert sm["dual_operator_symmetry_max_err"] < 1e-12
    assert sm["dual_operator_min_K_eig"] > 0.0
    assert sm["dual_operator_min_M_eig"] > 0.0
