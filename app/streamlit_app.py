"""AeroGrade-DO Offline Streamlit Dashboard."""

import json
from pathlib import Path
import streamlit as st

ROOT = Path(__file__).resolve().parents[1]
st.set_page_config(page_title="AeroGrade-DO Dashboard", layout="wide")
st.title("AeroGrade-DO — Variable-Density Wind Turbine Blade Co-Design")

p68 = ROOT / "artifacts" / "phase6_8"
opt = json.loads((p68 / "pareto_codesign.json").read_text())
aud = json.loads((p68 / "independent_fem_audit.json").read_text())
fsi = json.loads((p68 / "fsi_and_gust.json").read_text())

c1, c2, c3, c4 = st.columns(4)
c1.metric("Knee Winner Mass (kg)", opt["knee_winner"]["blade_mass_kg"], f"{-opt['knee_mass_reduction_pct']:.2f}%")
c2.metric("ccx Tip Deflection (m)", aud["ccx_tip_uy_m"])
c3.metric("ccx Tsai-Wu Index", aud["ccx_tsai_wu"])
c4.metric("FSI Residual", fsi["final_rel_residual"])

st.image(str(ROOT / "artifacts/figures/phase6_8/pareto_3d_and_lca.png"), caption="Pareto Front & LCA")
st.image(str(ROOT / "artifacts/figures/phase6_8/fsi_convergence_and_gust.png"), caption="FSI & 60 s Gust")
st.image(str(ROOT / "artifacts/figures/phase6_8/constraint_switching_phase_map.png"), caption="Constraint-Switching Map")
st.json(opt["knee_winner"])
