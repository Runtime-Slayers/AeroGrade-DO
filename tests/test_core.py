"""Unit and integration tests for the `aerograde_do` package and CLI."""

from __future__ import annotations

import json
from pathlib import Path

import numpy as np
import pytest

from aerograde_do import (
    __version__,
    build_spd_matrix,
    evaluate_tsai_wu,
    load_gate_summaries,
    solve_equilibrium,
    split_conformal_quantile,
)
from aerograde_do.cli import main as cli_main

ROOT = Path(__file__).resolve().parents[1]


def test_version_defined() -> None:
    assert __version__ == "0.1.0"


def test_build_spd_matrix_properties() -> None:
    params = np.array([0.2, -0.4, 0.5, 0.1, -0.3, 0.8])
    mat = build_spd_matrix(params, dim=3)
    assert mat.shape == (3, 3)
    assert np.array_equal(mat, mat.T)
    eigs = np.linalg.eigvalsh(mat)
    assert np.all(eigs > 0.0)


def test_build_spd_matrix_rejects_bad_inputs() -> None:
    with pytest.raises(ValueError):
        build_spd_matrix([1.0], dim=0)
    with pytest.raises(ValueError):
        build_spd_matrix([1.0, 2.0], dim=3)
    with pytest.raises(ValueError):
        build_spd_matrix([float("nan"), 0.0, 0.0], dim=2)
    with pytest.raises(ValueError):
        build_spd_matrix([0.0, 0.0, 0.0], dim=2, min_diag=0.0)


def test_solve_equilibrium_zero_load_and_linearity() -> None:
    k_mat = build_spd_matrix([0.1, 0.2, -0.1, 0.3, 0.05, 0.25], dim=3)
    zero_u = solve_equilibrium(k_mat, np.zeros(3))
    assert np.array_equal(zero_u, np.zeros(3))

    force = np.array([10.0, -5.0, 3.5])
    u1 = solve_equilibrium(k_mat, force)
    u3 = solve_equilibrium(k_mat, 3.0 * force)
    assert np.allclose(u3, 3.0 * u1, atol=1e-12, rtol=1e-12)
    assert np.allclose(k_mat @ u1, force, atol=1e-12, rtol=1e-12)


def test_evaluate_tsai_wu_analytical_limits() -> None:
    xt, xc, yt, yc, s12 = 1000.0, 600.0, 40.0, 120.0, 60.0
    assert evaluate_tsai_wu(0.0, 0.0, 0.0, xt, xc, yt, yc, s12) == 0.0
    assert pytest.approx(1.0, abs=1e-12) == evaluate_tsai_wu(xt, 0.0, 0.0, xt, xc, yt, yc, s12)
    assert pytest.approx(1.0, abs=1e-12) == evaluate_tsai_wu(-xc, 0.0, 0.0, xt, xc, yt, yc, s12)
    assert pytest.approx(1.0, abs=1e-12) == evaluate_tsai_wu(0.0, yt, 0.0, xt, xc, yt, yc, s12)
    assert pytest.approx(1.0, abs=1e-12) == evaluate_tsai_wu(0.0, -yc, 0.0, xt, xc, yt, yc, s12)
    assert pytest.approx(1.0, abs=1e-12) == evaluate_tsai_wu(0.0, 0.0, s12, xt, xc, yt, yc, s12)


def test_split_conformal_quantile_exact() -> None:
    res = [0.1, 0.2, 0.3, 0.4, 0.5, 0.6, 0.7, 0.8, 0.9]
    # n=9, alpha=0.10 => ceil(10 * 0.9) = 9 => 0.9
    assert pytest.approx(0.9, abs=1e-12) == split_conformal_quantile(res, alpha=0.10)
    # n=9, alpha=0.50 => ceil(10 * 0.5) = 5 => 0.5
    assert pytest.approx(0.5, abs=1e-12) == split_conformal_quantile(res, alpha=0.50)
    with pytest.raises(ValueError):
        split_conformal_quantile([], alpha=0.10)
    with pytest.raises(ValueError):
        split_conformal_quantile([0.1, 0.2], alpha=1.0)


def test_load_gate_summaries_and_cli(capsys: pytest.CaptureFixture[str]) -> None:
    gates = load_gate_summaries(ROOT)
    assert "phase6_8" in gates

    rc = cli_main(["info"])
    assert rc == 0
    info = json.loads(capsys.readouterr().out)
    assert info["package"] == "aerograde-do"

    rc = cli_main(["verify"])
    assert rc == 0
    ver = json.loads(capsys.readouterr().out)
    assert ver["invariants_passed"] is True

    rc = cli_main(["status", "--root", str(ROOT)])
    assert rc == 0
    st = json.loads(capsys.readouterr().out)
    assert "phase6_8" in st["gates_found"]

    rc = cli_main(["conformal-check", "--residuals", "0.02", "-0.05", "0.03", "--alpha", "0.10"])
    assert rc == 0
    conf = json.loads(capsys.readouterr().out)
    assert pytest.approx(0.05, abs=1e-12) == conf["q_1_minus_alpha"]
