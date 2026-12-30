# Third-Party Notices & License Isolation — AeroGrade-DO

AeroGrade-DO enforces strict process/CLI boundary isolation between permissive project code and copyleft external scientific tools. No GPL/LGPL source code is statically linked or vendored inside `src/`.

| Component | License | Integration Boundary | Notes |
| :--- | :--- | :--- | :--- |
| **AeroGrade-DO (`src/`, `configs/`, `scripts/`)** | MIT (intended) | Repository code | Core pure-Python physics, operator, UQ & optimization code |
| **build123d / OCP** | Apache-2.0 / LGPL (OCP/OCCT) | Python dependency | Parametric CAD generation (`CAD-01..CAD-06`) |
| **OpenFAST** | Apache-2.0 | Subprocess / CLI | Benchmark aeroelastic cross-checks |
| **ROSCO** | Apache-2.0 | Subprocess / shared controller lib | Closed-loop pitch/torque control |
| **CalculiX (`ccx`)** | GPL-2.0 | **CLI / subprocess only** | Invoked externally via `.inp` / `.frd` / `.dat` files; zero source vendored |
| **Gmsh** | GPL-2.0+ | **CLI / subprocess / Python API** | Invoked as external meshing tool; zero source vendored |
| **SONATA (`NLRWindSystems/SONATA`)** | LGPL-3.0 | **Subprocess / isolated conda env** | Full `6x6` cross-sectional homogenization (optional with CLT fallback) |
| **NREL 5-MW (`r-test`, `TP-500-38060`)** | Public domain / U.S. Gov. | Reference data in `data/` | Checksummed in `data/SHA256SUMS.txt` |
| **Open-Access Papers in `data/references/`** | CC BY / Public Gov. Reports | Local reference PDFs | Retained for provenance only; see `data/manifest.json` |
