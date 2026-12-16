-- Relational schema for the PMMA Cell-Cast Reactor Digital Twin (ADR-005).
-- Requires SQLite >= 3.37.0 for STRICT tables and PRAGMA foreign_keys = ON per connection.

CREATE TABLE IF NOT EXISTS simulation_runs (
    run_id INTEGER PRIMARY KEY CHECK (run_id >= 0),
    condition_id INTEGER NOT NULL CHECK (condition_id >= 0),
    split TEXT NOT NULL CHECK (split IN ('train', 'val', 'test', 'control')),
    calibration_mode TEXT NOT NULL CHECK (length(trim(calibration_mode)) > 0),
    thickness_mm REAL NOT NULL CHECK (thickness_mm IN (3.0, 6.0)),
    t0_c REAL NOT NULL CHECK (t0_c > -273.15),
    i0_mol_l REAL NOT NULL CHECK (i0_mol_l > 0.0),
    ta_in_c REAL NOT NULL CHECK (ta_in_c > -273.15),
    t_peak_z0_min REAL NOT NULL CHECK (t_peak_z0_min >= 0.0),
    temp_peak_z0_c REAL NOT NULL CHECK (temp_peak_z0_c > -273.15),
    t_peak_zl_min REAL NOT NULL CHECK (t_peak_zl_min >= 0.0),
    temp_peak_zl_c REAL NOT NULL CHECK (temp_peak_zl_c > -273.15),
    delta_t_peak_c REAL NOT NULL,
    x_final_z0 REAL NOT NULL CHECK (x_final_z0 >= 0.0 AND x_final_z0 <= 1.0),
    x_final_zl REAL NOT NULL CHECK (x_final_zl >= 0.0 AND x_final_zl <= 1.0),
    mw_final_kda REAL NOT NULL CHECK (mw_final_kda >= 0.0),
    pdi_final REAL NOT NULL CHECK (pdi_final >= 1.0)
) STRICT;

-- Normalized long-format deterministic 1D MOL time-series profiles.
-- Note: conversion, Mw, and PDI are deterministic simulator ground-truth profiles,
-- not direct outputs of the SGML neural network surrogate.
CREATE TABLE IF NOT EXISTS simulation_profiles (
    run_id INTEGER NOT NULL,
    time_min REAL NOT NULL CHECK (time_min >= 0.0),
    temp_z0_c REAL NOT NULL CHECK (temp_z0_c > -273.15),
    temp_zl_c REAL NOT NULL CHECK (temp_zl_c > -273.15),
    conversion_z0 REAL NOT NULL CHECK (conversion_z0 >= 0.0 AND conversion_z0 <= 1.0),
    conversion_zl REAL NOT NULL CHECK (conversion_zl >= 0.0 AND conversion_zl <= 1.0),
    mw_zl_kda REAL NOT NULL CHECK (mw_zl_kda >= 0.0),
    pdi_zl REAL NOT NULL CHECK (pdi_zl >= 1.0),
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
    time_min REAL NOT NULL CHECK (time_min >= 0.0),
    temp_c REAL NOT NULL CHECK (temp_c > -273.15),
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
