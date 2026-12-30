# Model Card — AeroGrade-DO Physics-Factored Dual-Operator Surrogate

- **Architecture:** POD basis + Cholesky SPD operators `K_r(t, phi) = L_K L_K^T`, `M_r(t, phi, rho_c) = L_M L_M^T`, bias-free force projection `P_force`.
- **Guaranteed Invariants:** Symmetry, positive-definiteness, `u(F=0) == 0` identically (`float64`).
- **OOD Caveat:** Conformal `ESS = 8.0` on `L4`; low-ESS warning flags when exchangeability breaks.
- **Non-Certification Notice:** Academic software study only; never deploy for physical turbine certification.
