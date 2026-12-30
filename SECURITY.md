# Security Policy

## Supported Versions

| Version | Supported |
| :--- | :--- |
| `0.1.x` | Yes |
| `< 0.1.0` | No |

## Reporting a Vulnerability

Please **do not** disclose suspected security vulnerabilities, supply-chain issues, or credential exposures in public GitHub issues.

Report privately via **GitHub Private Vulnerability Reporting (Security Advisories)** on `Runtime-Slayers/AeroGrade-DO`:

1. Go to the repository **Security** tab → **Report a vulnerability**.
2. Provide a concise description, affected module/version, reproduction steps, and potential impact.
3. Expected response timeline:
   - Initial acknowledgment: within **72 hours**.
   - Triage & severity assessment: within **7 days**.
   - Coordinated remediation/advisory target: within **30 days** for critical/high issues.

## Security Boundaries & Hardening

- External solvers (`ccx`, `gmsh`, `openfast`, `SONATA`) are isolated via subprocess boundaries with explicit argument lists (`shell=False`) and zero untrusted code evaluation.
- Container images (`Dockerfile`) install hash-pinned dependencies (`--require-hashes`) and run strictly as a non-root user.
- Release publishing uses GitHub Actions **OIDC PyPI Trusted Publishing** (no long-lived PyPI API tokens stored in repository secrets).
- Never commit `.env`, API tokens, `kaggle.json`, private keys, or credential material.
