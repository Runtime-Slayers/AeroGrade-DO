# Assurance Case — AeroGrade-DO

## Top-Level Claim

> Within its stated **software-only academic scope** on the NREL 5-MW (61.5 m) reference turbine, AeroGrade-DO prevents black-box physical invariant violations, detects out-of-distribution (`L4`) covariate shift honestly, and verifies every recommended Pareto blade with an independent fresh CalculiX (`ccx 2.24`) solve.

## Argument & Evidence Structure

| Risk / Failure Mode | Claim / Guarantee | Evidence Artifact |
| :--- | :--- | :--- |
| Unverified geometry or material drift | All reference files and baseline specs are checksummed | `data/SHA256SUMS.txt` (`46/46 OK`), `tests/test_env.py`, `tests/test_docs_refs.py` |
| Disconnected mesh / discretization error | Conformal `S6` mesh (`connected_components == 1`), 3-grid ASME V&V 20 GCI | `artifacts/phase1_gate.json` (`GCI_fine = 0.3136%` tip, `0.1952%` freq1) |
| Data leakage across load shapes | `L4` held strictly disjoint from training, tuning, and scaling | `configs/loads_iec.yaml`, `tests/test_docs_refs.py`, `tests/test_phase3_doe.py` |
| Unphysical ML predictions (`F=0 => u!=0`, asymmetry) | Cholesky SPD factorization enforces symmetry, PD, linearity & zero-load identity | `aerograde_do/core.py`, `tests/test_security_fuzz.py`, `artifacts/kaggle_outputs/results_summary.json` |
| Overconfident surrogate safety margins | Split-conformal `q_(1-alpha)` bounds + ESS covariate-shift reporting | `artifacts/phase6_8/conformal_uq.json`, `aerograde_do/core.py` |
| False optimum passing surrogate only | Mandatory independent fresh `ccx 2.24` truth-gate re-solve | `artifacts/phase6_8_gate.json` (`P031`: `Tsai-Wu = 0.792053`, `eq_err = 0.00412%`) |
| Supply-chain / CI security regressions | SHA-pinned Actions, hash-pinned pip deps, non-root Dockerfile, SAST/fuzz/audit CI | `.github/workflows/ci.yml`, `requirements/`, `Dockerfile`, `SECURITY_AUDIT_REPORT.md` |

## Explicit Non-Claims & Limitations

- No physical static or fatigue full-scale blade testing performed.
- No commercial IEC 61400-5 / DNV type certification.
- 60 s ASTM E1049 1-Hz DEL is a relative ranking metric, not a 20-year multi-bin rainflow fatigue certification.
- External GPL/LGPL solvers (`ccx`, `gmsh`, `openfast`) remain isolated behind subprocess boundaries (`THIRD_PARTY_NOTICES.md`).
