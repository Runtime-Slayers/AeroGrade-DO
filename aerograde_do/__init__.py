"""AeroGrade-DO: Physics-Factored Dual-Operator & Conformal Aeroelastic Co-Design."""

from __future__ import annotations

from aerograde_do.core import (
    build_spd_matrix,
    evaluate_tsai_wu,
    load_gate_summaries,
    solve_equilibrium,
    split_conformal_quantile,
)

__version__ = "0.1.0"

__all__ = [
    "__version__",
    "build_spd_matrix",
    "evaluate_tsai_wu",
    "load_gate_summaries",
    "solve_equilibrium",
    "split_conformal_quantile",
]
