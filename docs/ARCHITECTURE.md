# Architecture — AeroGrade-DO

See the overview diagram in [`../assets/aerograde_do-architecture.svg`](../assets/aerograde_do-architecture.svg).

## System Layers

1. **Reference Data & Config Layer (`data/`, `configs/`):**
   Checksummed NREL 5-MW (`NREL/TP-500-38060`) and Sandia (`SAND2013-2569`, `SAND2002-0771`) reference specs plus locked YAML configs (`loads_iec.yaml`, `safety_factors.yaml`, `materials_dfm.yaml`, `materials_fatigue.yaml`, `lca_factors.yaml`, `conformal_opt.yaml`). All quantities use strict SI units (`m`, `kg`, `s`, `N`, `Pa`, `rad`).

2. **Parametric CAD, Conformal Meshing & Physics Layer (`pipeline/`, `mesh/`, `docker/`):**
   - `pipeline/01_cad_and_mesh.py`: `build123d` assemblies (`CAD-01`..`CAD-06`, 61.5 m span), conformal Gmsh `S6` meshes (`occ.fragment`), quality audits (`SICN`, connectivity = 1), and 3-grid ASME V&V 20 GCI via `ccx 2.24`.
   - `pipeline/02_physics_and_doe.py`: OpenFAST-polar BEM + `ccx 2.24` static/modal/buckling/Tsai-Wu baseline + Campbell & ASTM E1049 1-Hz DEL.
   - `pipeline/03_doe_and_kaggle_pack.py`: Disjoint `L1–L3` (train/cal) vs. `L4` (held-out gust/shear OOD) DOE with SHA-256 caching and offline Kaggle bundle.

3. **Physics-Factored Dual-Operator Surrogate (`kaggle_jobs/`, `artifacts/kaggle_outputs/`):**
   Decoupled Cholesky SPD reduced stiffness `K_r(t, phi) = L_K L_K^T > 0` and mass `M_r(t, phi, rho_c) = L_M L_M^T > 0` over a POD basis (`99.9995%` captured energy), enforcing symmetry, positive-definiteness, linearity in load, and `F = 0 => u = 0` by construction.

4. **Two-Way FSI, Conformal UQ & Safe Pareto Co-Design (`pipeline/04_fsi_conformal_opt_and_release.py`):**
   Fixed-point deflected BEM ↔ `(K_r, M_r)` coupling, 60 s turbulent gust drivetrain ODE (`J dOmega/dt = tau_aero - tau_gen`), split-conformal bounds (`alpha = 0.10`) with ESS covariate-shift diagnostics, Pareto co-design (`Mass`, `Cost`, `Gust Error`), and mandatory fresh independent `ccx 2.24` truth-gate verification.

5. **Packaged Core API & CLI (`aerograde_do/`):**
   Zero-bloat, typed, security-hardened Python package (`aerograde_do.core`, `aerograde_do.cli`) exposing SPD matrix construction, Cholesky equilibrium solving, quadratic Tsai-Wu evaluation, split-conformal quantiles, and safe repository gate inspection.

6. **Interactive Visualization & Paper Artifacts (`app/`, `paper/`, `docs/`):**
   Offline Three.js cutaway showcase (`app/cad_showcase.html`, zero external CDN), Streamlit dashboard (`app/streamlit_app.py`), LaTeX manuscript macros (`paper/generated_metrics.tex`), and FAIR metadata (`CITATION.cff`, `codemeta.json`).
