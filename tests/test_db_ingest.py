"""Unit tests for the atomic, pickle-free SQLite ingestion pipeline."""

from __future__ import annotations

import csv
import sqlite3
from pathlib import Path

import numpy as np
import pytest

from pmma_digital_twin.db import get_connection, ingest_database
from pmma_digital_twin.db.ingest import PROFILES_NPZ_FILENAME, SUMMARY_CSV_FILENAME


def _write_synthetic_source_dir(
    source_dir: Path,
    *,
    npz_run_ids: list[int] | None = None,
    bad_conversion: float | None = None,
) -> None:
    """Create a minimal synthetic CSV + pickle-free NPZ dataset for fast isolated tests."""
    source_dir.mkdir(parents=True, exist_ok=True)
    fieldnames = [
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
    ]
    rows = [
        {
            "run_id": 0,
            "condicion_id": 0,
            "split": "train",
            "modo_calibracion": "optimizado",
            "espesor_mm": 3.0,
            "T0_C": 52.79,
            "I0_mol_L": 0.0363,
            "Ta_in_C": 50.63,
            "t_pico_z0_min": 110.58,
            "T_pico_z0_C": 64.64,
            "t_pico_zL_min": 104.45,
            "T_pico_zL_C": 67.48,
            "Delta_T_pico_L_0_C": 2.85,
            "X_final_z0": 0.9008,
            "X_final_zL": 0.9123,
            "Mw_final_kDa": 2.09,
            "PDI_final": 7.952,
        },
        {
            "run_id": 1,
            "condicion_id": 1,
            "split": "control_planta",
            "modo_calibracion": "optimizado",
            "espesor_mm": 6.0,
            "T0_C": 23.0,
            "I0_mol_L": 0.025,
            "Ta_in_C": 50.72,
            "t_pico_z0_min": 166.0,
            "T_pico_z0_C": 74.0,
            "t_pico_zL_min": 165.0,
            "T_pico_zL_C": 93.0,
            "Delta_T_pico_L_0_C": 19.0,
            "X_final_z0": 0.94,
            "X_final_zL": 0.96,
            "Mw_final_kDa": 1.15,
            "PDI_final": 8.4,
        },
    ]
    with (source_dir / SUMMARY_CSV_FILENAME).open("w", encoding="utf-8", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=fieldnames)
        writer.writeheader()
        writer.writerows(rows)

    x_z0 = np.array([[0.0, 0.5, 0.9008], [0.0, 0.55, 0.94]], dtype=np.float64)
    if bad_conversion is not None:
        x_z0[1, 2] = bad_conversion

    np.savez(
        source_dir / PROFILES_NPZ_FILENAME,
        t_eval=np.array([0.0, 120.0, 240.0], dtype=np.float64),
        run_ids=np.array(npz_run_ids if npz_run_ids is not None else [0, 1], dtype=np.int64),
        T_z0=np.array([[52.79, 64.64, 51.0], [23.0, 74.0, 51.0]], dtype=np.float64),
        T_zL=np.array([[52.79, 67.48, 51.0], [23.0, 93.0, 51.0]], dtype=np.float64),
        X_z0=x_z0,
        X_zL=np.array([[0.0, 0.52, 0.9123], [0.0, 0.58, 0.96]], dtype=np.float64),
        Mw_zL=np.array([[0.0, 1.8, 2.09], [0.0, 1.0, 1.15]], dtype=np.float64),
        PDI_zL=np.array([[1.0, 4.2, 7.952], [1.0, 4.8, 8.4]], dtype=np.float64),
    )


def test_ingest_database_loads_counts_and_normalizes_labels(tmp_path: Path) -> None:
    source_dir = tmp_path / "source"
    db_path = tmp_path / "reactor.db"
    _write_synthetic_source_dir(source_dir)

    summary = ingest_database(db_path, source_dir)

    assert summary.simulation_runs == 2
    assert summary.simulation_profiles == 6
    assert summary.experimental_records == 134
    assert summary.thermophysical_backends == 2

    with get_connection(db_path) as conn:
        splits = [
            row["split"]
            for row in conn.execute("SELECT split FROM simulation_runs ORDER BY run_id;")
        ]
        modes = {
            row["calibration_mode"]
            for row in conn.execute("SELECT calibration_mode FROM simulation_runs;")
        }
        assert splits == ["train", "control"]
        assert modes == {"optimized"}


def test_ingest_database_replace_is_idempotent(tmp_path: Path) -> None:
    source_dir = tmp_path / "source"
    db_path = tmp_path / "reactor.db"
    _write_synthetic_source_dir(source_dir)

    first = ingest_database(db_path, source_dir)
    second = ingest_database(db_path, source_dir, replace=True)

    assert first == second
    with get_connection(db_path) as conn:
        count = conn.execute("SELECT COUNT(*) FROM simulation_profiles;").fetchone()[0]
        assert count == 6


def test_ingest_database_rolls_back_atomically_on_check_violation(tmp_path: Path) -> None:
    source_dir = tmp_path / "source"
    db_path = tmp_path / "reactor.db"
    _write_synthetic_source_dir(source_dir, bad_conversion=1.5)

    with pytest.raises(sqlite3.IntegrityError):
        ingest_database(db_path, source_dir)

    with get_connection(db_path) as conn:
        for table in (
            "simulation_runs",
            "simulation_profiles",
            "experimental_records",
            "thermophysical_backends",
        ):
            count = conn.execute(f"SELECT COUNT(*) FROM {table};").fetchone()[0]  # noqa: S608
            assert count == 0, f"Table {table} was not rolled back atomically."


def test_ingest_database_rejects_misaligned_run_ids(tmp_path: Path) -> None:
    source_dir = tmp_path / "source"
    db_path = tmp_path / "reactor.db"
    _write_synthetic_source_dir(source_dir, npz_run_ids=[0, 99])

    with pytest.raises(ValueError, match="Mismatch between run_ids"):
        ingest_database(db_path, source_dir)


def test_ingest_database_rejects_split_leakage(tmp_path: Path) -> None:
    source_dir = tmp_path / "source"
    db_path = tmp_path / "reactor.db"
    _write_synthetic_source_dir(source_dir)

    csv_path = source_dir / SUMMARY_CSV_FILENAME
    with csv_path.open("r", encoding="utf-8", newline="") as handle:
        rows = list(csv.DictReader(handle))
        fieldnames = list(rows[0].keys())
    rows[1]["condicion_id"] = "0"
    rows[1]["split"] = "test"
    with csv_path.open("w", encoding="utf-8", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=fieldnames)
        writer.writeheader()
        writer.writerows(rows)

    with pytest.raises(ValueError, match="Split leakage detected"):
        ingest_database(db_path, source_dir)


def test_ingest_database_rejects_complex_npz_and_float_run_ids(tmp_path: Path) -> None:
    source_dir = tmp_path / "source_complex"
    db_path = tmp_path / "reactor.db"
    _write_synthetic_source_dir(source_dir)

    npz_path = source_dir / PROFILES_NPZ_FILENAME
    with np.load(npz_path) as data:
        payload = {k: data[k] for k in data.files}
    payload["T_z0"] = payload["T_z0"].astype(np.complex128) + 1j
    np.savez(npz_path, **payload)

    with pytest.raises(ValueError, match="non-real numeric dtype"):
        ingest_database(db_path, source_dir)

    source_dir_float = tmp_path / "source_float_ids"
    _write_synthetic_source_dir(source_dir_float)
    npz_float = source_dir_float / PROFILES_NPZ_FILENAME
    with np.load(npz_float) as data:
        payload = {k: data[k] for k in data.files}
    payload["run_ids"] = np.array([0.9, 1.9], dtype=np.float64)
    np.savez(npz_float, **payload)

    with pytest.raises(ValueError, match="1D integer array"):
        ingest_database(db_path, source_dir_float)


def test_ingest_database_rejects_truncated_csv_row(tmp_path: Path) -> None:
    source_dir = tmp_path / "source"
    db_path = tmp_path / "reactor.db"
    _write_synthetic_source_dir(source_dir)

    csv_path = source_dir / SUMMARY_CSV_FILENAME
    lines = csv_path.read_text(encoding="utf-8").splitlines()
    lines[-1] = "1,1,control_planta,optimizado,6.0"
    csv_path.write_text("\n".join(lines) + "\n", encoding="utf-8")

    with pytest.raises(ValueError, match="Truncated or malformed CSV row"):
        ingest_database(db_path, source_dir)


def test_ingest_database_reconciles_legacy_mda_mw_and_rejects_mismatch(tmp_path: Path) -> None:
    source_dir = tmp_path / "source"
    db_path = tmp_path / "reactor.db"
    _write_synthetic_source_dir(source_dir)

    # Simulate legacy IFE dataset: CSV Mw_final_kDa is in MDa (2.09, 1.15) while NPZ Mw_zL is kDa.
    npz_path = source_dir / PROFILES_NPZ_FILENAME
    with np.load(npz_path) as data:
        payload = {k: data[k] for k in data.files}
    payload["Mw_zL"] = np.array(
        [[0.0, 1800.0, 2089.38], [0.0, 1000.0, 1152.40]], dtype=np.float64
    )
    np.savez(npz_path, **payload)

    ingest_database(db_path, source_dir)
    with get_connection(db_path, read_only=True) as conn:
        mw_values = [
            row["mw_final_kda"]
            for row in conn.execute("SELECT mw_final_kda FROM simulation_runs ORDER BY run_id;")
        ]
    assert mw_values == pytest.approx([2089.38, 1152.40])

    # Truly inconsistent Mw must fail cleanly.
    payload["Mw_zL"] = np.array([[0.0, 50.0, 75.0], [0.0, 50.0, 75.0]], dtype=np.float64)
    np.savez(npz_path, **payload)
    with pytest.raises(ValueError, match="Inconsistent Mw_final_kDa"):
        ingest_database(db_path, source_dir, replace=True)
