"""Command-line interface for AeroGrade-DO (`aerograde-do`)."""

from __future__ import annotations

import argparse
import json
from collections.abc import Sequence
from pathlib import Path
from typing import Any

import numpy as np

from aerograde_do.core import (
    build_spd_matrix,
    evaluate_tsai_wu,
    load_gate_summaries,
    solve_equilibrium,
    split_conformal_quantile,
)


def _cmd_info() -> dict[str, Any]:
    return {
        "package": "aerograde-do",
        "import_name": "aerograde_do",
        "repository": "https://github.com/Runtime-Slayers/AeroGrade-DO",
        "license": "MIT",
        "unit_system": "SI (m, kg, s, N, Pa, rad)",
        "reference_turbine": "NREL 5-MW (61.5 m blade, Jonkman et al. 2009)",
    }


def _cmd_status(repo_root: Path) -> dict[str, Any]:
    gates = load_gate_summaries(repo_root)
    summary: dict[str, Any] = {}
    for name, payload in gates.items():
        summary[name] = {
            "status": payload.get("status", payload.get("mode", "LOADED")),
        }
    if "phase6_8" in gates:
        p = gates["phase6_8"]
        summary["phase6_8"].update(
            {
                "knee_mass_kg": p.get("knee_mass_kg"),
                "knee_mass_reduction_pct": p.get("knee_mass_reduction_pct"),
                "independent_ccx_tsai_wu": p.get("independent_ccx_tsai_wu"),
                "independent_ccx_safe": p.get("independent_ccx_safe"),
            }
        )
    if "kaggle_gpu" in gates:
        k = gates["kaggle_gpu"]
        summary["kaggle_gpu"].update(
            {
                "dual_operator_l4_rmse_mean": k.get("dual_operator_multiseed_l4_rmse_mean"),
                "zero_load_max_err": k.get("dual_operator_zero_load_max_err"),
                "latency_p50_ms": k.get("latency_p50_ms"),
            }
        )
    return {"repo_root": str(repo_root), "gates_found": sorted(gates.keys()), "summary": summary}


def _cmd_verify() -> dict[str, Any]:
    dim = 4
    params = np.linspace(-0.2, 0.4, dim * (dim + 1) // 2)
    k_mat = build_spd_matrix(params, dim=dim)
    sym_err = float(np.max(np.abs(k_mat - k_mat.T)))
    min_eig = float(np.min(np.linalg.eigvalsh(k_mat)))

    zero_u = solve_equilibrium(k_mat, np.zeros(dim))
    zero_err = float(np.max(np.abs(zero_u)))

    force = np.array([1.0, -0.5, 2.0, 0.25], dtype=np.float64)
    u1 = solve_equilibrium(k_mat, force)
    u2 = solve_equilibrium(k_mat, 2.0 * force)
    lin_err = float(np.max(np.abs(u2 - 2.0 * u1)))

    tw_zero = evaluate_tsai_wu(0.0, 0.0, 0.0, 1000.0, 600.0, 40.0, 120.0, 60.0)
    tw_tensile_limit = evaluate_tsai_wu(1000.0, 0.0, 0.0, 1000.0, 600.0, 40.0, 120.0, 60.0)
    q = split_conformal_quantile([0.02, 0.05, 0.01, 0.09, 0.04, 0.03, 0.08, 0.06, 0.07], alpha=0.10)

    passed = (
        sym_err == 0.0
        and min_eig > 0.0
        and zero_err == 0.0
        and lin_err < 1e-12
        and abs(tw_zero) < 1e-15
        and abs(tw_tensile_limit - 1.0) < 1e-12
        and q >= 0.08
    )
    return {
        "invariants_passed": passed,
        "symmetry_max_err": sym_err,
        "min_eigenvalue": min_eig,
        "zero_load_max_err": zero_err,
        "linearity_2x_max_err": lin_err,
        "tsai_wu_zero_stress": tw_zero,
        "tsai_wu_xt_limit": tw_tensile_limit,
        "sample_conformal_q_alpha_0_10": q,
    }


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="aerograde-do",
        description="AeroGrade-DO CLI: physics-invariant checks, gate inspection, and conformal UQ.",
    )
    sub = parser.add_subparsers(dest="command", required=True)
    sub.add_parser("info", help="Print package metadata and unit system.")
    status_p = sub.add_parser("status", help="Summarize verified phase gate JSON artifacts.")
    status_p.add_argument(
        "--root",
        type=Path,
        default=Path.cwd(),
        help="Repository root containing artifacts/.",
    )
    sub.add_parser("verify", help="Run built-in dual-operator, Tsai-Wu, and conformal invariant checks.")
    conf_p = sub.add_parser("conformal-check", help="Compute split-conformal quantile q_(1-alpha).")
    conf_p.add_argument(
        "--residuals",
        type=float,
        nargs="+",
        required=True,
        help="Absolute or signed calibration residuals.",
    )
    conf_p.add_argument(
        "--alpha",
        type=float,
        default=0.10,
        help="Miscoverage level in (0, 1). Default: 0.10.",
    )
    return parser


def main(argv: Sequence[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)

    if args.command == "info":
        payload = _cmd_info()
    elif args.command == "status":
        payload = _cmd_status(args.root)
    elif args.command == "verify":
        payload = _cmd_verify()
    elif args.command == "conformal-check":
        q = split_conformal_quantile(args.residuals, alpha=args.alpha)
        payload = {"alpha": args.alpha, "n_cal": len(args.residuals), "q_1_minus_alpha": q}
    else:
        parser.error(f"Unknown command: {args.command}")
        return 2

    print(json.dumps(payload, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
