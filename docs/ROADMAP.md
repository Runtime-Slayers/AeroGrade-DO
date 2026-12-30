# Roadmap — AeroGrade-DO

## Completed Milestones (`v0.1.0`)

- [x] Phase 0: Environment audit, literature matrix, verified NREL 5-MW / Sandia refs (`46/46` SHA-256).
- [x] Phase 1: Parametric `build123d` CAD (`CAD-01`..`CAD-06`), conformal Gmsh `S6` meshes & ASME V&V 20 GCI.
- [x] Phase 2: OpenFAST-polar BEM + `ccx 2.24` static/modal/buckling/Tsai-Wu baseline + Campbell & DEL.
- [x] Phase 3: 83-run `ccx 2.24` variable-density DOE (`L1–L3` train/cal, `L4` held-out OOD) + Kaggle bundle.
- [x] Phases 4–5: Kaggle GPU `T4 × 2` black-box baselines vs. Cholesky SPD dual-operator (`K_r, M_r`).
- [x] Phases 6–8: Two-way FSI, 60 s gust ODE, split-conformal Pareto co-design, independent `ccx` gate (`P031`), offline viewer & LaTeX paper draft.
- [x] Production scaffolding: `aerograde_do` package/CLI, SHA-pinned CI/OIDC PyPI workflows, hash-pinned `requirements/`, non-root `Dockerfile`, governance docs.

## Planned Extensions (Informed by 2025–2026 Surveys)

- [ ] **Time-Domain Neural Operators:** Extend linear/modal `(K_r, M_r)` to nonlinear geometric + transient gust FNO/DeepONet operators.
- [ ] **Adaptive Conformal Prediction (ACI):** Online regime-shift calibration for streaming field sensor telemetry (e.g., *Aerosense*-style blade MEMS).
- [ ] **Double-Double Laminates & Defect UQ:** Incorporate DD angle parameterizations (`wes-2025-285`) and manufacturing-defect buckling knockdown factors.
- [ ] **Cross-Subsystem Co-Design:** Couple blade + tower + drivetrain + FOWT thrust control (`arXiv:2509.11707`) and cross-scale transfer to IEA 15-MW.
- [ ] **PyPI Release:** Configure GitHub Environment `pypi` Trusted Publisher and cut `v0.1.0` signed tag.
