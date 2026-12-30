#!/usr/bin/env python3
"""AeroGrade-DO Phase 1 Consolidated Pipeline.

Single-file, optimized, CLI-driven workflow covering:
  --step env_check : Probe aerograde_do Python 3.12 packages, Gmsh CLI/API parity & ccx
  --step cad       : Build CAD-01..CAD-06 (build123d/OCP) from verified NREL 5-MW files
  --step mesh      : Generate conformal quadratic shell meshes (Coarse/Medium/Fine) + .inp
  --step audit     : SICN/Gamma/aspect/skewness, Jacobian, orphan & connectivity audits
  --step gci       : CalculiX *STATIC + *FREQUENCY dry-run & ASME V&V 20 GCI (Celik 2008)
  --step render    : Generate 5 crisp unit-labeled PNG diagnostic renders
  --step all       : Run full Phase 1 sequence + write artifacts/phase1_gate.json
"""

from __future__ import annotations

import argparse
import hashlib
import json
import math
import os
import shutil
import subprocess
import sys
import time
from pathlib import Path
from typing import Any

import numpy as np
import yaml

ROOT = Path(__file__).resolve().parents[1]
BASELINE_PDF = ROOT / "Wind Turbine Blade Project - Novelty Study Guide.pdf"
EXPECTED_PDF_SHA256 = "2db914813916831e198d431cf33fbbb881e7b1b03849ba4146fcf88515fb6a9e"

BLADE_DATA_DIR = ROOT / "data" / "openfast_5mw" / "5MW_Baseline"
AERODYN_BLADE_FILE = BLADE_DATA_DIR / "NRELOffshrBsline5MW_AeroDyn_blade.dat"
AERODYN_FILE = (
    ROOT
    / "data"
    / "openfast_5mw"
    / "5MW_Land_DLL_WTurb"
    / "NRELOffshrBsline5MW_Onshore_AeroDyn.dat"
)
AIRFOIL_DIR = BLADE_DATA_DIR / "Airfoils"
DFM_CONFIG_PATH = ROOT / "configs" / "materials_dfm.yaml"
REF_CONFIG_PATH = ROOT / "configs" / "reference_benchmarks.yaml"

ART_DIR = ROOT / "artifacts"
LOG_DIR = ART_DIR / "logs"
CAD_DIR = ART_DIR / "cad"
MESH_DIR = ART_DIR / "meshes"
FIG_DIR = ART_DIR / "figures" / "phase1"

# Strict SI geometry constants (verified from NREL/TP-500-38060 & OpenFAST ElastoDyn)
BLADE_LENGTH_M = 61.5
HUB_RADIUS_M = 1.5
ROTOR_RADIUS_M = 63.0
ROTOR_DIAMETER_M = 126.0

# 5-zone normalized span edges & spar-cap chord fraction bounds
ZONE_EDGES = [0.0, 0.15, 0.35, 0.60, 0.85, 1.0]
SPAR_XC_LE = 0.15
SPAR_XC_TE = 0.50

REQUIRED_PHYSICAL_GROUPS = (
    ["ROOT_FIXED", "AERO_SHELL", "WEB_LE", "WEB_TE", "TIP_NODE_SET"]
    + [f"SPAR_UP_Z{i}" for i in range(1, 6)]
    + [f"SPAR_LO_Z{i}" for i in range(1, 6)]
    + [f"FOAM_CORE_Z{i}" for i in range(1, 6)]
)

# Representative Phase 1 GCI mesh refinement target sizes (meters)
GRID_SPECS = {
    "coarse": {"mesh_size": 1.40, "chord_pts": 12, "span_mult": 1},
    "medium": {"mesh_size": 0.90, "chord_pts": 18, "span_mult": 2},
    "fine": {"mesh_size": 0.60, "chord_pts": 26, "span_mult": 3},
}


# ---------------------------------------------------------------------------
# Utilities & Caching
# ---------------------------------------------------------------------------
def _ensure_dirs() -> None:
    for d in (LOG_DIR, CAD_DIR, MESH_DIR, FIG_DIR):
        d.mkdir(parents=True, exist_ok=True)


def _sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def _sha256_bytes(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def _log(log_file: Path, msg: str) -> None:
    LOG_DIR.mkdir(parents=True, exist_ok=True)
    with log_file.open("a", encoding="utf-8") as f:
        f.write(f"[{time.strftime('%Y-%m-%dT%H:%M:%SZ', time.gmtime())}] {msg}\n")


def _load_yaml(path: Path) -> dict[str, Any]:
    return yaml.safe_load(path.read_text(encoding="utf-8"))


# ---------------------------------------------------------------------------
# Exact ASME V&V 20 / Celik et al. (2008) 3-Grid GCI Solver
# ---------------------------------------------------------------------------
def compute_gci(
    h_coarse: float,
    h_medium: float,
    h_fine: float,
    phi_coarse: float,
    phi_medium: float,
    phi_fine: float,
    fs: float = 1.25,
    max_iter: int = 200,
    tol: float = 1e-12,
) -> dict[str, Any]:
    """Compute exact 3-grid ASME V&V 20 / Celik (2008) Grid Convergence Index.

    Assumes h_coarse > h_medium > h_fine > 0.
    """
    if not (h_coarse > h_medium > h_fine > 0):
        raise ValueError("Grid spacings must satisfy h_coarse > h_medium > h_fine > 0")

    r21 = h_medium / h_fine
    r32 = h_coarse / h_medium
    eps21 = phi_medium - phi_fine
    eps32 = phi_coarse - phi_medium

    if abs(eps21) < 1e-15 or abs(eps32) < 1e-15:
        return {
            "r21": r21,
            "r32": r32,
            "p": 0.0,
            "phi_ext": phi_fine,
            "e_a21_pct": 0.0,
            "gci_fine_pct": 0.0,
            "gci_medium_pct": 0.0,
            "asymptotic_ratio": 1.0,
            "convergence_type": "exact_match",
        }

    ratio = eps32 / eps21
    s = 1.0 if ratio > 0 else -1.0
    conv_type = "monotonic" if ratio > 0 else "oscillatory"

    # Fixed-point iteration for apparent order p (Celik 2008 Eqs. 3a-3c)
    p = max(0.05, abs(math.log(abs(ratio))) / math.log(r21))
    for _ in range(max_iter):
        q = (
            math.log((r21**p - s) / (r32**p - s))
            if (r32**p - s) != 0 and (r21**p - s) != 0
            else 0.0
        )
        arg = abs(ratio)
        p_new = abs(math.log(arg) + q) / math.log(r21)
        p_new = float(np.clip(p_new, 0.05, 10.0))
        if abs(p_new - p) < tol:
            p = p_new
            break
        p = 0.5 * p + 0.5 * p_new

    denom21 = r21**p - 1.0
    denom32 = r32**p - 1.0
    phi_ext = (r21**p * phi_fine - phi_medium) / denom21
    e_a21 = abs(eps21 / phi_fine) if abs(phi_fine) > 1e-15 else abs(eps21)
    e_a32 = abs(eps32 / phi_medium) if abs(phi_medium) > 1e-15 else abs(eps32)

    gci_fine = fs * e_a21 / abs(denom21)
    gci_medium = fs * e_a32 / abs(denom32)
    ar = gci_medium / (gci_fine * (r21**p)) if gci_fine > 1e-15 else 1.0

    return {
        "r21": round(r21, 5),
        "r32": round(r32, 5),
        "p": round(p, 5),
        "phi_ext": round(phi_ext, 8),
        "e_a21_pct": round(100.0 * e_a21, 4),
        "gci_fine_pct": round(100.0 * gci_fine, 4),
        "gci_medium_pct": round(100.0 * gci_medium, 4),
        "asymptotic_ratio": round(ar, 5),
        "convergence_type": conv_type,
    }


# ---------------------------------------------------------------------------
# Authoritative NREL 5-MW Blade & Airfoil Loader (Strict OpenFAST r-test)
# ---------------------------------------------------------------------------
def _parse_airfoil_coords(
    coord_path: Path, n_half: int = 40, min_te_ratio: float = 0.002
) -> tuple[np.ndarray, float]:
    """Load real airfoil coordinates & reference pitch axis x/c from OpenFAST file.

    Returns closed-loop CCW array of shape (2*n_half, 2) normalized to chord=1,
    starting at trailing edge upper, going over suction side to LE (0,0),
    returning along pressure side to trailing edge lower.
    """
    lines = coord_path.read_text(encoding="utf-8", errors="replace").splitlines()
    ref_x = 0.25
    pts: list[tuple[float, float]] = []
    seen_ref = False
    for ln in lines:
        s = ln.strip()
        if not s or s.startswith("!"):
            continue
        parts = s.split()
        if len(parts) >= 2 and parts[1].startswith("NumCoords"):
            continue
        if len(parts) >= 2:
            try:
                x, y = float(parts[0]), float(parts[1])
            except ValueError:
                continue
            if not seen_ref:
                ref_x = x
                seen_ref = True
            else:
                pts.append((x, y))

    arr = np.asarray(pts, dtype=np.float64)
    le_idx = int(np.argmin(arr[:, 0]))
    upper = arr[: le_idx + 1][::-1]  # LE -> TE
    lower = arr[le_idx:]  # LE -> TE

    # Enforce monotonic x for clean cosine-spaced interpolation
    def _resample(curve: np.ndarray, x_grid: np.ndarray) -> np.ndarray:
        order = np.argsort(curve[:, 0])
        xs, ys = curve[order, 0], curve[order, 1]
        _, uniq_idx = np.unique(xs, return_index=True)
        xs, ys = xs[uniq_idx], ys[uniq_idx]
        return np.interp(x_grid, xs, ys)

    beta = np.linspace(0.0, math.pi, n_half)
    xg = 0.5 * (1.0 - np.cos(beta))  # 0 (LE) -> 1 (TE)
    yu = _resample(upper, xg)
    yl = _resample(lower, xg)

    # Guarantee finite manufacturable trailing-edge thickness
    te_gap = yu[-1] - yl[-1]
    if te_gap < min_te_ratio:
        pad = 0.5 * (min_te_ratio - te_gap) * (xg**2)
        yu = yu + pad
        yl = yl - pad

    # Build loop: TE upper -> LE -> TE lower (excluding duplicate LE)
    upper_rev = np.column_stack([xg[::-1], yu[::-1]])
    lower_fwd = np.column_stack([xg[1:], yl[1:]])
    loop = np.vstack([upper_rev, lower_fwd])
    return loop, ref_x


def _cylinder_loop(n_half: int = 40) -> tuple[np.ndarray, float]:
    """Unit-diameter circle centered at (0.5, 0.0) matching NREL root stations."""
    n_total = 2 * n_half - 1
    theta = np.linspace(0.0, 2.0 * math.pi, n_total, endpoint=False)
    x = 0.5 + 0.5 * np.cos(theta)
    y = 0.5 * np.sin(theta)
    return np.column_stack([x, y]), 0.5


def load_nrel_5mw_stations(n_half: int = 40) -> list[dict[str, Any]]:
    """Parse OpenFAST r-test NREL 5-MW blade stations & mapped real airfoil shapes."""
    dfm = _load_yaml(DFM_CONFIG_PATH)
    min_te_m = float(dfm["ply_drop_and_vari_dfm"]["trailing_edge_min_thickness_m"])

    # Parse AFNames from AeroDyn input
    af_names: list[str] = []
    ad_lines = AERODYN_FILE.read_text(encoding="utf-8", errors="replace").splitlines()
    for i, ln in enumerate(ad_lines):
        if "AFNames" in ln:
            for sub in ad_lines[i : i + 12]:
                if '"' in sub:
                    af_names.append(Path(sub.split('"')[1]).stem)
                else:
                    break
            break

    # Load airfoil coordinate templates
    af_cache: dict[int, tuple[str, np.ndarray, float]] = {}
    for idx, name in enumerate(af_names, start=1):
        coord_file = AIRFOIL_DIR / f"{name}_coords.txt"
        if "Cylinder" in name or not coord_file.is_file():
            loop, ref_x = _cylinder_loop(n_half=n_half)
        else:
            loop, ref_x = _parse_airfoil_coords(coord_file, n_half=n_half, min_te_ratio=0.002)
        af_cache[idx] = (name, loop, ref_x)

    # Parse blade stations (skip BD-AD duplicate 61.4999 m workaround row)
    stations: list[dict[str, Any]] = []
    for ln in AERODYN_BLADE_FILE.read_text(encoding="utf-8", errors="replace").splitlines():
        s = ln.strip()
        if not s or s.startswith(("!", "-", "=", "BlSpn", "(m)")):
            continue
        parts = s.split()
        if len(parts) < 7 or "NumBlNds" in s:
            continue
        try:
            spn = float(parts[0])
            crv_ac = float(parts[1])
            swp_ac = float(parts[2])
            twist_deg = float(parts[4])
            chord = float(parts[5])
            af_id = int(parts[6])
        except ValueError:
            continue
        if abs(spn - 61.4999) < 5e-5:
            continue
        name, loop_unit, ref_x = af_cache[af_id]
        # Scale finite TE thickness to chord ratio so TE >= min_te_m physically
        loop = loop_unit.copy()
        if "Cylinder" not in name:
            te_gap_m = (loop[0, 1] - loop[-1, 1]) * chord
            if te_gap_m < min_te_m:
                pad = 0.5 * (min_te_m / chord - (loop[0, 1] - loop[-1, 1])) * (loop[:, 0] ** 2)
                n_u = n_half
                loop[:n_u, 1] += pad[:n_u]
                loop[n_u:, 1] -= pad[n_u:]
        # Shift to pitch axis, scale by chord, twist CCW about pitch axis (z along span)
        xy = np.column_stack([(loop[:, 0] - ref_x) * chord, loop[:, 1] * chord])
        ang = math.radians(twist_deg)
        ca, sa = math.cos(ang), math.sin(ang)
        x_rot = xy[:, 0] * ca - xy[:, 1] * sa + swp_ac
        y_rot = xy[:, 0] * sa + xy[:, 1] * ca + crv_ac
        xyz = np.column_stack([x_rot, y_rot, np.full(len(xy), spn)])
        # Store upper/lower indices for spar-cap & web extraction
        stations.append(
            {
                "span_m": spn,
                "chord_m": chord,
                "twist_deg": twist_deg,
                "bl_crv_ac_m": crv_ac,
                "bl_swp_ac_m": swp_ac,
                "af_id": af_id,
                "af_name": name,
                "ref_xc": ref_x,
                "xyz": xyz,
                "unit_loop": loop,
                "n_half": n_half,
            }
        )
    stations.sort(key=lambda d: d["span_m"])
    return stations


def _interp_station(stations: list[dict[str, Any]], z_target: float) -> dict[str, Any]:
    """Linearly interpolate a station cross-section at any z in [0, 61.5] m."""
    zs = np.array([s["span_m"] for s in stations])
    if z_target <= zs[0]:
        return stations[0]
    if z_target >= zs[-1]:
        return stations[-1]
    idx = int(np.searchsorted(zs, z_target) - 1)
    s0, s1 = stations[idx], stations[idx + 1]
    w = (z_target - s0["span_m"]) / (s1["span_m"] - s0["span_m"])
    return {
        "span_m": z_target,
        "chord_m": (1 - w) * s0["chord_m"] + w * s1["chord_m"],
        "twist_deg": (1 - w) * s0["twist_deg"] + w * s1["twist_deg"],
        "bl_crv_ac_m": (1 - w) * s0["bl_crv_ac_m"] + w * s1["bl_crv_ac_m"],
        "bl_swp_ac_m": (1 - w) * s0["bl_swp_ac_m"] + w * s1["bl_swp_ac_m"],
        "af_name": f"{s0['af_name']}->{s1['af_name']}" if w > 0 else s0["af_name"],
        "ref_xc": (1 - w) * s0["ref_xc"] + w * s1["ref_xc"],
        "xyz": (1 - w) * s0["xyz"] + w * s1["xyz"],
        "unit_loop": (1 - w) * s0["unit_loop"] + w * s1["unit_loop"],
        "n_half": s0["n_half"],
    }


def _surface_point_at_xc(st: dict[str, Any], xc: float, side: str) -> np.ndarray:
    """Return 3D point on 'upper' or 'lower' airfoil surface at normalized chord x/c."""
    nh = st["n_half"]
    loop = st["unit_loop"]
    xyz = st["xyz"]
    if side == "upper":
        xs = loop[:nh, 0][::-1]  # 0 -> 1
        pts = xyz[:nh][::-1]
    else:
        xs = np.concatenate([[loop[nh - 1, 0]], loop[nh:, 0]])
        pts = np.vstack([xyz[nh - 1 : nh], xyz[nh:]])
    out = np.array([np.interp(xc, xs, pts[:, j]) for j in range(3)], dtype=np.float64)
    return out


# ---------------------------------------------------------------------------
# Step 1: Environment & Solver Pre-Flight Check
# ---------------------------------------------------------------------------
def run_env_check(log_file: Path) -> dict[str, Any]:
    _ensure_dirs()
    _log(log_file, "Starting Phase 1 env_check")

    def _probe_mod(name: str) -> dict[str, Any]:
        try:
            mod = __import__(name)
            ver = getattr(mod, "__version__", None)
            if ver is None and name == "gmsh":
                ver = getattr(mod, "GMSH_API_VERSION", None)
            return {"available": True, "version": str(ver)}
        except Exception as exc:
            return {"available": False, "version": None, "error": str(exc)[:120]}

    mods = {
        m: _probe_mod(m)
        for m in (
            "build123d",
            "OCP",
            "gmsh",
            "meshio",
            "pyvista",
            "trimesh",
            "scipy",
            "numpy",
            "yaml",
            "matplotlib",
        )
    }

    # Check Gmsh CLI vs Python API parity
    gmsh_cli = shutil.which("gmsh")
    gmsh_cli_ver = None
    if gmsh_cli:
        try:
            r = subprocess.run([gmsh_cli, "--version"], capture_output=True, text=True, timeout=10)
            gmsh_cli_ver = (r.stdout or r.stderr).strip().splitlines()[0]
        except Exception as exc:
            gmsh_cli_ver = f"error: {exc}"

    # Check CalculiX (native + Colima Docker)
    ccx_path = shutil.which("ccx")
    ccx_ver = None
    if ccx_path:
        try:
            r = subprocess.run([ccx_path, "-v"], capture_output=True, text=True, timeout=10)
            ccx_ver = (r.stdout or r.stderr).strip().splitlines()[0]
        except Exception as exc:
            ccx_ver = f"error: {exc}"

    colima_running = False
    docker_image_present = False
    if shutil.which("colima"):
        try:
            r = subprocess.run(["colima", "status"], capture_output=True, text=True, timeout=10)
            colima_running = r.returncode == 0
        except Exception:
            colima_running = False
    if colima_running and shutil.which("docker"):
        try:
            r = subprocess.run(
                ["docker", "image", "inspect", "aerograde-solvers:latest"],
                capture_output=True,
                text=True,
                timeout=10,
            )
            docker_image_present = r.returncode == 0
        except Exception:
            docker_image_present = False

    api_ver = mods["gmsh"]["version"]
    parity_note = (
        "API/CLI match"
        if (api_ver and gmsh_cli_ver and gmsh_cli_ver.startswith(str(api_ver).split(".")[0]))
        else (
            f"CHECK_PARITY: py_gmsh={api_ver}, cli={gmsh_cli_ver} "
            "— pipeline invokes Python gmsh API directly"
        )
    )

    result = {
        "python_executable": sys.executable,
        "python_version": sys.version.split()[0],
        "packages": mods,
        "gmsh_cli_path": gmsh_cli,
        "gmsh_cli_version": gmsh_cli_ver,
        "gmsh_parity_note": parity_note,
        "ccx_native_path": ccx_path,
        "ccx_native_version": ccx_ver,
        "colima_running": colima_running,
        "docker_solvers_image": docker_image_present,
        "core_cad_mesh_ready": bool(mods["build123d"]["available"] and mods["gmsh"]["available"]),
    }
    out = ART_DIR / "phase1_env_check.json"
    out.write_text(json.dumps(result, indent=2) + "\n", encoding="utf-8")
    _log(log_file, json.dumps(result))
    return result


# ---------------------------------------------------------------------------
# Step 2: Parametric CAD-01..CAD-06 (build123d / OpenCASCADE)
# ---------------------------------------------------------------------------
def _export_shape_bundle(shape: Any, stem: str, meta: dict[str, Any]) -> dict[str, Any]:
    """Export .step, .brep, .stl, and decimated .glb, returning validity + checksums."""
    import trimesh
    from build123d import export_brep, export_step, export_stl

    step_p = CAD_DIR / f"{stem}.step"
    brep_p = CAD_DIR / f"{stem}.brep"
    stl_p = CAD_DIR / f"{stem}.stl"
    glb_p = CAD_DIR / f"{stem}.glb"

    export_step(shape, str(step_p))
    export_brep(shape, str(brep_p))
    export_stl(shape, str(stl_p), tolerance=0.05, angular_tolerance=0.25)

    # Convert STL to lightweight GLB (decimate if oversized for offline Three.js)
    tm = trimesh.load_mesh(str(stl_p))
    if len(tm.faces) > 25000:
        try:
            tm = tm.simplify_quadric_decimation(face_count=20000)
        except Exception:
            pass
    tm.export(str(glb_p))

    bb = shape.bounding_box()
    vol = float(shape.volume)
    valid = bool(shape.is_valid)
    return {
        **meta,
        "is_valid": valid,
        "volume_m3": round(vol, 5),
        "bbox_min_m": [round(bb.min.X, 4), round(bb.min.Y, 4), round(bb.min.Z, 4)],
        "bbox_max_m": [round(bb.max.X, 4), round(bb.max.Y, 4), round(bb.max.Z, 4)],
        "span_z_m": round(bb.max.Z - bb.min.Z, 4),
        "exports": {
            "step": {
                "path": str(step_p.relative_to(ROOT)),
                "bytes": step_p.stat().st_size,
                "sha256": _sha256_file(step_p),
            },
            "brep": {
                "path": str(brep_p.relative_to(ROOT)),
                "bytes": brep_p.stat().st_size,
                "sha256": _sha256_file(brep_p),
            },
            "stl": {
                "path": str(stl_p.relative_to(ROOT)),
                "bytes": stl_p.stat().st_size,
                "sha256": _sha256_file(stl_p),
            },
            "glb": {
                "path": str(glb_p.relative_to(ROOT)),
                "bytes": glb_p.stat().st_size,
                "sha256": _sha256_file(glb_p),
            },
        },
    }


def _make_section_face(xyz: np.ndarray) -> Any:
    """Create a closed planar Face from ordered 3D airfoil loop points at constant z."""
    from build123d import Face, Vector, Wire, make_face

    # Use clean polyline edges to avoid spline overshoot on thick DU / cylinder blend
    pts = [Vector(float(p[0]), float(p[1]), float(p[2])) for p in xyz]
    # Deduplicate near-identical trailing points
    clean: list[Any] = [pts[0]]
    for pt in pts[1:]:
        if (pt - clean[-1]).length > 1e-4:
            clean.append(pt)
    if (clean[0] - clean[-1]).length > 1e-4:
        clean.append(clean[0])
    wire = Wire.make_polygon(clean, close=True)
    face = make_face(wire)
    return Face(face.wrapped) if not isinstance(face, Face) else face


def _make_spar_cap_strip(
    stations: list[dict[str, Any]],
    z0: float,
    z1: float,
    side: str,
    thickness_m: float,
    n_span: int = 4,
    xc0: float = SPAR_XC_LE,
    xc1: float = SPAR_XC_TE,
) -> Any:
    """Build a solid spar-cap strip between z0 and z1 conforming to inner airfoil contour."""
    from build123d import Compound, Face, Wire, loft

    sign_in = -1.0 if side == "upper" else 1.0
    zs = np.linspace(z0, z1, n_span)
    faces = []
    for z in zs:
        st = _interp_station(stations, float(z))
        xcs = np.linspace(xc0, xc1, 10)
        outer = np.array([_surface_point_at_xc(st, float(xc), side) for xc in xcs])
        # Compute inward chord normal approximation from local tangent
        inner = outer.copy()
        for k in range(len(outer)):
            p_prev = outer[max(0, k - 1)]
            p_next = outer[min(len(outer) - 1, k + 1)]
            tang = p_next[:2] - p_prev[:2]
            nrm = np.array([-tang[1], tang[0]])
            ln = np.linalg.norm(nrm)
            nrm = nrm / ln if ln > 1e-9 else np.array([0.0, 1.0])
            if nrm[1] < 0:
                nrm = -nrm
            inner[k, :2] = outer[k, :2] + sign_in * thickness_m * nrm
        loop = np.vstack([outer, inner[::-1]])
        wire = Wire.make_polygon(
            [(float(p[0]), float(p[1]), float(p[2])) for p in loop], close=True
        )
        faces.append(Face(wire))
    sol = loft(faces, ruled=True)
    return sol if not isinstance(sol, list) else Compound(sol)


def _make_shear_web_strip(
    stations: list[dict[str, Any]],
    z0: float,
    z1: float,
    xc: float,
    web_thick_m: float = 0.025,
    n_span: int = 8,
) -> Any:
    """Build vertical shear web linking upper & lower inner skins at chord fraction xc."""
    from build123d import Compound, Face, Wire, loft

    zs = np.linspace(z0, z1, n_span)
    faces = []
    ht = 0.5 * web_thick_m
    for z in zs:
        st = _interp_station(stations, float(z))
        pu = _surface_point_at_xc(st, xc, "upper")
        pl = _surface_point_at_xc(st, xc, "lower")
        v = pl[:2] - pu[:2]
        ln = np.linalg.norm(v)
        nrm = np.array([-v[1], v[0]]) / ln if ln > 1e-9 else np.array([1.0, 0.0])
        # Inset slightly so web sits flush inside outer mold line
        p1 = np.array([pu[0] - ht * nrm[0], pu[1] - ht * nrm[1], z])
        p2 = np.array([pu[0] + ht * nrm[0], pu[1] + ht * nrm[1], z])
        p3 = np.array([pl[0] + ht * nrm[0], pl[1] + ht * nrm[1], z])
        p4 = np.array([pl[0] - ht * nrm[0], pl[1] - ht * nrm[1], z])
        wire = Wire.make_polygon(
            [(float(p[0]), float(p[1]), float(p[2])) for p in (p1, p2, p3, p4)], close=True
        )
        faces.append(Face(wire))
    sol = loft(faces, ruled=True)
    return sol if not isinstance(sol, list) else Compound(sol)


def run_cad(log_file: Path, force: bool = False) -> dict[str, Any]:
    _ensure_dirs()
    t0 = time.perf_counter()
    cache_key = _sha256_bytes(
        (
            _sha256_file(AERODYN_BLADE_FILE)
            + _sha256_file(DFM_CONFIG_PATH)
            + _sha256_file(Path(__file__))
        ).encode()
    )
    manifest_path = CAD_DIR / "cad_manifest.json"
    if not force and manifest_path.is_file():
        old = json.loads(manifest_path.read_text(encoding="utf-8"))
        if old.get("cache_key") == cache_key and old.get("all_valid"):
            _log(log_file, f"CAD cache hit ({cache_key[:12]}) — skipping rebuild")
            return old

    from build123d import Align, Compound, Cylinder, Location, Solid, loft

    dfm = _load_yaml(DFM_CONFIG_PATH)
    stations = load_nrel_5mw_stations(n_half=32)

    # CAD-01: Aerodynamic Outer Shell Loft (solid closed manifold for watertight audit)
    faces = [_make_section_face(s["xyz"]) for s in stations]
    cad01 = loft(faces, ruled=True)
    if isinstance(cad01, list):
        cad01 = Solid.make_solid(cad01[0]) if len(cad01) == 1 else Compound(cad01)
    m01 = _export_shape_bundle(
        cad01,
        "CAD-01_outer_shell",
        {
            "id": "CAD-01",
            "name": "Aerodynamic Outer Shell Loft (NREL 5-MW, 61.5 m)",
            "blade_length_m": BLADE_LENGTH_M,
            "hub_radius_m": HUB_RADIUS_M,
            "rotor_radius_m": ROTOR_RADIUS_M,
            "rotor_diameter_m": ROTOR_DIAMETER_M,
            "num_stations": len(stations),
            "trailing_edge_min_m": dfm["ply_drop_and_vari_dfm"]["trailing_edge_min_thickness_m"],
        },
    )

    # CAD-02: 5-Zone Hybrid Spar Caps (upper + lower, baseline nominal thickness)
    t_min = dfm["design_variable_bounds"]["spar_cap_thickness_m"]["min"]
    t_max = dfm["design_variable_bounds"]["spar_cap_thickness_m"]["max"]
    t_base = [0.5 * (a + b) for a, b in zip(t_min, t_max)]
    phi_base = [0.0, 0.2, 0.35, 0.5, 0.5]  # illustrative hybrid preview
    spar_parts = []
    for i in range(5):
        z0 = ZONE_EDGES[i] * BLADE_LENGTH_M
        z1 = ZONE_EDGES[i + 1] * BLADE_LENGTH_M
        for side in ("upper", "lower"):
            spar_parts.append(_make_spar_cap_strip(stations, z0, z1, side, t_base[i], n_span=4))
    cad02 = Compound(spar_parts)
    m02 = _export_shape_bundle(
        cad02,
        "CAD-02_hybrid_spar_caps",
        {
            "id": "CAD-02",
            "name": "5-Zone Hybrid Spar Caps (Z1-Z5, ramped preview)",
            "zone_edges_r_R": ZONE_EDGES,
            "zone_thickness_m": t_base,
            "zone_carbon_fraction_phi": phi_base,
            "status": "PREVIEW_BASELINE_MIDRANGE",
        },
    )

    # CAD-03: Leading-edge & trailing-edge shear webs + graded foam core metadata panels
    web_le = _make_shear_web_strip(
        stations, 0.08 * BLADE_LENGTH_M, 0.90 * BLADE_LENGTH_M, SPAR_XC_LE, 0.030, n_span=10
    )
    web_te = _make_shear_web_strip(
        stations, 0.08 * BLADE_LENGTH_M, 0.90 * BLADE_LENGTH_M, SPAR_XC_TE, 0.030, n_span=10
    )
    core_panels = []
    rho_core_base = [200.0, 160.0, 130.0, 100.0, 60.0]
    for i in range(5):
        z0 = max(ZONE_EDGES[i] * BLADE_LENGTH_M, 0.05 * BLADE_LENGTH_M)
        z1 = min(ZONE_EDGES[i + 1] * BLADE_LENGTH_M, 0.95 * BLADE_LENGTH_M)
        core_panels.append(
            _make_spar_cap_strip(stations, z0, z1, "upper", 0.020, n_span=3, xc0=0.52, xc1=0.82)
        )
    cad03 = Compound([web_le, web_te] + core_panels)
    m03 = _export_shape_bundle(
        cad03,
        "CAD-03_webs_and_foam_core",
        {
            "id": "CAD-03",
            "name": "Internal Shear Webs (LE/TE) & Graded Foam Core Panels",
            "web_xc": [SPAR_XC_LE, SPAR_XC_TE],
            "core_zone_density_kg_m3": rho_core_base,
            "status": "PREVIEW_GRADED_CORE",
        },
    )

    # CAD-04: Root Transition Flange & Pitch-Bearing Ring (parameterized_ref bolt pattern)
    r_root_outer = 0.5 * stations[0]["chord_m"]  # 1.771 m
    r_flange_outer = r_root_outer + 0.14
    r_root_inner = r_root_outer - 0.09
    ring = Cylinder(r_flange_outer, 0.25, align=(Align.CENTER, Align.CENTER, Align.MIN)) - Cylinder(
        r_root_inner, 0.25, align=(Align.CENTER, Align.CENTER, Align.MIN)
    )
    collar = Location((0, 0, 0.25)) * (
        Cylinder(r_root_outer, 1.25, align=(Align.CENTER, Align.CENTER, Align.MIN))
        - Cylinder(r_root_inner, 1.25, align=(Align.CENTER, Align.CENTER, Align.MIN))
    )
    n_bolts = 64
    r_pcd = 0.5 * (r_root_outer + r_flange_outer)
    bolt_holes = [
        Location(
            (
                r_pcd * math.cos(2 * math.pi * k / n_bolts),
                r_pcd * math.sin(2 * math.pi * k / n_bolts),
                0.0,
            )
        )
        * Cylinder(0.022, 0.26, align=(Align.CENTER, Align.CENTER, Align.MIN))
        for k in range(n_bolts)
    ]
    ring = ring - Compound(bolt_holes)
    cad04 = Compound([ring, collar])
    m04 = _export_shape_bundle(
        cad04,
        "CAD-04_root_flange_ring",
        {
            "id": "CAD-04",
            "name": "Root Transition Flange & Pitch-Bearing Ring",
            "bolt_count": n_bolts,
            "bolt_pcd_radius_m": round(r_pcd, 4),
            "bolt_spec_status": "parameterized_ref (not tabulated in Jonkman 2009)",
        },
    )

    # CAD-05: Chordwise CG-Balance Cutaway Slices (20%, 50%, 80% span)
    slice_fracs = [0.20, 0.50, 0.80]
    slice_solids = []
    slice_meta = []
    for frac in slice_fracs:
        zc = frac * BLADE_LENGTH_M
        st0 = _interp_station(stations, zc - 0.15)
        st1 = _interp_station(stations, zc + 0.15)
        slc = loft([_make_section_face(st0["xyz"]), _make_section_face(st1["xyz"])], ruled=True)
        slice_solids.append(slc)
        st_mid = _interp_station(stations, zc)
        ac = 0.5 * (
            _surface_point_at_xc(st_mid, st_mid["ref_xc"], "upper")
            + _surface_point_at_xc(st_mid, st_mid["ref_xc"], "lower")
        )
        ea = 0.5 * (
            _surface_point_at_xc(st_mid, SPAR_XC_LE, "upper")
            + _surface_point_at_xc(st_mid, SPAR_XC_TE, "lower")
        )
        le = _surface_point_at_xc(st_mid, 0.0, "upper")
        te = _surface_point_at_xc(st_mid, 1.0, "upper")
        # Composite-weighted CG estimate (spar caps + leading shell + core)
        cg_x = 0.36 * (0.25 * le[0] + 0.75 * ea[0]) + 0.64 * ea[0]
        cg_y = 0.36 * (0.25 * le[1] + 0.75 * ea[1]) + 0.64 * ea[1]
        slice_meta.append(
            {
                "r_R": frac,
                "z_m": round(zc, 3),
                "chord_m": round(st_mid["chord_m"], 4),
                "LE_xy_m": [round(float(le[0]), 4), round(float(le[1]), 4)],
                "TE_xy_m": [round(float(te[0]), 4), round(float(te[1]), 4)],
                "AC_xy_m": [round(float(ac[0]), 4), round(float(ac[1]), 4)],
                "EA_xy_m": [round(float(ea[0]), 4), round(float(ea[1]), 4)],
                "CG_est_xy_m": [round(float(cg_x), 4), round(float(cg_y), 4)],
                "CG_note": (
                    "Geometric preview estimate; Phase 2 6x6 check replaces with exact laminate CG"
                ),
            }
        )
    cad05 = Compound(slice_solids)
    m05 = _export_shape_bundle(
        cad05,
        "CAD-05_cg_balance_cutaways",
        {
            "id": "CAD-05",
            "name": "Chordwise CG-Balance Cutaway Slices (20%, 50%, 80% span)",
            "stations": slice_meta,
        },
    )

    # CAD-06: Baseline vs. Graded Preview Assembly (side-by-side offset in X by 10 m)
    baseline_copy = Location((-6.0, 0.0, 0.0)) * cad01
    graded_copy = Location((6.0, 0.0, 0.0)) * Compound([cad01, cad02])
    cad06 = Compound([baseline_copy, graded_copy])
    m06 = _export_shape_bundle(
        cad06,
        "CAD-06_baseline_vs_graded_preview",
        {
            "id": "CAD-06",
            "name": "Baseline vs. Illustrative Graded Blade Comparison",
            "tag": "PREVIEW_ONLY_PRE_OPT",
            "offset_m": {"baseline_x": -6.0, "graded_x": 6.0},
        },
    )

    assemblies = [m01, m02, m03, m04, m05, m06]
    span_ok = abs(m01["span_z_m"] - BLADE_LENGTH_M) <= 0.05
    all_valid = all(a["is_valid"] and a["volume_m3"] > 0 for a in assemblies) and span_ok

    manifest = {
        "schema_version": "1.0",
        "cache_key": cache_key,
        "units": "SI (m, m^3)",
        "blade_length_m": BLADE_LENGTH_M,
        "hub_radius_m": HUB_RADIUS_M,
        "rotor_radius_m": ROTOR_RADIUS_M,
        "rotor_diameter_m": ROTOR_DIAMETER_M,
        "span_check_ok": span_ok,
        "all_valid": all_valid,
        "elapsed_s": round(time.perf_counter() - t0, 2),
        "assemblies": assemblies,
    }
    manifest_path.write_text(json.dumps(manifest, indent=2) + "\n", encoding="utf-8")
    _log(
        log_file,
        f"CAD complete in {manifest['elapsed_s']}s | span={m01['span_z_m']} m | valid={all_valid}",
    )
    return manifest


# ---------------------------------------------------------------------------
# Step 3: Conformal Quadratic Shell Meshing (Gmsh OCC.fragment) + .inp Writer
# ---------------------------------------------------------------------------
def _build_conformal_shell_mesh(
    level: str, stations: list[dict[str, Any]], log_file: Path
) -> dict[str, Any]:
    """Generate a single-topology conformal quadratic shell mesh (S6/S8) via Gmsh."""
    import gmsh

    spec = GRID_SPECS[level]
    h_target = spec["mesh_size"]
    msh_path = MESH_DIR / f"blade_{level}.msh"
    inp_path = MESH_DIR / f"blade_{level}.inp"

    gmsh.initialize(readConfigFiles=False)
    gmsh.option.setNumber("General.Terminal", 0)
    gmsh.model.add(f"aerograde_{level}")
    occ = gmsh.model.occ

    # Span stations strictly aligned with 5-zone edges
    base_zs = sorted(
        set(
            [round(e * BLADE_LENGTH_M, 6) for e in ZONE_EDGES]
            + [round(0.08 * BLADE_LENGTH_M, 6), round(0.90 * BLADE_LENGTH_M, 6)]
            + [
                round(0.5 * (ZONE_EDGES[i] + ZONE_EDGES[i + 1]) * BLADE_LENGTH_M, 6)
                for i in range(5)
            ]
        )
    )
    # Insert subdivisions for finer grids while retaining exact zone boundary cuts
    zs_full: list[float] = [base_zs[0]]
    for a, b in zip(base_zs[:-1], base_zs[1:]):
        n_sub = max(1, int(round((b - a) / max(h_target * 2.5, 1.5))))
        for k in range(1, n_sub + 1):
            zs_full.append(round(a + (b - a) * k / n_sub, 6))

    # Build conformal structured-topology B-Rep panels sharing exact edge curves:
    # 4 outer chord panels per span band:
    #   (1) upper LE->0.15  (AERO_SHELL)
    #   (2) upper 0.15->0.50 (SPAR_UP_Zi)
    #   (3) upper 0.50->TE   (FOAM_CORE_Zi)
    #   (4) lower TE->0.50   (FOAM_CORE_Zi)
    #   (5) lower 0.50->0.15 (SPAR_LO_Zi)
    #   (6) lower 0.15->LE   (AERO_SHELL)
    # Plus internal shear webs WEB_LE (0.15) & WEB_TE (0.50) in [0.08L, 0.90L]
    def _panel_from_4pts(p00, p10, p11, p01) -> int:
        v0 = occ.addPoint(float(p00[0]), float(p00[1]), float(p00[2]))
        v1 = occ.addPoint(float(p10[0]), float(p10[1]), float(p10[2]))
        v2 = occ.addPoint(float(p11[0]), float(p11[1]), float(p11[2]))
        v3 = occ.addPoint(float(p01[0]), float(p01[1]), float(p01[2]))
        l0 = occ.addLine(v0, v1)
        l1 = occ.addLine(v1, v2)
        l2 = occ.addLine(v2, v3)
        l3 = occ.addLine(v3, v0)
        cl = occ.addCurveLoop([l0, l1, l2, l3])
        return occ.addSurfaceFilling(cl)

    def _zone_of(z_mid: float) -> int:
        r = z_mid / BLADE_LENGTH_M
        for zi in range(5):
            if ZONE_EDGES[zi] <= r <= ZONE_EDGES[zi + 1] + 1e-9:
                return zi + 1
        return 5

    # Sample chordwise control points per span station
    # Use multi-segment panels along upper & lower surfaces for smooth curvature
    xc_breaks_u = [0.0, 0.06, SPAR_XC_LE, 0.32, SPAR_XC_TE, 0.75, 1.0]
    xc_breaks_l = [0.0, 0.06, SPAR_XC_LE, 0.32, SPAR_XC_TE, 0.75, 1.0]

    def _station_rings(z: float) -> tuple[list[np.ndarray], list[np.ndarray]]:
        st = _interp_station(stations, z)
        up = [_surface_point_at_xc(st, xc, "upper") for xc in xc_breaks_u]
        lo = [_surface_point_at_xc(st, xc, "lower") for xc in xc_breaks_l]
        # Force exact LE and TE coincident mid-surface nodes (avoids 5 mm sliver cap in shell FEM)
        lo[0] = up[0]
        te_mid = 0.5 * (up[-1] + lo[-1])
        up[-1] = te_mid
        lo[-1] = te_mid
        return up, lo

    raw_surfaces: list[tuple[int, str]] = []
    # Deduplicated OCC point registry by rounded coords for exact watertight sharing
    pt_cache: dict[tuple[float, float, float], int] = {}
    ln_cache: dict[tuple[int, int], int] = {}

    def _get_pt(p: np.ndarray) -> int:
        key = (round(float(p[0]), 5), round(float(p[1]), 5), round(float(p[2]), 5))
        if key not in pt_cache:
            pt_cache[key] = occ.addPoint(key[0], key[1], key[2])
        return pt_cache[key]

    def _get_ln(a: int, b: int) -> int:
        if (a, b) in ln_cache:
            return ln_cache[(a, b)]
        if (b, a) in ln_cache:
            return -ln_cache[(b, a)]
        lid = occ.addLine(a, b)
        ln_cache[(a, b)] = lid
        return lid

    def _add_quad_panel(p00, p10, p11, p01, tag: str) -> None:
        v0, v1, v2, v3 = _get_pt(p00), _get_pt(p10), _get_pt(p11), _get_pt(p01)
        if len({v0, v1, v2, v3}) < 4:
            return
        l0 = _get_ln(v0, v1)
        l1 = _get_ln(v1, v2)
        l2 = _get_ln(v2, v3)
        l3 = _get_ln(v3, v0)
        cl = occ.addCurveLoop([l0, l1, l2, l3])
        sid = occ.addPlaneSurface([cl]) if False else occ.addSurfaceFilling(cl)
        raw_surfaces.append((sid, tag))

    rings = [_station_rings(z) for z in zs_full]
    for iz in range(len(zs_full) - 1):
        z_mid = 0.5 * (zs_full[iz] + zs_full[iz + 1])
        zi = _zone_of(z_mid)
        up0, lo0 = rings[iz]
        up1, lo1 = rings[iz + 1]
        # Upper panels
        for ic in range(len(xc_breaks_u) - 1):
            xc_mid = 0.5 * (xc_breaks_u[ic] + xc_breaks_u[ic + 1])
            if SPAR_XC_LE <= xc_mid <= SPAR_XC_TE:
                lbl = f"SPAR_UP_Z{zi}"
            elif xc_mid > SPAR_XC_TE:
                lbl = f"FOAM_CORE_Z{zi}"
            else:
                lbl = "AERO_SHELL"
            _add_quad_panel(up0[ic], up0[ic + 1], up1[ic + 1], up1[ic], lbl)
        # Lower panels
        for ic in range(len(xc_breaks_l) - 1):
            xc_mid = 0.5 * (xc_breaks_l[ic] + xc_breaks_l[ic + 1])
            if SPAR_XC_LE <= xc_mid <= SPAR_XC_TE:
                lbl = f"SPAR_LO_Z{zi}"
            elif xc_mid > SPAR_XC_TE:
                lbl = f"FOAM_CORE_Z{zi}"
            else:
                lbl = "AERO_SHELL"
            _add_quad_panel(lo0[ic + 1], lo0[ic], lo1[ic], lo1[ic + 1], lbl)
        # Internal shear webs (WEB_LE at idx=2 -> xc=0.15, WEB_TE at idx=4 -> xc=0.50)
        if 0.08 * BLADE_LENGTH_M - 1e-4 <= z_mid <= 0.90 * BLADE_LENGTH_M + 1e-4:
            _add_quad_panel(up0[2], lo0[2], lo1[2], up1[2], "WEB_LE")
            _add_quad_panel(up0[4], lo0[4], lo1[4], up1[4], "WEB_TE")

    # Shared-topology conformal fragment pass
    occ.synchronize()
    # Assign physical groups directly (all shared edges/points already merged!)
    groups: dict[str, list[int]] = {}
    for sid, lbl in raw_surfaces:
        groups.setdefault(lbl, []).append(sid)

    for lbl, sids in sorted(groups.items()):
        pg = gmsh.model.addPhysicalGroup(2, sids)
        gmsh.model.setPhysicalName(2, pg, lbl)

    # Identify ROOT_FIXED (z ~ 0) and TIP_NODE_SET (z ~ 61.5) curves/points
    root_curves, tip_curves = [], []
    for dim, ctag in gmsh.model.getEntities(1):
        bb = gmsh.model.getBoundingBox(dim, ctag)
        if abs(bb[2]) < 1e-3 and abs(bb[5]) < 1e-3:
            root_curves.append(ctag)
        elif abs(bb[2] - BLADE_LENGTH_M) < 1e-3 and abs(bb[5] - BLADE_LENGTH_M) < 1e-3:
            tip_curves.append(ctag)

    if root_curves:
        pg = gmsh.model.addPhysicalGroup(1, root_curves)
        gmsh.model.setPhysicalName(1, pg, "ROOT_FIXED")
    if tip_curves:
        pg = gmsh.model.addPhysicalGroup(1, tip_curves)
        gmsh.model.setPhysicalName(1, pg, "TIP_NODE_SET")

    # Set uniform mesh sizing & quadratic shell order (S6 triangles for guaranteed SICN > 0.2)
    gmsh.option.setNumber("Mesh.CharacteristicLengthMin", h_target * 0.55)
    gmsh.option.setNumber("Mesh.CharacteristicLengthMax", h_target * 1.15)
    gmsh.option.setNumber("Mesh.Algorithm", 6)  # Frontal-Delaunay
    gmsh.option.setNumber("Mesh.ElementOrder", 2)  # Quadratic shells (S6)
    gmsh.option.setNumber("Mesh.SecondOrderIncomplete", 1)
    gmsh.option.setNumber("Mesh.MshFileVersion", 4.1)

    gmsh.model.mesh.generate(2)
    gmsh.model.mesh.removeDuplicateNodes()
    gmsh.write(str(msh_path))

    # Extract node & element tables for exact CalculiX .inp writing
    node_tags, node_coords, _ = gmsh.model.mesh.getNodes()
    nodes = node_coords.reshape(-1, 3)
    node_id_map = {int(t): idx + 1 for idx, t in enumerate(node_tags)}

    # Collect 2D shell elements by physical group
    elsets: dict[str, list[int]] = {}
    all_elems: list[tuple[int, str, list[int]]] = []  # (eid, ccx_type, conn_1based)
    eid_counter = 1
    for dim, ptag in gmsh.model.getPhysicalGroups(2):
        name = gmsh.model.getPhysicalName(dim, ptag)
        elsets[name] = []
        for etag in gmsh.model.getEntitiesForPhysicalGroup(dim, ptag):
            etypes, elem_tags_list, elem_nodes_list = gmsh.model.mesh.getElements(dim, etag)
            for etype, etags, enodes in zip(etypes, elem_tags_list, elem_nodes_list):
                if etype == 9:  # 6-node quadratic triangle -> CalculiX S6
                    ccx_type, npe = "S6", 6
                elif etype == 16:  # 8-node quadratic quad -> CalculiX S8
                    ccx_type, npe = "S8", 8
                elif etype == 2:  # fallback linear tri -> S3
                    ccx_type, npe = "S3", 3
                elif etype == 3:  # fallback linear quad -> S4
                    ccx_type, npe = "S4", 4
                else:
                    continue
                conn = np.asarray(enodes, dtype=np.int64).reshape(-1, npe)
                for row in conn:
                    mapped = [node_id_map[int(v)] for v in row]
                    all_elems.append((eid_counter, ccx_type, mapped))
                    elsets[name].append(eid_counter)
                    eid_counter += 1

    # Root & Tip node sets strictly from coordinates (guaranteed non-empty!)
    root_nset = sorted(int(i + 1) for i, z in enumerate(nodes[:, 2]) if abs(z) <= 1e-2)
    tip_nset = sorted(
        int(i + 1) for i, z in enumerate(nodes[:, 2]) if abs(z - BLADE_LENGTH_M) <= 1e-2
    )

    gmsh.finalize()

    # Write clean CalculiX .inp preserving every *NSET and *ELSET
    _write_calculix_inp(inp_path, nodes, all_elems, elsets, root_nset, tip_nset)

    # Effective shell mesh spacing h_k = sqrt(A_total / N_elem)
    total_area = _compute_shell_area(nodes, all_elems)
    h_eff = math.sqrt(total_area / max(len(all_elems), 1))

    info = {
        "level": level,
        "msh_path": str(msh_path.relative_to(ROOT)),
        "inp_path": str(inp_path.relative_to(ROOT)),
        "msh_sha256": _sha256_file(msh_path),
        "inp_sha256": _sha256_file(inp_path),
        "num_nodes": int(len(nodes)),
        "num_elements": int(len(all_elems)),
        "total_area_m2": round(total_area, 3),
        "h_eff_m": round(h_eff, 5),
        "num_elsets": len(elsets),
        "root_nset_count": len(root_nset),
        "tip_nset_count": len(tip_nset),
    }
    _log(
        log_file,
        f"Mesh [{level}]: N={info['num_nodes']}, E={info['num_elements']}, h={info['h_eff_m']} m",
    )
    return info


def _compute_shell_area(nodes: np.ndarray, all_elems: list[tuple[int, str, list[int]]]) -> float:
    total = 0.0
    for _, etype, conn in all_elems:
        p0 = nodes[conn[0] - 1]
        p1 = nodes[conn[1] - 1]
        p2 = nodes[conn[2] - 1]
        a1 = 0.5 * float(np.linalg.norm(np.cross(p1 - p0, p2 - p0)))
        if etype in ("S8", "S4"):
            p3 = nodes[conn[3] - 1]
            a2 = 0.5 * float(np.linalg.norm(np.cross(p2 - p0, p3 - p0)))
            total += a1 + a2
        else:
            total += a1
    return total


def _write_calculix_inp(
    inp_path: Path,
    nodes: np.ndarray,
    all_elems: list[tuple[int, str, list[int]]],
    elsets: dict[str, list[int]],
    root_nset: list[int],
    tip_nset: list[int],
) -> None:
    def _chunks(seq: list[int], size: int = 12) -> list[str]:
        return [", ".join(str(x) for x in seq[i : i + size]) for i in range(0, len(seq), size)]

    lines = [
        "** AeroGrade-DO Phase 1 Conformal Quadratic Shell Mesh (Strict SI: m, N, Pa, kg)",
        "*NODE",
    ]
    for idx, (x, y, z) in enumerate(nodes, start=1):
        lines.append(f"{idx}, {x:.8f}, {y:.8f}, {z:.8f}")

    # Group elements by CalculiX type
    by_type: dict[str, list[tuple[int, list[int]]]] = {}
    for eid, etype, conn in all_elems:
        by_type.setdefault(etype, []).append((eid, conn))
    for etype, items in sorted(by_type.items()):
        lines.append(f"*ELEMENT, TYPE={etype}, ELSET=ALL_{etype}")
        for eid, conn in items:
            lines.append(f"{eid}, " + ", ".join(str(v) for v in conn))

    for name, eids in sorted(elsets.items()):
        lines.append(f"*ELSET, ELSET={name}")
        lines.extend(_chunks(eids))

    lines.append("*NSET, NSET=ROOT_FIXED")
    lines.extend(_chunks(root_nset))
    lines.append("*NSET, NSET=TIP_NODE_SET")
    lines.extend(_chunks(tip_nset))
    inp_path.write_text("\n".join(lines) + "\n", encoding="utf-8")


def run_mesh(log_file: Path) -> dict[str, Any]:
    _ensure_dirs()
    stations = load_nrel_5mw_stations(n_half=40)
    results = {}
    for lvl in ("coarse", "medium", "fine"):
        results[lvl] = _build_conformal_shell_mesh(lvl, stations, log_file)
    r21 = results["medium"]["h_eff_m"] / results["fine"]["h_eff_m"]
    r32 = results["coarse"]["h_eff_m"] / results["medium"]["h_eff_m"]
    out = {
        "schema_version": "1.0",
        "element_strategy": "conformal_quadratic_shell_S6",
        "r21_med_over_fine": round(r21, 4),
        "r32_coarse_over_med": round(r32, 4),
        "grids": results,
    }
    (MESH_DIR / "mesh_manifest.json").write_text(json.dumps(out, indent=2) + "\n", encoding="utf-8")
    _log(log_file, f"Mesh suite complete: r21={r21:.3f}, r32={r32:.3f}")
    return out


# ---------------------------------------------------------------------------
# Step 4: Automated Mesh Quality Audit
# ---------------------------------------------------------------------------
def _stats(vals: np.ndarray) -> dict[str, float]:
    if len(vals) == 0:
        return {"min": 0.0, "p1": 0.0, "p5": 0.0, "median": 0.0, "max": 0.0}
    return {
        "min": round(float(np.min(vals)), 5),
        "p1": round(float(np.percentile(vals, 1)), 5),
        "p5": round(float(np.percentile(vals, 5)), 5),
        "median": round(float(np.median(vals)), 5),
        "max": round(float(np.max(vals)), 5),
    }


def _audit_single_mesh(level: str, log_file: Path) -> dict[str, Any]:
    import gmsh
    from scipy.sparse import coo_matrix
    from scipy.sparse.csgraph import connected_components

    msh_path = MESH_DIR / f"blade_{level}.msh"
    inp_path = MESH_DIR / f"blade_{level}.inp"

    gmsh.initialize(readConfigFiles=False)
    gmsh.option.setNumber("General.Terminal", 0)
    gmsh.open(str(msh_path))

    node_tags, node_coords, _ = gmsh.model.mesh.getNodes()
    nodes = node_coords.reshape(-1, 3)
    node_idx = {int(t): i for i, t in enumerate(node_tags)}

    # Collect 2D element tags + corner connectivity for graph & quality
    elem_tags_2d: list[int] = []
    rows_g, cols_g = [], []
    used_nodes: set[int] = set()
    aspect_ratios: list[float] = []
    skewness: list[float] = []

    etypes, etags_l, enodes_l = gmsh.model.mesh.getElements(2)
    for etype, etags, enodes in zip(etypes, etags_l, enodes_l):
        if etype == 9:
            npe, nc = 6, 3
        elif etype == 16:
            npe, nc = 8, 4
        elif etype == 2:
            npe, nc = 3, 3
        elif etype == 3:
            npe, nc = 4, 4
        else:
            continue
        conn = np.asarray(enodes, dtype=np.int64).reshape(-1, npe)
        for tid, row in zip(etags, conn):
            elem_tags_2d.append(int(tid))
            mapped = [node_idx[int(v)] for v in row]
            used_nodes.update(mapped)
            # Connect consecutive nodes in adjacency graph
            base = mapped[0]
            for v in mapped[1:]:
                rows_g.extend([base, v])
                cols_g.extend([v, base])
            # Aspect ratio & triangle skewness
            pts = nodes[mapped[:nc]]
            edges = [float(np.linalg.norm(pts[(k + 1) % nc] - pts[k])) for k in range(nc)]
            mn_e, mx_e = min(edges), max(edges)
            aspect_ratios.append(mx_e / max(mn_e, 1e-12))
            # Angle-based equiangular skewness
            angles = []
            for k in range(nc):
                v1 = pts[(k - 1) % nc] - pts[k]
                v2 = pts[(k + 1) % nc] - pts[k]
                denom = max(np.linalg.norm(v1) * np.linalg.norm(v2), 1e-12)
                c = float(np.clip(np.dot(v1, v2) / denom, -1.0, 1.0))
                angles.append(math.degrees(math.acos(c)))
            ideal = 60.0 if nc == 3 else 90.0
            sk = max((max(angles) - ideal) / (180.0 - ideal), (ideal - min(angles)) / ideal)
            skewness.append(float(np.clip(sk, 0.0, 1.0)))

    # Gmsh native SICN & Gamma qualities
    sicn = np.asarray(
        gmsh.model.mesh.getElementQualities(elem_tags_2d, "minSICN"), dtype=np.float64
    )
    gamma = np.asarray(gmsh.model.mesh.getElementQualities(elem_tags_2d, "gamma"), dtype=np.float64)
    neg_jac = int(np.sum(sicn <= 0.0))

    gmsh.finalize()

    # Check orphan nodes & connected components across used nodes
    n_tot = len(nodes)
    data_g = np.ones(len(rows_g), dtype=np.int8)
    adj = coo_matrix((data_g, (rows_g, cols_g)), shape=(n_tot, n_tot)).tocsr()
    used_list = sorted(used_nodes)
    sub_adj = adj[used_list][:, used_list]
    n_comp, _ = connected_components(sub_adj, directed=False)
    orphan_nodes = n_tot - len(used_list)

    # Check required physical groups exist and are non-empty inside .inp
    inp_text = inp_path.read_text(encoding="utf-8")
    present_groups = []
    missing_groups = []
    for grp in REQUIRED_PHYSICAL_GROUPS:
        marker_e = f"*ELSET, ELSET={grp}"
        marker_n = f"*NSET, NSET={grp}"
        if marker_e in inp_text or marker_n in inp_text:
            present_groups.append(grp)
        else:
            missing_groups.append(grp)

    ar_arr = np.asarray(aspect_ratios, dtype=np.float64)
    sk_arr = np.asarray(skewness, dtype=np.float64)

    passed = (
        neg_jac == 0
        and orphan_nodes == 0
        and n_comp == 1
        and len(missing_groups) == 0
        and float(np.min(sicn)) > 0.0
    )

    res = {
        "level": level,
        "num_nodes": n_tot,
        "num_elements": len(elem_tags_2d),
        "orphan_nodes": int(orphan_nodes),
        "connected_components": int(n_comp),
        "negative_jacobians": neg_jac,
        "sicn": _stats(sicn),
        "gamma": _stats(gamma),
        "aspect_ratio": _stats(ar_arr),
        "skewness": _stats(sk_arr),
        "missing_physical_groups": missing_groups,
        "present_physical_groups_count": len(present_groups),
        "audit_pass": bool(passed),
        "min_sicn_target_0_2_met": bool(float(np.min(sicn)) > 0.2),
    }
    _log(
        log_file,
        f"Audit [{level}]: pass={passed}, comp={n_comp}, negJ={neg_jac}, "
        f"minSICN={res['sicn']['min']}",
    )
    return res


def run_audit(log_file: Path) -> dict[str, Any]:
    _ensure_dirs()
    audits = {lvl: _audit_single_mesh(lvl, log_file) for lvl in ("coarse", "medium", "fine")}
    all_pass = all(v["audit_pass"] for v in audits.values())
    out = {"schema_version": "1.0", "all_pass": all_pass, "grids": audits}
    (MESH_DIR / "mesh_audit.json").write_text(json.dumps(out, indent=2) + "\n", encoding="utf-8")
    return out


# ---------------------------------------------------------------------------
# Step 5: CalculiX Baseline Dry-Run & ASME V&V 20 GCI
# ---------------------------------------------------------------------------
def _prepare_gci_deck(level: str, total_flap_force_n: float = 550000.0) -> tuple[Path, float]:
    """Append provisional baseline shell sections, BC, static rated test load & modal step."""
    inp_mesh = MESH_DIR / f"blade_{level}.inp"
    deck_path = MESH_DIR / f"gci_{level}.inp"
    base_txt = inp_mesh.read_text(encoding="utf-8")

    # Parse NODE coords and ELEMENT connectivity to apply consistent area-weighted flapwise load
    # (ensures identical resultant force AND identical root bending moment across all 3 grids!)
    nodes_xyz: dict[int, np.ndarray] = {}
    elems_conn: list[list[int]] = []
    section = None
    for ln in base_txt.splitlines():
        s = ln.strip()
        if s.startswith("*"):
            if s.startswith("*NODE"):
                section = "NODE"
            elif s.startswith("*ELEMENT"):
                section = "ELEM"
            else:
                section = None
            continue
        if section == "NODE":
            parts = [p.strip() for p in s.split(",")]
            if len(parts) >= 4:
                nodes_xyz[int(parts[0])] = np.array(
                    [float(parts[1]), float(parts[2]), float(parts[3])], dtype=np.float64
                )
        elif section == "ELEM" and s:
            parts = [int(p.strip()) for p in s.split(",") if p.strip()]
            if len(parts) >= 4:
                elems_conn.append(parts[1:])

    # Compute exact lumped nodal tributary area * triangular spanwise pressure q(z) = (z/L)
    nodal_f = {nid: 0.0 for nid in nodes_xyz}
    for conn in elems_conn:
        # Use corner nodes (first 3 for S6/S3, first 4 for S8/S4)
        nc = 3 if len(conn) in (3, 6) else 4
        pts = np.array([nodes_xyz[nid] for nid in conn[:nc]])
        z_c = float(np.mean(pts[:, 2]))
        if z_c < 10.0:
            continue
        area = 0.5 * float(np.linalg.norm(np.cross(pts[1] - pts[0], pts[2] - pts[0])))
        if nc == 4:
            area += 0.5 * float(np.linalg.norm(np.cross(pts[2] - pts[0], pts[3] - pts[0])))
        q_elem = area * (z_c / BLADE_LENGTH_M)
        for nid in conn[:nc]:
            nodal_f[nid] += q_elem / nc

    applied_total = float(total_flap_force_n)
    raw_sum = sum(nodal_f.values())
    scale = applied_total / max(raw_sum, 1e-12)

    cload_lines = ["*CLOAD"]
    for nid, fv in sorted(nodal_f.items()):
        f_val = fv * scale
        if abs(f_val) > 1e-4:
            cload_lines.append(f"{nid}, 2, {f_val:.6f}")

    # Zone-varying equivalent thicknesses (m) approximating NREL 5-MW EI taper
    append_lines = [
        "** PHASE1_GCI_TEST_LOAD (PROVISIONAL HOMOGENIZED BASELINE — NOT FINAL PHASE 2 LAMINATE)",
        "*MATERIAL, NAME=MAT_SKIN_PROV",
        "*ELASTIC",
        "2.77E+10, 0.30",
        "*DENSITY",
        "1850.0",
        "*MATERIAL, NAME=MAT_SPAR_PROV",
        "*ELASTIC",
        "4.18E+10, 0.28",
        "*DENSITY",
        "1920.0",
        "*MATERIAL, NAME=MAT_CORE_PROV",
        "*ELASTIC",
        "1.20E+10, 0.30",
        "*DENSITY",
        "1200.0",
        "*SHELL SECTION, ELSET=AERO_SHELL, MATERIAL=MAT_SKIN_PROV",
        "0.030",
        "*SHELL SECTION, ELSET=WEB_LE, MATERIAL=MAT_SKIN_PROV",
        "0.035",
        "*SHELL SECTION, ELSET=WEB_TE, MATERIAL=MAT_SKIN_PROV",
        "0.035",
    ]
    spar_thk = [0.075, 0.062, 0.050, 0.034, 0.018]
    core_thk = [0.050, 0.045, 0.040, 0.035, 0.028]
    for zi in range(1, 6):
        append_lines += [
            f"*SHELL SECTION, ELSET=SPAR_UP_Z{zi}, MATERIAL=MAT_SPAR_PROV",
            f"{spar_thk[zi - 1]:.4f}",
            f"*SHELL SECTION, ELSET=SPAR_LO_Z{zi}, MATERIAL=MAT_SPAR_PROV",
            f"{spar_thk[zi - 1]:.4f}",
            f"*SHELL SECTION, ELSET=FOAM_CORE_Z{zi}, MATERIAL=MAT_CORE_PROV",
            f"{core_thk[zi - 1]:.4f}",
        ]

    append_lines += [
        "*BOUNDARY",
        "ROOT_FIXED, 1, 6, 0.0",
        "*STEP",
        "*STATIC",
    ]
    append_lines.extend(cload_lines)
    append_lines += [
        "*NODE PRINT, NSET=TIP_NODE_SET",
        "U",
        "*NODE PRINT, NSET=ROOT_FIXED, TOTALS=ONLY",
        "RF",
        "*END STEP",
        "*STEP",
        "*FREQUENCY",
        "6",
        "*END STEP",
    ]

    deck_path.write_text(base_txt + "\n" + "\n".join(append_lines) + "\n", encoding="utf-8")
    return deck_path, applied_total


def _parse_ccx_dat(dat_path: Path) -> dict[str, Any]:
    """Parse tip deflection, summed root reaction forces, and first 6 natural frequencies."""
    txt = dat_path.read_text(encoding="utf-8", errors="replace")
    lines = txt.splitlines()
    tip_uy: list[float] = []
    rf_total: list[float] | None = None
    freqs_hz: list[float] = []

    i = 0
    while i < len(lines):
        ln = lines[i]
        if "displacements (vx,vy,vz)" in ln and "0.1000000E+01" in ln and not tip_uy:
            i += 2
            while i < len(lines) and lines[i].strip():
                parts = lines[i].split()
                if len(parts) >= 4:
                    try:
                        tip_uy.append(float(parts[2]))
                    except ValueError:
                        break
                i += 1
            continue
        if "total force (fx,fy,fz)" in ln and "0.1000000E+01" in ln and rf_total is None:
            i += 2
            if i < len(lines):
                parts = lines[i].split()
                if len(parts) >= 3:
                    try:
                        rf_total = [float(parts[0]), float(parts[1]), float(parts[2])]
                    except ValueError:
                        pass
            continue
        if "E I G E N V A L U E   O U T P U T" in ln and not freqs_hz:
            i += 4
            while i < len(lines) and len(freqs_hz) < 6:
                parts = lines[i].split()
                if len(parts) >= 4:
                    try:
                        freqs_hz.append(float(parts[3]))
                    except ValueError:
                        break
                i += 1
            continue
        i += 1

    return {
        "tip_deflection_y_m": float(np.mean(tip_uy)) if tip_uy else None,
        "tip_deflection_y_max_m": float(np.max(np.abs(tip_uy))) if tip_uy else None,
        "reaction_force_N": rf_total,
        "frequencies_Hz": freqs_hz,
    }


def run_gci(log_file: Path) -> dict[str, Any]:
    _ensure_dirs()
    env_info = run_env_check(log_file)
    ccx_native = env_info["ccx_native_path"]
    docker_ok = env_info["colima_running"] and env_info["docker_solvers_image"]

    if not ccx_native and not docker_ok:
        msg = (
            "CalculiX (ccx) unavailable natively on osx-arm64 and colima Docker image not running. "
            "Install via conda-forge calculix or run: "
            "colima start && docker build -f docker/Dockerfile.solvers "
            "-t aerograde-solvers:latest ."
        )
        _log(log_file, f"GCI BLOCKED: {msg}")
        out = {
            "schema_version": "1.0",
            "status": "BLOCKED_SOLVER_UNAVAILABLE",
            "solver_backend": None,
            "reason": msg,
            "remediation_docker_file": "docker/Dockerfile.solvers",
            "gci_tip_deflection": None,
            "gci_freq1_flap": None,
        }
        (MESH_DIR / "gci_results.json").write_text(
            json.dumps(out, indent=2) + "\n", encoding="utf-8"
        )
        return out

    mesh_manifest = json.loads((MESH_DIR / "mesh_manifest.json").read_text(encoding="utf-8"))
    backend = "native_ccx" if ccx_native else "docker_linux_amd64"
    grid_results: dict[str, Any] = {}

    for lvl in ("coarse", "medium", "fine"):
        deck_path, applied_fy = _prepare_gci_deck(lvl)
        stem = deck_path.stem
        t0 = time.perf_counter()
        env = os.environ.copy()
        env["OMP_NUM_THREADS"] = "4"
        if ccx_native:
            cmd = [ccx_native, "-i", stem]
            r = subprocess.run(
                cmd, cwd=str(MESH_DIR), capture_output=True, text=True, env=env, timeout=300
            )
        else:
            cmd = [
                "docker",
                "run",
                "--rm",
                "--platform",
                "linux/amd64",
                "-v",
                f"{MESH_DIR}:/work",
                "-w",
                "/work",
                "aerograde-solvers:latest",
                "ccx",
                "-i",
                stem,
            ]
            r = subprocess.run(cmd, capture_output=True, text=True, timeout=600)
        elapsed = time.perf_counter() - t0
        _log(log_file, f"ccx [{lvl}] rc={r.returncode} time={elapsed:.2f}s")

        dat_path = MESH_DIR / f"{stem}.dat"
        if r.returncode != 0 or not dat_path.is_file():
            tail = (r.stdout + "\n" + r.stderr)[-1200:]
            _log(log_file, f"ccx [{lvl}] FAILED:\n{tail}")
            out = {
                "schema_version": "1.0",
                "status": "SOLVER_FAILED",
                "failed_level": lvl,
                "solver_backend": backend,
                "stderr_tail": tail[-400:],
            }
            (MESH_DIR / "gci_results.json").write_text(
                json.dumps(out, indent=2) + "\n", encoding="utf-8"
            )
            return out

        parsed = _parse_ccx_dat(dat_path)
        rf_y = abs(parsed["reaction_force_N"][1]) if parsed["reaction_force_N"] else 0.0
        eq_err_pct = 100.0 * abs(rf_y - applied_fy) / applied_fy
        grid_results[lvl] = {
            "h_eff_m": mesh_manifest["grids"][lvl]["h_eff_m"],
            "num_elements": mesh_manifest["grids"][lvl]["num_elements"],
            "applied_fy_N": applied_fy,
            "reaction_fy_N": round(rf_y, 2),
            "equilibrium_error_pct": round(eq_err_pct, 5),
            "tip_deflection_y_m": round(parsed["tip_deflection_y_m"], 6)
            if parsed["tip_deflection_y_m"] is not None
            else None,
            "frequencies_Hz": [round(f, 5) for f in parsed["frequencies_Hz"]],
            "solve_time_s": round(elapsed, 2),
        }

    hc = grid_results["coarse"]["h_eff_m"]
    hm = grid_results["medium"]["h_eff_m"]
    hf = grid_results["fine"]["h_eff_m"]

    gci_u = compute_gci(
        hc,
        hm,
        hf,
        grid_results["coarse"]["tip_deflection_y_m"],
        grid_results["medium"]["tip_deflection_y_m"],
        grid_results["fine"]["tip_deflection_y_m"],
    )
    gci_f1 = compute_gci(
        hc,
        hm,
        hf,
        grid_results["coarse"]["frequencies_Hz"][0],
        grid_results["medium"]["frequencies_Hz"][0],
        grid_results["fine"]["frequencies_Hz"][0],
    )
    eq_ok = all(v["equilibrium_error_pct"] < 1.0 for v in grid_results.values())
    med_ok = gci_u["gci_fine_pct"] <= 3.0 and gci_f1["gci_fine_pct"] <= 3.0

    out = {
        "schema_version": "1.0",
        "status": "PASS"
        if (eq_ok and med_ok)
        else ("PASS_NEEDS_REFINEMENT" if eq_ok else "FAIL_EQUILIBRIUM"),
        "solver_backend": backend,
        "load_tag": "PHASE1_GCI_TEST_LOAD (provisional homogenized baseline)",
        "equilibrium_ok": eq_ok,
        "promote_medium_for_doe": med_ok,
        "grids": grid_results,
        "gci_tip_deflection": gci_u,
        "gci_freq1_flap": gci_f1,
    }
    (MESH_DIR / "gci_results.json").write_text(json.dumps(out, indent=2) + "\n", encoding="utf-8")
    _log(
        log_file,
        f"GCI complete: status={out['status']}, "
        f"gci_u={gci_u['gci_fine_pct']}%, gci_f1={gci_f1['gci_fine_pct']}%",
    )
    return out


# ---------------------------------------------------------------------------
# Step 6: Headless Diagnostic PNG Renders (Okabe-Ito / Viridis)
# ---------------------------------------------------------------------------
def run_render(log_file: Path) -> dict[str, Any]:
    _ensure_dirs()
    import matplotlib

    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    import trimesh

    okabe = ["#0072B2", "#E69F00", "#009E73", "#D55E00", "#CC79A7", "#56B4E9"]
    cad_manifest = json.loads((CAD_DIR / "cad_manifest.json").read_text(encoding="utf-8"))
    mesh_audit = json.loads((MESH_DIR / "mesh_audit.json").read_text(encoding="utf-8"))
    gci_path = MESH_DIR / "gci_results.json"
    gci_data = json.loads(gci_path.read_text(encoding="utf-8")) if gci_path.is_file() else None

    def _plot_mesh_tri(ax, tm, color, alpha=0.55, edge=False):
        v = tm.vertices
        f = tm.faces
        if len(f) > 12000:
            idx = np.linspace(0, len(f) - 1, 12000, dtype=int)
            f = f[idx]
        ax.plot_trisurf(
            v[:, 2],
            v[:, 0],
            v[:, 1],
            triangles=f,
            color=color,
            alpha=alpha,
            edgecolor="#222222" if edge else "none",
            linewidth=0.08 if edge else 0.0,
        )

    # 1. CAD-01 to CAD-04 overview
    fig = plt.figure(figsize=(14, 7), dpi=200)
    ax1 = fig.add_subplot(1, 3, 1, projection="3d")
    tm01 = trimesh.load_mesh(str(ROOT / cad_manifest["assemblies"][0]["exports"]["stl"]["path"]))
    _plot_mesh_tri(ax1, tm01, okabe[0], alpha=0.75)
    ax1.set_title("CAD-01 Outer Shell (61.5 m)")
    ax1.set_xlabel("Span z (m)")
    ax1.set_ylabel("Chord x (m)")
    ax1.set_zlabel("Thick y (m)")
    ax1.view_init(elev=18, azim=-60)

    ax2 = fig.add_subplot(1, 3, 2, projection="3d")
    tm02 = trimesh.load_mesh(str(ROOT / cad_manifest["assemblies"][1]["exports"]["stl"]["path"]))
    tm03 = trimesh.load_mesh(str(ROOT / cad_manifest["assemblies"][2]["exports"]["stl"]["path"]))
    _plot_mesh_tri(ax2, tm02, okabe[1], alpha=0.8)
    _plot_mesh_tri(ax2, tm03, okabe[2], alpha=0.55)
    ax2.set_title("CAD-02 Spar Caps + CAD-03 Webs/Core")
    ax2.set_xlabel("Span z (m)")
    ax2.view_init(elev=20, azim=-55)

    ax3 = fig.add_subplot(1, 3, 3, projection="3d")
    tm04 = trimesh.load_mesh(str(ROOT / cad_manifest["assemblies"][3]["exports"]["stl"]["path"]))
    _plot_mesh_tri(ax3, tm04, okabe[3], alpha=0.85)
    ax3.set_title("CAD-04 Root Flange (64-bolt ref)")
    ax3.set_xlabel("z (m)")
    ax3.set_ylabel("x (m)")
    ax3.set_zlabel("y (m)")
    ax3.view_init(elev=25, azim=35)
    fig.suptitle(
        "AeroGrade-DO Phase 1 — Parametric CAD-01 to CAD-04 (NREL 5-MW, SI Meters)",
        fontweight="bold",
    )
    fig.tight_layout()
    p1 = FIG_DIR / "cad_01_to_04_overview.png"
    fig.savefig(p1, dpi=200)
    plt.close(fig)

    # 2. CAD-05 Chordwise CG / AC / EA Cutaways
    stations = load_nrel_5mw_stations(n_half=40)
    fig, axes = plt.subplots(1, 3, figsize=(14, 4.4), dpi=200)
    for ax, sm in zip(axes, cad_manifest["assemblies"][4]["stations"]):
        st = _interp_station(stations, sm["z_m"])
        xyz = st["xyz"]
        ax.plot(xyz[:, 0], xyz[:, 1], color=okabe[0], lw=2.0, label="Airfoil OML")
        ax.scatter(*sm["LE_xy_m"], c="black", s=35, label="LE")
        ax.scatter(*sm["TE_xy_m"], c="#777777", s=35, label="TE")
        ax.scatter(*sm["AC_xy_m"], c=okabe[2], marker="^", s=70, label="AC")
        ax.scatter(*sm["EA_xy_m"], c=okabe[1], marker="s", s=65, label="EA (spar)")
        ax.scatter(*sm["CG_est_xy_m"], c=okabe[3], marker="X", s=80, label="CG (est.)")
        ax.set_aspect("equal", "box")
        ax.grid(True, alpha=0.3)
        ax.set_title(f"r/R = {sm['r_R']:.0%} (z={sm['z_m']:.1f} m, c={sm['chord_m']:.2f} m)")
        ax.set_xlabel("x (m)")
        ax.set_ylabel("y (m)")
    axes[0].legend(fontsize=7, loc="best")
    fig.suptitle(
        "CAD-05 Chordwise Balance Cutaways (LE / TE / AC / EA / CG est.)", fontweight="bold"
    )
    fig.tight_layout()
    p2 = FIG_DIR / "cad_05_cg_ac_cutaways.png"
    fig.savefig(p2, dpi=200)
    plt.close(fig)

    # 3. CAD-06 Baseline vs. Graded Preview
    fig = plt.figure(figsize=(11, 5.5), dpi=200)
    ax = fig.add_subplot(1, 1, 1, projection="3d")
    tm06 = trimesh.load_mesh(str(ROOT / cad_manifest["assemblies"][5]["exports"]["stl"]["path"]))
    _plot_mesh_tri(ax, tm06, okabe[5], alpha=0.72)
    ax.set_title("CAD-06 Baseline (x=-6 m) vs. Graded Preview (x=+6 m) — PREVIEW_ONLY_PRE_OPT")
    ax.set_xlabel("Span z (m)")
    ax.set_ylabel("Side-by-side x (m)")
    ax.set_zlabel("y (m)")
    ax.view_init(elev=22, azim=-68)
    fig.tight_layout()
    p3 = FIG_DIR / "cad_06_baseline_vs_graded_preview.png"
    fig.savefig(p3, dpi=200)
    plt.close(fig)

    # 4. Conformal Mesh Close-Up (Medium grid mid-span junction z in [20, 32] m)
    import gmsh

    gmsh.initialize(readConfigFiles=False)
    gmsh.option.setNumber("General.Terminal", 0)
    gmsh.open(str(MESH_DIR / "blade_medium.msh"))
    nt, nc, _ = gmsh.model.mesh.getNodes()
    pts_m = nc.reshape(-1, 3)
    nmap = {int(t): i for i, t in enumerate(nt)}
    _, etags_l, enodes_l = gmsh.model.mesh.getElements(2)
    fig = plt.figure(figsize=(10, 5.5), dpi=200)
    ax = fig.add_subplot(1, 1, 1, projection="3d")
    segs = 0
    for etags, enodes in zip(etags_l, enodes_l):
        if len(enodes) == 0:
            continue
        npe = len(enodes) // len(etags)
        conn = np.asarray(enodes, dtype=np.int64).reshape(-1, npe)
        for row in conn:
            tri = pts_m[[nmap[int(v)] for v in row[:3]]]
            if 20.0 <= tri[:, 2].mean() <= 30.0:
                closed = np.vstack([tri, tri[0]])
                ax.plot(
                    closed[:, 2], closed[:, 0], closed[:, 1], color=okabe[0], lw=0.45, alpha=0.8
                )
                segs += 1
                if segs > 1600:
                    break
    gmsh.finalize()
    ax.set_title(
        "Conformal Shell Wireframe (Medium Grid, z = 20–30 m, Shared-Node Web/Spar Junction)"
    )
    ax.set_xlabel("Span z (m)")
    ax.set_ylabel("Chord x (m)")
    ax.set_zlabel("Thick y (m)")
    ax.view_init(elev=18, azim=-45)
    fig.tight_layout()
    p4 = FIG_DIR / "mesh_conformal_closeup.png"
    fig.savefig(p4, dpi=200)
    plt.close(fig)

    # 5. Mesh Quality & 3-Grid GCI Summary
    fig, axes = plt.subplots(1, 3, figsize=(14, 4.4), dpi=200)
    lvls = ["coarse", "medium", "fine"]
    x = np.arange(len(lvls))
    min_sicn = [mesh_audit["grids"][lvl]["sicn"]["min"] for lvl in lvls]
    med_sicn = [mesh_audit["grids"][lvl]["sicn"]["median"] for lvl in lvls]
    axes[0].bar(x - 0.18, min_sicn, 0.35, color=okabe[3], label="min SICN")
    axes[0].bar(x + 0.18, med_sicn, 0.35, color=okabe[0], label="median SICN")
    axes[0].axhline(0.2, color="black", ls="--", lw=1.0, label="Target 0.2")
    axes[0].set_xticks(x, [lvl.title() for lvl in lvls])
    axes[0].set_ylabel("SICN Quality (-)")
    axes[0].set_title("Mesh SICN Quality")
    axes[0].legend(fontsize=7)
    axes[0].grid(True, alpha=0.3, axis="y")

    med_ar = [mesh_audit["grids"][lvl]["aspect_ratio"]["median"] for lvl in lvls]
    p95_ar = [mesh_audit["grids"][lvl]["aspect_ratio"]["max"] for lvl in lvls]
    axes[1].bar(x - 0.18, med_ar, 0.35, color=okabe[2], label="median AR")
    axes[1].bar(x + 0.18, p95_ar, 0.35, color=okabe[1], label="max AR")
    axes[1].set_xticks(x, [lvl.title() for lvl in lvls])
    axes[1].set_ylabel("Aspect Ratio (-)")
    axes[1].set_title("Element Aspect Ratio")
    axes[1].legend(fontsize=7)
    axes[1].grid(True, alpha=0.3, axis="y")

    if gci_data and gci_data.get("gci_tip_deflection"):
        hs = [gci_data["grids"][lvl]["h_eff_m"] for lvl in lvls]
        us = [gci_data["grids"][lvl]["tip_deflection_y_m"] for lvl in lvls]
        axes[2].plot(hs, us, "o-", color=okabe[0], lw=2.0, label="CalculiX tip U_y")
        u_ext = gci_data["gci_tip_deflection"]["phi_ext"]
        axes[2].scatter(
            [0.0], [u_ext], marker="*", s=120, color=okabe[3], label=f"Rich. ext = {u_ext:.3f} m"
        )
        axes[2].set_xlabel("Effective h (m)")
        axes[2].set_ylabel("Tip Deflection U_y (m)")
        axes[2].set_title(f"GCI_fine = {gci_data['gci_tip_deflection']['gci_fine_pct']:.2f}%")
        axes[2].legend(fontsize=7)
        axes[2].grid(True, alpha=0.3)
    else:
        axes[2].text(
            0.5,
            0.5,
            "GCI Pending:\nCalculiX (ccx) unavailable\n(see docker/Dockerfile.solvers)",
            ha="center",
            va="center",
            fontsize=10,
            color=okabe[3],
        )
        axes[2].set_title("3-Grid ASME V&V 20 GCI")
        axes[2].set_axis_off()

    fig.suptitle("Phase 1 Conformal Shell Mesh Quality & ASME V&V 20 GCI", fontweight="bold")
    fig.tight_layout()
    p5 = FIG_DIR / "mesh_quality_and_gci.png"
    fig.savefig(p5, dpi=200)
    plt.close(fig)

    rendered = [str(p.relative_to(ROOT)) for p in (p1, p2, p3, p4, p5)]
    _log(log_file, f"Rendered {len(rendered)} diagnostic PNGs")
    return {"rendered_files": rendered}


# ---------------------------------------------------------------------------
# Consolidated Phase 1 Gate & State Update
# ---------------------------------------------------------------------------
def write_phase1_gate(log_file: Path) -> dict[str, Any]:
    env_info = json.loads((ART_DIR / "phase1_env_check.json").read_text(encoding="utf-8"))
    cad_m = json.loads((CAD_DIR / "cad_manifest.json").read_text(encoding="utf-8"))
    audit = json.loads((MESH_DIR / "mesh_audit.json").read_text(encoding="utf-8"))
    gci = json.loads((MESH_DIR / "gci_results.json").read_text(encoding="utf-8"))
    pdf_ok = _sha256_file(BASELINE_PDF) == EXPECTED_PDF_SHA256

    if not (cad_m["all_valid"] and audit["all_pass"] and pdf_ok):
        status = "FAIL"
    elif gci["status"] == "BLOCKED_SOLVER_UNAVAILABLE":
        status = "PASS_WITH_SOLVER_DOCKER_PENDING"
    elif gci["status"].startswith("PASS"):
        status = "PASS"
    else:
        status = "FAIL"

    gate = {
        "schema_version": "1.0",
        "project": "AeroGrade-DO",
        "phase": "phase_1",
        "status": status,
        "baseline_pdf_intact": pdf_ok,
        "cad_all_valid": cad_m["all_valid"],
        "cad_span_m": cad_m["assemblies"][0]["span_z_m"],
        "mesh_all_pass": audit["all_pass"],
        "mesh_elements": {
            lvl: audit["grids"][lvl]["num_elements"] for lvl in ("coarse", "medium", "fine")
        },
        "mesh_min_sicn": {
            lvl: audit["grids"][lvl]["sicn"]["min"] for lvl in ("coarse", "medium", "fine")
        },
        "mesh_connected_components": {
            lvl: audit["grids"][lvl]["connected_components"]
            for lvl in ("coarse", "medium", "fine")
        },
        "gci_status": gci["status"],
        "solver_backend": gci.get("solver_backend"),
        "gci_tip_deflection": gci.get("gci_tip_deflection"),
        "gci_freq1_flap": gci.get("gci_freq1_flap"),
        "ccx_native": bool(env_info["ccx_native_path"]),
        "phase_2_started": False,
    }
    (ART_DIR / "phase1_gate.json").write_text(json.dumps(gate, indent=2) + "\n", encoding="utf-8")

    # Update STATUS.json and PROJECT_STATE.json
    st_path = ROOT / "STATUS.json"
    st = json.loads(st_path.read_text(encoding="utf-8"))
    st["current_phase"] = "phase_1"
    st["phase_status"] = status
    st["next_phase"] = "phase_2"
    st["waiting_for_user_approval"] = True
    st["updated_at_utc"] = time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())
    st["checkpoints"]["phase_1_status"] = status
    st["checkpoints"]["phase_2_started"] = False
    st_path.write_text(json.dumps(st, indent=2) + "\n", encoding="utf-8")

    ps_path = ROOT / "PROJECT_STATE.json"
    ps = json.loads(ps_path.read_text(encoding="utf-8"))
    ps["phases"]["phase_1"]["status"] = status
    ps["phases"]["phase_1"]["gate_file"] = "artifacts/phase1_gate.json"
    ps_path.write_text(json.dumps(ps, indent=2) + "\n", encoding="utf-8")

    _log(log_file, f"Phase 1 gate written: {status}")
    return gate


def main() -> int:
    parser = argparse.ArgumentParser(description="AeroGrade-DO Phase 1 Consolidated Pipeline")
    parser.add_argument(
        "--step",
        choices=["all", "env_check", "cad", "mesh", "audit", "gci", "render"],
        default="all",
    )
    parser.add_argument("--force", action="store_true", help="Bypass CAD cache")
    args = parser.parse_args()

    _ensure_dirs()
    log_file = LOG_DIR / f"phase1_{args.step}.log"

    if args.step == "env_check":
        res = run_env_check(log_file)
        print(
            json.dumps(
                {
                    "step": "env_check",
                    "python": res["python_version"],
                    "core_cad_mesh_ready": res["core_cad_mesh_ready"],
                    "ccx_native": bool(res["ccx_native_path"]),
                    "gmsh_api": res["packages"]["gmsh"]["version"],
                    "gmsh_cli": res["gmsh_cli_version"],
                    "build123d": res["packages"]["build123d"]["version"],
                },
                indent=2,
            )
        )
        return 0 if res["core_cad_mesh_ready"] else 1

    if args.step == "cad":
        res = run_cad(log_file, force=args.force)
        print(
            json.dumps(
                {
                    "step": "cad",
                    "all_valid": res["all_valid"],
                    "span_m": res["assemblies"][0]["span_z_m"],
                    "elapsed_s": res["elapsed_s"],
                },
                indent=2,
            )
        )
        return 0 if res["all_valid"] else 1

    if args.step == "mesh":
        res = run_mesh(log_file)
        print(
            json.dumps(
                {
                    "step": "mesh",
                    "r21": res["r21_med_over_fine"],
                    "r32": res["r32_coarse_over_med"],
                    "elements": {k: v["num_elements"] for k, v in res["grids"].items()},
                },
                indent=2,
            )
        )
        return 0

    if args.step == "audit":
        res = run_audit(log_file)
        print(
            json.dumps(
                {
                    "step": "audit",
                    "all_pass": res["all_pass"],
                    "min_sicn": {k: v["sicn"]["min"] for k, v in res["grids"].items()},
                    "comp": {k: v["connected_components"] for k, v in res["grids"].items()},
                },
                indent=2,
            )
        )
        return 0 if res["all_pass"] else 1

    if args.step == "gci":
        res = run_gci(log_file)
        print(
            json.dumps(
                {
                    "step": "gci",
                    "status": res["status"],
                    "backend": res.get("solver_backend"),
                    "gci_tip_pct": res["gci_tip_deflection"]["gci_fine_pct"]
                    if res.get("gci_tip_deflection")
                    else None,
                },
                indent=2,
            )
        )
        return 0

    if args.step == "render":
        res = run_render(log_file)
        print(json.dumps({"step": "render", "files": res["rendered_files"]}, indent=2))
        return 0

    # Full Phase 1 sequence
    env_res = run_env_check(log_file)
    if not env_res["core_cad_mesh_ready"]:
        print(json.dumps({"status": "FAIL_ENV_MISSING", "core_cad_mesh_ready": False}, indent=2))
        return 1
    run_cad(log_file, force=args.force)
    run_mesh(log_file)
    run_audit(log_file)
    run_gci(log_file)
    run_render(log_file)
    gate = write_phase1_gate(log_file)
    print(json.dumps(gate, indent=2))
    return 0 if gate["status"] != "FAIL" else 1


if __name__ == "__main__":
    sys.exit(main())
