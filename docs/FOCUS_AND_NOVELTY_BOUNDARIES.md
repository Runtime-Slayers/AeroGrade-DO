# AeroGrade-DO — Focus, Novelty Boundaries & Defense Q&A

> This brief defines **exactly what AeroGrade-DO focuses on**, **what it leaves strictly out of scope**, and **10 grounded panel answers** tied to verified literature and extracted baseline specs (`docs/LITERATURE_MATRIX.md`, `configs/reference_benchmarks.yaml`).

---

## 1. Top 5 Must-Focus Engineering Priorities (Ranked: Novelty Payoff vs. Build Risk)

| Rank | Priority | Why It Matters (Non-Incremental Novelty) | Build Risk & Mitigation | Primary Verification Gate |
| :---: | :--- | :--- | :--- | :--- |
| **1** | **Physics-Factored Dual-Operator Surrogate ($K_r, M_r$)** | Decouples reduced stiffness $K_r(t,\phi)=L_KL_K^T\succ0$ from reduced mass/inertia $M_r(t,\phi,\rho_c)=L_ML_M^T\succ0$ using POD basis $\Phi$. Enforces symmetry, positive-definiteness, and $F=0\Rightarrow u=0$ by construction, directly defeating black-box collapse on unseen gust loads (`L4`). | **Medium:** Ill-conditioned shell matrices (`kappa`). Mitigate with `float64` solves, Cholesky min-diagonal floor, and POD out-of-basis error audits. | Symmetry/PD $> 0$, zero-load identity, beats RF/XGB/MLP on `L4`, `< 5 ms` p95 latency on Kaggle T4 x2 / ONNX. |
| **2** | **Manufacturable Variable-Density Grading + $r^2$ Tip Inertia Lever** | Parameterizes 5 realistic zones $(t_i, \phi_i, \rho_{c,i})$ with ply-drop taper rules and parasitic mass accounting (`SAND2013-2569` Table 35). Decouples tip inertia $J = 3\int\rho A r^2\,dr$ from root buckling resistance—rejecting unbuildable 3D porous SIMP. | **Low–Medium:** Geometry/mesh conformity at zone transitions. Mitigate via `Gmsh` `occ.fragment` shared topology + DFM ILSS / bondline check. | Watertight `CAD-01..06`, connected mesh graph $= 1$, GCI 3-grid study, 100% ply-drop compliance. |
| **3** | **Closed-Loop Two-Way FSI & Gust Control Co-Design (`ROSCO`)** | Couples fast operator deflection to BEM inside fixed-point iteration with centrifugal stiffening (`+Omega^2 K_geom`), then evaluates a 60 s turbulent gust ODE under closed-loop pitch/torque control (cf. Abbas et al., 2023). | **Medium:** Convergence oscillation near stall. Mitigate via under-relaxation ($\omega \in [0.2, 0.5]$) and calibrated gain-scheduled PI fallback if `ROSCO` binary unavailable. | Fixed-point residual $< 10^{-3}$; open-loop vs. closed-loop `J(M_r)` sensitivity; ASTM E1049 1-Hz DEL. |
| **4** | **Split-Conformal Safety Bounds + Covariate-Shift Diagnostics** | Embeds finite-sample quantile bounds $q_{1-\alpha}$ ($\alpha=0.10$, 90% nominal) into Pareto constraints (`pymoo` NSGA-II: Mass vs. Cost/CO₂e vs. Gust Error) and triggers active FEM sampling where intervals straddle feasibility limits—while honestly reporting Wasserstein shift & `ESS` on `L4`. | **Low:** Overclaiming coverage under severe shift. Mitigate by explicitly flagging low `ESS` and reporting marginal, conditional coverage & Winkler score. | Empirical coverage vs. $1-\alpha$, sharpness width, active FEM call savings vs. passive LHS, Constraint-Switching Phase Map. |
| **5** | **Independent Full-Resolution FEM Truth Gate & Multi-Metric Release** | Prevents "surrogate self-delusion" by running independent `CalculiX` static, modal, buckling, and Tsai-Wu verification on every Pareto winner, plus Campbell/flutter screening, `Materials 2025` LCA/CO₂e audit, and automated LaTeX macros. | **Medium (platform):** `ccx`/`openfast` missing on macOS host at Phase 0. Mitigate via `conda-forge` `aerograde_do` env or `colima` Linux `amd64` Docker / Kaggle Linux worker. | Equilibrium error $< 1\%$, IEC 61400-5 computational tolerance comparison, `pytest` + `ruff` + `THIRD_PARTY_NOTICES.md`. |

---

## 2. Explicit Anti-Goals / Out-of-Scope List (Protecting Academic Honesty & Schedule)

AeroGrade-DO **explicitly excludes** the following items to prevent overclaiming and scope creep:
1. **No Full 3D Unsteady CFD / FSI (`OpenFOAM` / LLFVW):** Computationally prohibitive for multi-objective MDAO inside one term; we use fast deflected-blade BEM benchmarked against OpenFAST `r-test` and disclose conservatism/torsion limits per Behrens de Luna et al. (2025, `WES 10, 3045`).
2. **No 20-Year IEC Multi-Bin Fatigue Lifetime Certification:** We compute standardized 60 s **ASTM E1049** rainflow 1-Hz short-term **DEL** for comparative ranking, NOT full 20-year DLC 1.2/3.1/4.1 wind-bin life certification (MDPI Coatings Fatigue ML Survey, 2025).
3. **No Physical Static/Dynamic Blade Fabrication or Full-Scale IEC 61400-23 Testing:** Unlike Fagan et al. (2017), this is strictly a software-based computational study benchmarked against `NREL/TP-500-38060` and `SAND2013-2569`.
4. **No Resin-Cure Exotherm / 3D Darcy Flow CFD Optimization:** VARI dry-spot/fiber-bridging risks are flagged via rule-based DFM heuristics informed by literature (Yang & Pan, 2026), not simulated with coupled thermo-chemical mold-filling PDEs.
5. **No Porous 3D SIMP Topology Optimization:** Rejected deliberately because grayscale 3D voxels cannot be laid up inside female molds via VARI.
6. **No Black-Box Architecture Zoo / Leaderboards:** We include Ridge, RF, XGBoost, and MLP strictly as **matched-budget falsification baselines** on `L4`, not endless transformer/GNN swapping.
7. **No Unverified External Synthetic Labels:** Kaggle/HF probes confirmed `"none suitable — pure physics solvers used"`; zero internet tables are substituted for real `CalculiX` FEM labels.
8. **No Paywalled Clause Fabrication:** Exact IEC/DNV partial safety factors behind paywalls are tagged `provisional_literature_range` until verified from campus standards access.

---

## 3. Ten Hard Panel Questions & Literature-Grounded Answers

1. **Q1: Why not just use XGBoost or a standard MLP to map $(t, \phi, \rho_c, F) \mapsto (u, FI_{TW})$?**  
   *A:* Black-box regressors interpolate load shapes seen during training (`L1–L3`) but violate equilibrium ($F=0 \nRightarrow u=0$) and fail to extrapolate under unseen gust/inverted-shear shapes (`L4`). Factoring $K_r(t,\phi)=L_KL_K^T$ and $M_r(t,\phi,\rho_c)=L_ML_M^T$ enforces linearity in load $F$, symmetry, and positive-definiteness by construction (analogous to physics-structured decoding in `arXiv:2510.08582`).

2. **Q2: How is variable-density grading different from standard topology optimization (SIMP)?**  
   *A:* Porous 3D SIMP creates unbuildable internal voids that trap air during VARI infusion. Following manufacturable multi-material/thickness design paradigms (Hermansen, 2023; `wes-2025-285`), we vary commercial core foam densities (`60–200 kg/m³`, `Polymers 2022, 14, 3522`), spar-cap thickness with ply-drop ramps, and hybrid carbon/E-glass ratio $\phi_i$—all buildable in standard female molds.

3. **Q3: Why not make the entire spar cap 100% carbon fiber for minimum weight?**  
   *A:* Verified Granta Selector 2025 LCA data (`Materials 2025, 18(16), 3762`, Table 5) shows carbon fiber consumes **959 MJ/kg** and emits **68.1 kg CO₂e/kg**, versus **32.5 MJ/kg** and **2.54 kg CO₂e/kg** for E-glass (~27× carbon impact and ~20–30× typical material cost). Multi-objective Pareto optimization balances mass, cost/CO₂e, and gust tracking—plus evaluates an Elium® recyclable thermoplastic counterfactual (`Sustainability 2025, 17, 2026`).

4. **Q4: How can conformal prediction be trusted on held-out gust load case `L4` when exchangeability is violated?**  
   *A:* It cannot guarantee unconditional coverage under severe shift—and we never claim it does! Per Angelopoulos & Bates (2021/2023) and ETH Zurich RSUQ (2026), we measure Wasserstein distance and density-ratio effective sample size (`ESS`) between `L1–L3` and `L4`, compare standard vs. covariate-shift weighted conformal bounds, report conditional coverage and sharpness (Winkler score), and flag low `ESS` explicitly.

5. **Q5: Why use the NREL 5-MW (61.5 m) blade instead of the newer IEA 15-MW (117 m)?**  
   *A:* The NREL 5-MW has complete, open, checksummed aerodynamic and structural baseline files (`NREL/TP-500-38060`, OpenFAST `r-test`, and `SAND2013-2569` 3D composite shell properties including Table 35 BOM and ANSYS modal frequencies) that fit cleanly inside 16 GB Apple Silicon RAM / Kaggle free-tier memory. IEA 15-MW (`TP-5000-75698`, ~65 t) serves as our scale-context benchmark, and the workflow is parameterized in SI units for future transfer.

6. **Q6: Doesn't BEM ignore blade torsion, 3D stall delay, and vortex wake dynamics?**  
   *A:* Yes—explicitly! Behrens de Luna et al. (2025, `WES 10, 3045`) showed BEM + torsion-constrained Euler–Bernoulli beams are more conservative than LLFVW + Timoshenko beams and can shift optimal controller tuning. We mitigate this via two-way deflection updates, Campbell/flutter screening, `SONATA`/6×6 cross-section checks, OpenFAST benchmarking, and honest disclosure.

7. **Q7: Does lowering blade-tip mass really improve gust response once a real turbine controller is active?**  
   *A:* That is exactly why we include closed-loop control (`ROSCO` / calibrated PI pitch + Region-2 torque; Abbas et al., 2023) and compare **open-loop vs. closed-loop** 60 s turbulent gust simulations! Lower outer-span inertia $J(M_r)$ cuts torque demand during speed tracking while potentially raising peak overspeed risk—measuring $\sigma_{\Omega,\text{gust}}$, pitch duty, and torque ripple tests the trade-off fairly.

8. **Q8: You don't model 20-year fatigue rainflow certification—is your structural optimum actually realistic?**  
   *A:* We explicitly distinguish **ranking metrics** from **certification**. In addition to static Tsai-Wu, tip deflection, linear eigenvalue buckling, and 1P/3P separation, we compute standardized **ASTM E1049** 1-Hz short-term DEL across the 60 s gust and gravity cycle using GL/Sandia S–N exponents ($b=10$ GFRP, $b=14$ CFRP; `SAND2013-2569` Table 24) and flag `provisional` DNV-ST-0376 safety factors. Full 20-year multi-bin certification is listed as future work.

9. **Q9: If the surrogate optimizes thickness downward, won't parasitic mass (resin, adhesive, root steel, LPS) invalidate your % mass savings?**  
   *A:* Only if forgotten! `SAND2013-2569` Table 35 shows resin (31.0%), foam (21.8%), and gelcoat/non-structural mass represent over half of the 17,700 kg blade. We explicitly parameterize non-structural parasitic mass allowances in `configs/materials_dfm.yaml` and report mass savings against total blade mass, not bare spar-cap fiber mass.

10. **Q10: How do we know your surrogate didn't hallucinate an unsafe Pareto winner?**  
    *A:* Every reported Pareto winner must pass an **independent full-resolution `CalculiX` (`ccx`) verification** (static equilibrium `< 1%`, Tsai-Wu, tip deflection, modal frequencies, linear buckling) plus ASME V&V 20 GCI mesh audit and comparison against our frozen `L1–L3` vs. `L4` protocol. Any discrepancy (%) is reported transparently and used to tighten safety margins.
