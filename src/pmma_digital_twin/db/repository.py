"""Parameterized read-only SQLite repository with defense-in-depth input validation."""

from __future__ import annotations

import math
from contextlib import closing
from pathlib import Path

import pandas as pd

from pmma_digital_twin.db.connection import get_connection

VALID_SPLITS: frozenset[str] = frozenset({"train", "val", "test", "control"})
VALID_THICKNESSES: frozenset[float] = frozenset({3.0, 6.0})
VALID_AXIAL_POSITIONS: frozenset[str] = frozenset({"z0", "zL"})

_SELECT_RUNS_SQL = """
SELECT
    run_id, condition_id, split, calibration_mode, thickness_mm,
    t0_c, i0_mol_l, ta_in_c,
    t_peak_z0_min, temp_peak_z0_c, t_peak_zl_min, temp_peak_zl_c,
    delta_t_peak_c, x_final_z0, x_final_zl, mw_final_kda, pdi_final
FROM simulation_runs
WHERE (? IS NULL OR split = ?)
  AND (? IS NULL OR thickness_mm = ?)
  AND (? IS NULL OR t0_c >= ?)
  AND (? IS NULL OR t0_c <= ?)
  AND (? IS NULL OR i0_mol_l >= ?)
  AND (? IS NULL OR i0_mol_l <= ?)
  AND (? IS NULL OR ta_in_c >= ?)
  AND (? IS NULL OR ta_in_c <= ?)
ORDER BY run_id ASC;
"""

_SELECT_PROFILE_SQL = """
SELECT
    run_id, time_min, temp_z0_c, temp_zl_c,
    conversion_z0, conversion_zl, mw_zl_kda, pdi_zl
FROM simulation_profiles
WHERE run_id = ?
ORDER BY time_min ASC;
"""

_SELECT_EXPERIMENTAL_SQL = """
SELECT
    record_id, thickness_mm, axial_position, time_min, temp_c, source_citation
FROM experimental_records
WHERE (? IS NULL OR thickness_mm = ?)
  AND (? IS NULL OR axial_position = ?)
ORDER BY thickness_mm ASC, axial_position ASC, time_min ASC;
"""

_SELECT_BACKENDS_SQL = """
SELECT
    backend_id, display_name, availability,
    license_policy, description, source_reference
FROM thermophysical_backends
ORDER BY backend_id ASC;
"""

_SELECT_SPLIT_SUMMARY_SQL = """
SELECT
    split,
    thickness_mm,
    COUNT(*) AS run_count
FROM simulation_runs
GROUP BY split, thickness_mm
ORDER BY split ASC, thickness_mm ASC;
"""

_SELECT_LEAKAGE_SQL = """
SELECT condition_id
FROM simulation_runs
GROUP BY condition_id
HAVING COUNT(DISTINCT split) > 1
ORDER BY condition_id ASC;
"""


def _validate_split(split: str | None) -> str | None:
    if split is None:
        return None
    if not isinstance(split, str) or split not in VALID_SPLITS:
        allowed = ", ".join(sorted(VALID_SPLITS))
        raise ValueError(f"Invalid split {split!r}. Allowed values: {allowed}.")
    return split


def _validate_thickness(thickness_mm: float | None) -> float | None:
    if thickness_mm is None:
        return None
    if (
        isinstance(thickness_mm, bool)
        or not isinstance(thickness_mm, (int, float))
        or float(thickness_mm) not in VALID_THICKNESSES
    ):
        allowed = ", ".join(str(v) for v in sorted(VALID_THICKNESSES))
        raise ValueError(f"Invalid thickness_mm {thickness_mm!r}. Allowed values: {allowed}.")
    return float(thickness_mm)


def _validate_axial_position(axial_position: str | None) -> str | None:
    if axial_position is None:
        return None
    if not isinstance(axial_position, str) or axial_position not in VALID_AXIAL_POSITIONS:
        allowed = ", ".join(sorted(VALID_AXIAL_POSITIONS))
        raise ValueError(
            f"Invalid axial_position {axial_position!r}. Allowed values: {allowed}."
        )
    return axial_position


def _validate_range(
    bounds: tuple[float, float] | None, field_name: str
) -> tuple[float | None, float | None]:
    if bounds is None:
        return (None, None)
    if not isinstance(bounds, (tuple, list)) or len(bounds) != 2:
        raise ValueError(f"{field_name} must be a 2-element (min, max) tuple, got {bounds!r}.")
    low, high = bounds
    if (
        isinstance(low, bool)
        or isinstance(high, bool)
        or not isinstance(low, (int, float))
        or not isinstance(high, (int, float))
    ):
        raise ValueError(f"{field_name} bounds must be real numbers, got {bounds!r}.")
    if not (math.isfinite(low) and math.isfinite(high)):
        raise ValueError(f"{field_name} bounds must be finite numbers, got {bounds!r}.")
    if low > high:
        raise ValueError(f"{field_name} lower bound ({low}) cannot exceed upper bound ({high}).")
    return (float(low), float(high))


class ReactorRepository:
    """Read-only repository exposing parameterized SQLite queries as pandas DataFrames."""

    def __init__(self, db_path: str | Path) -> None:
        self._db_path = Path(db_path)

    @property
    def db_path(self) -> Path:
        """Return the configured SQLite database path."""
        return self._db_path

    def get_runs(
        self,
        *,
        split: str | None = None,
        thickness_mm: float | None = None,
        t0_range: tuple[float, float] | None = None,
        i0_range: tuple[float, float] | None = None,
        ta_in_range: tuple[float, float] | None = None,
    ) -> pd.DataFrame:
        """Query simulation runs with allowlist validation and parameterized SQL."""
        split_val = _validate_split(split)
        thickness_val = _validate_thickness(thickness_mm)

        t0_min, t0_max = _validate_range(t0_range, "t0_range")
        i0_min, i0_max = _validate_range(i0_range, "i0_range")
        ta_min, ta_max = _validate_range(ta_in_range, "ta_in_range")

        params = (
            split_val,
            split_val,
            thickness_val,
            thickness_val,
            t0_min,
            t0_min,
            t0_max,
            t0_max,
            i0_min,
            i0_min,
            i0_max,
            i0_max,
            ta_min,
            ta_min,
            ta_max,
            ta_max,
        )
        with closing(get_connection(self._db_path, read_only=True)) as conn:
            return pd.read_sql_query(_SELECT_RUNS_SQL, conn, params=params)

    def get_profile(self, run_id: int) -> pd.DataFrame:
        """Return the deterministic time-series profile for a single ``run_id``."""
        if isinstance(run_id, bool) or not isinstance(run_id, int) or run_id < 0:
            raise ValueError(f"run_id must be a non-negative integer, got {run_id!r}.")
        with closing(get_connection(self._db_path, read_only=True)) as conn:
            return pd.read_sql_query(_SELECT_PROFILE_SQL, conn, params=(run_id,))

    def get_experimental_records(
        self,
        *,
        thickness_mm: float | None = None,
        axial_position: str | None = None,
    ) -> pd.DataFrame:
        """Return pilot-plant experimental temperature records (Rivera-Toledo et al., 2006)."""
        thickness_val = _validate_thickness(thickness_mm)
        axial_val = _validate_axial_position(axial_position)

        params = (thickness_val, thickness_val, axial_val, axial_val)
        with closing(get_connection(self._db_path, read_only=True)) as conn:
            return pd.read_sql_query(_SELECT_EXPERIMENTAL_SQL, conn, params=params)

    def get_thermophysical_backends(self) -> pd.DataFrame:
        """Return metadata for registered thermophysical closure backends (ADR-003)."""
        with closing(get_connection(self._db_path, read_only=True)) as conn:
            return pd.read_sql_query(_SELECT_BACKENDS_SQL, conn)

    def get_split_summary(self) -> pd.DataFrame:
        """Return run counts grouped by split and sheet thickness."""
        with closing(get_connection(self._db_path, read_only=True)) as conn:
            return pd.read_sql_query(_SELECT_SPLIT_SUMMARY_SQL, conn)

    def find_split_leakage_conditions(self) -> list[int]:
        """Return any ``condition_id`` appearing in more than one split (must be empty)."""
        with closing(get_connection(self._db_path, read_only=True)) as conn:
            rows = conn.execute(_SELECT_LEAKAGE_SQL).fetchall()
        return [int(row["condition_id"]) for row in rows]
