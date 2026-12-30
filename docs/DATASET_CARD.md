# Dataset Card — AeroGrade-DO NREL 5-MW Pilot FEM Dataset

- **Solver:** Real CalculiX `ccx 2.24`, conformal `Medium` `S6` shell mesh (`3,653` elements).
- **Splits:** `72` train/cal (`L1–L3`), `10` strictly held-out (`L4`), `1` parked sanity (`L5`).
- **Quality:** `0` NaN/inf, `max_eq_err = 0.30832%`, `100%` DFM-feasible.
- **Known Limitation:** Transverse/shear strengths (`YT`, `YC`, `S12`) tagged provisional until campus datasheet lock.
- **License & Access:** CC0-1.0 metadata; private Kaggle dataset `saranboddu/aerograde-do-nrel5mw-pilot`.
