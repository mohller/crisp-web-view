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
from crisp.photonuclear_cross_sections import (
    CRPropa_model, GDR_atlas, Model_Rack, PSB_model, SimProp_model,
)

GDR_ATLAS = "GDR Atlas"


# CRPropa3-data's Talys 1.8 (Khan) table alone is missing deuteron, triton,
# He-3 and He-4 entirely (verified directly: none of (1,2), (1,3), (2,3),
# (2,4) are in its .nuclei) -- Talys is a statistical nuclear model and
# doesn't extend down to the lightest nuclei. PD_external supplies exactly
# those, among 10 other light nuclei (A<=12) it shares with Talys.
#
# Model_Rack.cross_section *sums* every member model's contribution for a
# shared nucleus rather than picking one, so combining the two tables
# unfiltered would double-count those 10 shared nuclei (verified directly:
# both tables carry independent, non-identical, comparable-magnitude cross
# sections for e.g. B-10 -- not a placeholder/zero overlap). Cross_Section_
# Model's own `filter_nuclei` constructor hook (a (Z, A) -> bool predicate,
# applied while CRPropa_model parses its table) restricts PD_external to
# exactly the 4 nuclei Talys doesn't have, so the rack ends up with zero
# overlap and every nucleus's cross section comes from exactly one source.
def _build_crpropa_model():
    tables_root = fetch_crpropa_tables(tables=["PD_external", "PD_Talys1.8_Khan"], verbose=False)
    talys = CRPropa_model(path=tables_root + "PD_Talys1.8_Khan/")
    talys_nuclei = set(talys.nuclei)
    external = CRPropa_model(
        path=tables_root + "PD_external/", filter_nuclei=lambda nuc: nuc not in talys_nuclei,
    )
    return Model_Rack(models=(external, talys))


MODEL_BUILDERS = {
    GDR_ATLAS: GDR_atlas,
    "PSB (1976)": PSB_model,
    "SimProp": SimProp_model,
    "CRPropa3-data (Talys 1.8 + external)": _build_crpropa_model,
}


@st.cache_resource(show_spinner="Loading cross-section model...")
def build_model(model_name: str):
    """Construct one cross-section model instance, cached for the process
    lifetime and shared by every panel that queries this model name."""
    return MODEL_BUILDERS[model_name]()
