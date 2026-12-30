# AeroGrade-DO — Curated Research Papers Collection

All PDFs in this folder are verified real open-access documents (`%PDF` magic header, `PdfReader` page-count check, SHA-256 recorded in [`manifest.json`](manifest.json)). Original copies in `data/` and `Wind Turbine Blade Project - Novelty Study Guide.pdf` were left untouched (copied, never moved).

```text
research_papers/
├── 01_referenced_in_project/     # 9 PDFs (6 local data/ refs + 3 newly fetched project-cited refs)
├── 02_wind_turbine_2025_latest/  # 4 new broader wind-turbine papers (2025)
├── 03_survey_reviews_2025_latest/# 2 latest comprehensive review/survey papers (2025–2026)
├── manifest.json                 # Full machine-readable audit (URLs, sizes, pages, SHA-256)
└── README.md                     # This index & research-gap synthesis
```

---

## 1. Referenced in AeroGrade-DO (`01_referenced_in_project/` — 9 PDFs)

| File | Authors & Year | Venue / Report | Pages | Size | SHA-256 (prefix) | Source | Role in AeroGrade-DO |
| :--- | :--- | :--- | :---: | :---: | :--- | :--- | :--- |
| `NREL_TP-500-38060_Jonkman_2009.pdf` | Jonkman, Butterfield, Musial & Scott (2009) | NREL/TP-500-38060 | 75 | 0.95 MB | `b4ce1e088368...` | [docs.nlr.gov](https://docs.nlr.gov/docs/fy09osti/38060.pdf) | Primary NREL 5-MW (61.5 m blade, 126 m rotor, 17,740 kg) baseline geometry, mass & inertia ground truth. |
| `SAND2013-2569_Resor_2013.pdf` | Brian R. Resor (2013) | Sandia Report SAND2013-2569 | 53 | 1.99 MB | `153079bdcf63...` | [osti.gov/1095962](https://www.osti.gov/servlets/purl/1095962) | Reference 5-MW / 61.5 m composite layup, laminate constants, modal frequencies & BOM tables. |
| `SAND2002-0771_Mandell_2002.pdf` | Mandell, Samborsky & Cairns (2002) | Sandia Report SAND2002-0771 | 279 | 20.36 MB | `d34e8c2d06a2...` | [osti.gov/793410](https://www.osti.gov/servlets/purl/793410) | DOE/MSU experimental fatigue database for wind-turbine composite laminates & substructures. |
| `Materials_2025_18_16_3762_Farazmandnia_Ilinca_LCA.pdf` | Farazmandnia & Ilinca (2025) | *Materials*, 18(16), 3762 | 21 | 2.27 MB | `2a747e3193ad...` | [mdpi.com](https://www.mdpi.com/1996-1944/18/16/3762/pdf) | Embodied energy & CO₂e LCA factors for carbon vs. E-glass fibers, epoxy vs. recyclable Elium®, and VARTM. |
| `Polymers_2022_14_17_3522_Yao_PVC_Foam.pdf` | Yao, Pang, Liu & Qu (2022) | *Polymers*, 14(17), 3522 | 11 | 9.66 MB | `10c872ddbe55...` | [mdpi.com](https://www.mdpi.com/2073-4360/14/17/3522/pdf) | Static & dynamic compression properties of closed-cell PVC core foams (H160/H180/H250). |
| `Sustainability_2025_17_05_2026_Carallo_LCA.pdf` | Carallo, Casa, Kelly & Alsaadi (2025) | *Sustainability*, 17(5), 2026 | 18 | 4.64 MB | `05d22be7cb14...` | [mdpi.com](https://www.mdpi.com/2071-1050/17/5/2026/pdf) | Mechanical tests & comparative LCA of recyclable GF/Elium® 191 XO/SA vs. GF/Epoxy blade composites. |
| `arXiv_2510.08582_Lipaei_2026_DualHead_Conformal_Wing.pdf` | Lipaei, Ghaemi & Sabzikari (2026) | `arXiv:2510.08582` | 57 | 1.96 MB | `2de305d18f09...` | [arxiv.org/pdf/2510.08582](https://arxiv.org/pdf/2510.08582) | Closest methodological analog: physics-structured dual-head surrogate + split-conformal robust multipoint wing optimization. |
| `WES_2025_10_3045_Behrens_de_Luna_Aeroelastic_CCD.pdf` | Behrens de Luna, Papi, Marten & Paschereit (2025) | *Wind Energ. Sci.*, 10, 3045–3068 | 24 | 7.24 MB | `f9128ebb80c2...` | [wes.copernicus.org](https://wes.copernicus.org/articles/10/3045/2025/wes-10-3045-2025.pdf) | Quantifies how aeroelastic model fidelity shifts control co-design (CCD) optima for floating offshore wind turbines. |
| `WES_2025_285_Werthen_DoubleDouble_Blades.pdf` | Werthen, Ribeiro, Dähne, Zerbst, Tönjes & Hühne (2025) | *WES Discuss.*, `wes-2025-285` | 37 | 3.07 MB | `872040e103f2...` | [wes.copernicus.org](https://wes.copernicus.org/preprints/wes-2025-285/wes-2025-285.pdf) | Multi-parametric composite blade optimization using Double-Double laminates (manufacturable shell alternative to porous 3D SIMP). |

*(Note: `SAND97-3002.pdf` remains archived in `data/references/`; it is an image-only scan and was omitted here in favor of the searchable text PDF `SAND2002-0771`.)*

---

## 2. Broader Wind-Turbine Papers — 2025+ (`02_wind_turbine_2025_latest/` — 4 PDFs)

| File | Authors & Year | Venue / Preprint | Pages | Size | SHA-256 (prefix) | Source | Topic & Takeaway |
| :--- | :--- | :--- | :---: | :---: | :--- | :--- | :--- |
| `arXiv_2509.11707_Zhang_2025_FOWT_Thrust_Control.pdf` | Zhang, Stansby, Apsley & Mullings (2025) | `arXiv:2509.11707` (*Renewable Energy*, Vol. 259) | 38 | 5.79 MB | `7d2f1fcfcfeb...` | [arxiv.org/pdf/2509.11707](https://arxiv.org/pdf/2509.11707) | Coupled aero-hydro-mooring-servo FOWT model + platform-feedback rotor thrust control using rotor-disk-averaged wind speed to mitigate negative damping and reduce pitch/thrust fluctuations. |
| `arXiv_2504.17709_Jonas_Meyer_2025_Fault_Detection_CycleGAN.pdf` | Jonas & Meyer (2025) | `arXiv:2504.17709` (*Energy and AI*, Vol. 22) | 24 | 6.40 MB | `2eb5551ed537...` | [arxiv.org/pdf/2504.17709](https://arxiv.org/pdf/2504.17709) | CycleGAN-based generative transfer learning maps SCADA data domains so normal behavior models (NBMs) trained on mature turbines detect faults on newly installed, data-scarce turbines. |
| `arXiv_2503.08860_Deparday_2025_Aerosense_Blade_MEMS.pdf` | Deparday, Marikovskiy, Abdallah & Barber (2025) | `arXiv:2503.08860` | 36 | 8.35 MB | `b9ac31114d81...` | [arxiv.org/pdf/2503.08860](https://arxiv.org/pdf/2503.08860) | *Aerosense* wireless, self-sufficient MEMS sensor system measuring time-resolved blade pressure distributions, local inflow, and dynamic blade response in field operation. |
| `arXiv_2507.21611_Shahirpour_2025_Blade_Feature_Detection_YOLO.pdf` | Shahirpour, Gebler, Sanders & Reuscher (2025) | `arXiv:2507.21611` | 8 | 3.60 MB | `a266f64ba910...` | [arxiv.org/pdf/2507.21611](https://arxiv.org/pdf/2507.21611) | Synthetic training data pipeline + modified-loss YOLOv11 detector enabling autonomous drone inspection and collision-free blade feature tracking across diverse weather/lighting. |

---

## 3. Latest Survey & Review Papers — 2025–2026 (`03_survey_reviews_2025_latest/` — 2 PDFs)

| File | Authors & Year | Venue / Preprint | Pages | Size | SHA-256 (prefix) | Source | Scope |
| :--- | :--- | :--- | :---: | :---: | :--- | :--- | :--- |
| `WES_2026_11_2103_Kestel_Drivetrain_CM_Review.pdf` | Kestel, Chesterman, Zappalá, Watson et al. (2026) | *Wind Energ. Sci.*, 11, 2103–2155 (`10.5194/wes-11-2103-2026`) | 53 | 5.90 MB | `4b8cdacfed0d...` | [wes.copernicus.org](https://wes.copernicus.org/articles/11/2103/2026/wes-11-2103-2026.pdf) | Comprehensive state-of-the-art review of wind turbine drivetrain sensing, diagnostics, prognostics, digital twins & O&M outlook. |
| `arXiv_2502.02594_Ribeiro_2025_OWT_Tower_Design_AI_Review.pdf` | Ribeiro, Ribeiro, Pimenta, Tavares, Zhang & Ahmed (2025) | `arXiv:2502.02594` (MIT / Univ. of Porto) | 45 | 1.94 MB | `dcf4965765c1...` | [arxiv.org/pdf/2502.02594](https://arxiv.org/pdf/2502.02594) | Comprehensive review of offshore wind turbine tower design & optimization (32 studies analyzed) plus 7 AI-driven future directions. |

---

## 4. Research Gaps Extracted from the 2 Latest Surveys (Novelty Map)

### A. From Kestel et al. (2026), *Wind Energy Science* 11, 2103–2155 (Section 7, pp. 38–39)
1. **Black-box "explainability gap" & lack of transparent UQ:** Industrial adoption of prognostics and RUL estimation is stalled by poor precision, missing uncertainty quantification, and opaque black-box AI models used for high-stakes operational decisions.
2. **Need for hybrid physics-informed + data-driven models:** Pure data-driven models fail under rare/extreme operating regimes and sparse fault data; the review identifies hybrid physics-based + ML digital twins as essential to balance interpretability, generalization, and simulated rare-event coverage.
3. **Real-time computational efficiency & multi-scale data:** Future turbine monitoring requires computationally efficient, scalable models balancing slow-cycle global behavior (e.g., main bearings/rotor) with fast transient events (gusts/gearbox spikes) for edge/real-time deployment.
4. **Cross-turbine generalization & data scarcity/imbalance:** Single-turbine models overfit site/unit distributions; transfer learning, fleet-wide normal-behavior models, standardized/anonymized sharing platforms (e.g., NREL Gearbox Reliability Database, EPRI WinNER), and better-labeled datasets are flagged as open priorities.
5. **Progression toward autonomous digital twins:** Moving from descriptive monitoring to predictive/prescriptive digital twins requires physics-grounded simulations of unseen extreme conditions.

### B. From Ribeiro et al. (2025), `arXiv:2502.02594` (Sections 5 & 6, pp. 24–29)
1. **Public engineering dataset limitations (Sec. 5.1):** Current wind-structure AI studies rely on scarce, fragmented datasets; open standardized structural simulation datasets with rich geometry/load metadata are missing.
2. **Physics-embedded surrogate generalization (Sec. 5.2):** Standard black-box surrogates struggle to generalize across diverse load cases, material variability, and as-built deviations; the review explicitly points to **PINNs and operator-learning models** to embed physical laws directly into structural analysis.
3. **Coupled AI-driven multiphysics simulations (Sec. 5.3):** Complex aero-hydro-servo-elastic interactions remain expensive in conventional FEA loops; fast coupled surrogates are needed inside optimization.
4. **AI-enhanced digital twins (Sec. 5.4):** Integrating real-time anomaly detection and structural models into DTs is still constrained by noise handling, sparse public validation data, and predictive uncertainty.
5. **Generative design vs. manufacturability gap (Sec. 5.5–5.6):** Manufacturing defects act as stress concentrators driving buckling and fatigue, and current manufacturing processes cannot reliably produce arbitrary generative/porous geometries; lighter, sustainable, defect-tolerant, manufacturable designs are urgently needed.
6. **Wind-farm-tailored structural design (Sec. 5.7):** Optimizing individual components in isolation misses turbine-to-turbine wake, loading, and control interactions.

### C. How These Gaps Position AeroGrade-DO & Next-Step Novelty
| Survey Gap | Status in Current AeroGrade-DO | Concrete Follow-On Novelty Opportunity |
| :--- | :--- | :--- |
| Operator learning & physics-embedded surrogates (Ribeiro Sec. 5.2) | **Addressed:** Cholesky PD dual operators $(K_r, M_r)$ enforce symmetry, PD, and $F=0 \Rightarrow u=0$ with `< 1 ms` latency. | Extend from linear/modal static operators to **nonlinear geometric + aero-servo-elastic time-domain neural operators** (e.g., FNO/DeepONet for transient gust loads). |
| Transparent UQ & explainability gap (Kestel Sec. 7.2) | **Addressed:** Split-conformal prediction + covariate-shift ESS diagnostic under unseen `L4` gust loads. | Pair with **online/adaptive conformal prediction** (ACI) under streaming wind-regime shift from real *Aerosense*-style blade sensors (Deparday 2025). |
| Manufacturability & sustainable materials (Ribeiro Sec. 5.6) | **Addressed:** 5-zone VARI-compatible ply-drop grading, discrete foam cores, and Elium®/carbon LCA trade-offs. | Couple **Double-Double laminate angles** (Werthen 2025) + **defect/variability-aware buckling UQ** to quantify manufacturing tolerance knockdowns. |
| Coupled multiphysics & cross-subsystem co-design (Ribeiro Sec. 5.3; Kestel Sec. 7) | **Partially addressed:** Two-way BEM + dual-operator FSI and 60 s gust drivetrain ODE. | Co-design **blade + tower + drivetrain + FOWT thrust controller** (Zhang 2025; Behrens de Luna 2025) in a unified multi-component digital twin with **transfer learning** across turbine scales (Jonas & Meyer 2025). |
| Open reproducible datasets (Ribeiro Sec. 5.1; Kestel Sec. 7.1) | **Addressed:** Checksummed 83-run `ccx 2.24` pilot dataset + Kaggle bundle & `DATASET_CARD.md`. | Scale to a multi-fidelity open benchmark (**NREL 5-MW + IEA 15-MW**, multi-mesh + OpenFAST/LLFVW labels) for reproducible wind-blade operator learning. |
