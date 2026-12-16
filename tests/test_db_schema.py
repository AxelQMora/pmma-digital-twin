"""Unit tests for the SQLite DDL schema, foreign keys, and physical CHECK constraints."""

from __future__ import annotations

import sqlite3
from pathlib import Path

import pytest

from pmma_digital_twin.db import get_connection, initialize_database


def _insert_valid_run(
    conn: sqlite3.Connection,
    *,
    run_id: int = 0,
    split: str = "train",
    thickness_mm: float = 3.0,
    x_final_z0: float = 0.90,
    pdi_final: float = 2.5,
) -> None:
    conn.execute(
        """
        INSERT INTO simulation_runs (
            run_id, condition_id, split, calibration_mode, thickness_mm,
            t0_c, i0_mol_l, ta_in_c,
            t_peak_z0_min, temp_peak_z0_c, t_peak_zl_min, temp_peak_zl_c,
            delta_t_peak_c, x_final_z0, x_final_zl, mw_final_kda, pdi_final
        ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
        """,
        (
            run_id,
            0,
            split,
            "optimized",
            thickness_mm,
            52.79,
            0.0363,
            50.63,
            110.58,
            64.64,
            104.45,
            67.48,
            2.85,
            x_final_z0,
            0.91,
            2.09,
            pdi_final,
        ),
    )


def test_initialize_database_creates_expected_tables_and_enables_fk(tmp_path: Path) -> None:
    db_path = tmp_path / "test_schema.db"
    with get_connection(db_path) as conn:
        initialize_database(conn)
        # Idempotency: calling initialize_database twice must succeed without error.
        initialize_database(conn)

        fk_status = conn.execute("PRAGMA foreign_keys;").fetchone()[0]
        assert fk_status == 1

        tables = {
            row["name"]
            for row in conn.execute("SELECT name FROM sqlite_master WHERE type = 'table';")
        }
        assert {
            "simulation_runs",
            "simulation_profiles",
            "experimental_records",
            "thermophysical_backends",
        }.issubset(tables)


def test_rejects_orphan_profile_without_parent_run() -> None:
    with get_connection(":memory:") as conn:
        initialize_database(conn)
        with pytest.raises(sqlite3.IntegrityError):
            conn.execute(
                """
                INSERT INTO simulation_profiles (
                    run_id, time_min, temp_z0_c, temp_zl_c,
                    conversion_z0, conversion_zl, mw_zl_kda, pdi_zl
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (999, 0.0, 23.0, 23.0, 0.0, 0.0, 0.0, 1.0),
            )


def test_enforces_on_delete_restrict_on_parent_run() -> None:
    with get_connection(":memory:") as conn:
        initialize_database(conn)
        _insert_valid_run(conn, run_id=1)
        conn.execute(
            """
            INSERT INTO simulation_profiles (
                run_id, time_min, temp_z0_c, temp_zl_c,
                conversion_z0, conversion_zl, mw_zl_kda, pdi_zl
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (1, 0.0, 52.79, 52.79, 0.0, 0.0, 0.0, 1.0),
        )
        with pytest.raises(sqlite3.IntegrityError):
            conn.execute("DELETE FROM simulation_runs WHERE run_id = ?", (1,))


@pytest.mark.parametrize(
    ("kwargs", "reason"),
    [
        ({"thickness_mm": 4.5}, "invalid sheet thickness"),
        ({"split": "leak"}, "invalid split label"),
        ({"x_final_z0": 1.05}, "conversion above 1.0"),
        ({"x_final_z0": -0.01}, "negative conversion"),
        ({"pdi_final": 0.95}, "PDI below 1.0"),
    ],
)
def test_simulation_runs_rejects_invalid_domain_values(
    kwargs: dict[str, object], reason: str
) -> None:
    with get_connection(":memory:") as conn:
        initialize_database(conn)
        with pytest.raises(sqlite3.IntegrityError, match=r".+"):
            _insert_valid_run(conn, **kwargs)  # type: ignore[arg-type]


def test_simulation_profiles_rejects_physical_and_strict_type_violations() -> None:
    with get_connection(":memory:") as conn:
        initialize_database(conn)
        _insert_valid_run(conn, run_id=0)

        # Conversion > 1.0
        with pytest.raises(sqlite3.IntegrityError):
            conn.execute(
                """
                INSERT INTO simulation_profiles (
                    run_id, time_min, temp_z0_c, temp_zl_c,
                    conversion_z0, conversion_zl, mw_zl_kda, pdi_zl
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (0, 10.0, 55.0, 56.0, 1.2, 0.5, 1.0, 2.0),
            )

        # PDI < 1.0
        with pytest.raises(sqlite3.IntegrityError):
            conn.execute(
                """
                INSERT INTO simulation_profiles (
                    run_id, time_min, temp_z0_c, temp_zl_c,
                    conversion_z0, conversion_zl, mw_zl_kda, pdi_zl
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (0, 10.0, 55.0, 56.0, 0.5, 0.5, 1.0, 0.8),
            )

        # STRICT table rejects text inside REAL column
        with pytest.raises(sqlite3.IntegrityError):
            conn.execute(
                """
                INSERT INTO simulation_profiles (
                    run_id, time_min, temp_z0_c, temp_zl_c,
                    conversion_z0, conversion_zl, mw_zl_kda, pdi_zl
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (0, 10.0, "not-a-number", 56.0, 0.5, 0.5, 1.0, 1.5),
            )


def test_experimental_records_enforces_uniqueness() -> None:
    with get_connection(":memory:") as conn:
        initialize_database(conn)
        row = (3.0, "z0", 0.0, 23.0, "Rivera-Toledo et al. (2006)")
        conn.execute(
            """
            INSERT INTO experimental_records (
                thickness_mm, axial_position, time_min, temp_c, source_citation
            ) VALUES (?, ?, ?, ?, ?)
            """,
            row,
        )
        with pytest.raises(sqlite3.IntegrityError):
            conn.execute(
                """
                INSERT INTO experimental_records (
                    thickness_mm, axial_position, time_min, temp_c, source_citation
                ) VALUES (?, ?, ?, ?, ?)
                """,
                row,
            )


def test_schema_rejects_infinite_floats_on_direct_sql_insert() -> None:
    with get_connection(":memory:") as conn:
        initialize_database(conn)
        with pytest.raises(sqlite3.IntegrityError):
            _insert_valid_run(conn, run_id=10, pdi_final=float("inf"))

        _insert_valid_run(conn, run_id=0)
        with pytest.raises(sqlite3.IntegrityError):
            conn.execute(
                """
                INSERT INTO simulation_profiles (
                    run_id, time_min, temp_z0_c, temp_zl_c,
                    conversion_z0, conversion_zl, mw_zl_kda, pdi_zl
                ) VALUES (?, ?, 1e999, ?, ?, ?, ?, ?)
                """,
                (0, 10.0, 56.0, 0.5, 0.5, 100.0, 1.5),
            )

        with pytest.raises(sqlite3.IntegrityError):
            conn.execute(
                """
                INSERT INTO experimental_records (
                    thickness_mm, axial_position, time_min, temp_c, source_citation
                ) VALUES (3.0, 'z0', 0.0, 1e999, 'Rivera-Toledo et al. (2006)')
                """
            )
