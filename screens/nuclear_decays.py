import streamlit as st

from crisp_adapter import decays
from crisp_adapter.nuclides import PRESET_NUCLIDES, nuclide_label, nuclide_option_label
from screens.widgets import nuclide_picker
from viz.decay_plots import branching_figure, segre_chart_figure

DEFAULT_UNSTABLE = (3, 8)  # Li-8: short-lived, visually clear branching


def _format_time(seconds: float) -> str:
    if seconds < 1e-6:
        return f"{seconds * 1e9:.2f} ns"
    if seconds < 1:
        return f"{seconds * 1e3:.2f} ms"
    if seconds < 60:
        return f"{seconds:.2f} s"
    if seconds < 3600:
        return f"{seconds / 60:.2f} min"
    if seconds < 86400 * 365:
        return f"{seconds / 86400:.2f} days"
    return f"{seconds / (86400 * 365.25):.3g} years"


def render():
    st.title(":material/orbit: Nuclear Decay Explorer")
    st.markdown("Which nuclei are radioactive, and what do they turn into?")

    with st.expander("Physics behind this panel"):
        st.markdown(
            r"""
An unstable nuclide decays with a fixed mean lifetime $\tau$: the surviving
fraction falls as $N(t) = N_0\, e^{-t/\tau}$, and the tabulated **half-life**
is $t_{1/2} = \tau \ln 2$. Many nuclides have several competing decay
channels (β⁻, β⁺/EC, α, spontaneous fission...); each one's share is its
**branching ratio**. This panel reads that data straight from the nubase
compilation bundled with `crisp`, the same table
[`InteractionCore`](https://leonel-morejon.org/crisp/crisp.html) uses
internally to resolve decay chains during propagation.
            """
        )

    selectable = decays.get_selectable_nuclides()
    stable = set(decays.get_stable_species())

    st.session_state.setdefault("decay_nuclide", DEFAULT_UNSTABLE)

    st.markdown("**Pick a nuclide**")
    preset_cols = st.columns(len(PRESET_NUCLIDES) + 1)
    for col, (pz, pa) in zip(preset_cols, PRESET_NUCLIDES):
        with col:
            if st.button(nuclide_option_label(pz, pa), key=f"decay_preset_{pz}_{pa}", width="stretch"):
                st.session_state["decay_nuclide"] = (pz, pa)
    with preset_cols[-1]:
        if st.button(nuclide_option_label(*DEFAULT_UNSTABLE), key="decay_preset_li8", width="stretch"):
            st.session_state["decay_nuclide"] = DEFAULT_UNSTABLE

    z, a = nuclide_picker("Or pick any nuclide", selectable, key="decay_nuclide")
    selected = (z, a)

    info = decays.lookup_nuclide(z, a)

    col_stats, col_chart = st.columns([1, 2])
    with col_stats:
        st.metric("Nuclide", nuclide_label(z, a))
        if info.is_stable:
            st.metric("Status", "Stable")
        else:
            st.metric("Half-life", _format_time(info.half_life_s))
            st.metric("Mean lifetime τ", _format_time(info.decay_time_s))
    with col_chart:
        st.plotly_chart(branching_figure(info), width="stretch")

    # width="content", not "stretch": the figure's own width/height (set in
    # viz/decay_plots.py via equal_aspect_grid_size) already matches the
    # data's aspect ratio, so stretching it to fill the container would
    # just reintroduce the empty-gutter padding that sizing was meant to avoid.
    st.plotly_chart(segre_chart_figure(selectable, stable, selected), width="content")
