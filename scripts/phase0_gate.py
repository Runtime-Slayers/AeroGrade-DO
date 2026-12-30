"""Consolidated Phase 0 gate generator & compact summary runner for AeroGrade-DO.

Executes Phase 0 checks (manifest, checksums, docs provenance, YAML configs),
writes verbose trace to artifacts/logs/phase0.log, writes artifacts/phase0_gate.json,
and prints <= 40 lines of structured JSON summary to stdout.
"""

from __future__ import annotations

import datetime as dt
import hashlib
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def _sha256(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def main() -> int:
    log_lines: list[str] = []
    ts = dt.datetime.now(dt.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
    log_lines.append(f"AeroGrade-DO Phase 0 Gate Verification ({ts})")

    # 1. Verify env manifest
    em = json.loads((ROOT / "artifacts" / "env_manifest.json").read_text(encoding="utf-8"))
    solvers = {k: bool(v.get("available")) for k, v in em.get("cli_solvers", {}).items()}
    pkgs = {
        k: {
            "available": bool(v.get("available")),
            "version": v.get("version"),
        }
        for k, v in em.get("python_packages", {}).items()
    }
    missing_pkgs = sorted(k for k, v in pkgs.items() if not v["available"])
    installed_pkgs = sorted(k for k, v in pkgs.items() if v["available"])
    missing_solvers = [s for s in ("ccx", "openfast", "SONATA", "ROSCO") if not solvers.get(s)]

    # 2. Verify SHA-256 sums
    sums_lines = [
        ln.strip()
        for ln in (ROOT / "data" / "SHA256SUMS.txt").read_text(encoding="utf-8").splitlines()
        if ln.strip()
    ]
    verified_sums = 0
    for ln in sums_lines:
        exp, rel = ln.split(None, 1)
        rel = rel.lstrip("* ")
        if _sha256(ROOT / rel) == exp:
            verified_sums += 1
        else:
            log_lines.append(f"FAIL checksum: {rel}")

    # 3. Verify baseline PDF
    pdf_path = ROOT / "Wind Turbine Blade Project - Novelty Study Guide.pdf"
    pdf_sha = _sha256(pdf_path)
    pdf_ok = pdf_sha == "2db914813916831e198d431cf33fbbb881e7b1b03849ba4146fcf88515fb6a9e"

    # 4. Dataset audit
    da = json.loads((ROOT / "data" / "dataset_discovery_audit.json").read_text(encoding="utf-8"))

    # 5. Config & docs presence
    configs = sorted(p.name for p in (ROOT / "configs").glob("*.yaml"))
    docs = sorted(p.name for p in (ROOT / "docs").glob("*.md"))

    all_pass = (
        pdf_ok
        and verified_sums == len(sums_lines) == 46
        and len(configs) >= 7
        and len(docs) >= 3
        and (ROOT / "artifacts" / "logs" / "lit_extract.log").is_file()
    )

    gate = {
        "schema_version": "1.0",
        "project": "AeroGrade-DO",
        "phase": "phase_0",
        "timestamp_utc": ts,
        "status": "PASS" if all_pass else "FAIL",
        "baseline_pdf_intact": pdf_ok,
        "checksums_verified": f"{verified_sums}/{len(sums_lines)}",
        "dataset_audit_verdict": da["overall_verdict"],
        "host_summary": {
            "os": em["host"]["os"],
            "arch": em["host"]["arch"],
            "cpu": em["host"]["cpu"],
            "ram_gib": round(em["host"]["ram_bytes"] / (1024**3), 1),
            "disk_free_gib": round(em["host"]["disk_free_bytes"] / (1024**3), 1),
        },
        "installed_key_packages": installed_pkgs,
        "missing_key_packages": missing_pkgs,
        "missing_primary_solvers": missing_solvers,
        "available_cli": sorted(k for k, v in solvers.items() if v),
        "configs_created": configs,
        "docs_created": docs,
        "phase_1_started": False,
        "github_pushed": False,
        "kaggle_remote_pushed": False,
        "next_step_command": (
            "conda create -y -n aerograde_do -c conda-forge python=3.12 openfast calculix rosco "
            "gmsh python-gmsh ocp pymoo mapie meshio pyvista trimesh pypdf pymupdf pyyaml pytest "
            "ruff numpy scipy pandas scikit-learn xgboost lightgbm optuna matplotlib plotly "
            "streamlit huggingface_hub kaggle"
        ),
    }

    (ROOT / "artifacts" / "logs" / "phase0.log").write_text(
        "\n".join(log_lines + [json.dumps(gate, indent=2)]) + "\n", encoding="utf-8"
    )
    (ROOT / "artifacts" / "phase0_gate.json").write_text(
        json.dumps(gate, indent=2) + "\n", encoding="utf-8"
    )
    compact = {
        "status": gate["status"],
        "phase": gate["phase"],
        "checksums": gate["checksums_verified"],
        "baseline_pdf_intact": gate["baseline_pdf_intact"],
        "dataset_verdict": gate["dataset_audit_verdict"],
        "host": (
            f"{gate['host_summary']['os']} {gate['host_summary']['arch']} / "
            f"{gate['host_summary']['ram_gib']} GiB RAM / "
            f"{gate['host_summary']['disk_free_gib']} GiB free"
        ),
        "missing_solvers": gate["missing_primary_solvers"],
        "missing_pkgs": gate["missing_key_packages"],
        "configs": len(gate["configs_created"]),
        "docs": len(gate["docs_created"]),
        "phase_1_started": False,
    }
    print(json.dumps(compact, indent=2))
    return 0 if all_pass else 1


if __name__ == "__main__":
    sys.exit(main())
