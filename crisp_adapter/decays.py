"""Adapter for Panel 2 (Nuclear Decay Explorer). The only module that imports
crisp.data.nucleardecays / crisp.core's nuclide-id helpers for decay lookups.
"""

from __future__ import annotations

from dataclasses import dataclass

import streamlit as st

from crisp.core import get_ZA, get_nucid
from crisp.data.nucleardecays import NuclearDataTable

from crisp_adapter.nuclides import curate_nuclide_list

MAX_MASS_NUMBER = 60


@dataclass
class DecayChannel:
    branching_ratio: float
    daughter: tuple[int, int] | None  # None if the channel has no tracked daughter (pure beta/etc.)


@dataclass
class DecayInfo:
    z: int
    a: int
    is_stable: bool
    decay_time_s: float | None  # mean lifetime (seconds); None if stable
    half_life_s: float | None
    channels: list[DecayChannel]


@st.cache_resource(show_spinner=False)
def get_decay_table() -> dict:
    """Builds the nubase-derived decay table once per process."""
    return NuclearDataTable().prepare_decay_table()


@st.cache_data(show_spinner=False)
def get_stable_species(max_mass: int = MAX_MASS_NUMBER) -> list[tuple[int, int]]:
    return curate_nuclide_list(NuclearDataTable().get_stable_species(Amax=max_mass))


@st.cache_data(show_spinner=False)
def get_tracked_nuclides(max_mass: int = MAX_MASS_NUMBER) -> list[tuple[int, int]]:
    """All (Z, A) pairs present in the decay table (i.e. unstable ones), curated
    to a sane display range. Stable nuclides have no entry in this table at all
    -- use get_selectable_nuclides() for a picker that needs both.
    """
    table = get_decay_table()
    pairs = [get_ZA(nucid) for nucid in table]
    pairs = [(z, a) for z, a in pairs if a <= max_mass]
    return curate_nuclide_list(pairs)


@st.cache_data(show_spinner=False)
def get_selectable_nuclides(max_mass: int = MAX_MASS_NUMBER) -> list[tuple[int, int]]:
    """Unstable (tracked) + stable nuclides together -- the full universe a
    nuclide picker should offer, since a stable pick (e.g. Fe-56) is itself
    a meaningful answer ("no decay channels") rather than an invalid one.
    """
    return curate_nuclide_list(
        get_tracked_nuclides(max_mass) + get_stable_species(max_mass)
    )


def lookup_nuclide(z: int, a: int) -> DecayInfo:
    table = get_decay_table()
    nucid = get_nucid((z, a))
    entry = table.get(nucid)

    if entry is None:
        return DecayInfo(z=z, a=a, is_stable=True, decay_time_s=None, half_life_s=None, channels=[])

    channels = []
    for row in entry["channels"]:
        branching_ratio = row[0]
        daughter_ids = [d for d in row[1:] if d != -1]
        daughter = get_ZA(daughter_ids[0]) if daughter_ids else None
        channels.append(DecayChannel(branching_ratio=branching_ratio, daughter=daughter))

    decay_time = float(entry["decay_time"])
    return DecayInfo(
        z=z, a=a, is_stable=False,
        decay_time_s=decay_time,
        half_life_s=decay_time * 0.6931471805599453,  # ln(2)
        channels=channels,
    )
