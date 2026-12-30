# AeroGrade-DO — Conformal Mesh Strategy (`Gmsh` + `CalculiX`)

> **Target Host:** Apple M3 (`arm64`), 16.0 GiB unified RAM.  
> **Reference Blade:** NREL 5-MW Offshore Baseline (`61.5 m` blade span, `1.5 m` hub radius, `63.0 m` rotor tip radius, `126.0 m` rotor diameter).

---

## 1. Element Formulation Choice: Layered Quadratic Shells (`S8`/`S8R`) vs. Solid Tets (`C3D10`)

Wind turbine blades are **thin-walled composite shells** ($t / c \approx 0.005\text{–}0.035$ over most of the span, and $L / c_{\max} \approx 61.5 / 4.652 \approx 13.2$). Choosing pure 3D solid tetrahedral elements (`C3D10`) through a 5–50 mm skin over a 61.5 m span forces either:
- **Extreme aspect ratios / slivers** (`AR > 50–100`) that degrade Jacobian quality (`SICN`) and induce shear locking, **or**
- **Millions of DOF** that exceed 16 GiB RAM during Phase 2–3 batch DOE solves and linear eigenvalue buckling (`*BUCKLE`).

Therefore, AeroGrade-DO uses a **conformal mid-surface layered quadratic shell strategy (`S8` / 8-node second-order quadrilateral-dominant, falling back cleanly to `S6` triangles in transition regions where required)** built with `gmsh.model.occ.fragment` shared-topology interfaces:
- **Outer Aerodynamic Shell (`AERO_SHELL`):** Layered shell elements with local `*ORIENTATION` axes aligned along the blade spanwise axis (`+Z` local fiber `1`-direction) and tangent to the airfoil surface.
- **5-Zone Hybrid Spar Caps (`SPAR_UP_Z1..Z5`, `SPAR_LO_Z1..Z5`):** Partitioned directly on the conformal shell surface between normalized span edges `[0.0, 0.15, 0.35, 0.60, 0.85, 1.0]` (`Z1_root` through `Z5_tip`) so thickness $t_i$ and hybrid carbon fraction $\phi_i$ enter cleanly via `*SHELL SECTION, COMPOSITE` without remeshing topology.
- **Leading-Edge & Trailing-Edge Shear Webs (`WEB_LE`, `WEB_TE`):** Vertical conformal internal shells sharing exact edge/node topology with the suction and pressure skins via `occ.fragment` (zero floating/disconnected webs; `connected_components == 1`).
- **Graded Foam Core (`FOAM_CORE_Z1..Z5`):** Represented structurally as zone-tagged sandwich shell panels (homogenized core layer inside `*SHELL SECTION, COMPOSITE`, carrying zone foam density $\rho_{c,i} \in [60, 200]\text{ kg/m}^3$ and thickness metadata from `CAD-03`). Where localized root thick-core effects require solid resolution in later phases, targeted `C3D10` sub-modeling can be attached via `*TIE`.
- **Root Boundary Condition (`ROOT_FIXED`) & Tip Set (`TIP_NODE_SET`):** Explicit node sets captured at $z = 0\text{ m}$ (clamped root flange ring) and $z = 61.5\text{ m}$ (tip deflection extraction).

---

## 2. Required Physical Groups

| Group Name | Dimension / Type | Role |
| :--- | :--- | :--- |
| `ROOT_FIXED` | 1D Curve / Node Set (`*NSET`) | Clamped root boundary condition ($U_1=U_2=U_3=UR_1=UR_2=UR_3=0$) at $z = 0\text{ m}$ |
| `AERO_SHELL` | 2D Surface (`*ELSET`) | Outer aerodynamic suction/pressure skin outside spar caps |
| `SPAR_UP_Z1..Z5` | 2D Surface (`*ELSET`) | Upper (suction-side) hybrid spar cap zones 1–5 |
| `SPAR_LO_Z1..Z5` | 2D Surface (`*ELSET`) | Lower (pressure-side) hybrid spar cap zones 1–5 |
| `WEB_LE`, `WEB_TE` | 2D Surface (`*ELSET`) | Leading-edge and trailing-edge internal shear webs |
| `FOAM_CORE_Z1..Z5` | 2D Surface (`*ELSET`) | Sandwich foam core zones 1–5 (carrying $\rho_{c,i}$ metadata) |
| `TIP_NODE_SET` | 0D/1D Node Set (`*NSET`) | Blade tip station ($z \approx 61.5\text{ m}$) for deflection tracking |

---

## 3. Three-Grid Refinement & ASME V&V 20 GCI Protocol

To verify grid independence rigorously per **ASME V&V 20-2009 / Celik et al. (2008)**, three geometrically consistent conformal shell grids (`Coarse`, `Medium`, `Fine`) are generated with effective mesh size $h_k = (A_{\text{total}} / N_{\text{elem}})^{1/2}$ targeting refinement ratios $r_{21} = h_{\text{med}} / h_{\text{fine}} \ge 1.3$ and $r_{32} = h_{\text{coarse}} / h_{\text{med}} \ge 1.3$:
- Apparent order $p$ solved nonlinearly when $r_{21} \neq r_{32}$ (fixed-point iteration with tolerance $10^{-10}$).
- Safety factor $F_s = 1.25$ (3-grid recommendation).
- Reported metrics for **tip deflection** and **1st flapwise natural frequency**: $p$, Richardson-extrapolated $\phi_{\text{ext}}$, $\text{GCI}_{\text{fine}}$ (%), $\text{GCI}_{\text{medium}}$ (%), asymptotic range ratio $AR$, and convergence class (`monotonic` vs. `oscillatory`).
- **Promotion Gate:** `Medium` is promoted for Phase 2–3 batch DOE only when $\text{GCI}_{\text{fine}} \le 3\%$.

---

## 4. Quality Thresholds & Solver Safeguards

- **Zero negative / inverted Jacobians** (`min Jacobian > 0` hard gate).
- **Zero unreferenced / orphan nodes.**
- **Single connected component** (`scipy.sparse.csgraph.connected_components == 1` on shared-node adjacency graph).
- **Element quality distributions** logged as `(min, p1, p5, median, max)` for **SICN**, **Gamma**, **aspect ratio**, and **skewness** (`min SICN > 0.2` target; hard fail if `<= 0`).
- **Equilibrium dry-run gate:** Reaction force sum at `ROOT_FIXED` must match total applied static wind force within `< 1.0%` on every solved grid.
- **License boundary:** `Gmsh` (GPL-2.0+) and `CalculiX` (`ccx`, GPL-2.0) run strictly as external tools/subprocesses (`THIRD_PARTY_NOTICES.md`).
