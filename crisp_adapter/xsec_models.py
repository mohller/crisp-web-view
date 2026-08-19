"""Shared cross-section model registry. Cross_Section_Model instances are
expensive enough to be worth building at most once per process (CRPropa3-data
downloads a table on first use; even the local ones parse real data files),
and both Panel 1 (Cross-Section Explorer, plain .cross_section() queries) and
Panel 3 (Cosmic Journey Simulator, builds an InteractionCore from the same
instance) query the same named models. Centralizing the builder + cache here
means switching between panels never rebuilds or re-downloads a model the
other panel already built -- there is exactly one PSB_model(), one
SimProp_model(), one CRPropa_model() per process, shared by both.
"""

from __future__ import annotations

import streamlit as st

from crisp.data_download import fetch_crpropa_tables
from crisp.photonuclear_cross_sections import CRPropa_model, GDR_atlas, PSB_model, SimProp_model

GDR_ATLAS = "GDR Atlas"


# CRPropa3-data ships several table variants (see fetch_crpropa_tables'
# `tables` default); Talys 1.8 (Khan) is the one CRPropa itself defaults to
# for photodisintegration, so it's the only one fetched here. Downloaded
# lazily on first use (~179 nuclei, small) and cached under
# ~/.cache/crisp/ by crisp itself -- fetch_crpropa_tables no-ops if already
# present, so this is fast on every call after the first.
def _build_crpropa_model():
    tables_root = fetch_crpropa_tables(tables=["PD_Talys1.8_Khan"], verbose=False)
    return CRPropa_model(path=tables_root + "PD_Talys1.8_Khan/")


MODEL_BUILDERS = {
    GDR_ATLAS: GDR_atlas,
    "PSB (1976)": PSB_model,
    "SimProp": SimProp_model,
    "CRPropa3-data (Talys 1.8)": _build_crpropa_model,
}


@st.cache_resource(show_spinner="Loading cross-section model...")
def build_model(model_name: str):
    """Construct one cross-section model instance, cached for the process
    lifetime and shared by every panel that queries this model name."""
    return MODEL_BUILDERS[model_name]()
