import streamlit as st

from crisp_adapter import xsec
from crisp_adapter.nuclides import DEFAULT_NUCLIDE, PRESET_NUCLIDES, nuclide_option_label
from screens.widgets import nuclide_picker
from viz.xsec_plots import cross_section_figure

MODEL_NAMES = list(xsec.MODEL_BUILDERS.keys())

# GDR Atlas's own .nuclei is a dense theoretical (Z, A) systematics grid --
# up to ~50 isotopes per element within Z<=30, including combinations far
# off the valley of stability -- not a curated set of nuclides worth
# offering in a picker. PSB/SimProp's much smaller, physically-curated
# lists (~54 nuclides total) drive the picker instead; GDR Atlas stays
# selectable as a comparison overlay and is still evaluated at whatever
# nuclide gets picked (its coverage is broad enough to include essentially
# all of PSB/SimProp's nuclides, checked below rather than assumed).
PICKER_MODELS = ["PSB (1976)", "SimProp"]


def render():
    st.title(":material/target: Cross-Section Explorer")
    st.markdown("How photons break nuclei apart.")

    with st.expander("Physics behind this panel"):
        st.markdown(
            r"""
A high-energy photon absorbed by a nucleus can excite a collective
oscillation of protons against neutrons, called the **giant dipole
resonance**, which promptly ejects one or more nucleons:

$$\gamma + (Z, A) \rightarrow (Z', A') + \text{nucleon(s)}$$

Each curve below is a different parametrization of the cross section
$\sigma(\varepsilon)$, the probability of this reaction as a function of
photon energy $\varepsilon$ in the nucleus's rest frame. They broadly
agree on the resonance location but differ in width, tail behavior, and
which nuclides they cover; comparing them is itself informative about
how well-constrained this physics is.

Toggling **energy-weighted** below switches to
$g(\varepsilon) = \frac{2}{\varepsilon^2}\int_0^\varepsilon \varepsilon' \sigma(\varepsilon')\, d\varepsilon'$,
the transform `crisp` actually folds against an isotropic photon field's
energy density to get the interaction rate -- the quantity that matters
for propagation, not just $\sigma(\varepsilon)$ itself.
            """
        )

    nuclide_lists = {name: xsec.available_nuclides(name) for name in MODEL_NAMES}
    pickable = sorted(set().union(*(nuclide_lists[name] for name in PICKER_MODELS)))

    st.session_state.setdefault("xsec_nuclide", DEFAULT_NUCLIDE)

    st.markdown("**Pick a nuclide**")
    preset_cols = st.columns(len(PRESET_NUCLIDES))
    for col, (pz, pa) in zip(preset_cols, PRESET_NUCLIDES):
        if (pz, pa) in pickable:
            with col:
                # Setting the picker's own key *before* it's instantiated is what
                # makes the click actually move the selection (see PLAN.md note on
                # Streamlit's keyed-widget-owns-its-state gotcha).
                if st.button(nuclide_option_label(pz, pa), key=f"xsec_preset_{pz}_{pa}", width="stretch"):
                    st.session_state["xsec_nuclide"] = (pz, pa)

    z, a = nuclide_picker("Or pick any nuclide covered by PSB/SimProp", pickable, key="xsec_nuclide")

    st.markdown("**Compare models**")
    chosen_models = st.multiselect(
        "Cross-section models", options=MODEL_NAMES,
        default=[m for m in MODEL_NAMES if (z, a) in nuclide_lists[m]],
        label_visibility="collapsed",
    )
    weighted = st.checkbox(
        "Energy-weighted (interaction-rate integrand)", key="xsec_weighted",
        help="Shows g(ε) = (2/ε²)∫₀^ε ε′σ(ε′)dε′ instead of the raw cross section -- "
             "see the expander above for what this represents.",
    )

    curves = {}
    for model_name in chosen_models:
        if (z, a) not in nuclide_lists[model_name]:
            st.caption(f"⚠️ {model_name} doesn't cover this nuclide, skipped.")
            continue
        curves[model_name] = xsec.query_cross_section(model_name, z, a, weighted=weighted)

    if curves:
        st.plotly_chart(cross_section_figure(z, a, curves, weighted=weighted), width="stretch")
    else:
        st.info("Pick at least one model that covers this nuclide.")
