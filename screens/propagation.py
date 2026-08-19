import numpy as np
import streamlit as st

from crisp_adapter import propagation as prop
from crisp_adapter.nuclides import PRESET_NUCLIDES, nuclide_option_label
from screens.widgets import nuclide_picker
from viz.propagation_plots import arrival_pdf_figure, composition_nuclide_chart_figure

GROUP_MODES = ["Single nuclide", "Mass range"]


def _group_picker(prefix: str, options: list[tuple[int, int]], max_mass: int) -> prop.GroupSpec:
    """Renders a mode radio + the matching widget (selectbox or two number
    inputs), each bound directly to its own session_state key
    (`{prefix}_mode` / `{prefix}_species` / `{prefix}_mass_min/max`), and
    returns the resulting GroupSpec. Binding widgets to their own keys
    directly -- rather than a separate index/value shadow variable -- is
    what lets an external writer (a preset button, the composition chart's
    click handler) move a widget just by setting that same key *before*
    this function runs; see PLAN.md's note on this Streamlit gotcha.
    """
    mode = st.radio("Mode", GROUP_MODES, key=f"{prefix}_mode", horizontal=True, label_visibility="collapsed")

    if mode == "Single nuclide":
        species = nuclide_picker("Nuclide", options, key=f"{prefix}_species")
        return prop.GroupSpec(kind="species", species=species)

    st.session_state[f"{prefix}_mass_min"] = min(st.session_state.get(f"{prefix}_mass_min", 1), max_mass)
    st.session_state[f"{prefix}_mass_max"] = min(st.session_state.get(f"{prefix}_mass_max", max_mass), max_mass)
    col_min, col_max = st.columns(2)
    with col_min:
        a_min = st.number_input("Min mass number A", min_value=0, max_value=max_mass, key=f"{prefix}_mass_min")
    with col_max:
        a_max = st.number_input("Max mass number A", min_value=0, max_value=max_mass, key=f"{prefix}_mass_max")
    return prop.GroupSpec(kind="mass_range", mass_range=(min(a_min, a_max), max(a_min, a_max)))


def render():
    st.title(":material/rocket_launch: Cosmic Journey Simulator")
    st.markdown(
        "Inject a nucleus at a given energy, pick what you're injecting and what you're watching "
        "for, and see the exact distribution of distances at which the transition happens."
    )

    with st.expander("Physics behind this panel", expanded=False):
        st.markdown(
            r"""
`crisp` solves the nuclear cascade transport equation **exactly**, as a
matrix exponential, rather than by Monte Carlo simulation. Treat leaving
the *source* group and first entering the *target* group as an absorption
event: the distance $L$ at which that happens is a random variable with an
exact probability density

$$f(L) = \boldsymbol{\alpha}\, e^{\Lambda L}\, \boldsymbol{\omega}$$

and cumulative distribution $F(L) = 1 - \boldsymbol{\alpha}\, e^{\Lambda L}\,\mathbf{1}$,
where $\Lambda$ is the transport matrix restricted to everything **outside**
the target (the "transient" states), $\boldsymbol{\alpha}$ is the injected
mix, and $\boldsymbol{\omega}$ is the rate of leaving those transient states
into the target. That's exactly
[`InteractionCore.pdf_boost_range`](https://leonel-morejon.org/crisp/crisp.html)
/ `.cdf_boost_range`, plotted below over a distance window chosen
adaptively per source/target/energy so it always brackets the real
distribution instead of a fixed range that could clip or miss it entirely.

This model propagates in a straight line at fixed energy; it doesn't
include cosmological redshift or adiabatic energy loss over the huge
distances some source/target/energy combinations need, so treat very large
L (beyond roughly the ~14,000 Mpc particle horizon) as illustrating the
interaction physics rather than a literal cosmological prediction.
            """
        )
        st.caption(
            "This demo uses a reduced 60-point boost grid (vs. the library's 201-point research "
            "default) so it stays interactive; see PLAN.md for details."
        )

    st.markdown("**Physics model**")
    col_xsec, col_ebl = st.columns(2)
    with col_xsec:
        xsec_model = st.selectbox(
            "Nuclear (cross-section) model", options=list(prop.XSEC_MODEL_BUILDERS.keys()),
            key="prop_xsec_model",
            help="GDR Atlas (available in the Cross-Section Explorer) isn't offered here: it tracks "
                 "8,980 nuclei and building the full transport model from it takes minutes, not seconds.",
        )
    with col_ebl:
        ebl_model = st.selectbox(
            "Photon background (CMB + EBL)", options=list(prop.EBL_MODEL_SPLINES.keys()),
            key="prop_ebl_model",
            help="The CMB is always present as a target photon field; each EBL option *adds* one of "
                 "three extragalactic background light models on top of it, it doesn't replace the CMB. "
                 "EBL lets photodisintegration proceed at energies where the CMB alone wouldn't touch a "
                 "nucleus, since EBL photons are far more energetic in the lab frame.",
        )
    config = prop.PhysicsConfig(xsec_model=xsec_model, ebl_model=ebl_model)

    all_species = prop.available_nuclides(config)

    st.markdown("**Source (injected)**")
    preset_cols = st.columns(len(PRESET_NUCLIDES))
    for col, (pz, pa) in zip(preset_cols, PRESET_NUCLIDES):
        with col:
            # Every key this touches is set *before* the widget with that key
            # is instantiated later in this same run.
            if st.button(nuclide_option_label(pz, pa), key=f"prop_preset_{pz}_{pa}", width="stretch"):
                st.session_state["prop_energy_slider"] = float(
                    np.log10(prop.SUGGESTED_ENERGY_EV.get((pz, pa), prop.DEFAULT_ENERGY_EV))
                )
                st.session_state["prop_source_mode"] = "Single nuclide"
                st.session_state["prop_source_species"] = (pz, pa)
                st.session_state["prop_target_mode"] = "Mass range"
                st.session_state["prop_target_mass_min"] = 1
                st.session_state["prop_target_mass_max"] = max(pa - 1, 1)

    st.session_state.setdefault("prop_source_mode", "Single nuclide")
    st.session_state.setdefault("prop_source_species", (26, 56))
    st.session_state.setdefault(
        "prop_energy_slider", float(np.log10(prop.SUGGESTED_ENERGY_EV[(26, 56)]))
    )
    source = _group_picker("prop_source", all_species, max(a for _, a in all_species))
    a_ref = source.reference_mass()

    if source.kind == "species":
        st.caption(f"Source: {nuclide_option_label(*source.species)}")
        if source.species == (1, 1):
            st.info(
                "Protons don't undergo photodisintegration (no giant-dipole channel), so this model "
                "shows them as never leaving the source group. Photopion production, which *does* "
                "affect protons at higher energy, isn't part of this demo."
            )
    else:
        st.caption(f"Source: {source.label()}")

    energy_exp = st.slider(
        "Injection energy (log₁₀ eV)",
        min_value=float(np.log10(prop.ENERGY_MIN_EV)),
        max_value=float(np.log10(prop.ENERGY_MAX_EV)),
        step=0.05,
        key="prop_energy_slider",
    )
    energy_ev = 10 ** energy_exp
    st.caption(f"= {energy_ev:.2e} eV")

    st.markdown("**Target (what you're watching for)**")
    st.caption(
        "Pick a nuclide or a mass range to see the exact distribution of distances until the "
        "source first becomes that, or click a bar in the composition chart below to target it directly."
    )
    st.session_state.setdefault("prop_target_mode", "Mass range")
    st.session_state.setdefault("prop_target_species", all_species[0])
    st.session_state.setdefault("prop_target_mass_min", 1)
    st.session_state.setdefault("prop_target_mass_max", max(a_ref - 1, 1))
    target = _group_picker("prop_target", all_species, a_ref)

    try:
        arrival = prop.compute_arrival(source, target, energy_ev, config)
    except prop.ArrivalUnavailable as e:
        st.warning(str(e))
        arrival = None

    if arrival is not None:
        st.plotly_chart(arrival_pdf_figure(arrival), width="stretch")
        snapshot_l_grid = arrival.l_grid_mpc
        default_l = float(np.interp(0.5, arrival.cdf, arrival.l_grid_mpc))
    else:
        snapshot_l_grid = np.logspace(0, 4, 80)
        default_l = 100.0

    st.markdown("**Composition at one distance**")
    st.caption("Independent of the target above: a plain snapshot of the full fragment mix.")
    l_min, l_max = float(snapshot_l_grid[0]), float(snapshot_l_grid[-1])
    # Log-scale slider, not linear: the PDF above spans several decades in L
    # (see compute_arrival's adaptive window), so a linear slider spent
    # almost all its travel on the over-represented long-distance tail and
    # made the short-distance end -- often where most of the actual density
    # sits -- nearly impossible to land on precisely.
    log_l_min, log_l_max = np.log10(l_min), np.log10(l_max)
    default_log_l = float(np.log10(np.clip(default_l, l_min, l_max)))
    st.session_state["prop_snapshot_log_l"] = min(
        max(st.session_state.get("prop_snapshot_log_l", default_log_l), log_l_min), log_l_max
    )
    log_l = st.slider(
        "Distance L (Mpc, log₁₀ scale)", min_value=log_l_min, max_value=log_l_max,
        step=0.02, key="prop_snapshot_log_l",
        help="1 Mpc ≈ 3.26 million light-years.",
    )
    l_mpc = 10 ** log_l
    st.caption(f"= {l_mpc:,.2f} Mpc")

    if source.kind == "species":
        composition = prop.composition(*source.species, energy_ev, tuple(snapshot_l_grid.tolist()), config)
        # width="content", not "stretch": the figure's own width/height
        # (set via equal_aspect_grid_size) already matches the tracked A/Z
        # range's aspect ratio, so stretching it to fill the container
        # would reintroduce the empty-gutter padding that sizing avoids.
        breakdown_event = st.plotly_chart(
            composition_nuclide_chart_figure(composition, l_mpc, source.species),
            width="content", on_select="rerun", selection_mode="points", key="prop_breakdown_chart",
        )
        clicked_points = breakdown_event.selection.points if breakdown_event and breakdown_event.selection else []
        if clicked_points:
            point = clicked_points[0]
            # The click lands on the transparent Scatter overlay (see
            # viz/propagation_plots.py for why the visible Heatmap can't
            # handle selection itself), whose x/y are the clicked
            # nuclide's (A, Z) directly and customdata its population
            # fraction -- only ever missing if the point is malformed.
            population_here = point.get("customdata")
            if point.get("x") is not None and point.get("y") is not None and population_here is not None:
                clicked_nuclide = (int(point["y"]), int(point["x"]))
                if (
                    st.session_state["prop_target_mode"] != "Single nuclide"
                    or st.session_state["prop_target_species"] != clicked_nuclide
                ):
                    st.session_state["prop_target_mode"] = "Single nuclide"
                    st.session_state["prop_target_species"] = clicked_nuclide
                    st.rerun()
    else:
        st.caption("Composition snapshot needs a single-nuclide source; pick one above to see it.")
