# Changelog

All notable changes to this project will be documented in this file.

The format is based on [Keep a Changelog](https://keepachangelog.com/en/1.1.0/),
and this project adheres to [Semantic Versioning](https://semver.org/spec/v2.0.0.html).

## [Unreleased]

### Added
- Recorded `ADR-005` in `docs/DECISIONS.md` selecting SQLite (`sqlite3`) with `STRICT` tables, `PRAGMA foreign_keys = ON`, physical `CHECK` constraints, parameterized queries, and pickle-free numeric ingestion for `v0.2`.
- Added strict SQLite relational DDL schema (`src/pmma_digital_twin/db/schema.sql`) with 4 normalized tables (`simulation_runs`, `simulation_profiles`, `experimental_records`, `thermophysical_backends`), `ON DELETE RESTRICT` foreign keys, physical `CHECK` constraints, and indexes.
- Added centralized SQLite connection factory (`src/pmma_digital_twin/db/connection.py`) enforcing `PRAGMA foreign_keys = ON` and unit tests (`tests/test_db_schema.py`) verifying referential integrity and physical constraints.
- Added atomic, pickle-free ingestion pipeline (`src/pmma_digital_twin/db/ingest.py`) and pilot-plant experimental dataset module (`src/pmma_digital_twin/db/experimental_data.py`) normalizing Spanish source labels into English (`DEC-01`) with full ACID rollback tests (`tests/test_db_ingest.py`).
- Added read-only `ReactorRepository` (`src/pmma_digital_twin/db/repository.py`) with static parameterized SQL queries (`?`), allowlist input validation, pandas DataFrame outputs, split-leakage detection, and SQL injection test coverage (`tests/test_db_repository.py`).

### Changed
- Updated `.gitignore` to exclude generated SQLite database artifacts (`data/processed/`, `*.db*`) and local `.agent/` scratch directories.

## [0.1.0] - 2026-12-14

### Added
- Hardened `.gitignore` blocking secrets, local governance notes, unsafe `.pkl`/`.joblib` artifacts, internal academic documents, and proprietary thermophysical tables.
- MIT `LICENSE` and scientific third-party attributions in `NOTICE`.
- Public Architecture Decision Records in `docs/DECISIONS.md` (`ADR-001` through `ADR-004`).
- Standard `src/` Python package layout (`pyproject.toml`, `src/pmma_digital_twin/`) with editable development installation support.
- Initial `pytest` suite (`tests/test_smoke.py`) verifying package import resolution, required governance/legal files, and automated git-tracking checks against forbidden files.
- Ruff linter (including Bandit security rules `S`) and formatting configuration in `pyproject.toml`.
- Least-privilege GitHub Actions CI workflow (`.github/workflows/ci.yml`) running `ruff check`, `ruff format --check`, and `pytest` across Python 3.11 and 3.12.
- Consolidated English `README.md` with scientific methodology, validated operating domain, reproducible setup instructions, roadmap, and references.

### Changed
- Standardized the default Git branch to `main` and established English-only public commit conventions.
- Updated `.gitignore` to also exclude local Spanish learning notes (`notas_aprendizaje.md`).

## [0.0.0] - 2026-12-13

### Added
- Initial English methodology and diagnostic figures (`images/fig1`–`fig7`) and draft `README.md`.
- Clean migration audit separating read-only academic reference sources from the public repository (excluding internal PDFs, legacy Spanish assets, unsafe pickle/joblib files, and proprietary Aspen Plus v14 tables).
