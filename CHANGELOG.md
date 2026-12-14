# Changelog

All notable changes to this project will be documented in this file.

The format is based on [Keep a Changelog](https://keepachangelog.com/en/1.1.0/),
and this project adheres to [Semantic Versioning](https://semver.org/spec/v2.0.0.html).

## [Unreleased]

### Added
- Hardened `.gitignore` blocking secrets, local governance notes, unsafe `.pkl`/`.joblib` artifacts, internal academic documents, and proprietary thermophysical tables.
- MIT `LICENSE` and scientific third-party attributions in `NOTICE`.
- Public Architecture Decision Records in `docs/DECISIONS.md` (`ADR-001` through `ADR-004`).

### Changed
- Standardized the default Git branch to `main` and established English-only public commit conventions.

## [0.0.0] - 2026-12-13

### Added
- Initial English methodology and diagnostic figures (`images/fig1`–`fig7`) and draft `README.md`.
- Clean migration audit separating read-only academic reference sources from the public repository (excluding internal PDFs, legacy Spanish assets, unsafe pickle/joblib files, and proprietary Aspen Plus v14 tables).
