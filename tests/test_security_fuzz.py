"""Hypothesis property-based fuzzing and safety boundary tests."""

from __future__ import annotations

import math

import numpy as np
import pytest
from hypothesis import given, settings
from hypothesis import strategies as st

from aerograde_do.core import (
    _safe_child_json,
    build_spd_matrix,
    evaluate_tsai_wu,
    solve_equilibrium,
    split_conformal_quantile,
)
from pathlib import Path

FINITE_SMALL = st.floats(min_value=-5.0, max_value=5.0, allow_nan=False, allow_infinity=False)
FINITE_FORCE = st.floats(min_value=-1e4, max_value=1e4, allow_nan=False, allow_infinity=False)
POS_STRENGTH = st.floats(min_value=1.0, max_value=1e4, allow_nan=False, allow_infinity=False)


@settings(max_examples=60, deadline=None)
@given(
    params=st.lists(FINITE_SMALL, min_size=6, max_size=6),
    force=st.lists(FINITE_FORCE, min_size=3, max_size=3),
    scale=st.floats(min_value=0.25, max_value=4.0, allow_nan=False, allow_infinity=False),
)
def test_fuzz_spd_equilibrium_invariants(
    params: list[float],
    force: list[float],
    scale: float,
) -> None:
    k_mat = build_spd_matrix(params, dim=3, min_diag=1e-3)
    assert np.allclose(k_mat, k_mat.T, atol=0.0)
    assert np.min(np.linalg.eigvalsh(k_mat)) > 0.0

    # Zero-load identity holds strictly
    assert np.array_equal(solve_equilibrium(k_mat, np.zeros(3)), np.zeros(3))

    # Linearity under positive scaling
    f_vec = np.asarray(force, dtype=np.float64)
    u1 = solve_equilibrium(k_mat, f_vec)
    us = solve_equilibrium(k_mat, scale * f_vec)
    assert np.allclose(us, scale * u1, rtol=1e-7, atol=1e-7)


@settings(max_examples=60, deadline=None)
@given(
    tau=st.floats(min_value=-500.0, max_value=500.0, allow_nan=False, allow_infinity=False),
    xt=POS_STRENGTH,
    xc=POS_STRENGTH,
    yt=POS_STRENGTH,
    yc=POS_STRENGTH,
    s12=POS_STRENGTH,
)
def test_fuzz_tsai_wu_shear_nonnegative(
    tau: float,
    xt: float,
    xc: float,
    yt: float,
    yc: float,
    s12: float,
) -> None:
    idx = evaluate_tsai_wu(0.0, 0.0, tau, xt, xc, yt, yc, s12)
    assert math.isfinite(idx)
    assert idx >= 0.0


@settings(max_examples=60, deadline=None)
@given(
    residuals=st.lists(
        st.floats(min_value=-1e3, max_value=1e3, allow_nan=False, allow_infinity=False),
        min_size=1,
        max_size=100,
    ),
    alpha=st.floats(min_value=0.01, max_value=0.99, allow_nan=False, allow_infinity=False),
)
def test_fuzz_split_conformal_bounds(residuals: list[float], alpha: float) -> None:
    q = split_conformal_quantile(residuals, alpha=alpha)
    abs_res = np.abs(np.asarray(residuals, dtype=np.float64))
    assert q >= 0.0
    assert q >= float(np.min(abs_res)) - 1e-12
    assert q <= float(np.max(abs_res)) + 1e-12
    # Empirical in-sample coverage must satisfy finite-sample bound when n is large enough
    emp_cov = float(np.mean(abs_res <= q + 1e-12))
    assert emp_cov >= min(1.0, math.ceil((len(abs_res) + 1) * (1.0 - alpha)) / len(abs_res)) - 1e-12


def test_path_traversal_blocked(tmp_path: Path) -> None:
    with pytest.raises(ValueError, match="outside repository root"):
        _safe_child_json(tmp_path, "../etc/passwd")
