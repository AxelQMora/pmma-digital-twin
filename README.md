# PMMA Cell-Cast Reactor Digital Twin

**Current release:** `v0.2.0` (Relational SQL Data Layer) — **Author:** Axel Daniel Quintana Mora

## Summary

This open-source project translates academic scientific machine learning research developed at the Faculty of Chemistry, National Autonomous University of Mexico (UNAM), into a reproducible engineering codebase for educational, portfolio, and research purposes.

In industrial chemical processes—especially polymerizations governed by stiff kinetics, diffusion-controlled gel/glass effects, and coupled heat transfer—first-principles solvers are often too computationally expensive for real-time plant monitoring or interactive exploration. Here, we build and benchmark a physics-guided hybrid **Digital Twin** for the batch cell-cast polymerization of methyl methacrylate (MMA) into poly(methyl methacrylate) (PMMA) initiated with *tert*-butyl peroxypivalate (TBPP, `I_0`), grounded in pilot-plant experimental measurements [1] and diffusion-controlled polymerization kinetics [2].

![Schematic of the PMMA cell-cast batch reactor process](./images/fig2_cell_cast_process_schematic.jpg)

## Methodology

The modeling pipeline comprises five sequential stages:

1. **Spatial Discretization & Decoupled Thermophysical Closure:**
   A transient 1D Method-of-Lines (MOL) reactor model (`N = 20` axial nodes, 180 stiff ODEs) coupled with tempered-glass mold heat transfer and convective cooling air. Following [ADR-003](./docs/DECISIONS.md#adr-003-decoupled-thermophysical-closure-architecture-strategy-pattern), no proprietary Aspen Plus property tables are redistributed; the deterministic solver (`v0.3`) is designed with a Strategy interface supporting open-literature property correlations by default and an optional local CSV table loader (*Bring Your Own Table* with C² bicubic splines) for exact academic baseline parity.
2. **Stiff ODE Integration & Inverse Calibration:**
   Implicit integration via Radau IIA (`scipy.integrate.solve_ivp`) using a sparse CSR Jacobian pattern, calibrated via Weighted Least Squares Trust-Region Reflective (WLS TRF) optimization against 134 pilot-plant thermocouple records (`3.0 mm` and `6.0 mm` sheets at `z = 0` and `z = L`).
3. **Synthetic Dataset Design (No Data Leakage):**
   360 deterministic runs (`150 LHS + 27 full 3×3×3 factorial + 3 plant control` operating points × 2 sheet thicknesses), grouped strictly by operating condition (`288 train / 36 val / 30 test / 6 control`) and audited for physical invariants (`0 ≤ X ≤ 1`, `dX/dt ≥ 0`, `PDI ≥ 1.0`).
4. **Physics-Guided Hybrid Surrogate (SGML Digital Twin):**
   14 physicochemical descriptors derived from Arrhenius scaling and heat-transfer ratios + `PCA(n_components=25)` + an ensemble of 5 L-BFGS multi-layer perceptrons (MLPs) trained on phase-aligned modal bases (`τ = t - t_peak`) with algebraic initial-condition and physical-bound anchoring.
5. **Experimental Validation & Runtime Benchmarking:**
   Quantitative comparison of thermal trajectories, peak temperature prediction, residual diagnostics, and inference speedup against the calibrated 1D MOL solver.

![Five-stage methodology flowchart from physical model to SGML Digital Twin](./images/fig1_methodology_flowchart.jpg)

## Baseline Results (Academic Reference)

- **Deterministic 1D MOL Calibration (WLS TRF):** `f_I = 0.4202`, `T_a,in = 50.72 °C` (`df = 73`, `σ_WLS = 1.44 °C`, `95% CI(T_a,in) = [50.47, 50.98] °C`), reducing global RMSE against the 134 experimental records by **59.5%** (from `9.08 °C` uncalibrated to `3.67 °C` calibrated).
- **Hybrid SGML Digital Twin:** achieves **`R²_test ≈ 0.9825`**, **`RMSE_test ≈ 1.62 °C`**, and **`MAE(T_peak)_val+test ≈ 1.65 °C`**, delivering **`> 1000×` faster inference** (millisecond-scale runtime) compared to Radau IIA integration.

![Comparison of experimental measurements, uncalibrated deterministic, calibrated deterministic, and SGML hybrid model profiles](./images/fig6_experimental_comparison_final.jpg)

![Parity plots, residual diagnostics, and runtime speedup of the SGML Digital Twin](./images/fig7_parity_residuals_runtime_diagnostics.jpg)

## Validated Operating Domain and Limitations

Predictions of the SGML Digital Twin are validated strictly within the following operating domain:

- **Initial mold temperature (`T_0`):** `[22.0, 70.0] °C`
- **Initial TBPP initiator concentration (`I_0`):** `[0.0100, 0.0500] mol/dm³`
- **Cooling air inlet temperature (`T_a,in`):** `[40.0, 70.0] °C`
- **Sheet thickness (`2H`):** discrete values `{3.0, 6.0} mm` only

**Key limitations:**
- Extrapolating outside these bounds or predicting intermediate sheet thicknesses without formal retraining and physical validation is unsupported and will be blocked at input validation in the production service.
- Proprietary thermophysical property tables exported from Aspen Plus v14 are intentionally excluded from this repository (see [ADR-003](./docs/DECISIONS.md#adr-003-decoupled-thermophysical-closure-architecture-strategy-pattern)).
- As of `v0.2.0`, the repository includes packaging, governance, automated hygiene checks, CI, and the audited relational SQLite data layer (`pmma_digital_twin.db`); the 1D MOL solver (`v0.3`), safe-serialized SGML Digital Twin (`v0.4`), and web UI (`v0.5`–`v1.0`) will be released incrementally.

## Development Setup and SQL Data Layer (`v0.2.0`)

Requires Python `>= 3.10`:

```bash
python3 -m venv .venv
source .venv/bin/activate
python -m pip install -e ".[dev]"
```

Run linting, formatting verification, and the test suite:

```bash
ruff check .
ruff format --check .
pytest
```

Build the local SQLite database from read-only synthetic sources (`banco_datos_resumen.csv` and `banco_datos_pmma.npz`) and query it via the read-only `ReactorRepository`:

```bash
python -m pmma_digital_twin.db.ingest \
  --source-dir /path/to/bancos_de_datos \
  --db-path data/processed/pmma_reactor.db
```

```python
from pmma_digital_twin.db import ReactorRepository

repo = ReactorRepository("data/processed/pmma_reactor.db")
runs = repo.get_runs(split="test", thickness_mm=3.0)
profile = repo.get_profile(int(runs.iloc[0]["run_id"]))
exp_df = repo.get_experimental_records(thickness_mm=6.0, axial_position="zL")
```

## Roadmap and Documentation

| Version | Scope | Status |
| :--- | :--- | :--- |
| `v0.1.0` | Repository foundations (`src/` layout, MIT license, ADRs, `ruff`, `pytest`, CI) | **Completed** |
| `v0.2.0` | Relational SQL layer (experimental records, metadata, 360 synthetic runs) | **Completed** |
| `v0.3` | Refactored 1D MOL deterministic simulator with decoupled thermophysical closure | Planned |
| `v0.4` | SGML Digital Twin with safe weight serialization and SHA-256 verification | Planned |
| `v0.5` | Local backend service and interactive English web interface | Planned |
| `v1.0` | Public HTTPS deployment, dependency/security audit, and portfolio release | Planned |

- Release history: [CHANGELOG.md](./CHANGELOG.md)
- Architecture & security decisions: [docs/DECISIONS.md](./docs/DECISIONS.md)
- Third-party notices & academic attributions: [NOTICE](./NOTICE)

## References and License

[1] M. Rivera-Toledo, L. E. García-Crispín, A. Flores-Tlacuahuac, and L. Vílchis-Ramírez, "Dynamic modeling and experimental validation of the MMA cell-cast process for plastic sheet production," *Industrial & Engineering Chemistry Research*, vol. 45, no. 25, pp. 8539–8553, Dec. 2006. DOI: `10.1021/ie060206u`.

[2] W. Y. Chiu, G. M. Carratt, and D. S. Soong, "A computer model for the gel effect in free-radical polymerization," *Macromolecules*, vol. 16, no. 3, pp. 348–357, 1983.

Original source code in this repository is licensed under the [MIT License](./LICENSE).
