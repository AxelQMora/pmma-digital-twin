"""Unit and security tests for ReactorRepository parameterized queries."""

from __future__ import annotations

from contextlib import closing
from pathlib import Path

import numpy as np
import pytest

from pmma_digital_twin.db import ReactorRepository, get_connection

_LOCAL_DB_PATH = Path("data/processed/pmma_reactor.db")


def test_get_runs_supports_split_thickness_and_operating_ranges(
    sample_repo: ReactorRepository,
) -> None:
    all_runs = sample_repo.get_runs()
    assert len(all_runs) == 2

    train_3mm = sample_repo.get_runs(split="train", thickness_mm=3.0)
    assert train_3mm["run_id"].tolist() == [0]

    control_range = sample_repo.get_runs(
        t0_range=(20.0, 30.0),
        i0_range=(0.02, 0.03),
        ta_in_range=(50.0, 51.0),
    )
    assert control_range["run_id"].tolist() == [1]


def test_get_profile_returns_ordered_time_series(sample_repo: ReactorRepository) -> None:
    profile = sample_repo.get_profile(0)
    assert profile["time_min"].tolist() == [0.0, 120.0, 240.0]
    assert list(profile.columns) == [
        "run_id",
        "time_min",
        "temp_z0_c",
        "temp_zl_c",
        "conversion_z0",
        "conversion_zl",
        "mw_zl_kda",
        "pdi_zl",
    ]


def test_get_experimental_records_and_backends(sample_repo: ReactorRepository) -> None:
    assert len(sample_repo.get_experimental_records()) == 134
    assert len(sample_repo.get_experimental_records(thickness_mm=3.0)) == 66
    assert len(sample_repo.get_experimental_records(thickness_mm=6.0)) == 68
    assert len(sample_repo.get_experimental_records(thickness_mm=3.0, axial_position="z0")) == 33

    backends = sample_repo.get_thermophysical_backends()
    assert set(backends["backend_id"]) == {"open_literature", "local_tabular_c2"}


def test_split_summary_and_leakage_detection(sample_repo: ReactorRepository) -> None:
    summary = sample_repo.get_split_summary()
    assert summary["run_count"].sum() == 2
    assert sample_repo.find_split_leakage_conditions() == []

    # Inject a synthetic split leak sharing condition_id=0 across train and test.
    with closing(get_connection(sample_repo.db_path)) as conn:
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
                99,
                0,
                "test",
                "optimized",
                6.0,
                52.79,
                0.0363,
                50.63,
                98.0,
                82.0,
                87.0,
                88.0,
                6.0,
                0.93,
                0.96,
                1.05,
                8.0,
            ),
        )
        conn.commit()

    assert sample_repo.find_split_leakage_conditions() == [0]


@pytest.mark.parametrize(
    "payload",
    [
        "' OR '1'='1",
        "train'; DROP TABLE simulation_runs; --",
        "train UNION SELECT * FROM experimental_records --",
        "trani",
    ],
)
def test_sql_injection_and_typo_payloads_are_rejected_without_harm(
    sample_repo: ReactorRepository, payload: str
) -> None:
    with pytest.raises(ValueError, match="Invalid split"):
        sample_repo.get_runs(split=payload)

    with pytest.raises(ValueError, match="Invalid axial_position"):
        sample_repo.get_experimental_records(axial_position=payload)

    # Confirm the database was completely untouched.
    assert len(sample_repo.get_runs()) == 2
    assert len(sample_repo.get_experimental_records()) == 134


@pytest.mark.parametrize(
    "invalid_kwargs",
    [
        {"thickness_mm": 4.5},
        {"thickness_mm": "3.0"},
        {"thickness_mm": True},
        {"split": ["train"]},
        {"t0_range": (70.0, 20.0)},
        {"t0_range": (False, True)},
        {"t0_range": ("20", "70")},
        {"t0_range": (20.0,)},
        {"t0_range": (20.0, 30.0, 40.0)},
        {"i0_range": (float("nan"), 0.05)},
        {"ta_in_range": (40.0, float("inf"))},
    ],
)
def test_get_runs_rejects_invalid_numeric_filters(
    sample_repo: ReactorRepository, invalid_kwargs: dict[str, object]
) -> None:
    with pytest.raises(ValueError):
        sample_repo.get_runs(**invalid_kwargs)  # type: ignore[arg-type]


def test_repository_read_only_does_not_create_missing_database(tmp_path: Path) -> None:
    missing_dir = tmp_path / "ghost_dir"
    missing_db = missing_dir / "does_not_exist.db"
    repo = ReactorRepository(missing_db)

    with pytest.raises(FileNotFoundError):
        repo.get_runs()

    assert not missing_db.exists()
    assert not missing_dir.exists()


@pytest.mark.parametrize("bad_run_id", [-1, True, "0"])
def test_get_profile_rejects_invalid_run_id(
    sample_repo: ReactorRepository, bad_run_id: object
) -> None:
    with pytest.raises(ValueError, match="non-negative integer"):
        sample_repo.get_profile(bad_run_id)  # type: ignore[arg-type]


def test_sample_profiles_satisfy_conversion_monotonicity(sample_repo: ReactorRepository) -> None:
    for run_id in sample_repo.get_runs()["run_id"].tolist():
        profile = sample_repo.get_profile(int(run_id))
        assert np.all(np.diff(profile["conversion_z0"].to_numpy()) >= 0.0)
        assert np.all(np.diff(profile["conversion_zl"].to_numpy()) >= 0.0)


@pytest.mark.skipif(
    not _LOCAL_DB_PATH.exists(),
    reason="Local generated pmma_reactor.db is gitignored and not required in CI.",
)
def test_real_database_physical_invariants_and_zero_leakage() -> None:
    repo = ReactorRepository(_LOCAL_DB_PATH)
    runs = repo.get_runs()
    assert len(runs) == 360
    assert repo.find_split_leakage_conditions() == []
    assert len(repo.get_experimental_records()) == 134
    assert len(repo.get_thermophysical_backends()) == 2

    with closing(get_connection(_LOCAL_DB_PATH, read_only=True)) as conn:
        assert conn.execute("PRAGMA integrity_check;").fetchone()[0] == "ok"
        assert conn.execute("PRAGMA foreign_key_check;").fetchall() == []
        total_profiles = conn.execute("SELECT COUNT(*) FROM simulation_profiles;").fetchone()[0]
        assert total_profiles == 360 * 241

    for row in runs.itertuples(index=False):
        profile = repo.get_profile(int(row.run_id))
        assert len(profile) == 241
        assert np.all(np.diff(profile["conversion_z0"].to_numpy()) >= 0.0)
        assert np.all(np.diff(profile["conversion_zl"].to_numpy()) >= 0.0)
        assert float(profile["pdi_zl"].min()) >= 1.0
        # Thermal lower bound with 0.01 C tolerance for 2-decimal CSV rounding of T0_C / Ta_in_C.
        t_min_bound = min(float(row.t0_c), float(row.ta_in_c)) - 0.01
        assert float(profile["temp_z0_c"].min()) >= t_min_bound
        assert float(profile["temp_zl_c"].min()) >= t_min_bound
        # Summary mw_final_kda must match final profile Mw in consistent kDa units.
        assert float(row.mw_final_kda) == pytest.approx(
            float(profile["mw_zl_kda"].iloc[-1]), rel=0.0, abs=1e-6
        )
