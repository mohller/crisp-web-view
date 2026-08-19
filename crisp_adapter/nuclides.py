"""Nuclide bookkeeping shared by every demo page: element symbols, labels,
and the curated preset list. No `crisp` import here — this is pure lookup data.
"""

from __future__ import annotations

# Element symbols for Z = 0..30 (neutron through zinc). This intentionally
# stops well short of the Z range some crisp models report (e.g. GDR_atlas
# goes up to Z=136 from systematics extrapolation) — the showcase only
# picks nuclides in this physically-curated range.
ELEMENT_SYMBOLS: dict[int, str] = {
    0: "n", 1: "H", 2: "He", 3: "Li", 4: "Be", 5: "B", 6: "C", 7: "N",
    8: "O", 9: "F", 10: "Ne", 11: "Na", 12: "Mg", 13: "Al", 14: "Si",
    15: "P", 16: "S", 17: "Cl", 18: "Ar", 19: "K", 20: "Ca", 21: "Sc",
    22: "Ti", 23: "V", 24: "Cr", 25: "Mn", 26: "Fe", 27: "Co", 28: "Ni",
    29: "Cu", 30: "Zn",
}

MAX_CURATED_Z = 30

_SUPERSCRIPT_DIGITS = str.maketrans("0123456789", "⁰¹²³⁴⁵⁶⁷⁸⁹")


def nuclide_label(z: int, a: int) -> str:
    """e.g. (26, 56) -> '⁵⁶Fe'."""
    symbol = ELEMENT_SYMBOLS.get(z, f"Z{z}")
    return f"{str(a).translate(_SUPERSCRIPT_DIGITS)}{symbol}"


def nuclide_option_label(z: int, a: int) -> str:
    """Longer label for selectbox options, e.g. '⁵⁶Fe (Z=26, A=56)'."""
    return f"{nuclide_label(z, a)}  (Z={z}, A={a})"


# Cosmic-ray-relevant presets shown as quick-pick buttons on every demo.
PRESET_NUCLIDES: list[tuple[int, int]] = [
    (1, 1),   # proton
    (2, 4),   # helium-4 (alpha)
    (7, 14),  # nitrogen-14
    (26, 56),  # iron-56
]

DEFAULT_NUCLIDE: tuple[int, int] = (26, 56)


def curate_nuclide_list(nuclei: list[tuple[int, int]], max_z: int = MAX_CURATED_Z) -> list[tuple[int, int]]:
    """Restrict a raw model.nuclei list to the physically-curated Z range and sort it."""
    curated = [(z, a) for z, a in nuclei if 1 <= z <= max_z]
    return sorted(set(curated))
