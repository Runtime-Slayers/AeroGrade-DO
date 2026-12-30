"""Automated performance and physics-assurance benchmark for AeroGrade-DO."""

from __future__ import annotations

import json
import sys
import time
from pathlib import Path

import numpy as np

from aerograde_do.core import (
    build_spd_matrix,
    evaluate_tsai_wu,
    load_gate_summaries,
    solve_equilibrium,
    split_conformal_quantile,
)


def run_benchmark(iterations: int = 500, dim: int = 4) -> dict[str, object]:
    """Measure real local Cholesky SPD operator solve latency and invariant errors."""
    rng = np.random.default_rng(42)
    n_params = dim * (dim + 1) // 2
    params = rng.normal(0.0, 0.3, size=n_params)
    force = rng.normal(0.0, 1000.0, size=dim)

    t0 = time.perf_counter()
    latencies_ms: list[float] = []
    max_sym_err = 0.0
    max_zero_err = 0.0
    min_eig = float("inf")

    for _ in range(iterations):
        step_start = time.perf_counter()
        k_mat = build_spd_matrix(params, dim=dim)
        _ = solve_equilibrium(k_mat, force)
        latencies_ms.append((time.perf_counter() - step_start) * 1000.0)

        max_sym_err = max(max_sym_err, float(np.max(np.abs(k_mat - k_mat.T))))
        min_eig = min(min_eig, float(np.min(np.linalg.eigvalsh(k_mat))))
        max_zero_err = max(max_zero_err, float(np.max(np.abs(solve_equilibrium(k_mat, np.zeros(dim))))))

    elapsed_s = time.perf_counter() - t0
    lat = np.asarray(latencies_ms, dtype=np.float64)

    tw_val = evaluate_tsai_wu(500.0, 10.0, 15.0, 1000.0, 600.0, 40.0, 120.0, 60.0)
    cal_res = rng.uniform(0.01, 0.15, size=200)
    q90 = split_conformal_quantile(cal_res, alpha=0.10)

    gates = load_gate_summaries(Path.cwd())
    return {
        "iterations": iterations,
        "operator_dim": dim,
        "total_elapsed_s": round(elapsed_s, 4),
        "solve_latency_p50_ms": round(float(np.percentile(lat, 50)), 4),
        "solve_latency_p95_ms": round(float(np.percentile(lat, 95)), 4),
        "solve_latency_p99_ms": round(float(np.percentile(lat, 99)), 4),
        "symmetry_max_err": max_sym_err,
        "zero_load_max_err": max_zero_err,
        "min_eigenvalue": round(min_eig, 6),
        "sample_tsai_wu": round(tw_val, 6),
        "sample_conformal_q90": round(q90, 6),
        "gates_present": sorted(gates.keys()),
    }


def main() -> int:
    report = run_benchmark()
    print(json.dumps(report, indent=2))
    return 0


if __name__ == "__main__":
    sys.exit(main())
