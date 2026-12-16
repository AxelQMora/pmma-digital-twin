-- Relational schema for the PMMA Cell-Cast Reactor Digital Twin (ADR-005).
-- Requires SQLite >= 3.37.0 for STRICT tables and PRAGMA foreign_keys = ON per connection.
-- Note on summary-vs-profile semantics:
--   * t_peak_*_min / temp_peak_*_c store the exothermic peak recorded in the IFE summary
--     (when T0 > Ta_in, the mold cools initially so the exothermic peak may be lower than T(0)).
--   * Summary operating temperatures (t0_c, ta_in_c) come from 2-decimal CSV records while
--     profiles store full float64 arrays, so T(0) may differ from t0_c by up to +/-0.005 C.
--   * Upper bounds (< 1e308) prevent IEEE 754 +/-Inf values from bypassing CHECK constraints
--     on direct SQL inserts.

CREATE TABLE IF NOT EXISTS simulation_runs (
    run_id INTEGER PRIMARY KEY CHECK (run_id >= 0),
    condition_id INTEGER NOT NULL CHECK (condition_id >= 0),
    split TEXT NOT NULL CHECK (split IN ('train', 'val', 'test', 'control')),
    calibration_mode TEXT NOT NULL CHECK (length(trim(calibration_mode)) > 0),
    thickness_mm REAL NOT NULL CHECK (thickness_mm IN (3.0, 6.0)),
    t0_c REAL NOT NULL CHECK (t0_c > -273.15 AND t0_c < 1e308),
    i0_mol_l REAL NOT NULL CHECK (i0_mol_l > 0.0 AND i0_mol_l < 1e308),
    ta_in_c REAL NOT NULL CHECK (ta_in_c > -273.15 AND ta_in_c < 1e308),
    t_peak_z0_min REAL NOT NULL CHECK (t_peak_z0_min >= 0.0 AND t_peak_z0_min < 1e308),
    temp_peak_z0_c REAL NOT NULL CHECK (temp_peak_z0_c > -273.15 AND temp_peak_z0_c < 1e308),
    t_peak_zl_min REAL NOT NULL CHECK (t_peak_zl_min >= 0.0 AND t_peak_zl_min < 1e308),
    temp_peak_zl_c REAL NOT NULL CHECK (temp_peak_zl_c > -273.15 AND temp_peak_zl_c < 1e308),
    delta_t_peak_c REAL NOT NULL CHECK (delta_t_peak_c > -1e308 AND delta_t_peak_c < 1e308),
    x_final_z0 REAL NOT NULL CHECK (x_final_z0 >= 0.0 AND x_final_z0 <= 1.0),
    x_final_zl REAL NOT NULL CHECK (x_final_zl >= 0.0 AND x_final_zl <= 1.0),
    mw_final_kda REAL NOT NULL CHECK (mw_final_kda >= 0.0 AND mw_final_kda < 1e308),
    pdi_final REAL NOT NULL CHECK (pdi_final >= 1.0 AND pdi_final < 1e308)
) STRICT;

-- Normalized long-format deterministic 1D MOL time-series profiles.
-- Note: conversion, Mw, and PDI are deterministic simulator ground-truth profiles,
-- not direct outputs of the SGML neural network surrogate.
CREATE TABLE IF NOT EXISTS simulation_profiles (
    run_id INTEGER NOT NULL,
    time_min REAL NOT NULL CHECK (time_min >= 0.0 AND time_min < 1e308),
    temp_z0_c REAL NOT NULL CHECK (temp_z0_c > -273.15 AND temp_z0_c < 1e308),
    temp_zl_c REAL NOT NULL CHECK (temp_zl_c > -273.15 AND temp_zl_c < 1e308),
    conversion_z0 REAL NOT NULL CHECK (conversion_z0 >= 0.0 AND conversion_z0 <= 1.0),
    conversion_zl REAL NOT NULL CHECK (conversion_zl >= 0.0 AND conversion_zl <= 1.0),
    mw_zl_kda REAL NOT NULL CHECK (mw_zl_kda >= 0.0 AND mw_zl_kda < 1e308),
    pdi_zl REAL NOT NULL CHECK (pdi_zl >= 1.0 AND pdi_zl < 1e308),
    PRIMARY KEY (run_id, time_min),
    FOREIGN KEY (run_id) REFERENCES simulation_runs(run_id)
        ON DELETE RESTRICT
        ON UPDATE RESTRICT
) STRICT;

-- Pilot-plant experimental temperature records (Rivera-Toledo et al., 2006).
CREATE TABLE IF NOT EXISTS experimental_records (
    record_id INTEGER PRIMARY KEY,
    thickness_mm REAL NOT NULL CHECK (thickness_mm IN (3.0, 6.0)),
    axial_position TEXT NOT NULL CHECK (axial_position IN ('z0', 'zL')),
    time_min REAL NOT NULL CHECK (time_min >= 0.0 AND time_min < 1e308),
    temp_c REAL NOT NULL CHECK (temp_c > -273.15 AND temp_c < 1e308),
    source_citation TEXT NOT NULL CHECK (length(trim(source_citation)) > 0),
    UNIQUE (thickness_mm, axial_position, time_min)
) STRICT;

-- Thermophysical closure backend registry (ADR-003).
-- Stores metadata only; proprietary Aspen Plus property grids are never stored here.
CREATE TABLE IF NOT EXISTS thermophysical_backends (
    backend_id TEXT PRIMARY KEY CHECK (length(trim(backend_id)) > 0),
    display_name TEXT NOT NULL CHECK (length(trim(display_name)) > 0),
    availability TEXT NOT NULL CHECK (availability IN ('public_default', 'local_optional')),
    license_policy TEXT NOT NULL CHECK (length(trim(license_policy)) > 0),
    description TEXT NOT NULL CHECK (length(trim(description)) > 0),
    source_reference TEXT NOT NULL CHECK (length(trim(source_reference)) > 0)
) STRICT;

CREATE INDEX IF NOT EXISTS idx_simulation_runs_split_thickness
    ON simulation_runs (split, thickness_mm);

CREATE INDEX IF NOT EXISTS idx_simulation_runs_condition
    ON simulation_runs (condition_id);

CREATE INDEX IF NOT EXISTS idx_experimental_thickness_position
    ON experimental_records (thickness_mm, axial_position, time_min);
