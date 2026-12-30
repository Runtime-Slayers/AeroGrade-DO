# AeroGrade-DO

## Tech Stack & Tags

**Languages & Formats**
[![Python 3.11+](https://img.shields.io/badge/Python-3.11%2B-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![YAML](https://img.shields.io/badge/YAML-Configs-CB171E?logo=yaml&logoColor=white)](configs/)
[![JSON](https://img.shields.io/badge/JSON-Artifacts-000000?logo=json&logoColor=white)](artifacts/)
[![Markdown](https://img.shields.io/badge/Markdown-Docs-000000?logo=markdown&logoColor=white)](docs/)
[![SVG](https://img.shields.io/badge/SVG-Architecture-FFB13B?logo=svg&logoColor=black)](assets/)

**Core Libraries & Simulation Software**
[![NumPy](https://img.shields.io/badge/NumPy-Scientific%20Computing-013243?logo=numpy&logoColor=white)](https://numpy.org/)
[![SciPy](https://img.shields.io/badge/SciPy-Linear%20Algebra-8CAAE6?logo=scipy&logoColor=white)](https://scipy.org/)
[![CalculiX 2.24](https://img.shields.io/badge/CalculiX-ccx%202.24-2E8B57)](https://www.calculix.de/)
[![Kaggle](https://img.shields.io/badge/Kaggle-Compute%20Jobs-20BEFF?logo=kaggle&logoColor=white)](kaggle_jobs/)

**DevOps, Containers & Security Tooling**
[![Docker](https://img.shields.io/badge/Docker-Non--Root%20Container-2496ED?logo=docker&logoColor=white)](Dockerfile)
[![GitHub Actions](https://img.shields.io/badge/GitHub%20Actions-SHA--Pinned%20CI-2088FF?logo=githubactions&logoColor=white)](.github/workflows/)
[![Ruff](https://img.shields.io/badge/Ruff-Linter-D7FF64?logo=ruff&logoColor=black)](https://docs.astral.sh/ruff/)
[![Bandit](https://img.shields.io/badge/Bandit-Security%20Audit-yellow)](https://bandit.readthedocs.io/)
[![Semgrep](https://img.shields.io/badge/Semgrep-SAST-00C7B7?logo=semgrep&logoColor=white)](https://semgrep.dev/)
[![pip-audit](https://img.shields.io/badge/pip--audit-Supply%20Chain-orange)](https://pypi.org/project/pip-audit/)
[![Hypothesis](https://img.shields.io/badge/Hypothesis-Fuzz%20Testing-4B8BBE)](https://hypothesis.readthedocs.io/)

**Standards & Reference Models**
[![NREL 5-MW](https://img.shields.io/badge/NREL-5--MW%20Baseline-0ea5e9)](configs/reference_benchmarks.yaml)
[![ASME V&V 20](https://img.shields.io/badge/ASME-V%26V%2020-0ea5e9)](configs/reference_benchmarks.yaml)
[![IEC Loads](https://img.shields.io/badge/IEC-Load%20Cases-0ea5e9)](configs/loads_iec.yaml)
[![Python 3.11+](https://img.shields.io/badge/python-3.11%2B-blue.svg)](https://www.python.org/downloads/)
[![License: MIT](https://img.shields.io/badge/License-MIT-green.svg)](LICENSE)
[![Standards: NREL 5-MW / ASME V&V 20](https://img.shields.io/badge/ref-NREL%205--MW%20%7C%20ASME%20V%26V%2020-0ea5e9)](configs/reference_benchmarks.yaml)

**Physics-Factored Dual-Operator Surrogate Modeling and Conformal-Certified Aeroelastic Co-Design of Manufacturable Variable-Density Wind Turbine Blades**

*Reference Baseline:* NREL 5-MW Offshore Baseline Wind Turbine (61.5 m blade, 126 m rotor, 12.1 rpm rated, 17,740 kg blade; Jonkman et al., 2009 — `NREL/TP-500-38060`).

![AeroGrade-DO Architecture Overview](assets/aerograde_do-architecture.svg)

---

## Threat Model & Design Overview

| Risk / Problem Addressed | Control / Solution | Module |
| :--- | :--- | :--- |
| Black-box ML violates physics (`F = 0 ⇒ u ≠ 0`, asymmetric stiffness, non-PD) | Cholesky SPD factorization `K_r = L_K L_Kᵀ > 0`, `M_r = L_M L_Mᵀ > 0` enforcing symmetry, PD, linearity, and zero-load identity by construction | `aerograde_do/core.py`, `kaggle_jobs/` |
| Surrogate overfitting & load-shape leakage (`L4` gust extrapolation) | Strict disjoint split: train/cal on `L1–L3`, hold out `L4` from training, tuning & scaling; report real `L4` degradation honestly | `configs/loads_iec.yaml`, `pipeline/03_doe_and_kaggle_pack.py`, `tests/test_docs_refs.py` |
| Overconfident safety bounds under distribution shift | Finite-sample split-conformal quantiles `q_(1−α)` (`α = 0.10`) plus ESS covariate-shift diagnostics | `aerograde_do/core.py`, `pipeline/04_fsi_conformal_opt_and_release.py` |
| Unmanufacturable 3D porous topology & frozen one-way loads | 5-zone VARI-compatible ply-drop spar caps (`tᵢ, φᵢ`), graded foam core (`ρc,i`), and closed-loop deflected BEM ↔ `(K_r, M_r)` FSI | `pipeline/01_cad_and_mesh.py`, `pipeline/04_fsi_conformal_opt_and_release.py` |
| False optimum passing only the surrogate | Mandatory independent fresh CalculiX (`ccx 2.24`) static/Tsai-Wu/modal truth gate before accepting any Pareto winner | `artifacts/phase6_8_gate.json` |
| Supply-chain tampering, CVEs & unsafe subprocess execution | Full SHA-pinned GitHub Actions, SHA-256 hash-pinned `requirements/base.txt`, non-root `Dockerfile`, `bandit`/`ruff`/`semgrep`/`pip-audit` + Hypothesis fuzzing | `.github/workflows/`, `requirements/`, `Dockerfile`, `tests/test_security_fuzz.py` |

---

## Verified Core Components

1. **`aerograde_do/core.py` — Physics-Invariant Core Library:** Pure NumPy/SciPy implementation of Cholesky SPD matrix construction (`build_spd_matrix`), symmetric positive-definite equilibrium solving (`solve_equilibrium`), exact 2D orthotropic quadratic Tsai-Wu evaluation (`evaluate_tsai_wu`), finite-sample split-conformal quantile calculation (`split_conformal_quantile`), and path-traversal-safe artifact loading (`load_gate_summaries`).
2. **`aerograde_do/cli.py` — CLI Entrypoint (`aerograde-do`):** Structured JSON CLI supporting `info`, `status`, `verify`, and `conformal-check` with strict input validation and zero shell/eval primitives.
3. **`pipeline/01_cad_and_mesh.py` — Parametric CAD & Conformal Meshing:** `build123d` assemblies (`CAD-01`–`CAD-06`, exact 61.5 m span), conformal Gmsh `S6` meshes (`occ.fragment`, `connected_components == 1`), quality audits (`min SICN`), and 3-grid ASME V&V 20 GCI via `ccx 2.24`.
4. **`pipeline/02_physics_and_doe.py` — Baseline Physics Solvers:** OpenFAST-polar BEM, `ccx 2.24` static/modal/buckling/Tsai-Wu baseline verification, Campbell resonance margins, and ASTM E1049 1-Hz DEL.
5. **`pipeline/03_doe_and_kaggle_pack.py` — Disjoint Variable-Density DOE:** 83 real `ccx 2.24` solves (`72` `L1–L3`, `10` disjoint `L4`, `1` parked `L5`), SHA-256 cached, packaged for offline Kaggle GPU execution.
6. **`kaggle_jobs/` & `artifacts/kaggle_outputs/` — Dual-Operator GPU Training (`T4 × 2`):** 5-seed × 450-epoch training comparing Ridge, Random Forest, XGBoost, MLP, and the Cholesky SPD Dual-Operator (`K_r, M_r`).
7. **`pipeline/04_fsi_conformal_opt_and_release.py` — Two-Way FSI, Conformal UQ & Release:** Coupled deflected BEM ↔ `(K_r, M_r)` fixed-point loop, 60 s turbulent gust drivetrain ODE, Pareto optimization (`Mass`, `Cost`, `Gust Error`), independent fresh `ccx 2.24` truth gate, offline Three.js viewer (`app/cad_showcase.html`), Streamlit app (`app/streamlit_app.py`), and LaTeX metrics (`paper/generated_metrics.tex`).

---

## Installation

### From PyPI *(pending first tagged release)*
```bash
pip install aerograde-do
# Optional extras:
pip install "aerograde-do[dev,bench]"
```

### From Source (Hash-Pinned Runtime Dependencies)
```bash
git clone https://github.com/Runtime-Slayers/AeroGrade-DO.git
cd AeroGrade-DO
pip install --require-hashes -r requirements/base.txt
pip install --no-deps -e .
pip install -e ".[dev,bench]"
```

### Build Wheel / Sdist
```bash
python -m build
```

### Docker (Non-Root OCI Container)
```bash
docker build -t aerograde-do:local .
docker run --rm aerograde-do:local info
docker run --rm aerograde-do:local verify
```

---

## Quickstart

```bash
# Inspect package metadata and SI unit system
aerograde-do info

# Verify Cholesky SPD, zero-load, linearity, Tsai-Wu & conformal invariants
aerograde-do verify

# Summarize verified phase gate JSON artifacts in this repository
aerograde-do status --root .

# Compute a finite-sample split-conformal quantile q_(1-alpha)
aerograde-do conformal-check --residuals 0.02 -0.05 0.03 0.07 0.01 --alpha 0.10

# Run local micro-benchmark & assurance script
python benchmarks/aerograde_do_bench.py

# Run unit, integration, physics-invariant & Hypothesis fuzz tests
pytest -v
```

---

## Measured Verification & Benchmark Results

All numbers below come strictly from executed runs recorded in this repository's JSON artifacts (no fabricated metrics; pending external checks are marked `TBD`).

### 1. Local Core Package Benchmark (`benchmarks/aerograde_do_bench.py`, Apple M3 / Python 3.12.16)
| Metric | Measured Value |
| :--- | :--- |
| Cholesky SPD solve latency `p50` / `p95` / `p99` (`500` iters, `dim=4`) | `0.0727 ms` / `0.0825 ms` / `0.2128 ms` |
| Symmetry max error | `0.0` |
| Zero-load violation (`F = 0 ⇒ u = 0`) | `0.0` |
| Minimum eigenvalue | `0.157285` |
| Test suite (`pytest -v`, incl. Hypothesis fuzzing) | `33 passed in 3.15s` |
| `ruff check aerograde_do --select S,B,E,F --ignore E501` | `All checks passed!` |
| `bandit -r aerograde_do -v` | `0` issues, `0` `#nosec` (289 LOC) |
| `semgrep` Python/OWASP (GitHub CI) | `TBD (pending CI run)` |
| `pip-audit -r requirements/base.txt --require-hashes` | See [`SECURITY_AUDIT_REPORT.md`](SECURITY_AUDIT_REPORT.md) |

### 2. Full AeroGrade-DO Engineering Gates (`artifacts/kaggle_outputs/results_summary.json`, `artifacts/phase6_8_gate.json`)
| Benchmark / Gate | Measured Value | Artifact |
| :--- | :--- | :--- |
| Conformal `S6` Mesh ASME V&V 20 `GCI_fine` (tip / 1st flap freq) | `0.3136%` / `0.1952%` (monotonic) | `artifacts/phase1_gate.json` |
| Dual-Operator (`K_r, M_r`, Kaggle `T4 × 2`, 5 seeds) `L4` OOD RMSE | `0.4658 ± 0.3496 m` (`p50 = 0.8156 ms`, `p95 = 0.96 ms`) | `artifacts/kaggle_outputs/results_summary.json` |
| Dual-Operator physics invariants (`zero_load`, `symmetry`, `0.5×–2.0×` linearity) | `0.0` / `0.0` / `0.0` | `artifacts/kaggle_outputs/results_summary.json` |
| Black-box `L4` OOD RMSE: Ridge / RF / XGBoost / MLP | `0.2722 m` / `1.6731 m` / `2.3467 m` / `0.7604 ± 0.2494 m` | `artifacts/kaggle_outputs/results_summary.json` |
| Black-box zero-load violation: Ridge / RF / XGBoost / MLP | `0.3054 m` / `1.0810 m` / `1.3820 m` / `0.5272 m` | `artifacts/kaggle_outputs/results_summary.json` |
| Knee winner `P031` mass & reduction vs. baseline | `11,678.41 kg` (`-34.64%`) | `artifacts/phase6_8_gate.json` |
| Independent fresh `ccx 2.24` truth gate (`P031`) | `U_y = 2.4891 m`, `Tsai-Wu = 0.79205`, `safe = true` | `artifacts/phase6_8_gate.json` |

---

## Project Structure

```text
AeroGrade-DO/
├── .github/workflows/
│   ├── ci.yml                         # SHA-pinned tests, bandit, ruff, semgrep, pip-audit
│   └── publish-pypi.yml               # SHA-pinned OIDC PyPI Trusted Publishing
├── aerograde_do/                      # Production Python package & CLI
│   ├── __init__.py
│   ├── __main__.py
│   ├── cli.py                         # `aerograde-do` CLI entrypoint
│   ├── core.py                        # SPD operators, Tsai-Wu, split-conformal UQ
│   └── py.typed                       # PEP 561 typing marker
├── app/                               # Offline Three.js CAD showcase & Streamlit app
├── artifacts/                         # Verified gate JSONs, figures, Kaggle GPU outputs
├── assets/
│   └── aerograde_do-architecture.svg  # Architecture overview SVG
├── benchmarks/
│   ├── __init__.py
│   └── aerograde_do_bench.py          # Automated performance & assurance benchmark
├── configs/                           # Locked SI YAML configs (NREL 5-MW, loads, UQ, LCA)
├── data/                              # Checksummed NREL 5-MW & Sandia reference files
├── docker/                            # Solver container definitions (CalculiX/OpenFAST)
├── docs/                              # Architecture, assurance case, roadmap & lit audit
├── kaggle_jobs/                       # Offline Kaggle T4×2 training scripts & bundle
├── mesh/                              # Conformal Gmsh strategy docs
├── paper/                             # LaTeX manuscript draft & generated macros
├── pipeline/                          # End-to-end phase runners (01..04)
├── requirements/
│   └── base.txt                       # SHA-256 hash-pinned runtime dependencies
├── research_papers/                   # 15 verified open-access PDFs + gap index
├── tests/
│   ├── test_core.py                   # Unit & integration tests for aerograde_do
│   ├── test_security_fuzz.py          # Hypothesis property-based fuzzing & safety tests
│   └── test_*.py                      # Phase 0–8 physics, CAD/mesh, DOE & doc tests
├── CODE_OF_CONDUCT.md                 # Contributor Covenant v2.1
├── CONTRIBUTING.md                    # PR workflow, DCO 1.1 sign-off, 2-person review
├── Dockerfile                         # Non-root OCI container with hash-pinned installs
├── GOVERNANCE.md                      # Maintainer continuity & testing policy
├── LICENSE                            # MIT License
├── MANIFEST.in
├── pyproject.toml                     # Modern PEP 621 config with CLI & extras
├── README.md
├── SECURITY.md                        # Coordinated vulnerability disclosure policy
└── SECURITY_AUDIT_REPORT.md           # Static security & dependency audit record
```

---

## Contributing & Governance

- [`CONTRIBUTING.md`](CONTRIBUTING.md) — PR workflow, DCO 1.1 sign-off, two-person review rule
- [`GOVERNANCE.md`](GOVERNANCE.md) — Maintainer continuity & scientific/security policy
- [`CODE_OF_CONDUCT.md`](CODE_OF_CONDUCT.md) — Contributor Covenant v2.1
- [`SECURITY.md`](SECURITY.md) — Coordinated vulnerability disclosure policy
- [`SECURITY_AUDIT_REPORT.md`](SECURITY_AUDIT_REPORT.md) — Executed static/dependency audit outputs
- [`docs/`](docs/) — Architecture, Assurance Case, Roadmap, Literature Matrix, Model/Dataset Cards

## Scope & Safety Disclaimer

AeroGrade-DO is a software-based academic computational study. It does **not** perform physical static blade testing, commercial IEC/DNV type certification, full 3D unsteady CFD, or 20-year multi-bin fatigue rainflow certification (60 s ASTM E1049 1-Hz DEL is used strictly as a comparative ranking metric). External GPL/LGPL solvers (`ccx`, `gmsh`, `openfast`) are isolated behind subprocess boundaries ([`THIRD_PARTY_NOTICES.md`](THIRD_PARTY_NOTICES.md)).

**Tags:** `python` `numpy` `scipy` `calculix` `docker` `github-actions` `ruff` `bandit` `semgrep` `pip-audit` `hypothesis` `kaggle` `yaml` `json` `svg` `markdown` `nrel-5mw` `asme-vv20` `iec-loads` `wind-turbine` `aeroelasticity` `conformal-prediction`
