"""Adapter for Panel 1 (Cross-Section Explorer). The only module that imports
crisp.photonuclear_cross_sections — screens/cross_sections.py never touches
crisp directly.
"""

from __future__ import annotations

import numpy as np
import streamlit as st

from crisp.photonuclear_cross_sections import GDR_atlas, PSB_model, SimProp_model

from crisp_adapter.nuclides import curate_nuclide_list

MODEL_BUILDERS = {
    "GDR Atlas": GDR_atlas,
    "PSB (1976)": PSB_model,
    "SimProp": SimProp_model,
}

# Photon energy grid for the plotted curves, in MeV (giant dipole resonances
# for light-to-iron-group nuclei sit in the ~5-30 MeV range).
EPS_GRID_MEV = np.logspace(np.log10(1.0), np.log10(150.0), 200)


@st.cache_resource(show_spinner=False)
def build_model(model_name: str):
    """Construct one cross-section model instance, cached for the process lifetime."""
    return MODEL_BUILDERS[model_name]()


@st.cache_data(show_spinner=False)
def available_nuclides(model_name: str) -> list[tuple[int, int]]:
    model = build_model(model_name)
    return curate_nuclide_list(model.nuclei)


@st.cache_data(show_spinner=False)
def query_cross_section(model_name: str, z: int, a: int) -> tuple[np.ndarray, np.ndarray]:
    """Returns (eps_MeV, sigma_mb) for one model/nuclide pair."""
    model = build_model(model_name)
    sigma = model.cross_section(EPS_GRID_MEV, z, a)
    return EPS_GRID_MEV, np.asarray(sigma, dtype=float)
