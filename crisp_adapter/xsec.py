"""Adapter for Panel 1 (Cross-Section Explorer). screens/cross_sections.py
never touches crisp directly. Model construction itself lives in
crisp_adapter/xsec_models.py, shared with Panel 3 -- see that module's
docstring for why.
"""

from __future__ import annotations

import numpy as np
import streamlit as st

from crisp.photonuclear_cross_sections import energy_weight_sigma

from crisp_adapter.nuclides import curate_nuclide_list
from crisp_adapter.xsec_models import MODEL_BUILDERS, build_model

# Photon energy grid for the plotted curves, in MeV (giant dipole resonances
# for light-to-iron-group nuclei sit in the ~5-30 MeV range).
EPS_GRID_MEV = np.logspace(np.log10(1.0), np.log10(150.0), 200)


@st.cache_data(show_spinner=False)
def available_nuclides(model_name: str) -> list[tuple[int, int]]:
    model = build_model(model_name)
    return curate_nuclide_list(model.nuclei)


@st.cache_data(show_spinner=False)
def query_cross_section(model_name: str, z: int, a: int, weighted: bool = False) -> tuple[np.ndarray, np.ndarray]:
    """Returns (eps_MeV, sigma_mb) for one model/nuclide pair.

    weighted=True returns the energy-weighted cumulative cross section
    g(y) = (2/y^2) int_0^y y' sigma(y') dy' instead of the raw sigma(eps) --
    crisp's own `energy_weight_sigma` transform, the actual integrand
    `interaction_rates.compute_rates` folds against an isotropic photon
    field to get the interaction rate (see the method paper). It's not
    just a cosmetic rescaling: the transform is cumulative in energy, so
    it reshapes the curve rather than only stretching its y-axis.
    """
    model = build_model(model_name)
    sigma = np.asarray(model.cross_section(EPS_GRID_MEV, z, a), dtype=float)
    if weighted:
        sigma = energy_weight_sigma(sigma, EPS_GRID_MEV)[0]
    return EPS_GRID_MEV, sigma
