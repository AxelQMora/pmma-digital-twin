# Architecture Decision Records (ADRs)

This document tracks key architectural, legal, security, and engineering governance decisions for the PMMA Cell-Cast Reactor Digital Twin public repository.

## Summary Index

| ID | Title | Status | Target Version |
| :--- | :--- | :--- | :--- |
| [ADR-001](#adr-001-public-repository-language-licensing-and-attribution) | Public Repository Language, Licensing, and Attribution | Accepted | `v0.1.0` |
| [ADR-002](#adr-002-engineering-governance-and-change-traceability) | Engineering Governance and Change Traceability | Accepted | `v0.1.0` |
| [ADR-003](#adr-003-decoupled-thermophysical-closure-architecture-strategy-pattern) | Decoupled Thermophysical Closure Architecture (Strategy Pattern) | Accepted | `v0.1.0` / `v0.3` |
| [ADR-004](#adr-004-ml-artifact-security-and-safe-serialization-policy) | ML Artifact Security and Safe Serialization Policy | Accepted Policy | `v0.1.0` / `v0.4` |
| [ADR-005](#adr-005-relational-sql-engine-and-data-layer-strategy) | Relational SQL Engine and Data Layer Strategy | Accepted | `v0.2.0` |

---

## Accepted Decisions

### ADR-001: Public Repository Language, Licensing, and Attribution

- **Status:** Accepted (implemented in `v0.1.0`)
- **Context:** The project adapts academic modeling and surrogate ML research into a clean, reproducible open-source engineering repository on GitHub.
- **Decision:**
  - All public repository artifacts—source code, identifiers, docstrings, tests, documentation, figures, UI, and Git commit messages—shall be written in English.
  - Original source code is licensed under the **MIT License** (`LICENSE`).
  - Third-party scientific datasets, kinetic formulations, and academic figure origins are explicitly attributed in `NOTICE` and `README.md` (including Rivera-Toledo et al., 2006 and Chiu et al., 1983).
- **Consequences:** Maximizes clarity and reproducibility for the international scientific and engineering community while preserving clear academic credit.

### ADR-002: Engineering Governance and Change Traceability

- **Status:** Accepted (implemented in `v0.1.0`)
- **Context:** Building a multi-stage scientific software project (`v0.1` through `v1.0`) requires clear auditability of scope, architecture shifts, and version milestones without exposing local working notes in the public Git history.
- **Decision:**
  - Development proceeds incrementally in bounded feature versions (`v0.1` Foundations, `v0.2` SQL Data Layer, `v0.3` 1D MOL Deterministic Solver, `v0.4` SGML Digital Twin, `v0.5` Local API & Web UI, `v1.0` Public HTTPS Deployment & Security Audit) on dedicated feature branches with atomic commits.
  - Local working governance notes (`instrucciones.md`) and learning notes (`notas_aprendizaje.md`) remain ignored via `.gitignore`.
  - Every milestone, scope update, or architectural change must be accompanied by synchronized updates to `CHANGELOG.md` and `docs/DECISIONS.md`.
  - Automated code quality and repository hygiene are enforced via a `src/` Python package layout (`pyproject.toml`), Ruff linting/formatting (including Bandit security rules), `pytest` repository-hygiene tests, and a least-privilege GitHub Actions CI workflow (`permissions: contents: read`).
- **Consequences:** Ensures the public repository maintains a clean, English-only, auditable decision trail aligned with industrial engineering practices.

### ADR-003: Decoupled Thermophysical Closure Architecture (Strategy Pattern)

- **Status:** Accepted (policy active in `v0.1.0`; simulator backends implemented in `v0.3`)
- **Context:** The reference academic 1D Method-of-Lines (MOL) deterministic simulator relies on C² bicubic splines evaluated over a `69 × 69` thermophysical property grid (`TEMP`, `MASSFRAC`, `RHO`, `CP`, `KMX`, `HMIX`) exported from Aspen Plus v14 (`base_termo_pmma_limpia.csv`). Redistributing proprietary property tables exported under an academic license is incompatible with open MIT redistribution. Meanwhile, inference with the SGML hybrid Digital Twin does **not** depend on this thermophysical table.
- **Decision:**
  - Never commit or redistribute `base_termo_pmma_limpia.csv` or any raw Aspen Plus property tables in the public repository (blocked via `.gitignore`).
  - Design the deterministic simulator around an explicit `ThermophysicalClosure` interface (Strategy pattern / dependency injection) supporting two backends:
    1. **Default public backend (open-literature correlations):** self-contained MMA/PMMA property correlations from open literature so anyone cloning the repository can run both the Digital Twin and the 1D MOL deterministic simulator out of the box without Aspen Plus.
    2. **Optional local tabular backend (*Bring Your Own Table*):** loads a user-supplied local CSV matching `(TEMP, MASSFRAC, RHO, CP, KMX, HMIX)` via an environment variable or CLI/config path, constructing C² bicubic splines to reproduce the exact reference deterministic baseline (`RMSE ≈ 3.67 °C` against the 134 experimental records).
- **Consequences:** Eliminates intellectual property risk, keeps the public repository 100% reproducible without proprietary software, enables exact local parity verification against the academic baseline, and enforces clean modular decoupling. Quantitative numerical parity between the open-literature backend and the reference spline closure will be benchmarked and documented in `v0.3`.

### ADR-004: ML Artifact Security and Safe Serialization Policy

- **Status:** Accepted Policy (blocks active in `v0.1.0`; safe weight export implemented in `v0.4`)
- **Context:** Legacy academic ML artifacts (`.pkl`, `.joblib`) rely on Python `pickle` deserialization, which permits arbitrary code execution if loaded from untrusted or tampered files in a public web service.
- **Decision:**
  - Block `*.pkl`, `*.pickle`, and `*.joblib` files from entering Git via `.gitignore`.
  - In `v0.4`, export the SGML surrogate model (`StandardScaler`, `PCA`, and 5 MLP ensemble weights) to a safe, non-executable weight serialization format (e.g., ONNX, `safetensors`, or explicit `.npz`/JSON arrays with deterministic reconstruction) accompanied by SHA-256 integrity verification on load.
- **Consequences:** Prevents deserialization vulnerabilities in the future public API and web application while maintaining exact numerical reproducibility (`R²_test ≈ 0.9825`, `RMSE_test ≈ 1.62 °C`).

### ADR-005: Relational SQL Engine and Data Layer Strategy

- **Status:** Accepted (implemented in `v0.2.0`)
- **Context:** The project needs a reproducible relational data layer storing 134 pilot-plant experimental records (Rivera-Toledo et al., 2006), 360 deterministic 1D MOL simulation runs with their grouped `train`/`val`/`test`/`control` splits and 241-point time-series profiles (`T_z0`, `T_zL`, `X_z0`, `X_zL`, `Mw_zL`, `PDI_zL`), and thermophysical backend metadata (`ADR-003`). The dataset is scientific, bounded (~6–8 MB), and read-heavy in downstream API/UI usage.
- **Decision:**
  - Use **SQLite** via Python's standard `sqlite3` library to maximize zero-configuration reproducibility across local environments and CI without requiring external database servers.
  - Enforce relational and physical integrity inside the engine by always enabling `PRAGMA foreign_keys = ON` per connection, defining `STRICT` tables in normalized long format, and encoding physical invariants (`0 <= conversion <= 1`, `PDI >= 1.0`, valid sheet thicknesses `{3.0, 6.0} mm`, valid split labels, and finite upper bounds `< 1e308` against IEEE 754 `±Inf`) as `CHECK` constraints.
  - Require 100% parameterized SQL queries (`?` placeholders) behind a dedicated read-only repository (`ReactorRepository`, opening SQLite in strict `mode=ro` URI mode) with allowlist and strict type validation to prevent SQL injection and unintended file creation.
  - Ingest synthetic profiles from `banco_datos_resumen.csv` and pure real numeric `.npy` arrays inside `banco_datos_pmma.npz` without `pickle` deserialization (`allow_pickle=False`), enforcing zero split leakage across `condition_id`s and reconciling legacy MDa `Mw_final_kDa` summary values into consistent kDa units from `Mw_zL[:, -1]`.
  - Exclude generated `.db` binaries from Git via `.gitignore` (`data/processed/`, `*.db`) and build the database reproducibly via an atomic transactional ingestion pipeline.
- **Consequences:** Zero server friction for contributors and GitHub Actions CI, strong engine-level integrity enforcement, verified physical/unit consistency across summary and profile tables, and clean separation between SQL access and physical/ML code. Trade-off: limited concurrent multi-writer scalability (acceptable for a static scientific dataset) and explicit discipline required to enable foreign keys on every connection.

---

## Planned Decisions (Pending Target Versions)

| ID | Topic | Target Version | Options to Evaluate |
| :--- | :--- | :--- | :--- |
| `ADR-006` | Concrete Safe ML Weight Format | `v0.4` | ONNX vs. `safetensors` vs. explicit `.npz`/JSON weights with SHA-256 verification. |
| `ADR-007` | Web API & Interactive UI Stack | `v0.5` | Backend API + interactive frontend framework balancing UX clarity, server-side input validation, and maintainability. |
| `ADR-008` | Public HTTPS Deployment Platform | `v1.0` | Hosting platform with HTTPS, predictable costs, and strong support for the `v0.5` stack. |
