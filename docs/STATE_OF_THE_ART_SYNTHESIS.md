# AeroGrade-DO — State-of-the-Art Synthesis

> **Project:** *AeroGrade-DO: Physics-Factored Dual-Operator Surrogate Modeling and Conformal-Certified Aeroelastic Co-Design of Manufacturable Variable-Density Wind Turbine Blades*  
> **Reference Baseline:** NREL 5-MW Offshore Baseline Wind Turbine (61.5 m blade, 126 m rotor, 1.5 m hub radius, 12.1 rpm rated; Jonkman et al., 2009 — `NREL/TP-500-38060`).  
> **Scope Notice:** Software-based academic computational study. All citations strictly trace to the verified seed list or locally fetched open-access reports logged in `data/manifest.json` and `artifacts/logs/lit_extract.log`. Unfetched/paywalled sources are flagged `[ABSTRACT/METADATA ONLY — FULL TEXT NEEDED]`.

---

## 1. Real-World Commercial Blade Anatomy & Scale Evolution

Modern utility-scale horizontal-axis wind turbine (HAWT) blades are thin-walled, hollow, curved aerodynamic composite shells reinforced internally to resist combined flapwise bending (aerodynamic thrust), edgewise bending (gravity + torque), torsion, and thin-shell buckling. Scaling from 5 MW to 15 MW+ drives steep mass and inertia growth because blade mass scales roughly super-linearly with rotor radius while second mass moment of inertia (rotational inertia) scales with $r^2$:

| Platform / Scale | Blade Length | Rotor Diameter | Hub / Rated Speed | Approx. Blade Mass | Structural Architecture & Key Shift | Provenance & Access Status |
| :--- | :---: | :---: | :---: | :---: | :--- | :--- |
| **NREL 5-MW** (Jonkman et al., 2009; `SAND2013-2569`) | 61.5 m | 126 m | $R_{\text{hub}} = 1.5\text{ m}$; 12.1 rpm (80 m/s tip) | 17,740 kg (`NREL/TP-500-38060`); 17,700 kg ANSYS (`SAND2013-2569`) | Cylindrical root $\to$ DU/NACA64 airfoils; E-glass/carbon hybrid spar caps, biax/triax skins, two shear webs, foam core | Verified full-text PDFs on disk (`data/nrel_5mw/`, `data/references/SAND2013-2569.pdf`) |
| **IEA 15-MW** (Gaertner et al., 2020; `NREL/TP-5000-75698`) | 117 m | 240 m | ~7.56 rpm rated | ~65,228 kg (~65 t) | Carbon spar caps standard; slender high-aspect-ratio blade; bend-twist coupling and aero-servo-elastic co-design become dominant | `[ABSTRACT/METADATA ONLY — FULL TEXT NEEDED]` (`https://orbit.dtu.dk/files/238027930/75698.pdf`) |
| **100 m+ Offshore Next-Gen** (Veers et al., 2019; WES Grand Challenges, 2022; MDPI Energies, 2025) | 100–120 m+ | 220–260 m+ | Lower rpm, high tip speeds | 65–100 t class | Large flexible aeroelastic deflections, active/passive load alleviation, hybrid composites, recyclability & end-of-life (EoL) circularity | `[ABSTRACT/METADATA ONLY — FULL TEXT NEEDED]` (seed list) |

**Key Structural Anatomy (Extracted from `SAND2013-2569` Table 35, 5-MW/61.5 m Reference):**
A representative 61.5 m composite blade bill of materials comprises:
- **Load-bearing spar caps (upper suction & lower pressure):** unidirectional E-glass (`E-LT-5500`: 2,439 kg, 13.8%) and/or unidirectional carbon prepreg (`Newport NB307`: 3,085 kg incl. resin, 17.4%), carrying the bulk of flapwise bending moment.
- **Shear webs (leading-edge & trailing-edge vertical webs) & aerodynamic skins:** biaxial/triaxial E-glass (`Saertex DB`: 2,811 kg, 15.9%) carrying shear flow, torsion, and edgewise bending.
- **Sandwich core panels:** structural foam (`FOAM`: 3,855 kg, 21.8%), stabilizing thin skins against local buckling.
- **Parasitic & matrix masses:** infusion resin (5,481 kg, 31.0%), gelcoat (29 kg, 0.2%), plus structural adhesive paste, steel root bushings/flange, leading-edge erosion protection coating, and lightning protection system (LPS) receptors/cables.
- **Baseline Rotor Inertia Context (`NREL/TP-500-38060` Table 2-2 & `ElastoDyn.dat`):** Single-blade first moment $M_1 = 363{,}231\text{ kg}\cdot\text{m}$ (CM = 20.475 m from root), second moment $I_{\text{root}} = 11{,}776{,}047\text{ kg}\cdot\text{m}^2$, hub inertia $115{,}926\text{ kg}\cdot\text{m}^2$, generator inertia (HSS) $534.116\text{ kg}\cdot\text{m}^2$ with gearbox ratio $N_g = 97$.

---

## 2. How Industry Actually Builds Blades (and Why 3D Porous SIMP Fails)

### 2.1 Commercial Manufacturing Pipeline
1. **Open-Mold Layup (Suction & Pressure Shells + Separate Shear Webs):** Dry fiber fabrics (UD, biaxial $\pm 45^\circ$, triaxial) and pre-cut/slotted structural foam core sheets are laid into heated female molds coated with gelcoat.
2. **Vacuum-Assisted Resin Infusion / Transfer Molding (VARI / VARTM):** A vacuum bag seals the dry stack; low-viscosity epoxy (or recyclable liquid thermoplastic such as Arkema Elium® 188 / 191 XO/SA evaluated in Farazmandnia & Ilinca, 2025, `Materials 18(16), 3762`, and Carallo et al., 2025, `Sustainability 17(5), 2026`) is drawn through flow media. Verified cradle-to-gate VARTM process intensity is **28.8–31.7 MJ/kg** and **1.89–2.09 kg CO₂e/kg** (`Materials 2025`, Table 6), far lower than autoclave prepreg (123 MJ/kg).
3. **Adhesive Bonding & Finishing:** Shear webs are bonded to upper/lower spar caps with thick structural paste; mold halves close and bond along the leading edge (LE) and finite-thickness trailing edge (TE), followed by steel root-stud/bushing integration, painting, erosion coating, and LPS installation.
4. **Core Foam Density Ranges:** Commercial closed-cell PVC foams (e.g., DIAB Divinycell series documented in Yao et al., 2022, `Polymers 14(17), 3522`, and `SAND2013-2569` Table 5) span roughly **60–250 kg/m³** (AeroGrade-DO bounds `rho_c,i in [60, 200] kg/m³` as discrete/stepped zones: denser near root for buckling resistance, lighter near tip for $r^2$ inertia relief). *(Note: `Polymers 2022` Table 1 prints an apparent typo listing H250 compressive modulus as 4,000 MPa and Poisson's ratio unit as MPa; AeroGrade-DO flags that value and treats it strictly as unverified until manufacturer datasheet confirmation.)*
5. **Ply-Drop Taper & Hybrid Transitions:** Real laminates change thickness via discrete commercial ply thicknesses (e.g., `0.47 mm` UD, `0.94 mm` triax, `1.0 mm` biax in `SAND2013-2569`) with gradual stepped ply-drop ramps to suppress interlaminar shear stress (ILSS) delamination and VARI resin dry-spots / fiber bridging. Hybrid glass–carbon spar caps introduce stiffness jumps ($E_{i+1}/E_i$) and thermal/hygroscopic mismatch strains across spanwise transitions.

### 2.2 Why Porous 3D SIMP Topology Optimization Fails Manufacturability
Standard 3D Solid Isotropic Material with Penalization (SIMP) assigns continuous intermediate densities $\rho_e \in (0, 1]$ per voxel, producing internal organic trusses, closed cavities, overhangs, and anisotropic grayscale porosity that:
- Cannot be laid up with flat continuous fiber plies inside a two-piece female mold.
- Violates VARI resin flow paths (trapping dry voids / air pockets).
- Creates unbondable micro-interfaces and breaks standard DNV/IEC laminate inspection rules.

**AeroGrade-DO Contrast:** Instead of unmanufacturable 3D porous voxels, AeroGrade-DO parameterizes **5 spanwise manufacturable zones** $(i = 1 \dots 5)$ using: (i) spar-cap thickness $t_i$ with ply-drop slope bounds, (ii) hybrid carbon/E-glass fiber volume fraction $\phi_i \in [0, 1]$ (continuous design relaxation snapped/checked against discrete ply counts), and (iii) commercial sandwich core foam density $\rho_{c,i} \in [60, 200]\text{ kg/m}^3$. This mirrors industry-viable multi-material/thickness workflows (e.g., DMTO in Hermansen, 2023; Double-Double multi-parametric skins in Werthen et al., 2026 / `wes-2025-285`).

---

## 3. Plain-English & Mathematical Map of Five Core Toolchains

### 3.1 BEM & Aeroelastic Solvers
- **Plain English:** Slices the rotating blade into radial strips and balances wind momentum slowdown against airfoil lift/drag to compute spanwise thrust and torque. Two-way coupling updates the inflow angle using the blade's bent/twisted shape.
- **Core Math:** Axial/tangential induction factors $(a, a')$ couple momentum equations to blade-element force coefficients $(C_l(\alpha), C_d(\alpha))$ via Prandtl tip/hub loss $F_{\text{loss}}$ and Glauert high-induction correction. Structural deflection feeds back via fixed-point iteration:
  $$\|F^{(k+1)} - F^{(k)}\| / \|F^{(k)}\| < 10^{-3}$$
- **Fidelity Honesty (Behrens de Luna et al., 2025, `WES 10, 3045`):** Comparing BEM + torsion-constrained Euler–Bernoulli beams against LLFVW + full Timoshenko beams shows higher fidelity reduces excessive conservatism and expands the feasible design space while affecting controller tuning and loads. AeroGrade-DO uses a fast deflected-blade BEM inner loop benchmarked against OpenFAST `r-test` 5-MW data, explicitly reporting torsion/beam-coupling limits.

### 3.2 Composite FEM & Cross-Sectional Homogenization
- **Plain English:** Breaks the blade geometry into shell/solid elements carrying directional composite layers (fibers oriented along span), solving static bending, natural vibration modes, and thin-shell buckling—while cross-sectional tools compute the full $6 \times 6$ beam stiffness and mass matrices.
- **Core Math:** Classical Laminate Theory (CLT) yields $[A, B, D]$; quadratic failure evaluation applies Tsai-Wu:
  $$FI_{TW} = \sum_i F_i \sigma_i + \sum_{i,j} F_{ij} \sigma_i \sigma_j \le 1$$
  Static equilibrium solves $K(t, \phi) u = F$; modal analysis solves $(K - \omega_n^2 M) \psi = 0$; linear buckling solves $(K + \lambda K_g) \psi = 0$.
- **Toolchain Choice:** Open-source `Gmsh` + `CalculiX` (`ccx`) via CLI/subprocess (strict GPL isolation per `THIRD_PARTY_NOTICES.md`), paired with `SONATA` (`ANBA4`/`VABS`) where available or documented CLT box-beam fallback for full $6\times6$ coupling (`K_45`, `K_46`, `GA`).

### 3.3 Surrogate ML vs. Physics-Factored Dual-Operator Learning
- **Plain English:** Conventional black-box surrogates (RF, XGBoost, MLP) memorize input-output pairs $(t, \phi, \rho_c, F) \mapsto (u, FI_{TW})$ and break under unseen load shapes (`L4`). AeroGrade-DO predicts **the physics matrices themselves**, guaranteeing symmetry, positive-definiteness, and zero-load equilibrium ($F=0 \Rightarrow u=0$).
- **Core Math:** Using POD/modal basis $\Phi$ extracted from baseline FEM snapshots:
  $$K_r(t, \phi) = L_K L_K^T \succ 0, \qquad M_r(t, \phi, \rho_c) = L_M L_M^T \succ 0$$
  $$u_r = K_r^{-1} \Phi^T F, \qquad \varepsilon = B_{\text{eff}}(t, \phi) u_r, \qquad (K_r - \omega_n^2 M_r)\psi = 0$$
  Separating $K_r$ (independent of core density $\rho_c$ and load $F$) from $M_r$ isolates structural stiffness from rotational inertia $J(M_r) = 3 \int \rho A r^2 \, dr$ (similar in spirit to physics-structured dual-head decoding in `arXiv:2510.08582`).

### 3.4 Aero-Servo-Elastic Control Co-Design (CCD)
- **Plain English:** A lighter tip lowers rotor rotational inertia $J$, helping pitch/torque controllers react faster during gusts—or causing overspeed if poorly tuned. Co-design simulates the blade and controller together.
- **Core Math:** Single-DOF drivetrain ODE coupled to closed-loop gain-scheduled PI pitch + Region-2 torque control (ROSCO v2.10.x or calibrated NREL 5-MW baseline controller; cf. Abbas et al., 2023):
  $$J(M_r)\,\frac{d\Omega}{dt} = \tau_{\text{aero}}\!\left(V_{\text{wind}}(t), \Omega(t), \beta(t)\right) - \tau_{\text{gen}}(t)$$
  tracking RMS speed error $\sigma_{\Omega,\text{gust}}$, torque ripple, pitch travel duty, and 1-Hz short-term ASTM E1049 rainflow DEL.

### 3.5 Split-Conformal Uncertainty Quantification (UQ)
- **Plain English:** Instead of trusting a single deterministic ML prediction, conformal prediction measures the surrogate's error on a held-out calibration set and adds a distribution-free safety cushion so constraints hold with high probability $(1 - \alpha)$.
- **Core Math:** Given calibration nonconformity scores $s_j = |y_j - \hat{y}_j|$ (or normalized residuals), split-conformal quantile (`Angelopoulos & Bates, 2021/2023`; `arXiv:2510.08582`):
  $$q_{1-\alpha} = \text{Quantile}\!\left(\frac{\lceil (n_{\text{cal}}+1)(1-\alpha) \rceil}{n_{\text{cal}}}; \{s_j\}_{j=1}^{n_{\text{cal}}}\right)$$
  **Exchangeability Caveat:** Finite-sample guarantees require exchangeability between calibration and test samples. Under extreme unseen wind loads (`L4`), covariate shift invalidates naive coverage guarantees; AeroGrade-DO explicitly measures Wasserstein distance and density-ratio effective sample size ($\text{ESS}$) before interpreting weighted conformal bounds.

---

## 4. Concrete Engineering Facts & Failure Lessons Extracted

1. **Mass vs. Cost & Carbon Trade-Off (`Materials 2025, 18(16), 3762`, Table 5):** Carbon fiber carries **~29.5× the embodied energy** (959 vs. 32.5 MJ/kg) and **~26.8× the cradle-to-gate CO₂e** (68.1 vs. 2.54 kg/kg) of E-glass (and ~20–30× typical material cost), proving pure carbon minimization without cost/LCA objectives yields unrealistic blades.
2. **Core Density & Parasitic Mass Realism (`SAND2013-2569`, Table 35):** Foam (~21.8%), resin (~31.0%), and non-structural items (gelcoat, adhesive, root hardware, LPS, erosion coating) account for over half of blade mass; optimizing spar caps alone without parasitic mass accounting severely distorts mass-reduction claims.
3. **Carbon Prepreg Density Verification (`SAND2013-2569`, Table 5):** `Newport NB307` carbon prepreg is listed at **1,220 kg/m³** (inverse-CLT calibrated), whereas typical cured carbon/epoxy laminates are ~1,550–1,600 kg/m³ (`Materials 2025` lists PAN fiber alone at 1,750 kg/m³). AeroGrade-DO explicitly logs `fiber` vs. `cured lamina` density basis so rule-of-mixtures/Halpin-Tsai mixing never confuses fiber vs. composite density.
4. **Fatigue Exponents & Safety Factors (`SAND2013-2569`, Tables 24–25):** GL-derived S–N slope parameters use $b = 10$ (E-glass) and $b = 14$ (carbon/epoxy), with fatigue $\gamma_m = 1.7$ (adequate SN data) / $1.2$ (great SN data), $\gamma_n = 1.15$ (Class 2). These are historical computational reference values tagged `provisional` until checked against current DNV-ST-0376 (Apr 2024) / IEC 61400-5:2020/AMD1:2025 clauses.
5. **Standards Comparison Tolerances (IEC 61400-5 / IEC 61400-23 Context):** Experimental validation benchmarks cited in the directive target $\pm 7\%$ tip deflection, $\pm 5\%$ first two natural frequencies, and $\pm 10\%$ axial strains—used transparently as indicative computational-reference tolerances (not physical test certification).
6. **Dataset Discovery Reality (`data/dataset_discovery_audit.json`):** Bounded live Kaggle/HF searches returned **zero** open datasets providing NREL 5-MW 3D composite blade FEM models, 360° DU/NACA64 polars, or 10–20 Hz IEC turbulent wind inflows (`none suitable — pure physics solvers used`). Primary labels must come strictly from real physics solvers.

---

## 5. References (Verified Seed & Logged Open-Access Fetches)

All URLs/DOIs correspond exclusively to the project seed list or `data/manifest.json`:
- Jonkman et al. (2009), `NREL/TP-500-38060`: https://docs.nlr.gov/docs/fy09osti/38060.pdf
- OpenFAST `r-test` 5-MW Baseline: https://github.com/OpenFAST/r-test
- Resor (2013), `SAND2013-2569`: https://www.osti.gov/servlets/purl/1095962
- Mandell et al. (2002), `SAND2002-0771`: https://www.osti.gov/servlets/purl/793410
- Mandell et al. (1997), `SAND97-3002`: https://www.osti.gov/servlets/purl/578635
- Yao et al. (2022), *Polymers* 14(17), 3522: https://www.mdpi.com/2073-4360/14/17/3522/pdf
- Farazmandnia & Ilinca (2025), *Materials* 18(16), 3762: https://www.mdpi.com/1996-1944/18/16/3762/pdf
- Carallo et al. (2025), *Sustainability* 17(5), 2026: https://www.mdpi.com/2071-1050/17/5/2026/pdf
- Veers et al. (2019), *Science*: https://escholarship.org/content/qt0rs902zv/qt0rs902zv.pdf
- WES Grand Challenges (2022): https://wes.copernicus.org/articles/7/2491/2022/
- MDPI Energies Blade Review (2025): https://www.mdpi.com/1996-1073/18/13/3319
- Hermansen (2023), AAU PhD Thesis: https://vbn.aau.dk/files/682323073/PHD_SMH.pdf
- Gaertner et al. (2020), IEA 15-MW (`TP-5000-75698`): https://orbit.dtu.dk/files/238027930/75698.pdf
- Werthen et al. (2025/2026), `wes-2025-285`: https://wes.copernicus.org/preprints/wes-2025-285/wes-2025-285.pdf
- Abbas et al. (2023), NREL Co-Design: https://docs.nlr.gov/docs/fy23osti/83156.pdf
- Behrens de Luna et al. (2025), *WES* 10, 3045: https://wes.copernicus.org/articles/10/3045/2025/
- Angelopoulos & Bates (2021/2023), doi:10.48550/arXiv.2107.07511
- Lipaei, Ghaemi & Sabzikari (2026), `arXiv:2510.08582`: https://arxiv.org/html/2510.08582v6
