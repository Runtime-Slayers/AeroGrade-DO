# AeroGrade-DO — Defense Deck Outline (First / Second / Final Viva)

1. **Problem & Industry Gap:** 3 flaws of black-box frozen-load blade sizing (`L4` collapse, missing 2-way FSI, uniform density inertia penalty).
2. **Manufacturable 5-Zone Grading:** VARI-compatible `(t_i, phi_i, rho_c,i)` vs. unbuildable 3D porous SIMP (`CAD-01..06`).
3. **Mesh & V&V 20 Rigor:** Conformal `S6` mesh (`connected_components=1`, `GCI_fine=0.3136%`).
4. **Physics-Factored Dual Operator:** `K_r, M_r` Cholesky factorization, zero-load identity, Kaggle `T4 x2` 5-seed Wilcoxon comparison.
5. **Two-Way FSI & Gust Control:** 10-iter convergence, Open- vs. Closed-Loop 60 s gust tracking.
6. **Conformal Safety & Shift Honesty:** `alpha=0.10`, Wasserstein shift & `ESS` diagnostic caveat.
7. **Pareto Co-Design, LCA & Truth Audit:** Mass (`+34.64%`), CO₂e, Elium® counterfactual, independent `ccx` check (`U_y=2.489081 m`, `TW=0.792053`).
8. **EGM Self-Critique & Limitations:** Software-only study, provisional `YT/YC/S12`, BEM vs. LLFVW/Timoshenko, 60 s DEL vs. 20-yr certification.
