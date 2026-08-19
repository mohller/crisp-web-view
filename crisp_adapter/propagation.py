"""Adapter for Panel 3 (Cosmic Journey Simulator). The only module that
imports crisp.core.InteractionCore — screens/propagation.py never touches
crisp directly. Cross-section model construction itself is delegated to
crisp_adapter/xsec_models.py, shared with Panel 1.

Verified interactively against crisp-pypi==0.3.0 (see PLAN.md "Implementation
notes"). Two things this module deliberately gets from the *real* crisp API
rather than approximating:

- The "how far does it get" question is answered by `pdf_boost_range` /
  `cdf_boost_range`, which are the exact hitting-time distribution of "the
  distance L at which the source first becomes a member of a user-chosen
  *absorption* group" -- a proper phase-type PDF/CDF over L, not just an
  instantaneous population fraction. The absorption group is set via
  `get_distribution_parameters(absorption_type=...)`, so both the injected
  (source) and absorbing (target) groups are real crisp concepts, not
  something reimplemented here.
- The distance axis is never a fixed range: for a given source/target/energy,
  a wide coarse CDF scan locates the L-window containing the 0.5%-99.5%
  percentiles of the arrival probability, and only *that* adaptive window is
  used for the actual (fine-resolution) PDF/CDF plot -- see compute_arrival().
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Literal

import numpy as np
import streamlit as st

import crisp.background_photon_models as bpm
from crisp.core import InteractionCore

from crisp_adapter.xsec_models import GDR_ATLAS, MODEL_BUILDERS, build_model

# Reduced boost grid for interactive responsiveness (library default is a
# 201-point grid spanning the same decades; ~2s to build at 60 points vs.
# much longer at full resolution).
WEB_BOOST_GRID = np.logspace(6, 14, 60)

# Very wide net for locating where a given arrival distribution actually
# lives -- 12 decades of distance, since the answer depends enormously on
# energy/source/target and must never clip the real distribution.
COARSE_SEARCH_GRID_MPC = np.logspace(-4, 8, 100)
FINE_GRID_POINTS = 120
SUPPORT_LOW_Q = 0.005
SUPPORT_HIGH_Q = 0.995
SUPPORT_PAD_FACTOR = 3.0  # widen the located window by this much on each side, for visual context
MIN_P_TOTAL = 1e-6  # below this, treat "ever arrives" as effectively never, in the searched range

DEFAULT_ENERGY_EV = 1.0e20
ENERGY_MIN_EV = 1.0e18
ENERGY_MAX_EV = 1.0e22

# Energy at which each preset nuclide crosses ~50% survival by L=100 Mpc,
# found by bisection against propagate() — used to pre-position the energy
# slider to something visually interesting when a preset is picked (the
# disintegration threshold varies a lot by nuclide: light nuclei break apart
# at much lower total energy than iron).
SUGGESTED_ENERGY_EV: dict[tuple[int, int], float] = {
    (1, 1): 1.0e22,  # proton: doesn't photodisintegrate in this model (no GDR channel) --
                      # shown at the slider's max just to make that explicit, not a real threshold
    (2, 4): 1.7e19,
    (7, 14): 4.4e19,
    (26, 56): 1.3e20,
}

# Nuclear (cross-section) models offered for the propagation InteractionCore
# -- everything in the shared registry (crisp_adapter/xsec_models.py) except
# GDR Atlas: it's a fine choice in the Cross-Section Explorer (a plain
# .cross_section() call), but it carries 8,980 nuclei (vs. ~51-179 for the
# rest) and building an InteractionCore from it was measured to still be
# running after 90+ seconds and climbing memory -- far outside interactive
# budget. The other models all build in a few seconds at most.
XSEC_MODEL_BUILDERS = {name: b for name, b in MODEL_BUILDERS.items() if name != GDR_ATLAS}

# Photon background field offered alongside the CMB (always present --
# InteractionCore's own default target_photons). Extragalactic background
# light (EBL) matters physically: it lets photodisintegration proceed at
# energies where CMB alone wouldn't touch a nucleus, because EBL photons
# are far more energetic in the lab frame (~eV, vs. the CMB's ~meV) and so
# need much less Lorentz boost to reach the giant-dipole resonance in the
# nucleus rest frame. Verified this matters in practice: at 3e19 eV, Fe-56
# shows zero photodisintegration out to 1000 Mpc against CMB alone, but a
# CDF already at ~65% by L=100 Mpc once Gilmore12 EBL is added.
EBL_MODEL_SPLINES = {
    "CMB only": None,
    "CMB + EBL (Gilmore 2012)": bpm.eblg_interp,
    "CMB + EBL (Saldaña-López 2021)": bpm.ebls_interp,
    "CMB + EBL (Andrews 2018)": bpm.ebla_interp,
}


def _make_ebl_photon_field(spline):
    """Wraps one of crisp's bundled EBL RectBivariateSpline objects (energy
    in eV, redshift z -> density in eV^-1 m^-3) into the callable
    InteractionCore's target_photons wants: energy in GeV -> density in
    GeV^-1 cm^-3. Always evaluated at z=0 (present-day EBL) -- consistent
    with this whole panel's straight-line, no-redshift propagation model.

    Queries outside the spline's tabulated energy domain return 0 rather
    than letting the spline extrapolate: RectBivariateSpline extrapolation
    is an unbounded polynomial continuation, not a physical estimate, and
    "no EBL photons beyond what was measured" is the honest default.
    """
    energy_knots = spline.get_knots()[0]
    e_min_ev, e_max_ev = float(energy_knots.min()), float(energy_knots.max())

    def field(eps_gev):
        eps_gev = np.atleast_1d(np.asarray(eps_gev, dtype=float))
        eps_ev = eps_gev * 1e9
        in_domain = (eps_ev >= e_min_ev) & (eps_ev <= e_max_ev)
        density_ev_m3 = np.zeros_like(eps_ev)
        if np.any(in_domain):
            vals = spline(eps_ev[in_domain], np.zeros(int(in_domain.sum())), grid=False)
            density_ev_m3[in_domain] = np.clip(vals, 0.0, None)
        return density_ev_m3 / 1e6 * 1e9  # eV^-1 m^-3 -> GeV^-1 cm^-3

    return field


@dataclass(frozen=True)
class PhysicsConfig:
    """Which nuclear (cross-section) model and photon background field build
    the InteractionCore -- both now user-selectable rather than hardcoded."""
    xsec_model: str = "PSB (1976)"
    ebl_model: str = "CMB only"

    def label(self) -> str:
        return f"{self.xsec_model} · {self.ebl_model}"


DEFAULT_CONFIG = PhysicsConfig()

GroupKind = Literal["species", "mass_range"]


@dataclass(frozen=True)
class GroupSpec:
    """A source or target group: either one specific nuclide, or every
    tracked isobar/isotope with A in [a_min, a_max]."""
    kind: GroupKind
    species: tuple[int, int] | None = None
    mass_range: tuple[int, int] | None = None

    def label(self) -> str:
        from crisp_adapter.nuclides import nuclide_label
        if self.kind == "species":
            return nuclide_label(*self.species)
        a_min, a_max = self.mass_range
        return f"A ∈ [{a_min}, {a_max}]"

    def reference_mass(self) -> int:
        return self.species[1] if self.kind == "species" else self.mass_range[1]

    def to_crisp_group(self, core: InteractionCore, role: Literal["injection", "absorption"]) -> tuple[str, object]:
        """crisp's own get_distribution_parameters is inconsistent about the
        shape it wants for 'only species': injection_type compares with `!=`
        against a bare (Z, A) tuple, but absorption_type checks `not in`
        against a *list* of (Z, A) tuples -- passing a bare tuple there
        silently matches nothing (iterating its two ints, neither of which
        equals a (Z, A) pair) rather than raising, so this distinction is
        load-bearing, not stylistic.
        """
        if self.kind == "species":
            return ("only species", self.species if role == "injection" else [self.species])
        a_min, a_max = self.mass_range
        masses = sorted({a for _, a in core.species if a_min <= a <= a_max})
        return ("only mass", masses)


@dataclass
class ArrivalResult:
    l_grid_mpc: np.ndarray  # (n_L,) -- adaptive window, NOT a fixed range
    pdf: np.ndarray  # (n_L,) probability density of "first arrival at target" vs L
    cdf: np.ndarray  # (n_L,) cumulative arrival probability vs L
    p_total: float  # asymptotic P(ever arrives at target), found from the coarse scan
    source: GroupSpec
    target: GroupSpec


class ArrivalUnavailable(Exception):
    """The chosen source/target pair doesn't define a meaningful hitting-time
    distribution (target doesn't remove anything from the cascade, or the
    probability of ever arriving there is negligible)."""


@st.cache_resource(show_spinner="Building the nuclear cascade transport model...")
def get_core(config: PhysicsConfig = DEFAULT_CONFIG) -> InteractionCore:
    # build_model is itself cached (crisp_adapter/xsec_models.py), so this
    # reuses the exact same model instance the Cross-Section Explorer built
    # (or builds it fresh here if that panel hasn't been visited yet) --
    # never a second download/build of the same named model.
    xsec_model = build_model(config.xsec_model)
    ebl_spline = EBL_MODEL_SPLINES[config.ebl_model]
    target_photons = [bpm.cmb_photon_density_GeVcm3]
    if ebl_spline is not None:
        target_photons.append(_make_ebl_photon_field(ebl_spline))
    return InteractionCore(xsec_model=xsec_model, target_photons=target_photons, boosts=WEB_BOOST_GRID)


@st.cache_data(show_spinner=False)
def available_nuclides(config: PhysicsConfig = DEFAULT_CONFIG) -> list[tuple[int, int]]:
    core = get_core(config)
    return sorted(set(core.species))


def _representative_charge(core: InteractionCore, a: int) -> int:
    """Some Z at mass number `a` to use as a boost-conversion reference for a
    mass-range group -- isobars differ negligibly in mass, so any tracked Z
    at that A is fine. Falls back to the nearest tracked mass if `a` itself
    isn't tracked (e.g. a group upper bound that isn't a real isotope)."""
    candidates = [z for z, aa in core.species if aa == a]
    if candidates:
        return max(candidates)
    all_masses = sorted({aa for _, aa in core.species})
    nearest = min(all_masses, key=lambda x: abs(x - a))
    return max(z for z, aa in core.species if aa == nearest)


@st.cache_data(show_spinner="Solving for the arrival-distance distribution...")
def compute_arrival(
    source: GroupSpec,
    target: GroupSpec,
    energy_ev: float,
    config: PhysicsConfig = DEFAULT_CONFIG,
) -> ArrivalResult:
    """The exact distribution of the distance L at which a nucleus injected
    as `source` first becomes a member of `target`, at a fixed injection
    energy. Raises ArrivalUnavailable if that's not a meaningful question for
    this source/target pair.
    """
    core = get_core(config)

    a_ref = source.reference_mass()
    z_ref = source.species[0] if source.kind == "species" else _representative_charge(core, a_ref)

    alpha_vec, mass_range, true_range, _ = core.get_distribution_parameters(
        mass_lims=(a_ref, 0),
        injection_type=source.to_crisp_group(core, "injection"),
        absorption_type=target.to_crisp_group(core, "absorption"),
    )
    if len(true_range) == 0 or len(true_range) == len(mass_range):
        raise ArrivalUnavailable(
            "That target doesn't remove any species from the source's cascade "
            "(it may be outside its reachable mass range, or not tracked in this model). "
            "Pick a different target."
        )

    # `alpha_vec` restricted to the transient (non-target) states is the mass
    # that actually starts *outside* the target and can have a meaningful
    # "distance until arrival". If the source is entirely contained in the
    # target (e.g. target == source), that restricted mass is ~0 -- crisp's
    # CDF formula then degenerates to a trivial 1 everywhere ("already
    # there"), not a real distribution, so this needs its own check; it is
    # NOT the same condition as the mass_range/true_range check above (that
    # one instead fires when the target removes *nothing*).
    transient_indices = [mass_range.index(i) for i in true_range]
    alpha_transient = float(np.asarray(alpha_vec)[transient_indices].sum())
    if alpha_transient < 1e-9:
        raise ArrivalUnavailable(
            "The source starts entirely inside the target (they fully overlap), so there's no "
            "meaningful distance-to-arrival distribution when it's already there at L=0. Pick a "
            "target that excludes the source."
        )

    boost = core.boost_of_energy((z_ref, a_ref), energy_ev / 1e9)

    _, cdf_coarse = core.cdf_boost_range(
        COARSE_SEARCH_GRID_MPC, alpha=alpha_vec, mass_range=mass_range, true_range=true_range,
        boost_range=[boost],
    )
    cdf_coarse = np.maximum.accumulate(np.clip(cdf_coarse[0], 0.0, 1.0))
    p_total = float(cdf_coarse[-1])

    if p_total < MIN_P_TOTAL:
        raise ArrivalUnavailable(
            f"At this energy, the probability of ever arriving at that target is negligible "
            f"({p_total:.1e}) even out to {COARSE_SEARCH_GRID_MPC[-1]:,.0f} Mpc. Try a higher "
            f"energy or a target closer in mass to the source."
        )

    lo = np.interp(SUPPORT_LOW_Q * p_total, cdf_coarse, COARSE_SEARCH_GRID_MPC)
    hi = np.interp(SUPPORT_HIGH_Q * p_total, cdf_coarse, COARSE_SEARCH_GRID_MPC)
    lo = max(lo / SUPPORT_PAD_FACTOR, COARSE_SEARCH_GRID_MPC[0])
    hi = min(hi * SUPPORT_PAD_FACTOR, COARSE_SEARCH_GRID_MPC[-1])
    if hi <= lo:
        hi = lo * 1.1 + 1e-6

    l_fine = np.logspace(np.log10(lo), np.log10(hi), FINE_GRID_POINTS)
    _, pdf_fine = core.pdf_boost_range(
        l_fine, alpha=alpha_vec, mass_range=mass_range, true_range=true_range, boost_range=[boost],
    )
    _, cdf_fine = core.cdf_boost_range(
        l_fine, alpha=alpha_vec, mass_range=mass_range, true_range=true_range, boost_range=[boost],
    )

    return ArrivalResult(
        l_grid_mpc=l_fine,
        pdf=np.clip(pdf_fine[0], 0.0, None),
        cdf=np.clip(cdf_fine[0], 0.0, 1.0),
        p_total=p_total,
        source=source,
        target=target,
    )


# --- Composition snapshot (unrelated to the arrival PDF above): a plain,
# no-absorption evolution of every tracked species vs L, used only for the
# exploratory "what does the mix look like" breakdown chart and its
# click-to-pick-a-target interaction. ---


@dataclass
class CompositionResult:
    l_grid_mpc: np.ndarray
    species_labels: list[tuple[int, int]]
    evolution: np.ndarray  # (n_L, n_sp)
    escaped: np.ndarray  # (n_L,)

    def nearest_l_index(self, l_mpc: float) -> int:
        return int(np.argmin(np.abs(self.l_grid_mpc - l_mpc)))

    def snapshot_at(self, l_mpc: float) -> tuple[np.ndarray, float]:
        idx = self.nearest_l_index(l_mpc)
        return self.evolution[idx], float(self.escaped[idx])


@st.cache_data(show_spinner="Solving the transport equation...")
def composition(
    z: int, a: int, energy_ev: float, l_grid_mpc: tuple[float, ...],
    config: PhysicsConfig = DEFAULT_CONFIG,
) -> CompositionResult:
    core = get_core(config)
    alpha_vec, mass_range, true_range, _ = core.get_distribution_parameters(
        mass_lims=(a, 0), injection_type=("only species", (z, a)), absorption_type=("only mass", []),
    )
    species = [core.species[i] for i in true_range]
    boost = core.boost_of_energy((z, a), energy_ev / 1e9)
    l_grid = np.asarray(l_grid_mpc, dtype=float)
    raw = np.asarray(
        core.species_evolution_boost_range(
            l_grid, alpha=alpha_vec, mass_range=mass_range, true_range=true_range, boost_range=[boost],
        )
    )[0]
    return CompositionResult(
        l_grid_mpc=l_grid, species_labels=species,
        evolution=np.clip(raw[:, :-1], 0.0, 1.0), escaped=np.clip(raw[:, -1], 0.0, 1.0),
    )
