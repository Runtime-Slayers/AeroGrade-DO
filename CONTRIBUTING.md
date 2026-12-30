# Contributing to AeroGrade-DO

Thank you for contributing to **AeroGrade-DO** (`Runtime-Slayers/AeroGrade-DO`).

## 1. Pull Request Workflow

1. Fork or branch from `main` using a descriptive branch name (e.g., `feat/conformal-aci` or `fix/bem-tip-loss`).
2. Keep changes minimal, cohesive, and strictly aligned with SI units (`m`, `kg`, `s`, `N`, `Pa`, `rad`).
3. Ensure no fabricated physics metrics, solver outputs, citations, or hardcoded credentials are introduced.
4. Run all local verification gates before opening a PR:
   ```bash
   pytest -v
   ruff check aerograde_do --select S,B,E,F --ignore E501
   bandit -r aerograde_do -v
   pip-audit
   ```
5. Open a pull request describing the change, motivation, and exact verification outputs.

## 2. Developer Certificate of Origin (DCO 1.1)

Every commit **must** include a `Signed-off-by:` trailer attesting compliance with the [Developer Certificate of Origin v1.1](https://developercertificate.org/):

```bash
git commit -s -m "feat: concise description of change"
```

## 3. Two-Person Review Rule

All pull requests targeting `main`—especially modifications to structural operators, conformal UQ logic, solver wrappers, CI workflows, or hash-pinned dependencies—require:

- Passing CI status (unit tests, Hypothesis fuzzing, `bandit`, `ruff`, `semgrep`, `pip-audit`).
- Approval from at least **one additional reviewer** besides the PR author (two-person integrity rule).

## 4. Reporting Bugs & Security Issues

- Use GitHub Issues for reproducible physics, CAD/mesh, or packaging bugs.
- Do **not** open public issues for security vulnerabilities; follow [`SECURITY.md`](SECURITY.md).
