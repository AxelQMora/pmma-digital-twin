# Changelog

All notable changes to this project will be documented in this file.

The format is based on [Keep a Changelog](https://keepachangelog.com/en/1.1.0/),
and this project adheres to [Semantic Versioning](https://semver.org/spec/v2.0.0.html).

## [Unreleased]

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
