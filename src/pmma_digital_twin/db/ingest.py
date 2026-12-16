"""Atomic, pickle-free ingestion pipeline for the PMMA SQLite database."""

from __future__ import annotations

import argparse
import csv
import io
import math
import zipfile
from dataclasses import dataclass
from pathlib import Path

import numpy as np
from numpy.lib.format import read_array

from pmma_digital_twin.db.connection import get_connection, initialize_database
from pmma_digital_twin.db.experimental_data import (
    THERMOPHYSICAL_BACKENDS,
    get_experimental_records,
)

SUMMARY_CSV_FILENAME = "banco_datos_resumen.csv"
PROFILES_NPZ_FILENAME = "banco_datos_pmma.npz"

SPLIT_NORMALIZATION: dict[str, str] = {
    "train": "train",
    "val": "val",
    "test": "test",
    "control": "control",
    "control_planta": "control",
}

CALIBRATION_NORMALIZATION: dict[str, str] = {
    "optimizado": "optimized",
    "optimized": "optimized",
    "original": "uncalibrated",
    "uncalibrated": "uncalibrated",
}

_REQUIRED_CSV_COLUMNS: tuple[str, ...] = (
    "run_id",
    "condicion_id",
    "split",
    "modo_calibracion",
    "espesor_mm",
    "T0_C",
    "I0_mol_L",
    "Ta_in_C",
    "t_pico_z0_min",
    "T_pico_z0_C",
    "t_pico_zL_min",
    "T_pico_zL_C",
    "Delta_T_pico_L_0_C",
    "X_final_z0",
    "X_final_zL",
    "Mw_final_kDa",
    "PDI_final",
)

_REQUIRED_NPZ_ARRAYS: tuple[str, ...] = (
    "t_eval.npy",
    "run_ids.npy",
    "T_z0.npy",
    "T_zL.npy",
    "X_z0.npy",
    "X_zL.npy",
    "Mw_zL.npy",
    "PDI_zL.npy",
)


@dataclass(frozen=True)
class IngestionSummary:
    """Row counts written by a completed atomic ingestion."""

    simulation_runs: int
    simulation_profiles: int
    experimental_records: int
    thermophysical_backends: int


def _normalize_label(raw_value: str, mapping: dict[str, str], field_name: str) -> str:
    cleaned = raw_value.strip()
    if cleaned not in mapping:
        raise ValueError(f"Unsupported {field_name} value: {raw_value!r}")
    return mapping[cleaned]


def _parse_finite_float(raw_value: str, field_name: str) -> float:
    value = float(raw_value)
    if not math.isfinite(value):
        raise ValueError(f"Non-finite float in {field_name}: {raw_value!r}")
    return value


def _load_summary_rows(csv_path: Path) -> list[tuple[object, ...]]:
    """Read and normalize simulation run summary rows from CSV."""
    rows: list[tuple[object, ...]] = []
    with csv_path.open("r", encoding="utf-8", newline="") as handle:
        reader = csv.DictReader(handle)
        if reader.fieldnames is None:
            raise ValueError(f"Summary CSV is missing header row: {csv_path}")
        missing_cols = [col for col in _REQUIRED_CSV_COLUMNS if col not in reader.fieldnames]
        if missing_cols:
            raise ValueError(f"Summary CSV {csv_path} is missing required columns: {missing_cols}")

        for line_no, row in enumerate(reader, start=2):
            if None in row or any(row[col] is None for col in _REQUIRED_CSV_COLUMNS):
                raise ValueError(f"Truncated or malformed CSV row at line {line_no} in {csv_path}.")
            rows.append(
                (
                    int(row["run_id"]),
                    int(row["condicion_id"]),
                    _normalize_label(row["split"], SPLIT_NORMALIZATION, "split"),
                    _normalize_label(
                        row["modo_calibracion"], CALIBRATION_NORMALIZATION, "calibration_mode"
                    ),
                    _parse_finite_float(row["espesor_mm"], "espesor_mm"),
                    _parse_finite_float(row["T0_C"], "T0_C"),
                    _parse_finite_float(row["I0_mol_L"], "I0_mol_L"),
                    _parse_finite_float(row["Ta_in_C"], "Ta_in_C"),
                    _parse_finite_float(row["t_pico_z0_min"], "t_pico_z0_min"),
                    _parse_finite_float(row["T_pico_z0_C"], "T_pico_z0_C"),
                    _parse_finite_float(row["t_pico_zL_min"], "t_pico_zL_min"),
                    _parse_finite_float(row["T_pico_zL_C"], "T_pico_zL_C"),
                    _parse_finite_float(row["Delta_T_pico_L_0_C"], "Delta_T_pico_L_0_C"),
                    _parse_finite_float(row["X_final_z0"], "X_final_z0"),
                    _parse_finite_float(row["X_final_zL"], "X_final_zL"),
                    _parse_finite_float(row["Mw_final_kDa"], "Mw_final_kDa"),
                    _parse_finite_float(row["PDI_final"], "PDI_final"),
                )
            )
    if not rows:
        raise ValueError(f"Summary CSV contains no rows: {csv_path}")
    return rows


def _validate_no_split_leakage(summary_rows: list[tuple[object, ...]]) -> None:
    """Reject ingestion if any operating ``condition_id`` appears in multiple splits."""
    condition_splits: dict[int, str] = {}
    leaked: set[int] = set()
    for row in summary_rows:
        condition_id = int(row[1])  # type: ignore[arg-type]
        split = str(row[2])
        previous = condition_splits.get(condition_id)
        if previous is None:
            condition_splits[condition_id] = split
        elif previous != split:
            leaked.add(condition_id)
    if leaked:
        raise ValueError(
            f"Split leakage detected during ingestion for condition_id(s): {sorted(leaked)}"
        )


def _load_numeric_npz_arrays(npz_path: Path) -> dict[str, np.ndarray]:
    """Safely load pure real numeric ``.npy`` members from an ``.npz`` archive without pickle."""
    arrays: dict[str, np.ndarray] = {}
    with zipfile.ZipFile(npz_path, "r") as archive:
        available = set(archive.namelist())
        missing = [name for name in _REQUIRED_NPZ_ARRAYS if name not in available]
        if missing:
            raise ValueError(f"NPZ archive {npz_path} is missing required arrays: {missing}")

        for member_name in _REQUIRED_NPZ_ARRAYS:
            with archive.open(member_name, "r") as member_fp:
                arr = read_array(io.BytesIO(member_fp.read()), allow_pickle=False)
            if not (
                np.issubdtype(arr.dtype, np.floating) or np.issubdtype(arr.dtype, np.integer)
            ):
                raise ValueError(
                    f"Array {member_name} has non-real numeric dtype {arr.dtype}; refusing to load."
                )
            if not np.all(np.isfinite(arr)):
                raise ValueError(f"Array {member_name} contains NaN or Inf values.")
            arrays[member_name.removesuffix(".npy")] = arr
    return arrays


def _reconcile_summary_mw_kda(
    summary_rows: list[tuple[object, ...]], arrays: dict[str, np.ndarray]
) -> list[tuple[object, ...]]:
    """Reconcile ``simulation_runs.mw_final_kda`` against ``Mw_zL[:, -1]`` in kDa.

    The legacy IFE summary CSV stored ``Mw_final_kDa`` in MDa (a factor of 1000 smaller
    than the kDa profile array ``Mw_zL``). When the CSV value matches either kDa directly
    or MDa (within 2-decimal CSV rounding tolerance), the full-precision kDa value from
    ``Mw_zL[:, -1]`` is stored so both tables share consistent kDa units.
    """
    mw_final_profile = arrays["Mw_zL"][:, -1]
    reconciled: list[tuple[object, ...]] = []
    for idx, row in enumerate(summary_rows):
        run_id = int(row[0])  # type: ignore[arg-type]
        csv_mw = float(row[15])  # type: ignore[arg-type]
        prof_mw_kda = float(mw_final_profile[idx])

        matches_kda = abs(csv_mw - prof_mw_kda) <= max(0.01, 1e-3 * abs(prof_mw_kda))
        matches_legacy_mda = abs(csv_mw - (prof_mw_kda / 1000.0)) <= 0.01
        if not (matches_kda or matches_legacy_mda):
            raise ValueError(
                f"Inconsistent Mw_final_kDa for run_id={run_id}: "
                f"CSV={csv_mw}, profile_final_kda={prof_mw_kda}."
            )
        reconciled.append((*row[:15], prof_mw_kda, row[16]))
    return reconciled


def _build_profile_rows(
    arrays: dict[str, np.ndarray], expected_run_ids: list[int]
) -> list[tuple[int, float, float, float, float, float, float, float]]:
    """Validate shapes/IDs and flatten deterministic time-series arrays into SQL-ready rows."""
    t_eval = arrays["t_eval"]
    if t_eval.ndim != 1 or t_eval.shape[0] == 0:
        raise ValueError(f"Array t_eval must be a non-empty 1D array, got shape {t_eval.shape}.")
    if t_eval.shape[0] > 1 and not np.all(np.diff(t_eval) > 0.0):
        raise ValueError("Array t_eval must be strictly increasing.")

    run_ids_arr = arrays["run_ids"]
    if run_ids_arr.ndim != 1 or not np.issubdtype(run_ids_arr.dtype, np.integer):
        raise ValueError(
            f"Array run_ids must be a 1D integer array, got shape {run_ids_arr.shape} "
            f"and dtype {run_ids_arr.dtype}."
        )
    run_ids = [int(rid) for rid in run_ids_arr.tolist()]
    if run_ids != expected_run_ids:
        raise ValueError("Mismatch between run_ids in summary CSV and profiles NPZ.")

    n_runs = len(run_ids)
    n_times = int(t_eval.shape[0])
    expected_shape = (n_runs, n_times)
    for key in ("T_z0", "T_zL", "X_z0", "X_zL", "Mw_zL", "PDI_zL"):
        if arrays[key].shape != expected_shape:
            raise ValueError(
                f"Array {key} has shape {arrays[key].shape}, expected {expected_shape}."
            )

    t_list = [float(t) for t in t_eval.tolist()]
    t_z0 = arrays["T_z0"].tolist()
    t_zl = arrays["T_zL"].tolist()
    x_z0 = arrays["X_z0"].tolist()
    x_zl = arrays["X_zL"].tolist()
    mw_zl = arrays["Mw_zL"].tolist()
    pdi_zl = arrays["PDI_zL"].tolist()

    profile_rows: list[tuple[int, float, float, float, float, float, float, float]] = []
    for run_idx, run_id in enumerate(run_ids):
        for time_idx, time_min in enumerate(t_list):
            profile_rows.append(
                (
                    run_id,
                    time_min,
                    float(t_z0[run_idx][time_idx]),
                    float(t_zl[run_idx][time_idx]),
                    float(x_z0[run_idx][time_idx]),
                    float(x_zl[run_idx][time_idx]),
                    float(mw_zl[run_idx][time_idx]),
                    float(pdi_zl[run_idx][time_idx]),
                )
            )
    return profile_rows


def ingest_database(
    db_path: str | Path,
    source_dir: str | Path,
    *,
    replace: bool = False,
) -> IngestionSummary:
    """Build or refresh the SQLite database inside a single atomic ACID transaction.

    Parameters
    ----------
    db_path:
        Target SQLite database file path.
    source_dir:
        Read-only directory containing ``banco_datos_resumen.csv`` and ``banco_datos_pmma.npz``.
    replace:
        If ``True``, clears existing rows (deleting child tables before parent tables
        to respect ``ON DELETE RESTRICT``) before inserting fresh data atomically.
    """
    source_root = Path(source_dir)
    csv_path = source_root / SUMMARY_CSV_FILENAME
    npz_path = source_root / PROFILES_NPZ_FILENAME

    summary_rows = _load_summary_rows(csv_path)
    _validate_no_split_leakage(summary_rows)
    expected_run_ids = [int(row[0]) for row in summary_rows]
    arrays = _load_numeric_npz_arrays(npz_path)
    profile_rows = _build_profile_rows(arrays, expected_run_ids)
    summary_rows = _reconcile_summary_mw_kda(summary_rows, arrays)
    experimental_rows = get_experimental_records()
    backend_rows = [
        (
            b.backend_id,
            b.display_name,
            b.availability,
            b.license_policy,
            b.description,
            b.source_reference,
        )
        for b in THERMOPHYSICAL_BACKENDS
    ]

    conn = get_connection(db_path)
    try:
        initialize_database(conn)
        conn.isolation_level = None  # Explicit transaction control for true ACID atomicity
        conn.execute("BEGIN;")
        try:
            if replace:
                # Respect ON DELETE RESTRICT: delete child profiles before parent runs.
                conn.execute("DELETE FROM simulation_profiles;")
                conn.execute("DELETE FROM simulation_runs;")
                conn.execute("DELETE FROM experimental_records;")
                conn.execute("DELETE FROM thermophysical_backends;")

            conn.executemany(
                """
                INSERT INTO thermophysical_backends (
                    backend_id, display_name, availability,
                    license_policy, description, source_reference
                ) VALUES (?, ?, ?, ?, ?, ?)
                """,
                backend_rows,
            )
            conn.executemany(
                """
                INSERT INTO experimental_records (
                    thickness_mm, axial_position, time_min, temp_c, source_citation
                ) VALUES (?, ?, ?, ?, ?)
                """,
                experimental_rows,
            )
            conn.executemany(
                """
                INSERT INTO simulation_runs (
                    run_id, condition_id, split, calibration_mode, thickness_mm,
                    t0_c, i0_mol_l, ta_in_c,
                    t_peak_z0_min, temp_peak_z0_c, t_peak_zl_min, temp_peak_zl_c,
                    delta_t_peak_c, x_final_z0, x_final_zl, mw_final_kda, pdi_final
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                summary_rows,
            )
            conn.executemany(
                """
                INSERT INTO simulation_profiles (
                    run_id, time_min, temp_z0_c, temp_zl_c,
                    conversion_z0, conversion_zl, mw_zl_kda, pdi_zl
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?)
                """,
                profile_rows,
            )
            conn.execute("COMMIT;")
        except Exception:
            conn.execute("ROLLBACK;")
            raise
    finally:
        conn.close()

    return IngestionSummary(
        simulation_runs=len(summary_rows),
        simulation_profiles=len(profile_rows),
        experimental_records=len(experimental_rows),
        thermophysical_backends=len(backend_rows),
    )


def main(argv: list[str] | None = None) -> int:
    """CLI entry point to build the SQLite database from read-only source files."""
    parser = argparse.ArgumentParser(
        description="Build the PMMA reactor SQLite database from CSV and numeric NPZ sources."
    )
    parser.add_argument(
        "--source-dir",
        type=Path,
        required=True,
        help="Read-only directory containing banco_datos_resumen.csv and banco_datos_pmma.npz.",
    )
    parser.add_argument(
        "--db-path",
        type=Path,
        default=Path("data/processed/pmma_reactor.db"),
        help="Target SQLite database path (default: data/processed/pmma_reactor.db).",
    )
    parser.add_argument(
        "--replace",
        action="store_true",
        help="Clear existing rows atomically before inserting fresh data.",
    )
    args = parser.parse_args(argv)
    summary = ingest_database(args.db_path, args.source_dir, replace=args.replace)
    print(
        f"Ingested SQLite database at {args.db_path}: "
        f"runs={summary.simulation_runs}, "
        f"profiles={summary.simulation_profiles}, "
        f"experimental={summary.experimental_records}, "
        f"backends={summary.thermophysical_backends}"
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
