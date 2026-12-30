# Governance — AeroGrade-DO

**AeroGrade-DO** is maintained under the [`Runtime-Slayers`](https://github.com/Runtime-Slayers) GitHub organization.

## 1. Maintainer Roles & Continuity

- **Core Maintainers:** Responsible for scientific integrity, solver verification gates, release tagging, PyPI Trusted Publishing, and dependency updates.
- **Continuity Policy:** At least two active maintainers retain repository admin/triage access under `Runtime-Slayers` to prevent single-point-of-failure ownership. When a maintainer steps down, responsibilities are documented and transferred via pull request to this file.

## 2. Two-Person Review & Change Control

- Direct unreviewed pushes to `main` are prohibited by policy.
- Changes affecting physics invariants (`K_r`, `M_r`, Tsai-Wu, BEM), conformal uncertainty quantification, solver boundaries, `.github/workflows/*.yml`, `Dockerfile`, or `requirements/*.txt` require peer review by a second maintainer before merge.

## 3. Testing, Scientific Integrity & Security Policy

- **Zero Fabricated Results:** Structural labels, surrogate metrics, benchmark tables, and security audit results must originate from reproducible, executed commands or verified reference sources.
- **Automated Verification:** Pull requests must pass `pytest` (unit + Hypothesis fuzzing), `ruff`, `bandit`, `semgrep`, and `pip-audit`.
- **SHA/Hash Pinning:** GitHub Actions workflows must pin full 40-character commit SHAs, and Python runtime/container dependency manifests must use SHA-256 hash pinning (`--require-hashes`).
- **Scope Honesty:** Releases must retain explicit software-only academic scope disclaimers (no physical blade certification or commercial IEC/DNV approval).

## 4. Decision Making

Technical and roadmap decisions are resolved by consensus among maintainers in GitHub Issues/PRs. When consensus stalls, maintainers record trade-offs and a final rationale in `docs/ROADMAP.md` or an architectural decision note.
