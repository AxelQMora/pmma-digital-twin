"""Pilot-plant experimental records and thermophysical backend metadata.

Experimental temperature data (134 records) originate from:
Rivera-Toledo et al. (2006), Industrial & Engineering Chemistry Research,
45(25), 8539-8553. DOI: 10.1021/ie060206u.
"""

from __future__ import annotations

from dataclasses import dataclass

EXPERIMENTAL_SOURCE_CITATION = (
    "Rivera-Toledo et al. (2006), Ind. Eng. Chem. Res. 45(25), 8539-8553 (DOI: 10.1021/ie060206u)"
)

# Sheet A: 3.0 mm thickness (33 time points, 0 to 240 min)
_TIMES_3MM: tuple[float, ...] = (
    0.0,
    7.5,
    15.0,
    22.5,
    30.0,
    37.5,
    45.0,
    52.5,
    60.0,
    67.5,
    75.0,
    82.5,
    90.0,
    97.5,
    105.0,
    112.5,
    120.0,
    127.5,
    135.0,
    142.5,
    150.0,
    157.5,
    165.0,
    172.5,
    180.0,
    187.5,
    195.0,
    202.5,
    210.0,
    217.5,
    225.0,
    232.5,
    240.0,
)
_TEMP_3MM_Z0: tuple[float, ...] = (
    23.0,
    32.0,
    40.0,
    45.0,
    49.0,
    50.0,
    51.0,
    51.0,
    51.0,
    51.0,
    51.0,
    52.0,
    52.0,
    52.0,
    52.0,
    52.0,
    52.0,
    52.0,
    52.0,
    52.0,
    53.0,
    53.0,
    54.0,
    55.0,
    56.0,
    57.0,
    57.0,
    54.0,
    53.0,
    52.0,
    51.0,
    51.0,
    51.0,
)
_TEMP_3MM_ZL: tuple[float, ...] = (
    23.0,
    32.0,
    38.0,
    43.0,
    48.0,
    50.0,
    51.0,
    52.0,
    52.0,
    53.0,
    53.0,
    53.0,
    54.0,
    54.0,
    54.0,
    54.0,
    55.0,
    55.0,
    56.0,
    58.0,
    62.0,
    76.0,
    76.0,
    64.0,
    59.0,
    56.0,
    54.0,
    53.0,
    52.0,
    52.0,
    51.0,
    51.0,
    51.0,
)

# Sheet B: 6.0 mm thickness (34 time points, 0 to 240 min including peak at 166.0 min)
_TIMES_6MM: tuple[float, ...] = (
    0.0,
    7.5,
    15.0,
    22.5,
    30.0,
    37.5,
    45.0,
    52.5,
    60.0,
    67.5,
    75.0,
    82.5,
    90.0,
    97.5,
    105.0,
    112.5,
    120.0,
    127.5,
    135.0,
    142.5,
    150.0,
    157.5,
    165.0,
    166.0,
    172.5,
    180.0,
    187.5,
    195.0,
    202.5,
    210.0,
    217.5,
    225.0,
    232.5,
    240.0,
)
_TEMP_6MM_Z0: tuple[float, ...] = (
    24.0,
    34.0,
    40.0,
    43.0,
    48.0,
    51.0,
    52.0,
    52.0,
    52.0,
    52.0,
    52.0,
    52.0,
    53.0,
    53.0,
    53.0,
    53.0,
    53.0,
    54.0,
    54.0,
    56.0,
    58.0,
    65.0,
    73.0,
    74.0,
    63.0,
    56.0,
    53.0,
    52.0,
    51.0,
    51.0,
    51.0,
    51.0,
    51.0,
    51.0,
)
_TEMP_6MM_ZL: tuple[float, ...] = (
    23.0,
    32.0,
    38.0,
    43.0,
    48.0,
    50.0,
    51.0,
    52.0,
    52.0,
    53.0,
    53.0,
    53.0,
    54.0,
    54.0,
    54.0,
    54.0,
    55.0,
    55.0,
    56.0,
    58.0,
    62.0,
    76.0,
    93.0,
    76.0,
    64.0,
    59.0,
    56.0,
    54.0,
    53.0,
    52.0,
    52.0,
    51.0,
    51.0,
    51.0,
)


@dataclass(frozen=True)
class ThermophysicalBackendRecord:
    """Metadata row describing a decoupled thermophysical closure backend (ADR-003)."""

    backend_id: str
    display_name: str
    availability: str
    license_policy: str
    description: str
    source_reference: str


THERMOPHYSICAL_BACKENDS: tuple[ThermophysicalBackendRecord, ...] = (
    ThermophysicalBackendRecord(
        backend_id="open_literature",
        display_name="Open-Literature MMA/PMMA Correlations",
        availability="public_default",
        license_policy="MIT (publicly redistributable)",
        description=(
            "Self-contained open-literature correlations for MMA/PMMA density, heat capacity, "
            "thermal conductivity, and mixing enthalpy used as the default public backend."
        ),
        source_reference="Rivera-Toledo et al. (2006); Chiu et al. (1983); ADR-003",
    ),
    ThermophysicalBackendRecord(
        backend_id="local_tabular_c2",
        display_name="Optional Local Tabular C2 Bicubic Splines (Bring Your Own Table)",
        availability="local_optional",
        license_policy="User-supplied local CSV only (never redistributed in public repo)",
        description=(
            "Loads a user-supplied local 69x69 property grid (TEMP, MASSFRAC, RHO, CP, KMX, HMIX) "
            "via C2 bicubic splines to reproduce the exact reference deterministic baseline."
        ),
        source_reference="ADR-003 (excluded proprietary Aspen Plus v14 export)",
    ),
)


def get_experimental_records() -> list[tuple[float, str, float, float, str]]:
    """Return all 134 pilot-plant experimental records as SQL-ready tuples.

    Each tuple follows ``(thickness_mm, axial_position, time_min, temp_c, source_citation)``.
    """
    records: list[tuple[float, str, float, float, str]] = []
    series = (
        (3.0, "z0", _TIMES_3MM, _TEMP_3MM_Z0),
        (3.0, "zL", _TIMES_3MM, _TEMP_3MM_ZL),
        (6.0, "z0", _TIMES_6MM, _TEMP_6MM_Z0),
        (6.0, "zL", _TIMES_6MM, _TEMP_6MM_ZL),
    )
    for thickness_mm, axial_position, times, temps in series:
        for t_min, temp_c in zip(times, temps, strict=True):
            records.append(
                (thickness_mm, axial_position, t_min, temp_c, EXPERIMENTAL_SOURCE_CITATION)
            )
    return records
