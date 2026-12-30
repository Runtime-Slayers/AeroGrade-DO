"""Core physics-invariant operators, Tsai-Wu evaluator, and conformal UQ helpers.

All quantities follow strict SI units (m, kg, s, N, Pa, rad).
"""

from __future__ import annotations

import json
import math
from pathlib import Path
from typing import Any

import numpy as np
from numpy.typing import ArrayLike, NDArray


def build_spd_matrix(
    lower_params: ArrayLike,
    dim: int,
    min_diag: float = 1e-6,
) -> NDArray[np.float64]:
    """Construct a symmetric positive-definite matrix via Cholesky factor L L^T.

    Guarantees symmetry, strict positive-definiteness, and bounded conditioning
    by construction.
    """
    if dim < 1:
        raise ValueError("dim must be >= 1")
    if min_diag <= 0.0 or not math.isfinite(min_diag):
        raise ValueError("min_diag must be finite and strictly positive")

    expected = dim * (dim + 1) // 2
    vec = np.asarray(lower_params, dtype=np.float64).ravel()
    if vec.size != expected:
        raise ValueError(f"Expected {expected} Cholesky parameters for dim={dim}, got {vec.size}")
    if not np.all(np.isfinite(vec)):
        raise ValueError("lower_params must contain only finite values")

    factor = np.zeros((dim, dim), dtype=np.float64)
    rows, cols = np.tril_indices(dim)
    factor[rows, cols] = vec
    diag_idx = np.diag_indices(dim)
    factor[diag_idx] = np.log1p(np.exp(np.clip(factor[diag_idx], -30.0, 30.0))) + min_diag
    return factor @ factor.T


def solve_equilibrium(
    stiffness_spd: ArrayLike,
    load_vector: ArrayLike,
) -> NDArray[np.float64]:
    """Solve K_r * u = F cleanly using symmetric positive-definite Cholesky solve.

    Enforces zero-load identity (F = 0 => u = 0) and linearity in F.
    """
    k_mat = np.asarray(stiffness_spd, dtype=np.float64)
    force = np.asarray(load_vector, dtype=np.float64)

    if k_mat.ndim != 2 or k_mat.shape[0] != k_mat.shape[1] or k_mat.shape[0] < 1:
        raise ValueError("stiffness_spd must be a non-empty square 2D matrix")
    if force.ndim not in (1, 2) or force.shape[0] != k_mat.shape[0]:
        raise ValueError("load_vector leading dimension must match stiffness_spd")
    if not (np.all(np.isfinite(k_mat)) and np.all(np.isfinite(force))):
        raise ValueError("Inputs must contain only finite values")

    if np.all(force == 0.0):
        return np.zeros_like(force, dtype=np.float64)

    chol = np.linalg.cholesky(0.5 * (k_mat + k_mat.T))
    y = np.linalg.solve(chol, force)
    return np.linalg.solve(chol.T, y)


def evaluate_tsai_wu(
    sigma_11: float,
    sigma_22: float,
    tau_12: float,
    x_t: float,
    x_c: float,
    y_t: float,
    y_c: float,
    s_12: float,
    f12_coeff: float = -0.5,
) -> float:
    """Evaluate the 2D orthotropic quadratic Tsai-Wu failure index in ply axes.

    Compressive strengths ``x_c`` and ``y_c`` must be passed as positive magnitudes.
    Values < 1.0 indicate safety under the evaluated stress state.
    """
    vals = (sigma_11, sigma_22, tau_12, x_t, x_c, y_t, y_c, s_12, f12_coeff)
    if not all(math.isfinite(v) for v in vals):
        raise ValueError("All stress and strength inputs must be finite")
    if min(x_t, x_c, y_t, y_c, s_12) <= 0.0:
        raise ValueError("Strength allowables must be strictly positive")

    f1 = (1.0 / x_t) - (1.0 / x_c)
    f2 = (1.0 / y_t) - (1.0 / y_c)
    f11 = 1.0 / (x_t * x_c)
    f22 = 1.0 / (y_t * y_c)
    f66 = 1.0 / (s_12 * s_12)
    f12 = f12_coeff * math.sqrt(f11 * f22)

    return float(
        f1 * sigma_11
        + f2 * sigma_22
        + f11 * sigma_11 * sigma_11
        + f22 * sigma_22 * sigma_22
        + f66 * tau_12 * tau_12
        + 2.0 * f12 * sigma_11 * sigma_22
    )


def split_conformal_quantile(residuals: ArrayLike, alpha: float = 0.10) -> float:
    """Compute the finite-sample split-conformal quantile q_(1-alpha).

    Uses the standard ceiling rank k = ceil((n + 1) * (1 - alpha)) over
    non-negative absolute residuals.
    """
    if not (0.0 < alpha < 1.0) or not math.isfinite(alpha):
        raise ValueError("alpha must be strictly between 0 and 1")
    arr = np.asarray(residuals, dtype=np.float64).ravel()
    if arr.size == 0:
        raise ValueError("residuals must be non-empty")
    if not np.all(np.isfinite(arr)):
        raise ValueError("residuals must contain only finite values")

    abs_res = np.sort(np.abs(arr))
    n = abs_res.size
    rank = min(n, max(1, math.ceil((n + 1) * (1.0 - alpha))))
    return float(abs_res[rank - 1])


def _safe_child_json(root: Path, rel_path: str) -> dict[str, Any] | None:
    candidate = (root / rel_path).resolve()
    root_resolved = root.resolve()
    if not candidate.is_relative_to(root_resolved):
        raise ValueError(f"Refusing path outside repository root: {rel_path}")
    if not candidate.is_file():
        return None
    data = json.loads(candidate.read_text(encoding="utf-8"))
    return data if isinstance(data, dict) else None


def load_gate_summaries(repo_root: Path | None = None) -> dict[str, dict[str, Any]]:
    """Safely load verified AeroGrade-DO phase gate JSON artifacts if present."""
    root = Path.cwd() if repo_root is None else Path(repo_root)
    rel_paths = {
        "phase0": "artifacts/phase0_gate.json",
        "phase1": "artifacts/phase1_gate.json",
        "phase2": "artifacts/phase2_gate.json",
        "phase3": "artifacts/phase3_gate.json",
        "phase6_8": "artifacts/phase6_8_gate.json",
        "kaggle_gpu": "artifacts/kaggle_outputs/results_summary.json",
    }
    out: dict[str, dict[str, Any]] = {}
    for key, rel in rel_paths.items():
        loaded = _safe_child_json(root, rel)
        if loaded is not None:
            out[key] = loaded
    return out
