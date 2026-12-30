#!/usr/bin/env python3
"""Pure-stdlib environment and solver capability audit for AeroGrade-DO.

Safe across Python 3.9-3.15 and Seatbelt sandboxed execution.
"""

from __future__ import annotations

import argparse
import datetime
import json
import os
import platform
import shutil
import subprocess
import sys
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple


PACKAGE_SPECS: List[Tuple[str, str, List[str]]] = [
    ("build123d", "build123d", ["build123d"]),
    ("gmsh", "gmsh", ["gmsh", "python-gmsh"]),
    ("meshio", "meshio", ["meshio"]),
    ("pyvista", "pyvista", ["pyvista"]),
    ("trimesh", "trimesh", ["trimesh"]),
    ("openfast", "openfast_toolbox", ["openfast_toolbox", "openfast"]),
    ("SONATA", "SONATA", ["SONATA", "sonata"]),
    ("ROSCO", "rosco", ["rosco", "ROSCO"]),
    ("torch", "torch", ["torch"]),
    ("scikit-learn", "sklearn", ["scikit-learn"]),
    ("xgboost", "xgboost", ["xgboost"]),
    ("lightgbm", "lightgbm", ["lightgbm"]),
    ("optuna", "optuna", ["optuna"]),
    ("pymoo", "pymoo", ["pymoo"]),
    ("mapie", "mapie", ["mapie"]),
    ("streamlit", "streamlit", ["streamlit"]),
    ("matplotlib", "matplotlib", ["matplotlib"]),
    ("plotly", "plotly", ["plotly"]),
    ("pytest", "pytest", ["pytest"]),
    ("ruff", "ruff", ["ruff"]),
    ("kaggle", "kaggle", ["kaggle"]),
    ("huggingface_hub", "huggingface_hub", ["huggingface_hub"]),
    ("pyyaml", "yaml", ["PyYAML", "pyyaml"]),
    ("pypdf", "pypdf", ["pypdf"]),
    ("pymupdf", "fitz", ["PyMuPDF", "pymupdf"]),
    ("numpy", "numpy", ["numpy"]),
    ("scipy", "scipy", ["scipy"]),
    ("pandas", "pandas", ["pandas"]),
    ("ocp", "OCP", ["ocp", "cadquery-ocp"]),
]

CLI_SOLVERS: List[Tuple[str, List[str]]] = [
    ("ccx", ["ccx", "-v"]),
    ("openfast", ["openfast", "-v"]),
    ("gmsh", ["gmsh", "--version"]),
    ("SONATA", ["SONATA", "--help"]),
    ("ROSCO", ["ROSCO", "--version"]),
    ("docker", ["docker", "--version"]),
    ("colima", ["colima", "--version"]),
    ("kaggle", ["kaggle", "--version"]),
    ("conda", ["conda", "--version"]),
    ("uv", ["uv", "--version"]),
    ("git", ["git", "--version"]),
    ("gh", ["gh", "--version"]),
    ("ruff", ["ruff", "--version"]),
    ("pytest", ["pytest", "--version"]),
]

PROBE_CODE = (
    "import importlib.metadata, importlib.util, json, sys\n"
    "specs = json.loads(sys.argv[1])\n"
    "out = {}\n"
    "for key, mod_name, dist_names in specs:\n"
    "    version = None\n"
    "    path = None\n"
    "    avail = False\n"
    "    for d in dist_names:\n"
    "        try:\n"
    "            version = importlib.metadata.version(d)\n"
    "            avail = True\n"
    "            break\n"
    "        except Exception:\n"
    "            pass\n"
    "    try:\n"
    "        spec = importlib.util.find_spec(mod_name)\n"
    "        if spec is not None:\n"
    "            avail = True\n"
    "            if spec.origin and spec.origin != 'namespace':\n"
    "                path = spec.origin\n"
    "            elif spec.submodule_search_locations:\n"
    "                path = list(spec.submodule_search_locations)[0]\n"
    "            if version is None:\n"
    "                try:\n"
    "                    mod = importlib.import_module(mod_name)\n"
    "                    version = getattr(mod, '__version__', None)\n"
    "                except Exception:\n"
    "                    pass\n"
    "    except Exception:\n"
    "        pass\n"
    "    out[key] = {'available': avail, 'version': version, 'path': path}\n"
    "print(json.dumps(out))\n"
)


def safe_run(cmd: List[str], timeout: float = 8.0) -> Tuple[Optional[int], str, str, Optional[str]]:
    try:
        proc = subprocess.run(
            cmd,
            capture_output=True,
            text=True,
            timeout=timeout,
            check=False,
        )
        return proc.returncode, proc.stdout.strip(), proc.stderr.strip(), None
    except PermissionError as exc:
        return None, "", "", f"PermissionError: {exc}"
    except FileNotFoundError as exc:
        return None, "", "", f"FileNotFoundError: {exc}"
    except subprocess.TimeoutExpired:
        return None, "", "", f"TimeoutExpired after {timeout}s"
    except OSError as exc:
        return None, "", "", f"OSError: {exc}"


def probe_host(repo_root: Path) -> Dict[str, Any]:
    sys_name = platform.system()
    os_str = platform.platform()
    if sys_name == "Darwin":
        rc, out, _, _ = safe_run(["sw_vers", "-productVersion"], timeout=4.0)
        ver = out if rc == 0 and out else platform.mac_ver()[0]
        if ver:
            os_str = f"macOS {ver}"

    cpu_brand = platform.processor() or "unknown"
    if sys_name == "Darwin":
        rc, out, _, _ = safe_run(["sysctl", "-n", "machdep.cpu.brand_string"], timeout=4.0)
        if rc == 0 and out:
            cpu_brand = out

    ram_bytes: Optional[int] = None
    if sys_name == "Darwin":
        rc, out, _, _ = safe_run(["sysctl", "-n", "hw.memsize"], timeout=4.0)
        if rc == 0 and out.isdigit():
            ram_bytes = int(out)
    if ram_bytes is None and hasattr(os, "sysconf"):
        try:
            ram_bytes = int(os.sysconf("SC_PAGE_SIZE") * os.sysconf("SC_PHYS_PAGES"))
        except (ValueError, OSError):
            ram_bytes = None

    disk_free = shutil.disk_usage(repo_root).free
    return {
        "os": os_str,
        "arch": platform.machine(),
        "cpu": f"{cpu_brand} ({os.cpu_count()} logical cores)",
        "cpu_brand": cpu_brand,
        "cpu_cores": os.cpu_count(),
        "ram_bytes": ram_bytes,
        "disk_free_bytes": disk_free,
    }


def candidate_python_paths() -> List[Tuple[str, str]]:
    home = Path.home()
    raw_candidates: List[Tuple[str, Optional[str]]] = [
        ("miniconda_aerograde_do", str(home / "miniconda3" / "envs" / "aerograde_do" / "bin" / "python")),
        ("venv_aerograde_do", str(home / ".venvs" / "aerograde_do" / "bin" / "python")),
        ("miniconda_base", str(home / "miniconda3" / "bin" / "python")),
        ("anaconda_base", "/opt/anaconda3/bin/python"),
        ("homebrew_python3.12", "/opt/homebrew/bin/python3.12"),
        ("which_python3.12", shutil.which("python3.12")),
        ("which_python3", shutil.which("python3")),
        ("system_python3", "/usr/bin/python3"),
        ("sys_executable", sys.executable),
    ]
    deduped: List[Tuple[str, str]] = []
    seen: set[str] = set()
    for name, raw in raw_candidates:
        if not raw:
            continue
        # Normalize path without dereferencing venv symlinks, because Python venvs
        # determine sys.prefix/site-packages from the symlink location (pyvenv.cfg).
        key = os.path.abspath(os.path.expanduser(raw))
        if key in seen:
            continue
        seen.add(key)
        deduped.append((name, raw))
    return deduped


def probe_python_environments() -> Tuple[List[Dict[str, Any]], Dict[str, Any]]:
    envs: List[Dict[str, Any]] = []
    active_abs = os.path.abspath(sys.executable)
    for name, raw_path in candidate_python_paths():
        p = Path(raw_path)
        exists = False
        resolved = raw_path
        exists_err: Optional[str] = None
        try:
            exists = p.exists()
            if exists:
                resolved = str(p.resolve())
        except OSError as exc:
            exists_err = f"{type(exc).__name__}: {exc}"

        entry: Dict[str, Any] = {
            "name": name,
            "path": raw_path,
            "resolved_path": resolved,
            "exists": exists,
            "accessible": False,
            "version": None,
            "is_active": os.path.abspath(raw_path) == active_abs,
            "error": exists_err,
        }
        if exists or exists_err is None:
            rc, out, err, run_err = safe_run([raw_path, "-c", "import sys; print(sys.version.split()[0])"], timeout=5.0)
            if run_err:
                entry["error"] = run_err
            elif rc == 0 and out:
                entry["accessible"] = True
                entry["version"] = out.splitlines()[-1].strip()
                entry["exists"] = True
            else:
                entry["error"] = err or f"exit_code={rc}"
        envs.append(entry)

    conda_info: Dict[str, Any] = {"conda_accessible": False, "envs": [], "aerograde_do_present": False, "error": None}
    conda_bin = find_binary("conda")
    if conda_bin:
        rc, out, err, run_err = safe_run([conda_bin, "env", "list", "--json"], timeout=10.0)
        if run_err:
            conda_info["error"] = run_err
        elif rc == 0 and out:
            try:
                parsed = json.loads(out)
                env_list = parsed.get("envs", [])
                conda_info["conda_accessible"] = True
                conda_info["envs"] = env_list
                conda_info["aerograde_do_present"] = any(Path(e).name == "aerograde_do" for e in env_list)
            except json.JSONDecodeError as exc:
                conda_info["error"] = f"JSONDecodeError: {exc}"
        else:
            conda_info["error"] = err or f"exit_code={rc}"
    else:
        conda_info["error"] = "conda binary not found or inaccessible"

    return envs, conda_info


def probe_python_packages(envs: List[Dict[str, Any]]) -> Tuple[Dict[str, Any], Optional[str]]:
    accessible = [e for e in envs if e.get("accessible")]
    priority_order = [
        "miniconda_aerograde_do",
        "venv_aerograde_do",
        "miniconda_base",
        "anaconda_base",
        "homebrew_python3.12",
        "which_python3.12",
        "sys_executable",
    ]
    rank_map = {name: i for i, name in enumerate(priority_order)}
    accessible.sort(key=lambda e: rank_map.get(e["name"], 99))

    per_interp: Dict[str, Dict[str, Any]] = {}
    payload = json.dumps(PACKAGE_SPECS)
    for env in accessible:
        rc, out, _, _ = safe_run([env["path"], "-c", PROBE_CODE, payload], timeout=15.0)
        if rc == 0 and out:
            try:
                per_interp[env["path"]] = json.loads(out)
            except json.JSONDecodeError:
                pass

    best_interp = accessible[0]["path"] if accessible else None
    aggregated: Dict[str, Any] = {}
    for key, _, _ in PACKAGE_SPECS:
        found_in: List[Dict[str, Any]] = []
        chosen: Optional[Dict[str, Any]] = None
        for env in accessible:
            res = per_interp.get(env["path"], {}).get(key)
            if res and res.get("available"):
                item = {
                    "interpreter": env["path"],
                    "version": res.get("version"),
                    "path": res.get("path"),
                }
                found_in.append(item)
                if chosen is None:
                    chosen = item
        active_res = per_interp.get(sys.executable, {}).get(key)
        aggregated[key] = {
            "available": chosen is not None,
            "version": chosen["version"] if chosen else None,
            "path": chosen["path"] if chosen else None,
            "location": chosen["path"] if chosen else None,
            "interpreter": chosen["interpreter"] if chosen else None,
            "active_env_available": bool(active_res and active_res.get("available")),
            "found_in": found_in,
        }
    return aggregated, best_interp


def find_binary(name: str) -> Optional[str]:
    direct = shutil.which(name)
    if direct:
        return direct
    home = Path.home()
    search_dirs = [
        home / "miniconda3" / "envs" / "aerograde_do" / "bin",
        home / ".venvs" / "aerograde_do" / "bin",
        home / "miniconda3" / "bin",
        Path("/opt/anaconda3/bin"),
        Path("/opt/homebrew/bin"),
        Path("/usr/local/bin"),
    ]
    for d in search_dirs:
        cand = d / name
        try:
            if cand.exists() and os.access(cand, os.X_OK):
                return str(cand)
        except OSError:
            continue
    return None


def probe_cli_solvers() -> Dict[str, Any]:
    out: Dict[str, Any] = {}
    for name, version_cmd in CLI_SOLVERS:
        bin_path = find_binary(name)
        if not bin_path:
            out[name] = {
                "available": False,
                "path": None,
                "version": None,
                "status_note": "not found on PATH or standard conda/venv/homebrew directories",
            }
            continue

        cmd = [bin_path] + version_cmd[1:]
        rc, stdout, stderr, run_err = safe_run(cmd, timeout=6.0)
        if run_err:
            out[name] = {
                "available": False,
                "path": bin_path,
                "version": None,
                "status_note": f"inaccessible in current execution context ({run_err})",
            }
            continue

        combined = stdout or stderr
        first_line = combined.splitlines()[0].strip() if combined else None
        out[name] = {
            "available": True,
            "path": bin_path,
            "version": first_line,
            "status_note": "ok" if rc == 0 else f"binary present (version probe rc={rc})",
        }
    return out


def build_recommendations(
    envs: List[Dict[str, Any]],
    conda_info: Dict[str, Any],
    cli_solvers: Dict[str, Any],
    packages: Dict[str, Any],
) -> Dict[str, Any]:
    has_aerograde = any(
        e["name"] in ("miniconda_aerograde_do", "venv_aerograde_do") and e.get("accessible")
        for e in envs
    ) or conda_info.get("aerograde_do_present", False)

    missing_solvers = [k for k in ("ccx", "openfast", "SONATA", "ROSCO", "gmsh") if not cli_solvers.get(k, {}).get("available")]
    return {
        "recommended_python": "3.12 (~/miniconda3/envs/aerograde_do or ~/.venvs/aerograde_do)",
        "aerograde_do_env_ready": has_aerograde,
        "missing_primary_solvers": missing_solvers,
        "macos_arm64_native": {
            "supported": [
                "openfast (conda-forge, arm64)",
                "calculix/ccx (conda-forge, arm64)",
                "rosco (conda-forge, arm64)",
                "gmsh (Homebrew / conda-forge, arm64)",
                "build123d + ocp (conda-forge / PyPI, Python 3.12)",
                "pymoo, mapie, torch (MPS), scikit-learn, xgboost, lightgbm, optuna, streamlit",
            ],
            "caveats": [
                "Default Homebrew python3 is 3.15.2 — never use for Phase 1+ CAD/ML stack; target Python 3.12.",
                "16 GiB unified RAM caps large 3D shell/solid CalculiX FEM sweeps and deep ensembles.",
                "Seatbelt sandbox blocks ~/miniconda3 and /opt/anaconda3 unless executed outside sandbox.",
            ],
        },
        "linux_x86_64_docker_or_kaggle": {
            "required_for": [
                "WISDEM/SONATA (pythonocc-core + ANBA4/VABS; requires CONDA_SUBDIR=osx-64 Rosetta 2 or linux/amd64 Docker)"
            ],
            "recommended_for": [
                "Reproducible Linux x86_64 CI parity (colima + docker --platform linux/amd64)",
                "Large multi-fidelity CalculiX/OpenFAST/PyTorch surrogate sweeps (Kaggle CPU/GPU workers)",
            ],
        },
        "solver_notes": {
            "ccx": cli_solvers.get("ccx", {}).get("status_note"),
            "openfast": cli_solvers.get("openfast", {}).get("status_note"),
            "SONATA": cli_solvers.get("SONATA", {}).get("status_note"),
            "ROSCO": cli_solvers.get("ROSCO", {}).get("status_note"),
            "build123d_pkg": "available" if packages.get("build123d", {}).get("available") else "missing — install in Python 3.12 aerograde_do env",
        },
        "bootstrap_commands": [
            "conda create -y -n aerograde_do -c conda-forge python=3.12 openfast calculix rosco gmsh python-gmsh ocp pymoo mapie meshio pyvista trimesh pypdf pymupdf pyyaml pytest ruff numpy scipy pandas scikit-learn xgboost lightgbm optuna matplotlib plotly streamlit huggingface_hub kaggle",
            "conda create -y -n sonata_x64 -c conda-forge CONDA_SUBDIR=osx-64 python=3.11  # isolated Rosetta 2 env for WISDEM/SONATA",
        ],
    }


def main() -> int:
    parser = argparse.ArgumentParser(description="AeroGrade-DO environment and solver capability audit.")
    parser.add_argument("--out", default="artifacts/env_manifest.json", help="Output manifest JSON path.")
    args = parser.parse_args()

    repo_root = Path(__file__).resolve().parents[1]
    out_path = Path(args.out)
    if not out_path.is_absolute():
        out_path = repo_root / out_path
    out_path.parent.mkdir(parents=True, exist_ok=True)

    host = probe_host(repo_root)
    envs, conda_info = probe_python_environments()
    packages, best_interp = probe_python_packages(envs)
    cli_solvers = probe_cli_solvers()
    recommendations = build_recommendations(envs, conda_info, cli_solvers, packages)

    manifest = {
        "schema_version": "1.0",
        "project": "AeroGrade-DO",
        "audit_timestamp_utc": datetime.datetime.now(datetime.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "active_interpreter": sys.executable,
        "best_accessible_interpreter": best_interp,
        "host": host,
        "python_environments": envs,
        "conda_environments": conda_info,
        "python_packages": packages,
        "cli_solvers": cli_solvers,
        "platform_recommendations": recommendations,
    }

    out_path.write_text(json.dumps(manifest, indent=2) + "\n", encoding="utf-8")
    avail_pkgs = sum(1 for v in packages.values() if v.get("available"))
    avail_cli = sum(1 for v in cli_solvers.values() if v.get("available"))
    print(f"Wrote {out_path} (accessible_envs={sum(1 for e in envs if e['accessible'])}, pkgs={avail_pkgs}/{len(packages)}, cli={avail_cli}/{len(cli_solvers)})")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
